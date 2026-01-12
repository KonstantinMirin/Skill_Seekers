#!/usr/bin/env python3
"""
Phase 4: Reference Unit Synthesis

Synthesizes multiple reference units per concept into unified documentation.
Includes critical lineage validation to prevent hallucinated code.
"""

import asyncio
import json
import logging
import textwrap
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import dspy
except ImportError:
    dspy = None

from .reference_unit import Example, ReferenceUnit, SynthesisStats, SynthesizedUnit

logger = logging.getLogger(__name__)


class ConceptSynthesizer(dspy.Signature):
    """
    Synthesize reference units for a single concept.

    CRITICAL CONSTRAINTS:
    - Use EXACT code blocks from reference units (DO NOT MODIFY CODE)
    - Create subsections for different aspects (Option B: coarse-grained)
    - Write clear introduction that ties examples together
    - Each example must be traceable to source units
    - Follow guideline for subsection organization

    PATTERN: Progressive Disclosure
    - Introduction: High-level overview
    - Subsections: Organized by use case or complexity
    - Examples: Concrete, runnable code with explanations
    """

    # Input fields
    concept_name: str = dspy.InputField(
        desc="Canonical concept name (e.g., 'text_color', 'padding', 'useState')"
    )
    category_name: str = dspy.InputField(
        desc="Canonical category name (e.g., 'typography', 'layout', 'hooks')"
    )
    reference_units: str = dspy.InputField(
        desc="JSON array of ReferenceUnit objects (all units for this concept). "
        "Each unit has: {code, explanation, source_url, ...}"
    )
    concept_guideline: str = dspy.InputField(
        desc="Guidance for organizing subsections (e.g., 'basic usage, modifiers, custom values')"
    )

    # Output field
    synthesized_unit: str = dspy.OutputField(
        desc="JSON object with structure: "
        "{"
        "  'title': 'Display Title',  // Human-friendly"
        "  'introduction': 'Overview paragraph...',  // Ties examples together"
        "  'examples': ["
        "    {"
        "      'subsection_title': 'Basic Usage',  // Subsection name"
        "      'explanation': 'Description...',  // What this example shows"
        "      'code': 'EXACT code from reference unit',  // DO NOT MODIFY"
        "      'language': 'css'  // Programming language"
        "    },"
        "    ..."
        "  ]"
        "}"
    )


class SynthesisCorrectionSignature(dspy.Signature):
    """
    Correct a synthesis that failed lineage validation.

    The previous synthesis generated code that doesn't match any source unit.
    You must RE-SELECT code from the provided reference_units EXACTLY.

    CRITICAL: Copy code CHARACTER-FOR-CHARACTER from reference_units.
    DO NOT modify, combine, or create new code.
    """

    concept_name: str = dspy.InputField(desc="Concept being synthesized")
    category_name: str = dspy.InputField(desc="Category name")
    reference_units: str = dspy.InputField(
        desc="JSON array of source ReferenceUnit objects. "
        "You MUST use code EXACTLY as it appears here."
    )
    failed_examples: str = dspy.InputField(
        desc="JSON array of examples that failed validation: "
        "[{'subsection_title': '...', 'code': '...', 'error': 'not found in source'}]"
    )
    concept_guideline: str = dspy.InputField(desc="Subsection organization guidance")

    corrected_examples: str = dspy.OutputField(
        desc="JSON array of corrected examples. Each example MUST use "
        "code that is an EXACT copy from reference_units. Format: "
        "[{'subsection_title': '...', 'explanation': '...', "
        "'code': 'EXACT code from reference_units', 'language': '...'}]"
    )


def normalize_code_for_comparison(code: str) -> str:
    """
    Normalize code for lineage validation.

    Normalization:
    - Strip leading/trailing whitespace
    - Collapse consecutive blank lines to single blank
    - Normalize indentation (dedent)
    - Preserve code structure and content

    Does NOT:
    - Change code semantics
    - Remove comments
    - Modify strings
    """
    # Dedent (normalize indentation)
    normalized = textwrap.dedent(code)

    # Strip outer whitespace
    normalized = normalized.strip()

    # Collapse consecutive blank lines
    lines = normalized.split("\n")
    result_lines = []
    prev_blank = False
    for line in lines:
        is_blank = line.strip() == ""
        if is_blank:
            if not prev_blank:
                result_lines.append("")
            prev_blank = True
        else:
            result_lines.append(line)
            prev_blank = False

    return "\n".join(result_lines)


