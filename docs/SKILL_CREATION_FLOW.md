# Documentation Skill Creation Flow

This document traces the **ACTUAL** code paths for documentation-based skill creation in Skill Seekers v3.0+.

## Table of Contents

- [Overview](#overview)
- [Reference Units Pipeline](#reference-units-pipeline)
- [Output Structure](#output-structure)
- [Configuration Guide](#configuration-guide)

---

## Overview

**Skill Seekers v3.0** uses a single, LLM-powered pipeline for creating skills from scraped documentation:

**Reference Units Pipeline** - 5-phase LLM extraction system (extraction → validation → generalization → synthesis → consolidation)

### Breaking Changes from v2.x

- ❌ **Legacy pipeline removed** - `build_skill_legacy()` and all legacy categorization methods deleted
- ❌ **No more keyword-based categorization** - `smart_categorize()`, `llm_categorize()` removed
- ❌ **No more optional API key** - ANTHROPIC_API_KEY is now **mandatory**
- ✅ **Reference units is the only pipeline** - Superior quality, concept-based organization
- ✅ **Simpler codebase** - 3,578 lines of dead code removed

### Requirements

```bash
# MANDATORY: Set your Anthropic API key
export ANTHROPIC_API_KEY=sk-ant-...

# Get your API key from:
# https://console.anthropic.com/
```

---

## Reference Units Pipeline

**Function:** `build_skill_with_reference_units()` in `doc_scraper.py`

**Status:** Production-ready, default and only pipeline

### Execution Flow

```
┌─────────────────────────────────────────────────────────────┐
│               REFERENCE UNITS PIPELINE FLOW                 │
│                    (5-Phase System)                         │
└─────────────────────────────────────────────────────────────┘

0. Load Scraped Data
   ├─ Method: load_scraped_data()
   ├─ Input:  {data_dir}/pages/*.json
   └─ Output: List[Dict] (pages)
           │
           ▼
┌────────────────────────────────────────────────────────────┐
│ PHASE 1: EXTRACTION (LLM + async)                         │
└────────────────────────────────────────────────────────────┘
   ├─ Module: reference_unit_extractor.py
   ├─ Function: extract_reference_units_async(pages, data_dir)
   │
   ├─ Process (per page, parallel):
   │  ├─ Setup DSPy (Claude Sonnet 4)
   │  ├─ Signature: ReferenceUnitSignature
   │  ├─ Extract: code + explanation pairs
   │  ├─ Classify: category + concept
   │  ├─ Track: source_url, line_start, line_end
   │  └─ Workers: 10 concurrent
   │
   ├─ Output: {data_dir}/reference_units/page_{hash}.json
   │          (List[ReferenceUnit])
   │
   └─ Stats: units_extracted, pages_processed, errors
           │
           ▼
┌────────────────────────────────────────────────────────────┐
│ PHASE 2: VALIDATION (deterministic)                       │
└────────────────────────────────────────────────────────────┘
   ├─ Module: reference_unit_validator.py
   ├─ Function: validate_all_units_async(units_dir, pages)
   │
   ├─ Checks (per unit):
   │  ├─ Code validation: Exact string match in source
   │  │  └─ Threshold: code_threshold (default: 1.0 = 100%)
   │  ├─ Prose validation: Fuzzy match in content
   │  │  └─ Threshold: prose_threshold (default: 0.95 = 95%)
   │  └─ Retry logic: max_retries (default: 3)
   │
   ├─ Corrections (if failed):
   │  ├─ Signature: CorrectionSignature
   │  ├─ Attempt: Re-extract with exact match requirement
   │  └─ Orphans: OrphanedBlockSignature for unmatched code
   │
   ├─ Output: {data_dir}/reference_units_validated/
   │          (units marked: validated=true/false)
   │
   └─ Stats: validation_rate (% passed)
           │
           ▼
┌────────────────────────────────────────────────────────────┐
│ PHASE 3: GENERALIZATION (LLM + mapping)                   │
└────────────────────────────────────────────────────────────┘
   ├─ Module: reference_unit_generalizer.py
   ├─ Functions:
   │  ├─ generalize_categories_and_concepts(units, skill_name)
   │  ├─ apply_canonical_mappings(units, cat_map, con_map)
   │  └─ group_by_canonical(units)
   │
   ├─ Process:
   │  ├─ Collect unique terms (categories, concepts)
   │  ├─ LLM call: CategoryGeneralizer signature
   │  │  └─ Maps: "typography", "text_styling" → "typography"
   │  ├─ LLM call: ConceptBatchGeneralizer (batched)
   │  │  └─ Maps: "text_color", "font_color" → "text_color"
   │  └─ Generate guidelines (per concept)
   │
   ├─ Output:
   │  ├─ Units: canonical_category, canonical_concept added
   │  ├─ {data_dir}_generalized/ (artifacts)
   │  └─ Returns: (cat_map, con_map, guidelines)
   │
   └─ Stats: canonical_categories, canonical_concepts
           │
           ▼
┌────────────────────────────────────────────────────────────┐
│ PHASE 4: SYNTHESIS (LLM + lineage)                        │
└────────────────────────────────────────────────────────────┘
   ├─ Module: reference_unit_synthesizer.py
   ├─ Function: synthesize_all_concepts_async(grouped_units)
   │
   ├─ Process (per concept, parallel):
   │  ├─ Signature: ConceptSynthesizer
   │  ├─ Input: All ReferenceUnits for one concept
   │  ├─ Output: SynthesizedUnit
   │  │  ├─ title: Display name
   │  │  ├─ introduction: Overview paragraph
   │  │  └─ examples: List[Example]
   │  │     ├─ subsection_title
   │  │     ├─ explanation
   │  │     ├─ code (EXACT from source)
   │  │     └─ language
   │  │
   │  └─ Lineage validation:
   │     ├─ Check: Each code block exists in source units
   │     ├─ Threshold: 90% similarity required
   │     └─ Retry: SynthesisCorrectionSignature if failed
   │
   ├─ Output: {data_dir}_synthesized/
   │          Dict[category → Dict[concept → SynthesizedUnit]]
   │
   └─ Stats: concepts_synthesized, lineage_validation_rate
           │
           ▼
┌────────────────────────────────────────────────────────────┐
│ PHASE 5: CONSOLIDATION (file generation)                  │
└────────────────────────────────────────────────────────────┘
   ├─ Module: reference_unit_consolidator.py
   ├─ Function: consolidate_all_categories(synthesized, refs_dir)
   │
   ├─ Process (per category):
   │  ├─ Estimate file size
   │  ├─ Decision: Split if > max_lines (default: 1000)
   │  │
   │  ├─ Splitting strategies:
   │  │  ├─ Prefix detection (e.g., "layout_flex", "layout_grid")
   │  │  ├─ Semantic clustering
   │  │  └─ Alphabetical chunks
   │  │
   │  └─ Generate markdown:
   │     ├─ consolidate_category_to_markdown(cat, concepts, path)
   │     │
   │     ├─ Format:
   │     │  ├─ "# {Category Title}"
   │     │  ├─ "## Table of Contents" (concept list)
   │     │  ├─ Per concept:
   │     │  │  ├─ "## {concept.title}"
   │     │  │  ├─ introduction paragraph
   │     │  │  ├─ Per example:
   │     │  │  │  ├─ "### {subsection_title}"
   │     │  │  │  ├─ explanation
   │     │  │  │  └─ ```{language}\n{code}\n```
   │     │  │  └─ "---"
   │     │  │
   │     │  └─ Lineage warnings (if validation failed)
   │     │
   │     └─ Output: {skill_dir}/references/{category}.md
   │
   ├─ Generate index:
   │  └─ generate_hierarchical_index(categories, file_mapping)
   │
   └─ Stats: files_generated, concepts_count, examples_count
           │
           ▼
6. AI Enhancement (Recommended)
   ├─ Method: enhance_skill_local.py or enhance_skill.py
   ├─ Note: Creates comprehensive SKILL.md from synthesized units
   └─ Output: Enhanced {skill_dir}/SKILL.md
           │
           ▼
       ✅ DONE
```

### 5-Phase Details

#### Phase 1: Extraction

**Module:** `reference_unit_extractor.py`

**Input:** Scraped pages (JSON)

**Process:**
- LLM extracts code + explanation pairs
- Assigns category + concept to each unit
- Parallel processing (10 workers)

**Output:** `{data_dir}/reference_units/page_{hash}.json`

**Data Model:**
```python
{
    "code": "EXACT verbatim code from source",
    "explanation": "EXACT verbatim explanation",
    "category": "typography",
    "concept": "text_color",
    "source_url": "https://...",
    "source_line_start": 42,
    "source_line_end": 45,
    "validated": false,
    "validation_error": null
}
```

#### Phase 2: Validation

**Module:** `reference_unit_validator.py`

**Input:** Extracted units

**Process:**
- Code validation: Exact string match (100% threshold)
- Prose validation: Fuzzy match (95% threshold)
- Retry logic with correction signature (max 3 attempts)

**Output:** Units marked with `validated: true/false`

**Correction Strategy:**
- Single-unit targeted re-extraction
- Orphaned block detection for unmatched code

#### Phase 3: Generalization

**Module:** `reference_unit_generalizer.py`

**Input:** Validated units

**Process:**
- Collect unique categories/concepts
- LLM creates canonical vocabulary
- Maps synonyms: "text_styling" → "typography"
- Generates organization guidelines

**Output:**
- Canonical mappings (category_map, concept_map)
- Guidelines for synthesis

**Purpose:** Prevent fragmentation (e.g., "layout", "layouts", "layout_utilities" → "layout")

#### Phase 4: Synthesis

**Module:** `reference_unit_synthesizer.py`

**Input:** Grouped units by canonical concept

**Process:**
- LLM synthesizes multiple units into one documentation section
- Creates introduction + subsections
- CRITICAL: Lineage validation ensures no hallucinated code

**Output:** `SynthesizedUnit` with:
- `title`: Display name
- `introduction`: Overview paragraph
- `examples`: List of subsections with code

**Lineage Validation:**
- Every code block must match a source unit (90% similarity)
- Prevents LLM from inventing examples

#### Phase 5: Consolidation

**Module:** `reference_unit_consolidator.py`

**Input:** Synthesized units

**Process:**
- Estimates file size per category
- Splits large categories (> 1000 lines)
- Generates markdown with TOC

**Output:** `{skill_dir}/references/{category}.md`

**Format:**
```markdown
# Typography

## Table of Contents
- [Text Color](#text-color)
- [Font Size](#font-size)

## Text Color

Control the text color of an element using color utilities.

### Basic Usage

Use utilities like text-blue-600 to set text color:

```jsx
<p class="text-blue-600">Hello</p>
```

### With Opacity

Apply opacity modifiers:

```jsx
<p class="text-blue-600/50">Hello</p>
```

---

## Font Size
...
```

---

## Output Structure

```
output/{name}/
├── SKILL.md                        # Main skill file (enhanced)
└── references/
    ├── index.md                    # Hierarchical navigation
    ├── typography.md               # Synthesized concepts
    ├── layout-flex.md              # Split subcategory (if needed)
    ├── layout-grid.md              # Split subcategory (if needed)
    └── ...
```

**Characteristics:**
- ✅ Semantic structure (concept-based, not page-based)
- ✅ Prevents category fragmentation
- ✅ Lineage validation (no hallucinated code)
- ✅ Smart file splitting (auto-splits at 1000 lines)
- ✅ Higher quality documentation
- ⚠️ Requires ANTHROPIC_API_KEY (mandatory)
- ⚠️ Slower than legacy (30-90 min for large docs)

---

## Configuration Guide

### Basic Configuration

```json
{
  "name": "react",
  "description": "When to use this skill",
  "base_url": "https://react.dev/",
  "selectors": {
    "main_content": "article",
    "title": "h1",
    "code_blocks": "pre code"
  },
  "rate_limit": 0.5,
  "max_pages": 500
}
```

**Note:** `use_reference_units` config key is **deprecated** - reference units is now the default and only pipeline.

### Advanced Configuration

```json
{
  "name": "react",
  "base_url": "https://react.dev/",
  "ru_workers": 10,
  "code_threshold": 1.0,
  "prose_threshold": 0.95,
  "max_retries": 3,
  "no_generalization": false
}
```

**Parameters:**
- `ru_workers`: Parallel workers (default: 10)
- `code_threshold`: Code match strictness (default: 1.0 = 100%)
- `prose_threshold`: Prose match strictness (default: 0.95 = 95%)
- `max_retries`: Validation retry attempts (default: 3)
- `no_generalization`: Skip Phase 3 (default: false)

### Deprecated Config Keys

The following config keys are **deprecated** in v3.0 and will be ignored with a warning:

- ❌ `use_reference_units` - Always true (only pipeline available)
- ❌ `llm_categorization` - Removed with legacy pipeline
- ❌ `categories` - Not used by reference units (LLM extracts concepts)

---

## Migration from v2.x

### Step 1: Set API Key

```bash
# REQUIRED in v3.0
export ANTHROPIC_API_KEY=sk-ant-...
```

### Step 2: Remove Deprecated Flags

**Old v2.x command:**
```bash
skill-seekers scrape --config react.json --use-reference-units
```

**New v3.0 command:**
```bash
skill-seekers scrape --config react.json
# Reference units is now the default
```

### Step 3: Clean Up Configs

Remove deprecated keys from your config files:

```diff
{
  "name": "react",
  "base_url": "https://react.dev/",
- "use_reference_units": true,
- "llm_categorization": false,
- "categories": {
-   "getting_started": ["intro"],
-   "api": ["hooks"]
- }
}
```

### Step 4: Update CI/CD

Ensure your CI/CD pipeline has ANTHROPIC_API_KEY set:

```yaml
# .github/workflows/build-skills.yml
env:
  ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
```

---

## Performance Characteristics

| Operation | Time | Notes |
|-----------|------|-------|
| Phase 1: Extraction | 10-30 min | LLM calls, 10 workers |
| Phase 2: Validation | 5-15 min | Deterministic + retries |
| Phase 3: Generalization | 1-3 min | LLM calls (batched) |
| Phase 4: Synthesis | 10-25 min | LLM calls, parallel |
| Phase 5: Consolidation | 1-2 min | File generation |
| **Total** | **30-90 min** | Depends on doc size |

**Optimization Tips:**
- Increase `ru_workers` for faster extraction (default: 10)
- Use `--skip-scrape` to rebuild from cache
- Consider `no_generalization: true` for smaller docs

---

## Conclusion

Skill Seekers v3.0 uses a single, high-quality pipeline:

**Reference Units Pipeline**
- LLM-powered concept extraction
- 5-phase validation and synthesis
- Lineage validation prevents hallucinations
- Semantic, concept-based organization
- Production-ready and battle-tested

**Benefits:**
- ✅ Higher quality skills (concept-based vs page-based)
- ✅ No category fragmentation
- ✅ Simpler codebase (3,578 lines removed)
- ✅ Consistent output quality

**Requirements:**
- ⚠️ ANTHROPIC_API_KEY mandatory
- ⚠️ Slower build time (30-90 min)
- ⚠️ API costs (~$0.50-2 per skill)

**Recommendation:**
For the best skill quality, use the reference units pipeline (now the only option). If API costs are a concern, consider AI enhancement in LOCAL mode (uses Claude Code Max plan, no API charges).

---

**Last Updated:** 2026-01-13
**Codebase Version:** v3.0.0
