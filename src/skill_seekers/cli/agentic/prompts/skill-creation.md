---
name: Skill Creation from Scraped Documentation
description: Guide for creating skills that provide structured access to library documentation from scraped content
version: 0.1.0
---

# Creating Documentation Skills from Scraped Content

This guide provides instructions for creating SKILL.md files that enable structured access to library documentation. You are working with scraped documentation that already exists in the `references/` directory, and your task is to create a lean navigation guide in SKILL.md.

## About Documentation Skills

Documentation skills provide structured access to library documentation. They serve as navigation guides that help users quickly find relevant information, understand key concepts, and see practical examples without getting lost in extensive documentation.

### Purpose of Documentation Skills

Documentation skills transform large documentation sets into accessible, searchable knowledge bases by:

1. **Navigation** - Pointing users to the right documentation files for their needs
2. **Quick Reference** - Providing short, practical code examples for common use cases
3. **Structure Overview** - Explaining how the documentation is organized
4. **Context** - Helping identify when this library/framework should be used

### Examples of Documentation Skills

- **React Skill** - Navigate React documentation (components, hooks, state management)
- **Django Skill** - Access Django docs (models, views, ORM, templates)
- **FastAPI Skill** - Find FastAPI patterns (routing, dependencies, async)
- **NumPy Skill** - Quick reference to NumPy operations (arrays, indexing, math)

### Anatomy of a Documentation Skill

For scraped documentation, the structure is simplified:

```
library-name/
├── SKILL.md (you create this)
│   ├── YAML frontmatter metadata (required)
│   │   ├── name: Library Name (required)
│   │   ├── description: When to use (required)
│   │   └── version: 1.0.0 (required)
│   └── Markdown body (navigation guide, <500 lines)
│       ├── Overview - What this library does
│       ├── When to Use - Trigger phrases
│       ├── Quick Reference - 5-8 short examples
│       └── Documentation Structure - How references/ is organized
└── references/ (already exists from scraping)
    ├── index.md
    ├── getting-started.md
    ├── api/
    └── guides/
```

**Key Point:** The `references/` directory already contains the scraped documentation. Your job is to create SKILL.md as a lean navigation guide that points to this existing content.

#### SKILL.md Structure

**YAML Frontmatter (required):**
```yaml
---
name: Library Name
description: This skill should be used when the user asks about "library keyword", "specific feature", or needs help with [use case].
version: 1.0.0
---
```

**Markdown Body (required, keep under 500 lines):**
1. **Overview** - Brief description of what the library does
2. **When to Use** - Specific scenarios that should trigger this skill
3. **Quick Reference** - 5-8 short code examples (5-20 lines each)
4. **Documentation Structure** - Explain how `references/` is organized
5. **Key Files** - Point to important files in `references/`

#### The references/ Directory (already exists)

The `references/` directory contains the scraped documentation and already exists when you start creating SKILL.md.

**Your task:**
- **Explore** it to understand structure and content
- **Don't modify** it - the documentation is already complete
- **Reference** it from SKILL.md to help users navigate
- **Extract** examples from it for the Quick Reference section

**What's in references/:**
- Complete documentation files (getting-started.md, api-reference.md, guides/)
- Code examples embedded in the documentation
- All the detailed information users need

### Progressive Disclosure Design Principle

Documentation skills use a two-level loading system:

1. **SKILL.md** - Navigation guide loaded when skill triggers (<500 lines)
2. **references/** - Detailed documentation loaded as needed (varies by library)

**Keep SKILL.md lean** so it doesn't bloat the context window. Users can dive into specific `references/` files when they need detailed information.

## Workflow for Creating Documentation Skills

Follow these steps to create SKILL.md for scraped documentation:

### Step 1: Explore the references/ Directory

Before writing SKILL.md, understand what documentation exists.

**Use these tools:**
```bash
# See the file structure
glob "references/**/*.md"

# Find the main index or README
read references/index.md
# or
read references/README.md