def validate_synthesis_lineage(
    synthesized: SynthesizedUnit,
) -> Tuple[bool, List[Tuple[int, str, str]]]:
    """
    Verify all code blocks trace to source units.

    Lineage validation algorithm:
    1. Normalize all source codes
    2. For each example code:
       - Normalize
       - Check exact match
       - Check subset (example is part of source)
       - Check superset (example contains source + context)
    3. Report orphaned blocks (no lineage)

    Args:
        synthesized: SynthesizedUnit to validate

    Returns:
        (is_valid, orphaned_blocks)
        orphaned_blocks: [(example_index, subsection_title, code_preview)]
    """
    # Normalize all source codes
    source_codes = [
        normalize_code_for_comparison(u.code) for u in synthesized.source_units
    ]

    orphaned_blocks = []

    for i, example in enumerate(synthesized.examples, 1):
        normalized_code = normalize_code_for_comparison(example.code)

        # Check exact match
        if normalized_code in source_codes:
            continue

        # Check subset (synthesized is part of source)
        is_subset = any(normalized_code in src for src in source_codes)
        if is_subset:
            continue

        # Check superset (synthesized contains source)
        # This handles cases where LLM adds minor context
        contains_source = any(src in normalized_code for src in source_codes)
        if contains_source:
            # Log warning but don't fail (acceptable if minimal additions)
            logger.warning(
                f"Example {i} ({example.subsection_title}) contains source "
                f"but has additions. Manual review recommended."
            )
            continue

        # NO MATCH - orphaned block
        code_preview = normalized_code[:100].replace("\n", " ")
        orphaned_blocks.append((i, example.subsection_title, code_preview))

    is_valid = len(orphaned_blocks) == 0

    if not is_valid:
        logger.error(f"❌ Lineage validation FAILED for {synthesized.concept}:")
        for idx, title, preview in orphaned_blocks:
            logger.error(f"  Example {idx} ({title}): {preview}...")
    else:
        logger.info(
            f"✅ Lineage validation PASSED for {synthesized.concept}: "
            f"All {len(synthesized.examples)} examples traced"
        )

    return is_valid, orphaned_blocks


def synthesize_concept(
    concept_name: str,
    category_name: str,
    units: List[ReferenceUnit],
    guideline: str,
    max_correction_attempts: int = 2,
) -> SynthesizedUnit:
    """
    Synthesize all units for a single concept with lineage correction.

    Strategy (Option B - Coarse-grained):
    1. Call LLM to organize units into subsections
    2. LLM creates introduction paragraph
    3. For each subsection, LLM selects representative examples
    4. Each example keeps EXACT code from source
    5. Validate lineage
    6. If lineage fails, attempt targeted correction

    Args:
        concept_name: Canonical concept name
        category_name: Canonical category name
        units: All ReferenceUnit objects for this concept
        guideline: Subsection organization guidance
        max_correction_attempts: Max retries for lineage correction

    Returns:
        SynthesizedUnit with lineage validation
    """
    if dspy is None:
        # Fallback: create simple synthesis without LLM
        logger.warning(
            f"dspy not available - creating simple synthesis for {concept_name}"
        )
        return _create_simple_synthesis(concept_name, category_name, units)

    logger.debug(f"Synthesizing {category_name}/{concept_name} ({len(units)} units)...")

    # Prepare input
    units_json = json.dumps([u.to_dict() for u in units])

    # Call LLM
    synthesizer = dspy.Predict(ConceptSynthesizer)
    result = synthesizer(
        concept_name=concept_name,
        category_name=category_name,
        reference_units=units_json,
        concept_guideline=guideline,
    )

    # Parse result
    try:
        synth_data = json.loads(result.synthesized_unit)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse LLM output: {e}")
        logger.error(f"Output: {result.synthesized_unit[:500]}...")
        # Fallback to simple synthesis
        return _create_simple_synthesis(concept_name, category_name, units)

    # Create Example objects
    examples = _parse_examples(synth_data.get("examples", []))

    # Create SynthesizedUnit
    synthesized = SynthesizedUnit(
        concept=concept_name,
        category=category_name,
        title=synth_data.get("title", concept_name.replace("_", " ").title()),
        introduction=synth_data.get("introduction", ""),
        examples=examples,
        source_units=units,
        lineage_valid=False,  # Will be set by validation
    )

    # Validate lineage
    is_valid, orphaned = validate_synthesis_lineage(synthesized)

    # Attempt correction if lineage fails
    if not is_valid and max_correction_attempts > 0:
        synthesized = _attempt_lineage_correction(
            synthesized=synthesized,
            orphaned_blocks=orphaned,
            units=units,
            units_json=units_json,
            guideline=guideline,
            max_attempts=max_correction_attempts,
        )
        # Re-validate after correction
        is_valid, _ = validate_synthesis_lineage(synthesized)

    synthesized.lineage_valid = is_valid
    return synthesized


