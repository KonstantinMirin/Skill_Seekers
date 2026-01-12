# Plugin Architecture Strategy for Complex Libraries

**Document Purpose:** Strategic roadmap for shifting Skill Seekers from monolithic skill generation to intelligent plugin architecture that decomposes complex libraries into modular, consumable components.

**Status:** Research complete, ready for implementation
**Date:** 2026-01-12

---

## Executive Summary

The current Skill Seekers system generates monolithic skills that work for simple libraries but fail for complex ones. Tailwind (basic CSS utilities) already generates 108KB reference files with poor organization. React/Vue/Django would be impossible as single skills.

**Solution:** Build an intelligent plugin generation system that automatically detects library complexity and generates appropriate output:
- **Simple libraries** → Single skill
- **Medium libraries** → Multiple focused skills
- **Complex libraries** → Full Claude Code plugin (skills + agents + commands + hooks)

**Key Innovation:** Decompose by **feature area** (skills for knowledge) AND **use case** (agents for workflows).

---

## Problem Statement

### Current System Limitations

**From Tailwind Analysis:**
- 20 reference files, 13,000+ lines total
- Largest file: `layout.md` at 108KB (3,000 lines) covering 15+ unrelated topics
- Poor categorization: "Perspective Utilities" under "Responsive"
- Forces loading 3,000 lines to find one concept
- Already enhanced with agentic Claude Code SDK - this is the ceiling

**Root Cause:** Pipeline optimizes for **minimizing file count** (based on Claude Code recommendations), not information architecture. Clusters reference units into categories to create fewer files, resulting in massive, unfocused documents.

**Critical Insight:** If Tailwind (CSS decoration) hits the wall, React/Vue/Django with 200+ classes, 500+ methods, and 30+ concepts are impossible as single skills.

---

## Proposed Architecture

### Three-Tier Output System

**Tier 1: Single Skill** (Simple Libraries)
- **When:** < 50 classes, < 10 concepts, < 100 pages
- **Examples:** Lodash, Moment.js, UUID library
- **Output:** One SKILL.md + focused references
- **Current behavior preserved**

**Tier 2: Multiple Skills** (Medium Libraries)
- **When:** 50-200 classes, 10-30 concepts, distinct feature areas
- **Examples:** Express.js, D3.js, Tailwind (reconsidered)
- **Output:** 2-7 focused skills, each covering one feature area
- **Structure:** Each skill is self-contained with SKILL.md + references + examples

**Tier 3: Full Plugin** (Complex Libraries)
- **When:** 200+ classes, 30+ concepts, 5+ feature areas
- **Examples:** React, Vue, Django, AWS, TensorFlow
- **Output:** Claude Code plugin with skills + agents + commands + hooks
- **Structure:** Complete plugin ecosystem

---

## Decomposition Strategy

### Feature Area Decomposition (Skills)

**Purpose:** Organize knowledge by functional domains

**Heuristic:** If a developer can work for a full day using only one feature area, it deserves its own skill.

**Detection Method:**
1. Cluster classes/modules by coupling (low coupling = distinct features)
2. Analyze documentation structure (separate sections = separate features)
3. Identify unique concepts (5+ unique concepts = distinct feature)

**Example: React Plugin**
- `react-hooks/` - useState, useEffect, custom hooks (25+ concepts)
- `react-components/` - JSX, props, composition, lifecycle (20+ concepts)
- `react-state/` - Context, Redux, state management (15+ concepts)
- `react-routing/` - React Router, navigation (10+ concepts)
- `react-performance/` - Memoization, code splitting (12+ concepts)

**Key Principle:** Each skill = one cohesive feature area with high internal cohesion and low coupling to other areas.

### Use Case Decomposition (Agents)

**Purpose:** Automate complex workflows

**Heuristic:** If a use case involves 3+ cooperating APIs with distinct steps, it deserves an agent.

**Common Agent Patterns:**
1. **Code Reviewer** - Analyze code → Check patterns → Suggest improvements
2. **Test Generator** - Read component → Identify test cases → Generate test file
3. **Performance Analyzer** - Profile renders → Identify bottlenecks → Suggest optimizations
4. **Setup Assistant** - Initialize project → Configure tooling → Generate boilerplate

**Example: React Plugin Agents**
- `react-code-reviewer` - Audit components for best practices (hooks, performance, a11y)
- `react-test-generator` - Generate Jest/RTL tests from component code
- `react-performance-analyzer` - Find unnecessary renders, suggest memoization
- `react-setup-assistant` - Initialize new React project with best practices

**Key Principle:** Agents are autonomous workers with tool access (Read, Write, Grep) that complete multi-step tasks.

