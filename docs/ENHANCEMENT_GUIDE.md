# SKILL.md Enhancement Guide

Comprehensive guide to enhancing SKILL.md files with AI using different platforms and modes.

## Quick Start

```bash
# Best quality: Agentic enhancement (default)
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers enhance output/claude-code/ --target agentic

# Alternative: Local enhancement (no API key needed, uses Claude Code)
skill-seekers enhance output/claude-code/ --mode local
```

## Enhancement Options

### Targets (Platforms)

| Target | Platform | Quality | Features | API Key Required |
|--------|----------|---------|----------|------------------|
| `agentic` | Anthropic Agent SDK | ⭐⭐⭐⭐⭐ Best | Extended thinking, file tools, validation | `ANTHROPIC_API_KEY` |
| `claude` | Claude API | ⭐⭐⭐⭐ Very Good | Standard API enhancement | `ANTHROPIC_API_KEY` |
| `gemini` | Google Gemini | ⭐⭐⭐ Good | Gemini 2.0 Flash | `GOOGLE_API_KEY` |
| `openai` | OpenAI ChatGPT | ⭐⭐⭐ Good | GPT-4o | `OPENAI_API_KEY` |

### Modes

| Mode | Description | Pros | Cons |
|------|-------------|------|------|
| `api` | Uses platform APIs (default) | Fast, automated, validation | Requires API key, costs money |
| `local` | Opens Claude Code terminal | Free with Max plan, no API key | Manual, slower |

## Usage Examples

### Agentic Enhancement (Recommended)

The **agentic** target uses Anthropic Agent SDK with advanced features:

```bash
# Set API key
export ANTHROPIC_API_KEY=sk-ant-...

# Run agentic enhancement (default)
skill-seekers enhance output/react/

# Explicit target
skill-seekers enhance output/react/ --target agentic

# With explicit API key
skill-seekers enhance output/react/ --target agentic --api-key sk-ant-...
```

**What happens:**
1. ✅ Agent explores `references/` with file system tools (glob, read, grep)
2. ✅ Uses extended thinking (10K token budget) for better reasoning
3. ✅ Extracts best code examples from documentation
4. ✅ Creates lean SKILL.md (<500 lines) with progressive disclosure
5. ✅ **Automatically validates** using comprehensive validator
6. ✅ Shows detailed validation report

**Output example:**
```
Starting agentic enhancement for: /path/to/skill
References directory: /path/to/skill/references
Agent has access to:
  - Skill creation guide (embedded in system prompt)
  - File system tools for exploring references/

--- Iteration 1/20 ---
[Thinking]: Let me explore the references directory...
[Tool Call]: glob_tool({'pattern': 'references/**/*.md'})
...

--- Iteration 5/20 ---
[Tool Call]: write_tool({'file_path': 'SKILL.md', 'content': '...'})
✅ SKILL.md created!

============================================================
Running comprehensive validation...
============================================================

Overall Status: PASS

Summary: All validation checks passed!

Passed Checks:
  ✓ Name 'react' is valid
  ✓ Description is valid
  ✓ 5 code examples found
  ✓ Quick reference section found
  ✓ All reference links are valid
...

✅ SKILL.md created successfully!
```

### Claude API Enhancement

Standard Claude API enhancement (simpler than agentic):

```bash
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers enhance output/react/ --target claude
```

**Differences from agentic:**
- No extended thinking
- No file system tools
- No automatic validation
- Faster but lower quality

### Gemini Enhancement

```bash
export GOOGLE_API_KEY=AIza...
skill-seekers enhance output/react/ --target gemini
```

**Requirements:**
```bash
pip install google-generativeai
# or
uv pip install google-generativeai
```

### OpenAI Enhancement

```bash
export OPENAI_API_KEY=sk-proj-...
skill-seekers enhance output/react/ --target openai
```

**Requirements:**
```bash
pip install openai
# or
uv pip install openai
```

### Local Enhancement (No API Key)

Uses Claude Code Max plan (opens terminal):

```bash
skill-seekers enhance output/react/ --mode local
```

**Requirements:**
- Claude Code Max subscription
- No API key needed
- Manual interaction required

## Complete Workflow Example