def _parse_examples(examples_data: List[dict]) -> List[Example]:
    """Parse example dictionaries into Example objects."""
    examples = []
    for ex in examples_data:
        try:
            example = Example(
                subsection_title=ex["subsection_title"],
                explanation=ex["explanation"],
                code=ex["code"],
                language=ex.get("language", "text"),
            )
            examples.append(example)
        except KeyError as e:
            logger.warning(f"Skipping example with missing field: {e}")
            continue
    return examples


def _attempt_lineage_correction(
    synthesized: SynthesizedUnit,
    orphaned_blocks: List[Tuple[int, str, str]],
    units: List[ReferenceUnit],
    units_json: str,
    guideline: str,
    max_attempts: int,
) -> SynthesizedUnit:
    """
    Attempt to correct failed lineage by re-synthesizing with error feedback.

    Similar to Phase 2 validation correction - feeds the LLM what went wrong
    and asks it to re-select code from source units.
    """
    corrector = dspy.Predict(SynthesisCorrectionSignature)

    for attempt in range(max_attempts):
        # Build failed examples info
        failed_examples = []
        for idx, title, code_preview in orphaned_blocks:
            # Find the full example
            example = synthesized.examples[idx - 1]  # 1-indexed to 0-indexed
            failed_examples.append(
                {
                    "subsection_title": title,
                    "code": example.code,
                    "error": "Code not found in any source reference unit",
                }
            )

        logger.debug(
            f"  Correction attempt {attempt + 1}/{max_attempts} "
            f"for {len(failed_examples)} failed examples"
        )

        # Add attempt hint to bust cache
        attempt_hint = f"\n[Correction attempt {attempt + 1}/{max_attempts}]"

        result = corrector(
            concept_name=synthesized.concept,
            category_name=synthesized.category,
            reference_units=units_json,
            failed_examples=json.dumps(failed_examples) + attempt_hint,
            concept_guideline=guideline,
        )

        try:
            corrected_examples_data = json.loads(result.corrected_examples)
        except json.JSONDecodeError:
            logger.warning(f"  Failed to parse correction output, skipping attempt")
            continue

        # Replace failed examples with corrected ones
        corrected_map = {ex["subsection_title"]: ex for ex in corrected_examples_data}

        new_examples = []
        for i, example in enumerate(synthesized.examples):
            if example.subsection_title in corrected_map:
                corrected = corrected_map[example.subsection_title]
                new_examples.append(
                    Example(
                        subsection_title=corrected["subsection_title"],
                        explanation=corrected.get("explanation", example.explanation),
                        code=corrected["code"],
                        language=corrected.get("language", example.language),
                    )
                )
            else:
                new_examples.append(example)

        synthesized.examples = new_examples

        # Re-validate
        is_valid, orphaned_blocks = validate_synthesis_lineage(synthesized)
        if is_valid:
            logger.info(f"  ✅ Correction succeeded on attempt {attempt + 1}")
            return synthesized

    logger.warning(
        f"  Lineage correction failed after {max_attempts} attempts for "
        f"{synthesized.category}/{synthesized.concept}"
    )
    return synthesized


