# Agentic Adaptor Architecture

## Overview

The agentic adaptor creates high-quality SKILL.md files for scraped documentation using the Anthropic Agent SDK with embedded best practices from the Claude Code plugin marketplace.

## Design Philosophy

**Ship skill-development guidance with our distribution** rather than depending on marketplace plugin installation.

This ensures:
- **Reliability** - No dependency on users having marketplace plugins installed
- **Simplicity** - Basic file tools only, no complex marketplace path searching
- **Maintainability** - Single source of truth in skill-creation.md
- **Customization** - Tailored guidance for documentation skills specifically

## Architecture

### Directory Structure

```
skill-seekers/
├── src/skill_seekers/cli/
│   ├── agentic/
│   │   ├── prompts/
│   │   │   └── skill-creation.md  ← Local copy of marketplace skill (customized)
│   │   ├── enhancer.py            ← AgenticEnhancer implementation
│   │   ├── prompts.py             ← System prompt loading
│   │   └── __init__.py
│   └── adaptors/
│       └── agentic.py             ← AgenticAdaptor implementation
└── tests/test_adaptors/
    └── test_agentic_adaptor.py    ← 22 tests (all passing)
```

### Key Components

#### 1. `skill-creation.md` - Customized Skill Guide

**Source:** Copy of Claude Code plugin-dev's skill-development SKILL.md
**Location:** `src/skill_seekers/cli/agentic/prompts/skill-creation.md`
**Size:** 585 lines (customized from 637 lines original)

**Customizations made:**
- Focused on documentation skills (React, Django, FastAPI examples)
- Removed plugin-specific sections (commands/, agents/, hooks/)
- Removed scripts/ and assets/ directories (not used for doc skills)
- Simplified 6-step process to 4 steps focused on Step 4 (Edit the Skill)
- Added "Creating Documentation Skills from Scraped Content" section
- Updated examples to show navigation patterns for library documentation

**Key sections:**
- Progressive Disclosure Design Principle
- Skill Creation Process (4 steps)
- YAML frontmatter requirements
- Writing style guidelines (imperative/infinitive form, third-person)
- Validation checklist
- Common mistakes to avoid

#### 2. `agentic.py` - AgenticAdaptor

**Location:** `src/skill_seekers/cli/adaptors/agentic.py`
**Size:** 646 lines (reduced from 891 lines, 27.5% reduction)

**Removed complexity:**
- ❌ `load_skill_guide` tool (92 lines) - replaced with local file load
- ❌ `validate_skill` tool (116 lines) - agent validates naturally
- ❌ Hardcoded marketplace paths - no longer needed
- ❌ Special tool result handling - simplified

**Current implementation:**
```python
# Load local skill guide at module level
def _load_skill_creation_guide() -> str:
    guide_path = Path(__file__).parent.parent / "agentic/prompts/skill-creation.md"
    if guide_path.exists():
        content = guide_path.read_text(encoding='utf-8')
        parts = content.split('---', 2)  # Skip YAML frontmatter
        if len(parts) >= 3:
            return parts[2].strip()
        return content
    return "..."  # Minimal fallback

# System prompt with embedded guide
SYSTEM_PROMPT = f"""
{_load_skill_creation_guide()}

## Your Current Task
You are working in a skill directory where references/ contains scraped library documentation.
Create SKILL.md following the guidance above.
"""

# Minimal tool set (5 tools)
TOOLS = [
    glob_tool,
    read_tool,
    grep_tool,
    write_tool,
    bash_tool
]
```

**Agent workflow:**
1. Agent receives task with embedded skill creation guidance
2. Uses glob_tool to explore references/ structure
3. Uses read_tool to sample documentation files
4. Uses grep_tool to find code examples
5. Uses write_tool to create SKILL.md
6. Self-validates using guidance from system prompt

#### 3. `prompts.py` - System Prompt Loading

**Location:** `src/skill_seekers/cli/agentic/prompts.py`
**Purpose:** Load skill guide and build system prompt for AgenticEnhancer

**Implementation:**
```python
def _load_skill_creation_guide() -> str:
    """Load our local copy of skill-creation guidance."""
    guide_path = Path(__file__).parent / "prompts/skill-creation.md"
    # ... same loading logic as agentic.py

SYSTEM_PROMPT = f"""
{_load_skill_creation_guide()}

## Your Current Task
...
"""
```

Shared by `enhancer.py` for consistency.

### Before vs After

| Aspect | Before (Over-Engineered) | After (Simplified) |
|--------|--------------------------|-------------------|
| **Line Count** | 891 lines | 646 lines (-27.5%) |
| **Tools** | 7 (including custom marketplace access) | 5 (standard file tools only) |
| **Dependencies** | Requires marketplace plugin installed | Ships with customized guide |
| **Complexity** | Hardcoded paths, silent fallbacks | Single local file, clean |
| **Maintenance** | Brittle marketplace path searches | Stable local copy |
| **Tests** | 26 tests | 22 tests (removed obsolete ones) |