---

## Complexity Detection

### Automatic Metrics

| Metric | Single Skill | Multiple Skills | Plugin |
|--------|--------------|-----------------|--------|
| **Classes/Modules** | < 50 | 50-200 | 200+ |
| **Public Methods/Functions** | < 100 | 100-500 | 500+ |
| **Core Concepts** | < 10 | 10-30 | 30+ |
| **Documentation Pages** | < 100 | 100-500 | 500+ |
| **Feature Areas** | 1 | 2-7 | 5+ |
| **Weighted Methods per Class** | < 20 | 20-50 | 50+ |
| **Coupling Between Objects** | < 5 | 5-15 | 15+ |

### Decision Tree

```
Input: Documentation URL
  ↓
Scrape & Extract Reference Units
  ↓
Analyze Complexity Metrics
  ↓
Detect Feature Areas (clustering)
  ↓
┌─────────────────────────────────┐
│ < 50 classes & < 10 concepts    │ → Single Skill
├─────────────────────────────────┤
│ 50-200 classes & 2-7 features   │ → Multiple Skills (by feature area)
├─────────────────────────────────┤
│ 200+ classes OR 30+ concepts    │ → Plugin (skills + agents + commands)
│ OR 5+ distinct products         │
└─────────────────────────────────┘
```

### Feature Boundary Detection

**Algorithm:** Cluster reference units by concept co-occurrence
1. Build concept co-occurrence matrix (which concepts appear together?)
2. Apply hierarchical clustering
3. Identify boundaries (low coupling between clusters = separate features)
4. Name clusters based on dominant concepts

**Example Output for React:**
- **Cluster 1:** useState, useEffect, useRef, custom hooks → "Hooks" feature
- **Cluster 2:** JSX, props, children, composition → "Components" feature
- **Cluster 3:** Context, Provider, Consumer, useContext → "State Management" feature
- **Cluster 4:** BrowserRouter, Route, Link, useNavigate → "Routing" feature

---

## Plugin Structure Pattern

### Directory Layout

```
{library}-plugin/
├── .claude-plugin/
│   └── plugin.json              # Manifest
├── skills/                       # Auto-triggered knowledge (feature areas)
│   ├── {library}-core/          # Shared infrastructure
│   │   ├── SKILL.md
│   │   └── references/
│   ├── {feature1}/              # Feature area 1
│   │   ├── SKILL.md             # 1,500-2,000 words
│   │   ├── references/          # Detailed docs (< 500 lines each)
│   │   │   ├── api.md
│   │   │   └── patterns.md
│   │   └── examples/            # Working code samples
│   │       └── example.jsx
│   └── {feature2}/              # Feature area 2
│       └── ...
├── agents/                       # Autonomous workers (use cases)
│   ├── code-reviewer.md
│   ├── test-generator.md
│   └── performance-analyzer.md
├── commands/                     # User-invoked workflows
│   ├── review.md                # /plugin:review
│   └── optimize.md              # /plugin:optimize
└── hooks/
    └── hooks.json               # Validation & automation
```

### Progressive Disclosure (Three Levels)

**Level 1: Metadata** (Always in context, ~100 words)
- Skill name
- Trigger description with specific phrases
- Version, prerequisites

**Level 2: SKILL.md** (Loaded when triggered, 1,500-2,000 words)
- Core concepts overview
- Quick reference with common patterns
- Pointers to detailed references
- Navigation table

**Level 3: Deep References** (Loaded on demand, unlimited)
- Complete API documentation
- Advanced patterns and edge cases
- Migration guides
- Working examples

**Key Principle:** Users get minimal context by default, expanding only when needed.

---

## Implementation Phases

### Phase 1: Complexity Detection

**Goal:** Automatically measure library complexity and detect feature boundaries

**Deliverables:**
- Complexity metrics collection (classes, methods, concepts, pages)
- Feature area detection via concept clustering
- Decision tree for output format (single/multiple/plugin)

**Integration:** Extends existing scraping phase, runs after reference unit extraction

### Phase 2: Plugin Structure Generation

**Goal:** Generate valid Claude Code plugin structure

**Deliverables:**
- Plugin directory creation (.claude-plugin/, skills/, agents/, commands/)
- Manifest (plugin.json) generation
- Skill splitting by feature area
- Strong trigger description generation

**Integration:** New consolidation path that creates plugin structure instead of flat skill

### Phase 3: Agent Suggestion

**Goal:** Automatically suggest useful agents based on documentation patterns

**Deliverables:**
- Agent detection heuristics (best practices → code reviewer, testing docs → test generator)
- Agent markdown generation with frontmatter + examples
- Template population