# Search for code examples
grep "```" references/ -r
```

**What to look for:**
- How is the documentation organized? (by topic, by API, by use case?)
- What are the main categories? (getting-started, api, guides, tutorials)
- What code examples exist?
- What are the key concepts?

### Step 2: Extract Representative Examples

Find 5-8 short, practical code examples that demonstrate common use cases.

**Selection criteria:**
- **Short** - 5-20 lines each
- **Common** - Frequently used patterns
- **Diverse** - Cover different aspects of the library
- **Practical** - Real-world usage, not toy examples
- **Self-contained** - Understandable without extensive context

**Examples of good examples:**

For React:
```jsx
// Component with state
function Counter() {
  const [count, setCount] = useState(0);
  return <button onClick={() => setCount(count + 1)}>{count}</button>;
}
```

For Django:
```python
# Basic model
class Article(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField()
    published = models.DateTimeField(auto_now_add=True)
```

### Step 3: Write SKILL.md

Create SKILL.md following this structure:

#### 3.1 Write YAML Frontmatter

```yaml
---
name: Library Name
description: This skill should be used when the user asks about "library name", "key feature 1", "key feature 2", or needs help with [primary use case].
version: 1.0.0
---
```

**Tips for description:**
- Include the library name and common variations
- List 3-5 key features or concepts users might mention
- Mention the primary use case
- Use third-person format

#### 3.2 Write Overview Section

Brief description (2-3 sentences) of what the library does and its main purpose.

```markdown
# Library Name

Library Name is a [type of tool] for [primary purpose]. It provides [key capabilities] and is commonly used for [main use cases].
```

#### 3.3 Write When to Use Section

List specific scenarios that should trigger this skill.

```markdown
## When to Use This Skill

Use this skill when:
- Working with [library] projects
- Implementing [key feature 1]
- Using [key concept] or [important API]
- Questions about [common task]
```

#### 3.4 Write Quick Reference Section

Include your 5-8 extracted examples with brief explanations.

```markdown
## Quick Reference

### Common Pattern 1
Brief explanation of when to use this.
```language
code example here (5-20 lines)
```

### Common Pattern 2
Brief explanation.
```language
code example here
```
```

#### 3.5 Use Inline References (CRITICAL)

**Link to reference files IN CONTEXT, not just at the end!**

When mentioning a topic in Quick Reference or any section, immediately link to the relevant reference file and explain what's in it.

**❌ BAD - References only at the end:**
```markdown
### Enterprise Features
Configure enterprise settings...

[example code]

## Documentation Structure
- references/enterprise.md - Enterprise features
```

**✅ GOOD - Inline contextual references:**
```markdown
### Enterprise Features
Configure enterprise settings:

[example code]

**For complete enterprise setup including:**
- SSO authentication and identity providers
- Team-based access control
- Permission inheritance and policies

**See [references/enterprise.md](references/enterprise.md)**
```

**Why this matters:**
When an agent reads SKILL.md and the user asks "How do I set up SSO?", the agent can:
1. ✅ See enterprise features mentioned
2. ✅ See what's IN enterprise.md (SSO, team access, policies)
3. ✅ Know to read enterprise.md for this question
4. ✅ Make an informed decision about which file to explore

Without inline references, the agent sees:
1. ❌ Brief mention of enterprise
2. ❌ Generic "enterprise.md exists" at the end
3. ❌ Doesn't know if it's relevant
4. ❌ Might miss the right file or read everything

**Pattern for inline references:**
```markdown
### [Topic]
Brief explanation and quick example.

**For [specific aspects]:**
- [Feature 1]
- [Feature 2]
- [Feature 3]

**See [references/topic-file.md](references/topic-file.md)**
```

#### 3.6 Write Documentation Structure Section

Explain how `references/` is organized to help users navigate.

```markdown
## Documentation Structure

The documentation in `references/` is organized as follows:

- **Getting Started** - `references/getting-started.md`
- **Core Concepts** - `references/concepts/`
- **API Reference** - `references/api/`
- **Guides** - `references/guides/`

### Key Files

Important documentation files:
- `references/getting-started.md` - Installation and first steps
- `references/api/core.md` - Core API documentation
- `references/guides/best-practices.md` - Best practices
```

**Note:** This section is SUPPLEMENTARY to inline references, not a replacement!

### Step 4: Validate Your Work

Check that SKILL.md meets these criteria:

**Structure:**
- [ ] Has valid YAML frontmatter with name, description, version
- [ ] Under 500 lines total
- [ ] Has Overview, When to Use, Quick Reference, Documentation Structure sections

**Description Quality:**
- [ ] Uses third person ("This skill should be used when...")
- [ ] Includes specific trigger phrases
- [ ] Mentions library name and key features

**Content Quality:**
- [ ] 5-8 code examples in Quick Reference
- [ ] Examples are 5-20 lines each
- [ ] Examples show common, practical patterns
- [ ] Documentation Structure explains references/ organization
- [ ] Points to key files in references/

**Navigation (CRITICAL):**
- [ ] **Uses inline references** - links to reference files IN CONTEXT, not just at the end
- [ ] **Explains what's in each file** - so agents know if it's relevant
- [ ] Each topic section links to the relevant reference file
- [ ] Makes references/ discoverable
- [ ] Doesn't duplicate content from references/
- [ ] Helps users find what they need quickly

## Complete Example: React Documentation Skill

Here's what a complete SKILL.md looks like for a React documentation skill:

```markdown
---
name: React
description: This skill should be used when the user asks about "React", "React components", "React hooks", "useState", "useEffect", "JSX", or needs help with React development.
version: 1.0.0
---

# React Documentation

React is a JavaScript library for building user interfaces. It provides a component-based architecture with hooks for state management and side effects, commonly used for building web applications.

## When to Use This Skill

Use this skill when:
- Working with React projects
- Creating React components
- Using React hooks (useState, useEffect, useContext, etc.)
- Questions about JSX syntax
- Implementing state management or side effects

## Quick Reference

### Functional Component with State
```jsx
import { useState } from 'react';

function Counter() {
  const [count, setCount] = useState(0);

  return (
    <div>
      <p>Count: {count}</p>
      <button onClick={() => setCount(count + 1)}>Increment</button>
    </div>
  );
}
```

### Effect Hook
```jsx
import { useState, useEffect } from 'react';

function DataFetcher() {
  const [data, setData] = useState(null);

  useEffect(() => {
    fetch('/api/data')
      .then(res => res.json())
      .then(setData);
  }, []); // Empty array means run once on mount

  return <div>{data ? JSON.stringify(data) : 'Loading...'}</div>;
}
```

### Props and Children
```jsx
function Card({ title, children }) {
  return (
    <div className="card">
      <h2>{title}</h2>
      <div className="content">{children}</div>
    </div>
  );
}

// Usage
<Card title="Welcome">
  <p>This is the card content</p>
</Card>
```

### Context API
```jsx
import { createContext, useContext } from 'react';

const ThemeContext = createContext('light');

function ThemedButton() {
  const theme = useContext(ThemeContext);
  return <button className={theme}>Click me</button>;
}
```

### Custom Hook
```jsx
function useWindowWidth() {
  const [width, setWidth] = useState(window.innerWidth);

  useEffect(() => {
    const handleResize = () => setWidth(window.innerWidth);
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  return width;
}
```

## Documentation Structure

The documentation in `references/` is organized as follows:

- **Getting Started** - `references/getting-started.md`
- **Core Concepts** - `references/learn/` (components, hooks, state)
- **API Reference** - `references/reference/` (hooks, components, APIs)
- **Guides** - `references/guides/` (best practices, patterns)

### Key Files

Important documentation files:
- `references/getting-started.md` - Installation and quick start
- `references/learn/thinking-in-react.md` - Core React philosophy
- `references/reference/hooks.md` - Complete hooks reference
- `references/reference/components.md` - Built-in components
- `references/guides/best-practices.md` - Recommended patterns
```

This example shows:
- Clear, specific trigger phrases in description
- Brief overview
- 5 practical code examples (5-15 lines each)
- Organized references/ navigation
- Under 500 lines total

## Writing Style Requirements

### Third-Person in Description

The frontmatter description must use third person with specific trigger phrases:

**Correct:**
```yaml
description: This skill should be used when the user asks about "React", "React hooks", or needs help with React development.
```

**Incorrect:**
```yaml
description: Use this skill when you want to work with React...
description: Load this skill when user needs React help...
description: Provides React guidance.  # No triggers
```

### Clear, Direct Language in Body

Write using clear, direct instructions:

**Correct:**
```markdown
Import the library and initialize the client.
Configure the API endpoint before making requests.
Handle errors with try/catch blocks.
```

**Incorrect:**
```markdown
You should import the library and initialize...
The user needs to configure the API...
It's important that you handle errors...
```

### Avoid Second-Person Pronouns

Write in objective, technical reference style without addressing the reader directly.

**AVOID these words:**
- "you", "your", "you'll", "you're"
- "we", "our", "let's"

**Use instead:**
- Imperative mood: "Use X to...", "Configure Y by...", "Call the function with..."
- Passive voice: "The library can be configured...", "Errors are handled by..."
- Third person: "This utility enables...", "The framework provides..."

**Examples:**

❌ **Incorrect (second person):**
```markdown
You can use this utility to style backgrounds
You'll need to configure the theme first
Your application should handle errors
```

✅ **Correct (objective style):**
```markdown
This utility styles backgrounds
Configure the theme before use
Applications should handle errors
Use this utility to style backgrounds
```

## Validation Checklist

Before finalizing a documentation skill:

**Structure:**
- [ ] SKILL.md file exists with valid YAML frontmatter
- [ ] Frontmatter has `name`, `description`, and `version` fields
- [ ] Markdown body is under 500 lines
- [ ] Has Overview, When to Use, Quick Reference, Documentation Structure sections

**Description Quality:**
- [ ] Uses third person ("This skill should be used when...")
- [ ] Includes specific trigger phrases (library name, key features)
- [ ] Mentions concrete use cases
- [ ] Not vague or generic

**Content Quality:**
- [ ] Has 5-8 code examples in Quick Reference
- [ ] Examples are 5-20 lines each
- [ ] Examples show common, practical patterns
- [ ] Examples are self-contained and clear
- [ ] Documentation Structure explains references/ organization
- [ ] Points to key files in references/

**Navigation:**
- [ ] Makes references/ discoverable
- [ ] Doesn't duplicate content from references/
- [ ] Helps users find what they need quickly
- [ ] References to files are accurate

## Common Mistakes to Avoid

### Mistake 1: Weak Trigger Description

❌ **Bad:**
```yaml
description: Provides React documentation.
```

**Why bad:** Vague, no specific trigger phrases, not third person

✅ **Good:**
```yaml
description: This skill should be used when the user asks about "React", "React components", "React hooks", "useState", "useEffect", or needs help with React development.
```

**Why good:** Third person, specific trigger phrases, concrete library features

### Mistake 2: Too Many or Too Few Examples

❌ **Bad (too many):**
```markdown
## Quick Reference

[20 code examples covering every possible use case]
```

**Why bad:** Bloats SKILL.md, duplicates what's in references/

❌ **Bad (too few):**
```markdown
## Quick Reference

[1 trivial "Hello World" example]
```

**Why bad:** Not helpful, doesn't show real patterns

✅ **Good:**
```markdown
## Quick Reference

[5-8 practical examples, 5-20 lines each, covering common patterns]
```

**Why good:** Focused, practical, doesn't duplicate references/

### Mistake 3: Long Examples

❌ **Bad:**
```jsx
// 50-line example with extensive setup, edge cases, error handling...
```

**Why bad:** Too long for quick reference, should be in references/

✅ **Good:**
```jsx
// 8-line example showing the core pattern
```

**Why good:** Quick to understand, demonstrates the pattern clearly

### Mistake 4: References Only at the End (CRITICAL)

❌ **Bad:**
```markdown
### Enterprise Features
Configure enterprise permissions:

```json
{
  "permissions": {
    "deny": ["Task(Explore)"]
  }
}
```

## Documentation Structure
- references/enterprise.md - Enterprise features
```

**Why bad:** Agent reading SKILL.md can't tell if enterprise.md is relevant for a specific question. No context about what's in the file.

✅ **Good:**
```markdown
### Enterprise Features
Configure enterprise permissions:

```json
{
  "permissions": {
    "deny": ["Task(Explore)"]
  }
}
```

**For complete enterprise setup including:**
- SSO authentication and identity providers
- Team-based access control
- Permission inheritance

**See [references/enterprise.md](references/enterprise.md)**
```

**Why good:** Agent knows WHAT's in enterprise.md and can make an informed decision to read it. Progressive disclosure actually works!

### Mistake 5: No Documentation Structure Section

❌ **Bad:**
```markdown
# Library Name

[Overview and examples, but no mention of references/]
```

**Why bad:** Users don't know how to navigate the detailed documentation

✅ **Good:**
```markdown
## Documentation Structure

- **Getting Started** - `references/getting-started.md`
- **API Reference** - `references/api/`
- **Guides** - `references/guides/`
```

**Why good:** Clear navigation to detailed docs (SUPPLEMENTARY to inline references)

## Best Practices Summary

✅ **DO:**
- Use third-person in description ("This skill should be used when...")
- Include specific trigger phrases (library name, key features)
- Keep SKILL.md under 500 lines
- Include 5-8 practical code examples (5-20 lines each)
- **Use inline references IN CONTEXT** (link to files right where topics are mentioned)
- **Explain WHAT's in each reference file** (so agents know if it's relevant)
- Explain how references/ is organized (supplementary to inline refs)
- Point to key files in references/
- Extract examples from existing documentation
- Make references/ easily discoverable
- **Write in objective style** - use imperative mood or passive voice
- **Avoid second-person pronouns** ("you", "your", "you'll")

❌ **DON'T:**
- Use vague descriptions without trigger phrases
- Include too many examples (>8) or too few (<5)
- Make examples too long (>20 lines)
- Duplicate content from references/
- Skip the Documentation Structure section
- Reference files that don't exist
- Include examples without context
- **Use second-person language** - write objectively instead

## Summary

Creating a documentation skill from scraped content involves:

1. **Explore** references/ to understand structure and content
2. **Extract** 5-8 practical code examples (5-20 lines each)
3. **Write** SKILL.md with:
   - YAML frontmatter (name, description with triggers, version)
   - Overview (what the library does)
   - When to Use (trigger scenarios)
   - Quick Reference (5-8 examples)
   - Documentation Structure (how references/ is organized)
4. **Validate** using the checklist above
5. **Keep it lean** - under 500 lines total

The goal is a navigation guide that helps users quickly find relevant information and see practical examples without getting lost in extensive documentation.