## Usage

### Basic Enhancement

```python
from skill_seekers.cli.adaptors import get_adaptor

# Get agentic adaptor
adaptor = get_adaptor('agentic')

# Enhance skill
success = adaptor.enhance(
    skill_dir='output/react/',
    api_key=os.getenv('ANTHROPIC_API_KEY')
)
```

### What Happens

```
Starting agentic enhancement for: /path/to/output/react
References directory: /path/to/output/react/references
Agent has access to:
  - Skill creation guide (embedded in system prompt)
  - File system tools for exploring references/

--- Iteration 1/20 ---
[Tool Call]: glob_tool({'pattern': 'references/**/*.md'})
[Tool Result]: references/index.md
references/getting-started.md
references/api/hooks.md...

--- Iteration 2/20 ---
[Tool Call]: read_tool({'file_path': 'references/index.md', 'limit': 100})
[Tool Result]: # React Documentation...

--- Iteration 5/20 ---
[Tool Call]: write_tool({'file_path': 'SKILL.md', 'content': '---\nname: react\n...'})
✅ SKILL.md created!

Validation:
  - SKILL.md exists: Yes
  - Lines: 387 (target: <500)
  - Has frontmatter: True
  - Code examples: ~8
```

### Expected Output Quality

The created SKILL.md will have:
- ✅ YAML frontmatter (name, description, version)
- ✅ Third-person description with specific trigger phrases
- ✅ Lean body (<500 lines)
- ✅ 5-8 SHORT code examples (5-20 lines each)
- ✅ Quick reference section
- ✅ Documentation structure description
- ✅ Navigation to key reference files
- ✅ Imperative/infinitive writing style (not "you should")

## Testing

### Test Suite

**File:** `tests/test_adaptors/test_agentic_adaptor.py`
**Total tests:** 22 (all passing)

**Test categories:**
1. **Registration** (2 tests) - Platform availability, get adaptor
2. **Adaptor basics** (7 tests) - Platform info, API key validation, packaging
3. **Tools** (10 tests) - glob, read, grep, write, bash tools
4. **Enhancement** (3 tests) - Requires references dir, API key, creates SKILL.md

### Running Tests

```bash
# All agentic adaptor tests
pytest tests/test_adaptors/test_agentic_adaptor.py -v

# Specific test class
pytest tests/test_adaptors/test_agentic_adaptor.py::TestAgenticAdaptorTools -v

# Expected output
============================== test session starts ==============================
...
22 passed in 0.34s
```

## How It Works

### System Prompt Construction

1. **At module load time:**
   - `_load_skill_creation_guide()` reads `prompts/skill-creation.md`
   - Skips YAML frontmatter (splits on `---`)
   - Returns guide body (~585 lines of expertise)

2. **System prompt built:**
   - Skill guide content (comprehensive best practices)
   - Plus current task context (scraped docs, references/)
   - Total: ~600-650 lines of guidance

3. **Agent receives:**
   - Complete skill creation methodology
   - Progressive disclosure principles
   - Validation criteria
   - Writing style requirements
   - Examples and anti-patterns

### Agent Workflow

```
User: enhance output/react/ --target agentic

    ↓

AgenticAdaptor.enhance() called
    → Loads skill guide into system prompt
    → Initializes Anthropic client
    → Creates agent with 5 file tools

    ↓

Agent receives task:
    "Create SKILL.md for scraped documentation in: react"

    ↓

Agent reads system prompt:
    → Understands skill creation process
    → Learns progressive disclosure
    → Knows validation criteria

    ↓

Agent explores references/ (3-5 iterations):
    → glob_tool("references/**/*.md")
    → read_tool("references/index.md")
    → grep_tool("```", "references/")

    ↓

Agent creates SKILL.md (1-2 iterations):
    → write_tool("SKILL.md", content)
    → Self-validates against embedded criteria

    ↓