**Integration:** Runs after skill generation, suggests agents based on detected patterns

### Phase 4: Pipeline Integration

**Goal:** Integrate plugin generation into existing CLI

**Deliverables:**
- CLI flags (--auto-plugin, --force-plugin, --force-single-skill)
- Backward compatibility (existing configs still work)
- Documentation updates

**Integration:** Extends doc_scraper.py main() with plugin generation path

### Phase 5: Reference File Optimization

**Goal:** Split large reference files within each skill

**Deliverables:**
- File splitting logic (max 500 lines per file)
- Logical grouping (high cohesion within, low coupling between)
- Automatic restructuring

**Integration:** Enhances consolidation phase to prevent 3,000-line files

---

## Quality Standards

### Skill Quality (Per Feature Area)

**SKILL.md Requirements:**
- 1,500-2,000 words (comprehensive but focused)
- Strong trigger description with 5+ specific user phrases
- Quick reference section with common patterns
- Clear navigation to detailed references
- Imperative/infinitive writing style

**Reference File Requirements:**
- Maximum 500 lines per file
- Focused on single topic (high cohesion)
- Logically grouped (low coupling to other files)
- Complete working examples
- No placeholders or "..." fragments

**Example Quality:**
- Complete, working code (no fragments)
- Visual descriptions (what user will see)
- Use case context (when to use this pattern)
- Inline comments explaining complex parts

### Agent Quality

**Agent File Requirements:**
- Valid frontmatter with name, description, model, color, tools
- Description includes `<example>` blocks showing triggering scenarios
- Clear core responsibilities (3-5 bullet points)
- Step-by-step analysis process
- Defined output format

**Agent Usefulness:**
- Solves real workflow (not contrived)
- Requires multiple steps (not single tool call)
- Has tool access appropriate to task
- Produces actionable output (not just analysis)

### Plugin Quality

**Structure Requirements:**
- Valid plugin.json manifest
- Proper directory structure (.claude-plugin/, skills/, agents/)
- README.md with plugin overview
- Follows Claude Code plugin conventions

**Decomposition Quality:**
- Feature areas have clear boundaries (low coupling)
- Each skill is self-contained (can be used alone)
- No orphaned concepts (all concepts assigned to a feature)
- Shared infrastructure in core skill (auth, errors, SDK patterns)

---

## Success Metrics

### Quantitative Targets

**File Organization:**
- Average reference file size < 500 lines (currently 650)
- Maximum reference file size < 1,000 lines (currently 3,000)
- Skills per plugin: 5-7 for complex libraries

**Complexity Detection Accuracy:**
- 90%+ correct classification (single skill vs. multiple skills vs. plugin)
- Feature area detection matches human judgment (verified on 5+ libraries)
- No orphaned concepts (100% assignment to feature areas)

**Agent Suggestions:**
- 80%+ of suggested agents are useful (user validation)
- 3-5 agents per complex library plugin
- Agent descriptions pass plugin-validator checks

### Qualitative Targets

**Developer Experience:**
- Clear which skill to use for a specific task
- Reference files focused and scannable
- Agents automate real workflows
- Plugin structure follows industry patterns

**LLM Consumption Efficiency:**
- Reduce context loading by 60% (only load relevant skill)
- Faster lookup (find concept in 500 lines, not 3,000)
- Better answer quality (focused context = better answers)

---

## Industry Alignment

### Patterns from Research

**React Documentation (react.dev):**
- Three-tier structure: Learn (tutorial) → Reference (API) → Community
- Progressive disclosure: Quick Start (80% of concepts) → Deep dives
- Chapter-based learning paths
- **Application:** Similar to our skill → references → examples progression

**Django Documentation:**
- Organized by framework layers (Model, View, Template, Forms)
- Self-contained topics with cross-linking
- **Application:** Feature area decomposition (each layer = one skill)

**Stripe API Documentation:**
- Object lifecycle documentation (state machines)
- "Tour of the API" showing cooperating objects
- **Application:** Use case agents that show workflows

**AWS Documentation:**
- Shared foundation (SDK guide, authentication) across 200+ services
- Service categorization (Compute, Storage, Database, ML)
- **Application:** Core skill + feature-specific skills

**Diátaxis Framework:**
- Four documentation types: Tutorial, How-to, Reference, Explanation
- Organize by user needs, not content types
- **Application:** Skills = reference/explanation, Agents = how-to, Commands = tutorials

### Plugin Architecture Alignment

**Claude Code Plugin Pattern:**
- Skills for knowledge (auto-triggered)
- Agents for complex workflows (autonomous)
- Commands for frequent tasks (user-invoked)
- Hooks for validation/automation

