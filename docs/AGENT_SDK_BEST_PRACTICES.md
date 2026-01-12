# Agent SDK Best Practices Analysis

## Source

Analysis of the **agent-sdk-dev** marketplace plugin (Anthropic official)
Location: `~/.claude/plugins/marketplaces/claude-plugins-official/plugins/agent-sdk-dev/`

## Plugin Overview

The agent-sdk-dev plugin provides:
- **1 command**: `/new-sdk-app` - Interactive SDK application scaffolding
- **2 agents**: `agent-sdk-verifier-py`, `agent-sdk-verifier-ts` - Comprehensive verification
- **Purpose**: Streamline Agent SDK development lifecycle from creation to deployment

## Key Best Practices Identified

### 1. Verification-First Approach ⭐⭐⭐

**What they do:**
- Dedicated verifier agents that thoroughly inspect applications
- Automatic verification after creation
- Manual verification available on demand

**Verification scope:**
- SDK installation and version
- Configuration files (tsconfig.json, requirements.txt)
- Correct SDK usage patterns
- Type safety and imports
- Agent initialization
- Environment and security
- Error handling
- Documentation completeness

**Report format:**
```
Overall Status: PASS | PASS WITH WARNINGS | FAIL

Summary: Brief overview

Critical Issues:
- Issues preventing functionality
- Security problems
- Runtime failures

Warnings:
- Suboptimal patterns
- Missing features
- Deviations from docs

Passed Checks:
- What works correctly

Recommendations:
- Specific improvements
- SDK documentation references
```

**Principle:** Don't consider task complete until verification passes

### 2. Documentation-Driven Development ⭐⭐⭐

**What they do:**
- Always reference official SDK documentation
- Use WebFetch to get latest docs
- Compare implementation against official patterns
- Provide documentation links in recommendations

**Documentation sources:**
- https://docs.claude.com/en/api/agent-sdk/overview
- https://docs.claude.com/en/api/agent-sdk/typescript
- https://docs.claude.com/en/api/agent-sdk/python

**Pattern:**
```python
# Before implementation
1. WebFetch SDK documentation
2. Understand official patterns
3. Implement according to docs
4. Verify against documented best practices
```

### 3. Version Management ⭐⭐

**What they do:**
- Always check for latest package versions
- Use WebSearch or WebFetch to verify current versions
- Inform users which version is being installed
- Verify installed version after installation

**Implementation:**
```bash
# TypeScript
npm install @anthropic-ai/claude-agent-sdk@latest
npm list @anthropic-ai/claude-agent-sdk

# Python
pip install claude-agent-sdk  # Latest by default
pip show claude-agent-sdk
```

**Principle:** Use latest stable versions to ensure compatibility

### 4. Security and Environment Best Practices ⭐⭐⭐

**What they enforce:**
- `.env.example` exists with `ANTHROPIC_API_KEY`
- `.env` is in `.gitignore`
- No hardcoded API keys in source
- Proper error handling around API calls

**Pattern:**
```bash
# .env.example
ANTHROPIC_API_KEY=your_api_key_here

# .gitignore
.env
```

### 5. Type Safety and Validation ⭐⭐

**TypeScript:**
- Run `npx tsc --noEmit` for type checking
- Fix ALL type errors before finishing
- Ensure imports and types are correct
- Only proceed when type checking passes

**Python:**
- Verify imports are correct
- Check for syntax errors
- Validate SDK is properly imported

**Principle:** Validate before considering complete

### 6. Interactive and Educational Approach ⭐⭐

