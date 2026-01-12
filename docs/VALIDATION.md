# Skill Validation Guide

Comprehensive validation for SKILL.md files to ensure structural correctness and content quality.

## Overview

The Skill Seekers validation system provides two levels of validation:

1. **Structural Validation** (inspired by agentskills)
   - YAML frontmatter structure
   - Field naming conventions
   - Required fields presence

2. **Content Quality Validation** (inspired by Anthropic agent-sdk-dev)
   - Body content structure
   - Code examples quality
   - Progressive disclosure pattern
   - Reference files integrity

## Quick Start

```bash
# Validate a skill directory
skill-seekers validate output/react/

# Simple output (errors only)
skill-seekers validate output/react/ --simple

# Strict mode (warnings as errors)
skill-seekers validate output/react/ --strict
```

## Validation Report Format

The validator produces a structured report with:

```
============================================================
Overall Status: PASS | PASS WITH WARNINGS | FAIL
============================================================

Summary: Brief overview

Critical Issues:
  ✗ Issues preventing functionality
  ✗ Security problems
  ✗ Runtime failures

Warnings:
  ⚠ Suboptimal patterns
  ⚠ Missing features
  ⚠ Deviations from best practices

Passed Checks:
  ✓ What works correctly

Recommendations:
  → Specific improvements
  → Documentation references
============================================================
```

## Validation Rules

### Frontmatter Validation

#### Name Field

**Rules:**
- ✅ Required field
- ✅ Must be non-empty string
- ✅ Maximum 64 characters
- ✅ Lowercase only
- ✅ No leading/trailing hyphens
- ✅ No consecutive hyphens
- ✅ Only alphanumeric + hyphens
- ✅ Must match directory name

**Examples:**

```yaml
# ✅ Valid
name: react-hooks

# ❌ Invalid
name: React-Hooks          # Uppercase not allowed
name: -react               # Leading hyphen
name: react--hooks         # Consecutive hyphens
name: react_hooks          # Underscore not allowed
```

#### Description Field

**Rules:**
- ✅ Required field
- ✅ Must be non-empty string
- ✅ Maximum 1024 characters
- ⚠ Should use third person (not "you")
- ⚠ Should have trigger phrases ("when", "for", etc.)

**Examples:**

```yaml
# ✅ Good
description: Use this skill when working with React hooks and functional components

# ⚠ Suboptimal (second person)
description: You should use this skill when you need React hooks

# ⚠ Suboptimal (no trigger phrase)
description: React hooks are a feature of React
```

#### Version Field

**Rules:**
- ⚠ Recommended (warning if missing)
- ✅ Must be string if present
- ⚠ Should follow semantic versioning (x.y.z)

**Examples:**

```yaml
# ✅ Valid
version: 1.0.0

# ⚠ Suboptimal
version: v1.0        # Not semantic versioning
version: 1.0         # Not semantic versioning
```

#### Allowed Fields

Only these fields are allowed in frontmatter:
- `name` (required)
- `description` (required)
- `version` (recommended)
- `license`
- `allowed-tools`
- `metadata`
- `compatibility`
- `skill_seekers_version`
- `created_date`

Any other fields will trigger a warning.

### Body Content Validation

#### Length

**Rules:**
- ✅ Maximum 50,000 characters (~500 lines)
- ⚠ Warning if exceeds limit

**Rationale:** SKILL.md should be a lean navigation guide, not a duplicate of references/.

#### Voice and Style

**Rules:**
- ⚠ Should use imperative/infinitive form
- ⚠ Should NOT use second person ("you", "your")

**Examples:**

```markdown
<!-- ✅ Good -->
Use this skill when working with React.
To create a component, use the following pattern.

<!-- ⚠ Suboptimal -->
You should use this skill when you're working with React.
You can create a component using the following pattern.
```

#### Code Examples

**Rules:**
- ❌ Critical: Must have at least 1 code example
- ⚠ Warning: Should have 3-15 code examples
- ⚠ Warning: Examples should be 3-50 lines each

**Examples:**

```markdown
<!-- ✅ Good example -->
```python
import pytest

def test_example():
    assert 1 + 1 == 2
```

<!-- ⚠ Too short -->
```python
test()
```

<!-- ⚠ Too long -->
```python
# 100+ lines of code...
```
```

#### Required Sections

**Rules:**
- ⚠ Should have Quick Reference section
- ⚠ Should have Navigation section

**Example:**

```markdown
## Quick Reference

Common patterns:

```python
# Example code
```

## Navigation

See [references/index.md](references/index.md) for complete documentation.
```

### Reference Files Validation

#### Directory Structure

**Rules:**
- ⚠ references/ directory should exist
- ⚠ references/index.md should exist
- ⚠ Should have multiple reference files

**Example:**

```
skill-directory/
├── SKILL.md
└── references/
    ├── index.md
    ├── getting-started.md
    ├── api.md
    └── examples.md
```

#### Reference Links

**Rules:**
- ❌ Critical: All reference links must be valid
- ❌ Critical: Referenced files must exist

**Example:**

```markdown
<!-- ✅ Valid -->
See [Getting Started](references/getting-started.md)

<!-- ❌ Broken link -->
See [Missing](references/nonexistent.md)
```

## Integration with Workflow

### During Enhancement (Automatic)

The agentic adaptor automatically validates SKILL.md after creation:

