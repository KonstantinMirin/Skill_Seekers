# Agentic Adaptor with Marketplace Skill Integration

## Overview

The agentic adaptor now integrates with the Claude Code plugin marketplace to leverage existing skill-development best practices instead of reinventing the wheel. This follows the "don't reinvent the wheel" principle by using the official skill-development skill from the `plugin-dev` marketplace.

## Architecture

### Agent-to-Skill Integration

Instead of hardcoding skill creation logic, the agentic adaptor:

1. **Loads official guidelines** from the plugin marketplace
2. **Validates created skills** using skill-reviewer criteria
3. **Delegates expertise** to marketplace knowledge

This is a hybrid approach combining:
- **Option 1** (Dynamic Skill Loading) - Load skill-development guide at runtime
- **Option 2** (Agent-to-Agent Delegation) - Validate using skill-reviewer logic

## Implementation Details

### New Tools Added

The agentic adaptor now provides these tools to the Agent SDK agent:

#### 1. `load_skill_guide`

```python
{
    "name": "load_skill_guide",
    "description": "Load the official skill-development guide from the plugin marketplace. Returns comprehensive best practices.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}
```

**Implementation:**
- Searches multiple plugin cache locations
- Extracts SKILL.md body (skips frontmatter)
- Falls back to embedded best practices if marketplace skill not found
- Returns ~7,000+ words of expert guidance

**Example usage:**
```python
result = self._load_skill_guide()
# Returns the official skill-development guide content
```

#### 2. `validate_skill`

```python
{
    "name": "validate_skill",
    "description": "Validate a created SKILL.md against quality standards. Returns validation report with issues and recommendations.",
    "input_schema": {
        "type": "object",
        "properties": {
            "skill_path": {
                "type": "string",
                "description": "Path to SKILL.md file to validate",
                "default": "SKILL.md"
            }
        },
        "required": []
    }
}
```

**Validation Checks:**

1. **Frontmatter Structure**
   - ✅ Has YAML frontmatter (between `---` markers)
   - ✅ Has required `name:` field
   - ✅ Has required `description:` field
   - ✅ Description length (50-500 chars recommended)

2. **Description Quality** (Critical for triggering)
   - ✅ Uses third person ("This skill should be used when...")
   - ✅ Contains specific trigger phrases in quotes
   - ⚠️ Not too short (<50 chars)
   - ⚠️ Not too long (>500 chars)

3. **Content Quality**
   - ✅ Body has sufficient content (>500 words)
   - ⚠️ Not too long (>3000 words for scraped docs)
   - ✅ Uses imperative/infinitive form (not second person)
   - ✅ References supporting files

**Example report:**
```
## Skill Validation Report: SKILL.md

### Summary
- Lines: 342
- Words: 1,847
- Issues: 0
- Recommendations: 1

### Positive Aspects (7)
✅ Has YAML frontmatter
✅ Has 'name' field
✅ Description length good (142 chars)
✅ Description uses third person
✅ Has specific trigger phrases
✅ Body length appropriate (1,847 words)
✅ Uses imperative/infinitive form (no second person)

### Issues Found (0)
- None! ✅

### Recommendations (1)
💡 Consider adding references to files in references/ directory

### Overall Assessment
✅ PASS - Skill follows best practices!
```

### Updated System Prompt

The system prompt now instructs the agent to:

```python
SYSTEM_PROMPT = """You are enhancing a skill's SKILL.md file for scraped documentation.

CRITICAL FIRST STEP: Use load_skill_guide tool to load the official skill-development
guide from the plugin marketplace. This guide contains comprehensive best practices
that you MUST follow.

YOUR WORKFLOW:
1. load_skill_guide() - Load the official skill creation guide
2. Read and internalize the "Skill Creation Process" from the guide
3. Follow the guide's steps while adapting for scraped documentation context
4. validate_skill("SKILL.md") - Validate your work before finishing

KEY ADAPTATIONS FOR SCRAPED DOCS:
- The references/ directory already exists with scraped documentation
- Focus on Step 4 "Edit the Skill" from the official guide
- Keep SKILL.md very lean (<500 lines) since references/ has all details
- Use progressive disclosure: core navigation in SKILL.md, details in references/
"""
```

### Agent Workflow

The agent now follows this enhanced workflow:

```
User Request: Enhance skill for React documentation
         ↓
Agent receives task with scraped references/
         ↓
Step 1: load_skill_guide()
         → Loads official skill-development guide (7,000+ words)
         → Learns: progressive disclosure, trigger phrases, writing style
         ↓
Step 2: Explore references/ using glob_tool, read_tool
         → Finds index.md, api.md, guides.md
         → Samples code examples
         ↓
Step 3: Create SKILL.md following official guide
         → YAML frontmatter with strong triggers
         → Lean body (~500 lines)
         → References to existing docs
         ↓
Step 4: validate_skill("SKILL.md")
         → Checks frontmatter, description, body
         → Reports issues and recommendations
         ↓
Step 5 (if needed): Fix issues and re-validate
         ↓
✅ High-quality SKILL.md created!
```

## Benefits

### 1. Leverages Expert Knowledge

Instead of custom prompts, the agent learns from:
- Official skill-development best practices (~7,000 words)
- Real examples from plugin-dev's own skills
- Validated quality standards from skill-reviewer

### 2. Stays Up-to-Date

When the marketplace skill improves, the agentic adaptor automatically benefits:
- No code changes needed
- Latest best practices applied
- Community-driven improvements

### 3. Consistent Quality

All skills validated against the same criteria:
- Third-person trigger descriptions
- Progressive disclosure (lean SKILL.md, detailed references/)
- Imperative writing style
- Proper frontmatter structure

### 4. Graceful Fallback