**What they do:**
- Ask questions one at a time (don't overwhelm)
- Provide explanations with code
- Make experience educational
- Reference documentation for learning

**Example workflow:**
```
1. "Would you like to use TypeScript or Python?"
   [Wait for response]

2. "What would you like to name your project?"
   [Wait for response]

3. "What kind of agent are you building?"
   [Wait for response]
```

### 7. SDK Usage Patterns ⭐⭐⭐

**Focus areas:**
- Correct imports from SDK
- Proper agent initialization according to docs
- Configuration following SDK patterns (system prompts, models)
- SDK methods called correctly with proper parameters
- Proper response handling (streaming vs single mode)
- Permissions configured correctly
- MCP server integration if present

**What NOT to focus on:**
- General code style preferences
- Language-specific style debates
- Import ordering preferences
- General best practices unrelated to SDK

**Principle:** Focus on SDK-specific correctness, not general style

### 8. Error Handling and Robustness ⭐⭐

**What they check:**
- Basic error handling present
- SDK-specific errors handled
- API call errors caught
- Graceful failure modes

## Recommendations for Our Agentic Adaptor

### High Priority Additions

#### 1. Add Post-Creation Verification ⭐⭐⭐

**Current state:** Agent creates SKILL.md, minimal validation

**Recommended:** Add structured verification step

```python
def enhance(self, skill_dir: Path, api_key: str) -> bool:
    # ... existing enhancement logic ...

    # After SKILL.md created
    if skill_md_created:
        print("\n=== Verifying SKILL.md ===")
        verification = self._verify_skill_md(skill_dir / "SKILL.md")
        print(verification)

        if verification.status == "FAIL":
            print("⚠️  Critical issues found. Please review.")
            return False
        elif verification.status == "PASS WITH WARNINGS":
            print("✅ SKILL.md created with warnings")
        else:
            print("✅ SKILL.md created successfully!")

    return True
```

**Verification checklist:**
- ✅ YAML frontmatter exists (name, description, version)
- ✅ Description uses third person
- ✅ Description has specific trigger phrases
- ✅ Body uses imperative/infinitive form (not second person)
- ✅ Body length appropriate (<500 lines for scraped docs)
- ✅ Has quick reference section
- ✅ Has code examples (5-8 examples, 5-20 lines each)
- ✅ References supporting files in references/
- ✅ Has navigation section

#### 2. Reference Official Documentation

**Current state:** Embedded skill guide only

**Recommended:** Add documentation fetching capability

```python
# In TOOLS, add:
{
    "name": "fetch_docs",
    "description": "Fetch official Claude documentation or skill examples for reference",
    "input_schema": {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "Documentation URL to fetch"
            }
        },
        "required": ["url"]
    }
}
```

**System prompt addition:**
```
If you need clarification on skill best practices, you can fetch official documentation:
- Skill examples: https://docs.claude.com/en/agents-and-tools/agent-skills/examples
- Best practices: https://docs.claude.com/en/agents-and-tools/agent-skills/best-practices
```

#### 3. Add Structured Validation Report

**Current state:** Simple print statements

**Recommended:** Structured report like agent-sdk-verifier

```python
class VerificationReport:
    status: str  # PASS, PASS WITH WARNINGS, FAIL
    summary: str
    critical_issues: list
    warnings: list
    passed_checks: list
    recommendations: list

def _verify_skill_md(self, skill_path: Path) -> VerificationReport:
    # Comprehensive verification
    # Return structured report
    pass
```

### Medium Priority Additions

#### 4. Interactive Questioning

**If we make skill creation interactive:**

```python
def enhance_interactive(self, skill_dir: Path, api_key: str) -> bool:
    """Interactive enhancement with user guidance."""

    # Ask questions one at a time
    print("1. What is the library/framework name?")
    name = input()

    print("2. What are the main use cases? (e.g., 'React hooks', 'Django models')")
    use_cases = input()

    # Use answers to guide agent
    initial_message = f"""
    Create SKILL.md for {name} library.
    Main use cases: {use_cases}
    ...
    """
```

#### 5. Version Tracking

**Add version information to created skills:**

```yaml
---
name: react
description: ...
version: 1.0.0
skill_seekers_version: 2.5.1  # Track which version created it
created_date: 2026-01-11
---
```

### Low Priority (Nice to Have)

#### 6. Iterative Refinement

**Allow agent to refine based on feedback:**

```python
def refine_skill(self, skill_dir: Path, feedback: str, api_key: str) -> bool:
    """Refine existing SKILL.md based on user feedback."""
    # Load existing SKILL.md
    # Apply feedback
    # Re-verify
    pass
```

#### 7. Multiple Output Formats

**Support different skill styles:**

```python
def enhance(self, skill_dir: Path, api_key: str, style: str = "documentation"):
    """
    Enhance with different styles:
    - documentation: For library docs (current default)
    - tutorial: For learning resources
    - api-reference: For API documentation
    - cookbook: For code examples and recipes
    """
```

## Comparison: Our Approach vs agent-sdk-dev

| Aspect | agent-sdk-dev | Our Agentic Adaptor | Recommendation |
|--------|---------------|---------------------|----------------|
| **Verification** | Comprehensive agents | Basic validation | ⭐ Add structured verification |
| **Documentation** | WebFetch official docs | Embedded local guide | ⭐ Add doc fetching capability |
| **Reports** | Structured (PASS/WARN/FAIL) | Simple print | ⭐ Add structured reports |
| **Interaction** | One question at a time | Batch processing | Consider for future |
| **Versioning** | Always latest | N/A (docs are static) | Add version tracking |
| **Focus** | SDK-specific patterns | Skill-specific patterns | ✅ Already focused |
| **Education** | Explanatory | Automated | Consider adding explanations |

## Implementation Priority

### Phase 1 (Immediate) - Verification

**What:** Add comprehensive SKILL.md verification

**Why:** Ensures quality, catches issues early

**Effort:** Low (1-2 hours)

**Impact:** High

**Implementation:**
1. Add `_verify_skill_md()` method
2. Create `VerificationReport` class
3. Call after SKILL.md creation
4. Print structured report

### Phase 2 (Short-term) - Documentation

**What:** Add ability to fetch official docs

**Why:** Agent can reference latest patterns

**Effort:** Low (1 hour)

**Impact:** Medium

**Implementation:**
1. Add `fetch_docs` tool
2. Update system prompt with doc URLs
3. Agent can WebFetch as needed

### Phase 3 (Medium-term) - Reports

**What:** Structured output format

**Why:** Easier to parse, more professional

**Effort:** Medium (2-3 hours)

**Impact:** Medium

**Implementation:**
1. Create report formatting
2. Add status levels
3. Categorize issues
4. Provide recommendations

## Conclusion

The **agent-sdk-dev** plugin demonstrates enterprise-grade best practices for Agent SDK development:

**Key Takeaways:**
1. ✅ **Verification is essential** - Don't consider complete without it
2. ✅ **Documentation-driven** - Always reference official sources
3. ✅ **Structured feedback** - Clear reports with actionable items
4. ✅ **Focus on specifics** - SDK/skill patterns, not general style
5. ✅ **Latest versions** - Keep dependencies current
6. ✅ **Security-first** - Environment files, no hardcoded secrets

**For our agentic adaptor:**
- We already follow many patterns (focused approach, embedded guide)
- **High-value addition:** Structured verification with reports
- **Medium-value:** Documentation fetching capability
- **Nice-to-have:** Interactive questioning, version tracking

**Recommended next step:** Implement Phase 1 (verification) to bring our adaptor to production quality.