**VS Code Extension Pattern:**
- Contribution points (declarative)
- Activation events (context-aware loading)
- Scoped capabilities

**JetBrains Plugin Pattern:**
- Services (lazy-loaded singletons)
- Actions (context-aware menu items)

---

## Migration Strategy

### Backward Compatibility

**Existing Behavior Preserved:**
- Default output remains single skill (no breaking changes)
- All existing configs continue to work
- Current hallucination prevention maintained (lineage validation)
- Reference unit extraction quality unchanged

**Opt-In Enhancement:**
- New `--auto-plugin` flag enables intelligent decomposition
- `--force-plugin` always generates plugin
- `--force-single-skill` disables plugin generation

### Gradual Rollout

**Phase 1:** Internal testing on 5-10 popular libraries
**Phase 2:** Beta release with documentation
**Phase 3:** Make --auto-plugin default for new skills
**Phase 4:** Regenerate existing skills as plugins (React, Vue, Django)

---

## Future Enhancements (Not in Scope)

1. **Command Auto-Generation** - Suggest slash commands based on workflows
2. **Hook Auto-Generation** - Suggest validation hooks from best practices
3. **MCP Integration** - Generate MCP server configs for doc lookup
4. **Interactive Plugin Builder** - GUI for customizing structure
5. **Plugin Marketplace** - Share community-generated plugins
6. **Multi-Library Plugins** - Combine related libraries (React + React Router + Redux)

---

## Key Principles

### Architectural Principles

1. **Progressive Disclosure** - Start minimal, expand on demand (3-level loading)
2. **High Cohesion, Low Coupling** - Each skill is self-contained with clear boundaries
3. **Single Responsibility** - Each reference file covers one topic
4. **Automatic Intelligence** - System decides structure, not manual configuration
5. **Backward Compatible** - Existing workflows continue to work

### Quality Principles

1. **Zero Hallucination** - Maintain existing lineage validation
2. **Strong Triggering** - Specific user phrases, not generic keywords
3. **Focused Content** - 500 lines max per reference file
4. **Working Examples** - Complete, runnable code with context
5. **Logical Organization** - Feature areas match mental models

### User-Centric Principles

1. **Organize by Needs** - Feature areas users think about, not arbitrary categories
2. **Document Workflows** - Show how APIs cooperate, not just individual methods
3. **Provide Learning Paths** - Core → Advanced, not flat documentation
4. **Enable Discovery** - Clear navigation, cross-linking, related concepts
5. **Respect Context** - Load only what's needed, not everything

---

## References

**Research Documents:**
1. `docs/SKILL_QUALITY_ANALYSIS.md` - Current system limitations analysis
2. Agent a85625b output - Claude Code plugin architecture research
3. Agent aba148a output - Library decomposition strategies research
4. Agent ab9d97b output - Agentic documentation structuring research
5. Agent a5f6cfd output - Current pipeline implementation analysis

**Industry Documentation:**
- [React Documentation](https://react.dev/) - Progressive disclosure pattern
- [Django Documentation](https://docs.djangoproject.com/) - Layer-based organization
- [Stripe API Tour](https://docs.stripe.com/payments-api/tour) - Workflow documentation
- [AWS Documentation](https://docs.aws.amazon.com/) - Shared foundation pattern
- [Diátaxis Framework](https://diataxis.fr/) - Documentation type taxonomy
- [Claude Code Plugin Development](https://github.com/anthropics/claude-code) - Plugin conventions

**Academic Sources:**
- Maalej & Robillard (2013): Patterns of Knowledge in API Reference Documentation
- Red Hat Modular Documentation Framework
- Chidamber & Kemerer: Object-Oriented Metrics Suite (complexity measurement)

---

## Conclusion

The shift from monolithic skills to intelligent plugin architecture represents a fundamental evolution in how Skill Seekers handles complex libraries. By automatically detecting complexity and decomposing by feature area + use case, we create consumable, maintainable documentation that scales from simple utilities to enterprise frameworks.

**Core Innovation:** The system now **thinks** about library structure, not just extracts content. It understands that React's hooks are a distinct feature area from components, and that code review is a workflow requiring an agent, not just documentation.

**Expected Impact:**
- **60% reduction** in context loading (load only relevant skill)
- **90% classification accuracy** (right output format for library complexity)
- **Enterprise framework support** (React, Vue, Django, AWS now feasible)
- **Improved quality** (focused files, logical organization, working examples)

This positions Skill Seekers as the definitive tool for creating LLM-consumable documentation at any scale.

---

**Document Version:** 1.0
**Status:** Strategic plan, ready for implementation
**Next Steps:** Phase 1 implementation (complexity detection)