### From Scratch to Enhanced Skill

```bash
# 1. Scrape documentation
skill-seekers scrape --config configs/react.json

# 2. Enhance with agentic adaptor (best quality)
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers enhance output/react/ --target agentic

# 3. Validate (already done automatically by agentic)
skill-seekers validate output/react/

# 4. Package
skill-seekers package output/react/

# 5. Upload
skill-seekers upload output/react.zip
```

### One-Command Install (includes enhancement)

```bash
# Automatic enhancement with install command
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers install --config react
```

This automatically:
1. Fetches config
2. Scrapes documentation
3. **Enhances with agentic adaptor**
4. Packages skill
5. Uploads to Claude

## Agentic Enhancement Features

### Extended Thinking

The agentic adaptor uses 10,000 token thinking budget for better reasoning:

```
[Thinking]: Let me analyze the references directory structure first.
I can see there are multiple categories:
- getting-started.md
- api-reference.md
- hooks.md
- examples.md

I should extract examples from each category to provide comprehensive coverage.
The hooks.md file seems particularly important as it's a key React feature...
```

### File System Tools

The agent can explore documentation autonomously:

| Tool | Purpose | Example |
|------|---------|---------|
| `glob_tool` | Find files | `references/**/*.md` |
| `read_tool` | Read file contents | `references/api.md` |
| `grep_tool` | Search patterns | Find all `useState` examples |
| `write_tool` | Create SKILL.md | Write enhanced content |
| `bash_tool` | Run safe commands | `wc -l references/*.md` |

### Progressive Disclosure Pattern

The agentic adaptor enforces best practices:

✅ **SKILL.md** (lean navigation guide):
- YAML frontmatter
- Overview
- 5-8 SHORT code examples
- Quick reference
- Navigation to references/