def _create_simple_synthesis(
    concept_name: str, category_name: str, units: List[ReferenceUnit]
) -> SynthesizedUnit:
    """
    Create simple synthesis without LLM (fallback).

    Just wraps each unit as an example.
    """
    examples = []
    for i, unit in enumerate(units, 1):
        example = Example(
            subsection_title=f"Example {i}",
            explanation=unit.explanation,
            code=unit.code,
            language="text",
        )
        examples.append(example)

    synthesized = SynthesizedUnit(
        concept=concept_name,
        category=category_name,
        title=concept_name.replace("_", " ").title(),
        introduction=f"Documentation for {concept_name}",
        examples=examples,
        source_units=units,
        lineage_valid=True,  # Simple wrapping always has lineage
    )

    return synthesized


def synthesize_all_concepts(
    grouped_units: Dict[str, Dict[str, List[ReferenceUnit]]],
    concept_guidelines: Dict[str, str],
    output_dir: Path,
) -> Dict[str, Dict[str, SynthesizedUnit]]:
    """
    Synthesize units for all concepts across all categories (sequential).

    Args:
        grouped_units: {category: {concept: [units]}}
        concept_guidelines: {concept: "subsection guidance"}
        output_dir: Directory to save synthesized units

    Returns:
        {category: {concept: synthesized_unit}}
    """
    synthesized = {}

    total_concepts = sum(len(concepts) for concepts in grouped_units.values())
    processed = 0

    for category, concepts in grouped_units.items():
        synthesized[category] = {}

        for concept, units in concepts.items():
            processed += 1
            guideline = concept_guidelines.get(
                concept, "Organize examples logically by use case or complexity"
            )

            logger.info(
                f"[{processed}/{total_concepts}] Synthesizing {category}/{concept}..."
            )

            synth_unit = synthesize_concept(
                concept_name=concept,
                category_name=category,
                units=units,
                guideline=guideline,
            )

            synthesized[category][concept] = synth_unit

    # Save synthesized units
    _save_synthesized_units(synthesized, output_dir)

    return synthesized


async def synthesize_all_concepts_async(
    grouped_units: Dict[str, Dict[str, List[ReferenceUnit]]],
    concept_guidelines: Dict[str, str],
    output_dir: Path,
    max_concurrency: int = 10,
) -> Dict[str, Dict[str, SynthesizedUnit]]:
    """
    Synthesize units for all concepts with parallel processing.

    Uses asyncio with semaphore to limit concurrent LLM calls.

    Args:
        grouped_units: {category: {concept: [units]}}
        concept_guidelines: {concept: "subsection guidance"}
        output_dir: Directory to save synthesized units
        max_concurrency: Maximum concurrent synthesis tasks (default 10)

    Returns:
        {category: {concept: synthesized_unit}}
    """
    # Flatten into task list
    tasks_info = []
    for category, concepts in grouped_units.items():
        for concept, units in concepts.items():
            guideline = concept_guidelines.get(
                concept, "Organize examples logically by use case or complexity"
            )
            tasks_info.append((category, concept, units, guideline))

    total_concepts = len(tasks_info)
    logger.info(
        f"Synthesizing {total_concepts} concepts with max_concurrency={max_concurrency}"
    )

    # Semaphore for concurrency control
    semaphore = asyncio.Semaphore(max_concurrency)

    # Progress counter
    completed = [0]  # Use list for mutable closure

    async def synthesize_one(
        category: str, concept: str, units: List[ReferenceUnit], guideline: str
    ) -> Tuple[str, str, SynthesizedUnit]:
        async with semaphore:
            # Run synthesis in thread pool (dspy is sync)
            synth_unit = await asyncio.to_thread(
                synthesize_concept,
                concept_name=concept,
                category_name=category,
                units=units,
                guideline=guideline,
            )
            completed[0] += 1
            status = "✅" if synth_unit.lineage_valid else "❌"
            logger.info(
                f"[{completed[0]}/{total_concepts}] {status} {category}/{concept}"
            )
            return category, concept, synth_unit

    # Run all tasks concurrently
    tasks = [
        synthesize_one(category, concept, units, guideline)
        for category, concept, units, guideline in tasks_info
    ]

    results = await asyncio.gather(*tasks)

    # Organize results by category/concept
    synthesized: Dict[str, Dict[str, SynthesizedUnit]] = {}
    for category, concept, synth_unit in results:
        if category not in synthesized:
            synthesized[category] = {}
        synthesized[category][concept] = synth_unit

    # Save synthesized units
    _save_synthesized_units(synthesized, output_dir)

    return synthesized


