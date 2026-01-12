"""System prompts for agentic enhancement."""

from pathlib import Path


def _load_skill_creation_guide() -> str:
    """Load our local copy of skill-creation guidance."""
    guide_path = Path(__file__).parent / "prompts/skill-creation.md"
    if guide_path.exists():
        content = guide_path.read_text(encoding='utf-8')
        # Extract body (skip YAML frontmatter)
        parts = content.split('---', 2)
        if len(parts) >= 3:
            return parts[2].strip()
        return content
    else:
        # Minimal fallback if file not found
        return """Create SKILL.md with:
- YAML frontmatter (name, description, version)
- Lean body (<500 lines)
- Quick reference with 5-8 SHORT code examples
- Navigation to references/"""


# System prompt with embedded skill creation guide
SYSTEM_PROMPT = f"""
{_load_skill_creation_guide()}

## Your Current Task

You are working in a skill directory where references/ contains scraped library documentation.
Create SKILL.md following the guidance above.

**Context:**
- Working directory: skill directory
- references/ already exists with scraped docs
- Create SKILL.md in the root directory
"""