✅ **references/** (detailed docs):
- Complete documentation
- Organized by category
- Linked from SKILL.md

❌ **Anti-pattern** (don't do this):
- Duplicating all docs in SKILL.md
- >500 line SKILL.md files
- No references/

### Automatic Validation

After creating SKILL.md, agentic adaptor runs comprehensive validation:

**Checks:**
- ✅ Frontmatter structure (name, description, version)
- ✅ Content quality (code examples, voice, structure)
- ✅ Reference files (exist, linked correctly)

**Output:**
- PASS: All checks passed
- PASS WITH WARNINGS: Minor issues
- FAIL: Critical issues (enhancement fails)

See [VALIDATION.md](VALIDATION.md) for complete validation rules.

## Comparison: All Enhancement Methods

| Feature | Agentic (API) | Claude (API) | Local (Terminal) |
|---------|---------------|--------------|------------------|
| **Quality** | ⭐⭐⭐⭐⭐ Best | ⭐⭐⭐⭐ Very Good | ⭐⭐⭐⭐ Very Good |
| **Speed** | ~60 seconds | ~30 seconds | 2-5 minutes (manual) |
| **Cost** | ~$0.20-0.40 | ~$0.15-0.30 | Free (Max plan) |
| **Extended Thinking** | ✅ Yes | ❌ No | ✅ Yes |
| **File Tools** | ✅ Yes | ❌ No | ✅ Yes |
| **Validation** | ✅ Automatic | ❌ No | ❌ No |
| **API Key** | ✅ Required | ✅ Required | ❌ Not needed |
| **Automation** | ✅ Fully automated | ✅ Fully automated | ❌ Manual |
| **Iteration Visibility** | ✅ Shows thinking | ❌ Black box | ✅ Interactive |

## Troubleshooting

### "No API key provided"

```bash
# Set appropriate API key
export ANTHROPIC_API_KEY=sk-ant-...   # For agentic/claude
export GOOGLE_API_KEY=AIza...         # For gemini
export OPENAI_API_KEY=sk-proj-...     # For openai
```

### "Platform does not support enhancement"

Only these platforms support enhancement:
- ✅ agentic
- ✅ claude
- ✅ gemini
- ✅ openai
- ❌ markdown (no AI enhancement)

### "references/ directory not found"

Agentic enhancement requires `references/` directory:

```bash
# Make sure you scraped first
skill-seekers scrape --config configs/react.json

# Check references exist
ls output/react/references/
```

### "Validation failed"

If agentic enhancement fails validation:

1. Check the validation report (printed automatically)
2. Fix critical issues manually
3. Re-run enhancement or validate separately:

```bash
skill-seekers validate output/react/
```

See [VALIDATION.md](VALIDATION.md) for how to fix validation errors.

### Enhancement seems stuck

Agentic enhancement can take 30-120 seconds. It shows progress:

```
--- Iteration 1/20 ---
[Thinking]: ...
[Tool Call]: ...
```

If stuck for >5 minutes, Ctrl+C and try again.

## Best Practices

### 1. Always Use Agentic for Production

```bash
# Best quality for production skills
skill-seekers enhance output/react/ --target agentic
```

### 2. Validate After Enhancement

Agentic does this automatically, but if using other targets:

```bash
skill-seekers enhance output/react/ --target claude
skill-seekers validate output/react/
```

### 3. Review Before Packaging

Always review the enhanced SKILL.md:

```bash
# Check SKILL.md
cat output/react/SKILL.md

# If you don't like it, restore backup
mv output/react/SKILL.md.backup output/react/SKILL.md

# Re-run enhancement with different target
skill-seekers enhance output/react/ --target agentic
```

### 4. Use Local Mode for Development

When testing or experimenting:

```bash
# Free, interactive, no API costs
skill-seekers enhance output/test-skill/ --mode local
```

### 5. Backup Important Skills

Before enhancement, backup is automatic:

```
output/react/SKILL.md          # Enhanced version
output/react/SKILL.md.backup   # Original
```

## API Costs Estimate

| Target | Model | Cost per Enhancement |
|--------|-------|---------------------|
| agentic | claude-sonnet-4-20250514 | $0.20-0.40 |
| claude | claude-sonnet-4-20250514 | $0.15-0.30 |
| gemini | gemini-2.0-flash | $0.05-0.15 |
| openai | gpt-4o | $0.10-0.25 |
| local | N/A (Claude Max plan) | Free |

Costs depend on documentation size and iteration count.

## Advanced: Custom API Endpoints

For self-hosted or alternative endpoints:

```bash
# Claude/Agentic with custom endpoint
export ANTHROPIC_BASE_URL=https://custom-api.example.com
skill-seekers enhance output/react/ --target agentic
```

## CLI Reference

### Main Command

```bash
skill-seekers enhance <skill_directory> [OPTIONS]
```

### Options

```
--target {claude,agentic,gemini,openai}
    Target platform for enhancement (default: agentic)

--mode {api,local}
    Enhancement mode (default: api)
    - api: Uses platform API (requires API key)
    - local: Opens Claude Code terminal (requires Max plan)

--api-key <key>
    API key for the target platform
    Optional, uses environment variable if not provided
```

### Examples

```bash
# Default (agentic, API mode)
skill-seekers enhance output/react/

# Explicit agentic with API key
skill-seekers enhance output/react/ --target agentic --api-key sk-ant-...

# Claude API
skill-seekers enhance output/react/ --target claude

# Local mode (no API)
skill-seekers enhance output/react/ --mode local

# Gemini
skill-seekers enhance output/react/ --target gemini

# OpenAI
skill-seekers enhance output/react/ --target openai
```

## Related Documentation

- [VALIDATION.md](VALIDATION.md) - Validation rules and how to fix issues
- [AGENT_SDK_BEST_PRACTICES.md](AGENT_SDK_BEST_PRACTICES.md) - Analysis of Anthropic's verification approach
- [AGENTIC_ARCHITECTURE.md](AGENTIC_ARCHITECTURE.md) - Technical details of agentic adaptor
- [README.md](../README.md) - Main project documentation

## Changelog

### v3.0.0 (2026-01-10)

- ✅ Added `--target` parameter to enhance command
- ✅ Added `--mode` parameter (api vs local)
- ✅ New agentic adaptor (best quality)
- ✅ Extended thinking support
- ✅ File system tools for exploration
- ✅ Automatic validation after enhancement
- ✅ Comprehensive validation reports
- ✅ Support for multiple platforms (claude, agentic, gemini, openai)
- ✅ Backward compatible with existing workflows