def validate_all_lineage(
    synthesized_units: Dict[str, Dict[str, SynthesizedUnit]],
) -> SynthesisStats:
    """
    Validate lineage for all synthesized units.

    Updates each unit's lineage_valid flag and returns statistics.

    Args:
        synthesized_units: {category: {concept: synthesized_unit}}

    Returns:
        SynthesisStats with validation results
    """
    stats = SynthesisStats()

    for category, concepts in synthesized_units.items():
        for concept, synth_unit in concepts.items():
            stats.concepts_synthesized += 1
            stats.examples_total += len(synth_unit.examples)
            stats.code_blocks_total += len(synth_unit.examples)

            if synth_unit.lineage_valid:
                stats.lineage_passed += 1
            else:
                stats.lineage_failed += 1
                stats.lineage_failures.append(f"{category}/{concept}")

    if stats.lineage_failures:
        logger.warning(
            f"\n⚠️  {len(stats.lineage_failures)} concepts failed lineage validation:"
        )
        for concept_path in stats.lineage_failures:
            logger.warning(f"  - {concept_path}")
        logger.warning(
            "\nThese concepts contain code that couldn't be traced to source units."
            "\nManual review required before consolidation."
        )
    else:
        logger.info(
            f"\n✅ All {stats.concepts_synthesized} concepts passed lineage validation"
        )

    return stats


def _save_synthesized_units(
    synthesized_units: Dict[str, Dict[str, SynthesizedUnit]], output_dir: Path
) -> None:
    """Save synthesized units to directory structure."""
    output_dir.mkdir(parents=True, exist_ok=True)

    for category, concepts in synthesized_units.items():
        category_dir = output_dir / category
        category_dir.mkdir(exist_ok=True)

        for concept, synth_unit in concepts.items():
            concept_file = category_dir / f"{concept}.json"
            with open(concept_file, "w", encoding="utf-8") as f:
                json.dump(synth_unit.to_dict(), f, indent=2, ensure_ascii=False)


def load_synthesized_units_from_dir(
    input_dir: Path,
) -> Dict[str, Dict[str, SynthesizedUnit]]:
    """
    Load synthesized units from directory structure.

    Expects:
        {input_dir}/{category}/{concept}.json

    Returns:
        {category: {concept: synthesized_unit}}
    """
    synthesized = {}

    if not input_dir.exists():
        logger.warning(f"Synthesized units directory does not exist: {input_dir}")
        return synthesized

    for category_dir in sorted(input_dir.iterdir()):
        if not category_dir.is_dir():
            continue

        category_name = category_dir.name
        synthesized[category_name] = {}

        for concept_file in sorted(category_dir.glob("*.json")):
            concept_name = concept_file.stem

            try:
                with open(concept_file, "r", encoding="utf-8") as f:
                    synth_data = json.load(f)

                synth_unit = SynthesizedUnit.from_dict(synth_data)
                synthesized[category_name][concept_name] = synth_unit
            except Exception as e:
                logger.warning(f"Failed to load {concept_file}: {e}")
                continue

    logger.info(f"Loaded {len(synthesized)} categories from {input_dir}")
    return synthesized