```bash
skill-seekers scrape --config configs/react.json --enhance-local
# ... scraping ...
# ... enhancement ...
# ============================================================
# Running comprehensive validation...
# ============================================================
# Overall Status: PASS
# ...
```

### Standalone Validation

Validate existing skills:

```bash
# Full report
skill-seekers validate output/react/

# Simple output (CI/CD friendly)
skill-seekers validate output/react/ --simple
echo $?  # 0 if valid, 1 if errors

# Strict mode (warnings fail)
skill-seekers validate output/react/ --strict
```

### Pre-packaging Validation

Always validate before packaging:

```bash
# Validate first
skill-seekers validate output/react/

# If valid, package
skill-seekers package output/react/
```

## Exit Codes

The validator uses standard exit codes for scripting:

- **0**: Validation passed (PASS or PASS WITH WARNINGS in normal mode)
- **1**: Validation failed (FAIL, or warnings in strict mode)

## Common Issues and Fixes

### Issue: "Name must be lowercase"

```yaml
# ❌ Wrong
name: React-Hooks

# ✅ Fixed
name: react-hooks
```

### Issue: "Description should use third person"

```yaml
# ❌ Wrong
description: You should use this when you need React

# ✅ Fixed
description: Use this skill when working with React
```

### Issue: "No code examples found"

```markdown
<!-- ❌ Wrong -->
# React Skill

Just text, no code.

<!-- ✅ Fixed -->
# React Skill

```javascript
function Component() {
  return <div>Hello</div>;
}
```
```

### Issue: "No quick reference section found"

```markdown
<!-- ❌ Wrong -->
# React Skill

Content without structure.

<!-- ✅ Fixed -->
# React Skill

## Quick Reference

Common patterns:

```javascript
// Example
```
```

### Issue: "Broken reference links"

```markdown
<!-- ❌ Wrong -->
See [Missing](references/nonexistent.md)

<!-- ✅ Fixed -->
See [Getting Started](references/getting-started.md)
```

## Best Practices

### 1. Validate Early and Often

```bash
# After scraping
skill-seekers scrape --config configs/react.json
skill-seekers validate output/react/

# After manual edits
skill-seekers validate output/react/

# Before packaging
skill-seekers validate output/react/
skill-seekers package output/react/
```

### 2. Use Strict Mode in CI/CD

```bash
# In CI pipeline
skill-seekers validate output/react/ --strict --simple
```

### 3. Fix Critical Issues First

Focus on critical issues (❌) before warnings (⚠):

1. Fix broken reference links
2. Add code examples if missing
3. Fix frontmatter structure
4. Address warnings last

### 4. Progressive Disclosure

Keep SKILL.md lean:
- Use references/ for detailed documentation
- SKILL.md is a navigation guide
- 5-8 code examples maximum
- Link to references/ for details

## API Usage

### Python API

```python
from pathlib import Path
from skill_seekers.cli.validator import validate, validate_simple

# Full validation
skill_dir = Path("output/react/")
report = validate(skill_dir)

print(report.status)  # PASS, PASS WITH WARNINGS, or FAIL
print(report.summary)
print(report.critical_issues)
print(report.warnings)
print(report.passed_checks)
print(report.recommendations)

# Simple validation (compatible with agentskills)
errors = validate_simple(skill_dir)
if errors:
    for error in errors:
        print(error)
```

### Custom Validation

```python
from skill_seekers.cli.validator import (
    validate_metadata,
    VerificationReport
)

# Validate only frontmatter
metadata = {
    'name': 'test-skill',
    'description': 'Use this skill when testing'
}
report = validate_metadata(metadata, skill_dir)
```

## Comparison with Other Validators

### vs. agentskills validator

**Similarities:**
- YAML frontmatter validation
- Name/description field rules
- Simple error list output option

**Differences:**
- ✅ Content quality validation
- ✅ Code examples validation
- ✅ Structured reports
- ✅ Recommendations

### vs. agent-sdk-dev verifier

**Similarities:**
- Comprehensive verification
- Structured reports (PASS/WARN/FAIL)
- Recommendations with documentation links

**Differences:**
- ✅ Skill-specific patterns (not SDK-specific)
- ✅ Progressive disclosure validation
- ✅ Reference files validation

## Contributing

To add new validation rules:

1. Edit `src/skill_seekers/cli/validator.py`
2. Add validation function (e.g., `_validate_new_rule()`)
3. Call from `validate()` or `validate_metadata()`
4. Add tests to `tests/test_validator.py`
5. Update this documentation

## References

- [agentskills validator](https://github.com/agentskills/agentskills) - Structural validation inspiration
- [Anthropic agent-sdk-dev](https://github.com/anthropics/claude-plugins-official) - Content quality validation inspiration
- [AGENT_SDK_BEST_PRACTICES.md](AGENT_SDK_BEST_PRACTICES.md) - Analysis of Anthropic's approach

## Changelog

### v2.5.2 (2026-01-10)

- ✅ Initial validator implementation
- ✅ Frontmatter validation (name, description, version)
- ✅ Content quality validation
- ✅ Reference files validation
- ✅ Structured reports (PASS/WARN/FAIL)
- ✅ CLI integration (`skill-seekers validate`)
- ✅ Automatic validation in agentic adaptor
- ✅ 42 comprehensive tests
- ✅ agentskills-compatible simple output