✅ High-quality SKILL.md created
```

## Key Design Decisions

### 1. Why Local Copy Instead of Marketplace Access?

**Problem:** Marketplace paths are brittle and user-dependent
**Solution:** Ship customized guide with our distribution

**Benefits:**
- Works for anyone who clones the repo
- No dependency on marketplace plugin installation
- Can customize for our specific use case
- Stable and predictable

### 2. Why Remove Custom Tools?

**Problem:** `load_skill_guide` and `validate_skill` tools duplicated functionality
**Solution:** Embed guidance in system prompt, agent validates naturally

**Benefits:**
- Simpler tool set (5 vs 7)
- Reduced code (646 vs 891 lines)
- Agent learns best practices from prompt
- No custom tool execution logic

### 3. Why Keep Both agentic.py and enhancer.py?

**Reason:** Different use cases and flexibility

- `agentic.py` - Full adaptor implementing SkillAdaptor interface
- `enhancer.py` - Standalone enhancer that can be used independently
- Both share same system prompt via `prompts.py`

### 4. Why Customize the Marketplace Skill?

**Original:** 637 lines for generic Claude Code plugin skills
**Customized:** 585 lines focused on documentation skills

**Changes:**
- Removed plugin-specific sections (30+ lines)
- Added documentation-specific workflow (20+ lines)
- Simplified 6-step process to 4 steps
- Updated examples to React, Django, FastAPI

**Result:** Tailored guidance for our exact use case

## Maintenance

### Updating the Skill Guide

The skill guide is a local copy. To sync with marketplace updates:

```bash
# 1. Copy latest from marketplace
cp ~/.claude/plugins/marketplaces/claude-plugins-official/plugins/plugin-dev/skills/skill-development/SKILL.md \
   /tmp/skill-development-new.md

# 2. Review changes
diff src/skill_seekers/cli/agentic/prompts/skill-creation.md /tmp/skill-development-new.md

# 3. Manually merge updates while preserving customizations
# Keep our doc-specific sections, update universal best practices

# 4. Test
pytest tests/test_adaptors/test_agentic_adaptor.py -v
```

**Frequency:** Check every 3-6 months or when plugin-dev has major updates

### Adding New Features

To extend the agentic adaptor:

1. **Add tools** - Define in `TOOLS` list, implement `_tool_name()` method
2. **Update prompt** - Modify `prompts/skill-creation.md` or `SYSTEM_PROMPT` suffix
3. **Add tests** - Add to `test_agentic_adaptor.py`
4. **Document** - Update this file

## Troubleshooting

### Skill Guide Not Loading

**Symptom:** Agent uses minimal fallback prompt
**Cause:** `prompts/skill-creation.md` not found

**Fix:**
```bash
# Verify file exists
ls -l src/skill_seekers/cli/agentic/prompts/skill-creation.md

# If missing, copy from marketplace
cp ~/.claude/plugins/marketplaces/claude-plugins-official/plugins/plugin-dev/skills/skill-development/SKILL.md \
   src/skill_seekers/cli/agentic/prompts/skill-creation.md
```

### Tests Failing

**Symptom:** Tests fail with import errors
**Cause:** Package not installed in editable mode

**Fix:**
```bash
pip install -e .
pytest tests/test_adaptors/test_agentic_adaptor.py -v
```

### Poor Quality SKILL.md

**Symptom:** Generated SKILL.md doesn't follow best practices
**Cause:** System prompt may need adjustment

**Fix:**
1. Check if skill guide loaded correctly
2. Review `prompts/skill-creation.md` for clarity
3. Add more specific examples to guide
4. Increase `max_tokens` in `enhance()` method

## Benefits Summary

### For Users

- ✅ **No setup required** - Works out of the box
- ✅ **Consistent quality** - Follows marketplace best practices
- ✅ **Fast** - Extended thinking with 10K token budget
- ✅ **Reliable** - No dependency on marketplace installation

### For Developers

- ✅ **Simple codebase** - 646 lines vs 891 (27.5% reduction)
- ✅ **Easy to maintain** - Single source of truth (skill-creation.md)
- ✅ **Well tested** - 22 tests, all passing
- ✅ **Customizable** - Can modify skill guide for specific needs

### For the Project

- ✅ **Sustainable** - No external dependencies
- ✅ **Extensible** - Easy to add new features
- ✅ **Documented** - Clear architecture and usage
- ✅ **Professional** - Leverages official best practices

## Future Enhancements

### Potential Improvements

1. **Multi-language support** - Add language-specific examples to skill guide
2. **Quality metrics** - Automated scoring of generated SKILL.md files
3. **Iterative refinement** - Agent can improve SKILL.md based on feedback
4. **Template variations** - Different skill guide versions for different doc types

### Not Planned

- ❌ **Marketplace dependency** - We intentionally avoid this
- ❌ **Complex validation tools** - Agent should validate naturally
- ❌ **Additional custom tools** - Keep it simple with 5 file tools

## Conclusion

The agentic adaptor provides a **simple, reliable, maintainable** solution for creating high-quality SKILL.md files from scraped documentation. By shipping a customized copy of the marketplace skill-development guide, we avoid dependencies while maintaining professional quality standards.

**Key metrics:**
- **27.5% code reduction** (891 → 646 lines)
- **40% fewer tools** (7 → 5)
- **100% test pass rate** (22/22 tests)
- **Zero external dependencies** (local skill guide)

This architecture demonstrates how to leverage marketplace expertise without creating brittle dependencies, resulting in a sustainable and effective skill enhancement system.