If marketplace skill not available:
- Falls back to embedded best practices
- Continues working without errors
- User gets guidance either way

## Testing

### Test Coverage

Added comprehensive tests in `tests/test_adaptors/test_agentic_adaptor.py`:

```python
# Tool tests
test_load_skill_guide()                    # Loads marketplace skill
test_validate_skill_with_valid_skill()     # Validates good skills
test_validate_skill_missing_frontmatter()  # Catches errors

# All 26 tests pass ✅
```

### Running Tests

```bash
# All agentic adaptor tests
pytest tests/test_adaptors/test_agentic_adaptor.py -v

# Specific tool tests
pytest tests/test_adaptors/test_agentic_adaptor.py::TestAgenticAdaptorTools -v
```

## Usage Example

### Using the Agentic Adaptor

```python
from skill_seekers.cli.adaptors import get_adaptor

# Get agentic adaptor
adaptor = get_adaptor('agentic')

# Enhance skill (agent will use marketplace knowledge)
success = adaptor.enhance(
    skill_dir='output/react/',
    api_key=os.getenv('ANTHROPIC_API_KEY')
)

# Agent workflow:
# 1. Loads skill-development guide from marketplace
# 2. Explores references/ directory
# 3. Creates SKILL.md following official guidelines
# 4. Validates result using skill-reviewer criteria
# 5. Reports success/failure with detailed feedback
```

### Expected Output

```
Starting agentic enhancement for: /path/to/output/react
References directory: /path/to/output/react/references
Agent has access to:
  - Official skill-development guide from plugin marketplace
  - Skill validation using skill-reviewer criteria
  - File system tools for exploring references/

--- Iteration 1/20 ---
[Tool Call]: load_skill_guide({})
[Tool Result]: Loaded official skill-development guide (7234 chars)

--- Iteration 2/20 ---
[Tool Call]: glob_tool({'pattern': 'references/**/*.md'})
[Tool Result]: references/index.md
references/getting-started.md
references/api/hooks.md
references/api/components.md...

--- Iteration 3/20 ---
[Tool Call]: read_tool({'file_path': 'references/index.md', 'limit': 100})
[Tool Result]: # React Documentation
...

--- Iteration 5/20 ---
[Tool Call]: write_tool({'file_path': 'SKILL.md', 'content': '---\nname: react\n...'})
✅ SKILL.md created!

--- Iteration 6/20 ---
[Tool Call]: validate_skill({'skill_path': 'SKILL.md'})
[Tool Result]: Validation complete

## Skill Validation Report: SKILL.md

### Summary
- Lines: 387
- Words: 1,524
- Issues: 0
- Recommendations: 0

### Overall Assessment
✅ PASS - Skill follows best practices!

Agent completed (no more tool calls)

Validation:
  - SKILL.md exists: Yes
  - Lines: 387 (target: <500)
  - Has frontmatter: True
  - Code examples: ~8
```

## Marketplace Skill Locations

The adaptor searches these locations:

1. **Primary**: `~/.claude/plugins/cache/claude-plugins-official/plugin-dev/unknown/skills/skill-development/SKILL.md`
2. **Alternative**: `~/.claude/plugins/marketplaces/anthropic-agent-skills/skills/skill-development/SKILL.md`
3. **Search**: Recursively in `~/.claude/plugins/cache/claude-plugins-official/plugin-dev/**/skills/skill-development/SKILL.md`

## Key Files Modified

### Core Implementation

- `src/skill_seekers/cli/adaptors/agentic.py`
  - Added `load_skill_guide` tool and `_load_skill_guide()` method
  - Added `validate_skill` tool and `_validate_skill()` method
  - Updated `SYSTEM_PROMPT` to use marketplace knowledge
  - Enhanced `enhance()` progress reporting

### Tests

- `tests/test_adaptors/test_agentic_adaptor.py`
  - Added `test_load_skill_guide()` - Verifies marketplace integration
  - Added `test_validate_skill_with_valid_skill()` - Tests validation
  - Added `test_validate_skill_missing_frontmatter()` - Tests error detection

## Design Principles

### 1. Don't Reinvent the Wheel

✅ Use existing marketplace skills instead of custom logic
✅ Leverage community-validated best practices
✅ Benefit from ongoing marketplace improvements

### 2. Progressive Disclosure

✅ Load skill guide only when needed (on-demand)
✅ Agent decides when to load and what to reference
✅ Efficient context usage (guide loaded once per enhancement)

### 3. Graceful Degradation

✅ Fallback to embedded best practices if marketplace unavailable
✅ No failures if plugin cache structure changes
✅ Continues working in all scenarios

### 4. Agent Autonomy

✅ Agent controls when to load guide
✅ Agent decides how to apply guidelines
✅ Agent validates own work before finishing

## Future Enhancements

### Potential Improvements

1. **Multi-skill Access**
   - Load other marketplace skills (agent-development, hook-development)
   - Provide context-specific guidance

2. **Iterative Validation**
   - Auto-fix common issues
   - Iterative improvement loop

3. **Skill-to-Skill Learning**
   - Reference plugin-dev's own skills as examples
   - Copy proven patterns

4. **MCP Integration**
   - Expose marketplace skills via MCP
   - Allow other tools to access skill knowledge

## Conclusion

The agentic adaptor now leverages the plugin marketplace ecosystem instead of custom logic. This:

- ✅ Uses official best practices from plugin-dev
- ✅ Validates skills using skill-reviewer criteria
- ✅ Stays current with marketplace improvements
- ✅ Provides consistent, high-quality skill creation
- ✅ Falls back gracefully if marketplace unavailable

This is a superior design that follows the "don't reinvent the wheel" principle and creates a sustainable, maintainable skill enhancement system.
