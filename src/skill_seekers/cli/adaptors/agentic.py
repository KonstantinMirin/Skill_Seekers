#!/usr/bin/env python3
"""
Agentic Adaptor

Implements enhancement using Anthropic Agent SDK with file system tools.
This adaptor uses an agent loop to explore documentation and create
high-quality SKILL.md with progressive disclosure pattern.
"""

import os
import re
import glob as glob_module
import subprocess
import zipfile
from pathlib import Path
from typing import Dict, Any, Optional

from anthropic import Anthropic

from .base import SkillAdaptor, SkillMetadata


# Load skill creation guide at module level
def _load_skill_creation_guide() -> str:
    """Load our local copy of skill-creation guidance."""
    guide_path = Path(__file__).parent.parent / "agentic/prompts/skill-creation.md"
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

## Exploration Strategy (IMPORTANT)

Be STRATEGIC with file exploration - don't read every file sequentially!

**Efficient workflow:**
1. **Start with index**: Read references/index.md to understand the documentation structure
2. **Use grep**: Search for specific patterns across all files (e.g., grep for "example", "```", function names)
3. **Targeted reading**: Based on grep results, read ONLY the most relevant sections using offset/limit
4. **Sample, don't exhaust**: Read 2-3 representative files from each category, not all files
5. **Extract as you go**: Note good examples immediately, don't re-read files

**Example efficient exploration:**
```
1. read_tool('references/index.md') → understand structure
2. grep_tool(pattern='```python', output_mode='files_with_matches') → find files with Python examples
3. read_tool('references/api.md', offset=0, limit=100) → read first 100 lines only
4. grep_tool(pattern='useState|useEffect', output_mode='content') → find specific patterns
5. Create SKILL.md with extracted examples
```

**DON'T do this:**
```
❌ glob all files → read file1 → read file2 → read file3 → ... → read file100
```

**DO this:**
```
✅ Read index → Grep for patterns → Selectively read relevant sections → Create SKILL.md
```

For large documentation (>20 files), use grep and selective reading. You have 25 iterations total - use them wisely!
"""


class AgenticAdaptor(SkillAdaptor):
    """
    Agentic platform adaptor using Anthropic Agent SDK.

    Uses an agent with file system tools to explore documentation
    and create high-quality SKILL.md with progressive disclosure.

    Key features:
    - Extended thinking for better reasoning
    - File system tools (glob, read, grep, write, bash)
    - Progressive disclosure pattern enforcement
    - Consistent, high-quality output
    """

    PLATFORM = "agentic"
    PLATFORM_NAME = "Agentic (Anthropic Agent SDK)"
    DEFAULT_API_ENDPOINT = "https://api.anthropic.com/v1/skills"

    # Tool definitions for the agent
    TOOLS = [
        {
            "name": "glob_tool",
            "description": "Find files matching a glob pattern. Returns list of matching file paths relative to skill directory.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern (e.g., 'references/**/*.md', 'references/**/index.md')"
                    }
                },
                "required": ["pattern"]
            }
        },
        {
            "name": "read_tool",
            "description": "Read contents of a file. Returns file content as string.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path to file relative to skill directory"
                    },
                    "offset": {
                        "type": "integer",
                        "description": "Line number to start reading from (0-indexed). Optional.",
                        "default": 0
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of lines to read. Optional.",
                        "default": 500
                    }
                },
                "required": ["file_path"]
            }
        },
        {
            "name": "grep_tool",
            "description": "Search for a pattern in files. Returns matching file paths or content.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Regular expression pattern to search for"
                    },
                    "path": {
                        "type": "string",
                        "description": "Directory or file to search in (relative to skill directory)",
                        "default": "references/"
                    },
                    "output_mode": {
                        "type": "string",
                        "enum": ["files_with_matches", "content"],
                        "description": "Output mode: 'files_with_matches' returns file paths, 'content' returns matching lines",
                        "default": "files_with_matches"
                    }
                },
                "required": ["pattern"]
            }
        },
        {
            "name": "write_tool",
            "description": "Write content to a file. Creates or overwrites the file.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path to file relative to skill directory"
                    },
                    "content": {
                        "type": "string",
                        "description": "Content to write to the file"
                    }
                },
                "required": ["file_path", "content"]
            }
        },
        {
            "name": "bash_tool",
            "description": "Run a bash command. Returns stdout and stderr.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Bash command to execute"
                    }
                },
                "required": ["command"]
            }
        }
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize adaptor with optional configuration."""
        super().__init__(config)
        self._skill_dir: Optional[Path] = None
        self._client: Optional[Anthropic] = None

    def format_skill_md(self, skill_dir: Path, metadata: SkillMetadata) -> str:
        """
        Format SKILL.md with YAML frontmatter (same as Claude).

        Args:
            skill_dir: Path to skill directory
            metadata: Skill metadata

        Returns:
            Formatted SKILL.md content with YAML frontmatter
        """
        existing_content = self._read_existing_content(skill_dir)

        if existing_content and len(existing_content) > 100:
            content_body = existing_content
        else:
            content_body = f"""# {metadata.name.title()} Documentation Skill

{metadata.description}

## When to use this skill

Use this skill when the user asks about {metadata.name} documentation, including API references, tutorials, examples, and best practices.

## What's included

This skill contains comprehensive documentation organized into categorized reference files.

{self._generate_toc(skill_dir)}

## Quick Reference

{self._extract_quick_reference(skill_dir)}

## Navigation

See `references/index.md` for complete documentation structure.
"""

        return f"""---
name: {metadata.name}
description: {metadata.description}
version: {metadata.version}
---

{content_body}
"""

    def package(self, skill_dir: Path, output_path: Path) -> Path:
        """
        Package skill into ZIP file (same as Claude).

        Args:
            skill_dir: Path to skill directory
            output_path: Output path/filename for ZIP

        Returns:
            Path to created ZIP file
        """
        skill_dir = Path(skill_dir)

        if output_path.is_dir() or str(output_path).endswith('/'):
            output_path = Path(output_path) / f"{skill_dir.name}.zip"
        elif not str(output_path).endswith('.zip'):
            output_path = Path(str(output_path) + '.zip')

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            skill_md = skill_dir / "SKILL.md"
            if skill_md.exists():
                zf.write(skill_md, "SKILL.md")

            refs_dir = skill_dir / "references"
            if refs_dir.exists():
                for ref_file in refs_dir.rglob("*"):
                    if ref_file.is_file() and not ref_file.name.startswith('.'):
                        arcname = ref_file.relative_to(skill_dir)
                        zf.write(ref_file, str(arcname))

        return output_path

    def upload(self, package_path: Path, api_key: str, **kwargs) -> Dict[str, Any]:
        """
        Upload skill (uses same endpoint as Claude).

        Args:
            package_path: Path to skill ZIP file
            api_key: Anthropic API key
            **kwargs: Additional arguments

        Returns:
            Dictionary with upload result
        """
        try:
            import requests
        except ImportError:
            return {
                'success': False,
                'skill_id': None,
                'url': None,
                'message': 'requests library not installed. Run: pip install requests'
            }

        package_path = Path(package_path)
        if not package_path.exists():
            return {
                'success': False,
                'skill_id': None,
                'url': None,
                'message': f'File not found: {package_path}'
            }

        api_url = self.DEFAULT_API_ENDPOINT
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "anthropic-beta": "skills-2025-10-02"
        }

        timeout = kwargs.get('timeout', 60)

        try:
            with open(package_path, 'rb') as f:
                zip_data = f.read()

            files = {
                'files[]': (package_path.name, zip_data, 'application/zip')
            }

            response = requests.post(
                api_url,
                headers=headers,
                files=files,
                timeout=timeout
            )

            if response.status_code == 200:
                try:
                    response_data = response.json()
                    skill_id = response_data.get('id')
                except:
                    skill_id = None

                return {
                    'success': True,
                    'skill_id': skill_id,
                    'url': 'https://claude.ai/skills',
                    'message': 'Skill uploaded successfully'
                }

            return {
                'success': False,
                'skill_id': None,
                'url': None,
                'message': f'Upload failed: HTTP {response.status_code}'
            }

        except Exception as e:
            return {
                'success': False,
                'skill_id': None,
                'url': None,
                'message': f'Unexpected error: {str(e)}'
            }

    def validate_api_key(self, api_key: str) -> bool:
        """Validate Anthropic API key format."""
        return api_key.strip().startswith('sk-ant-')

    def get_env_var_name(self) -> str:
        """Get environment variable name for API key."""
        return "ANTHROPIC_API_KEY"

    def supports_enhancement(self) -> bool:
        """Agentic adaptor's primary feature is enhancement."""
        return True

    def enhance(self, skill_dir: Path, api_key: str) -> bool:
        """
        Enhance SKILL.md using agentic approach with file system tools.

        Uses an agent loop with extended thinking to explore the documentation
        and create a high-quality SKILL.md with progressive disclosure.

        Args:
            skill_dir: Path to skill directory
            api_key: Anthropic API key

        Returns:
            True if enhancement succeeded
        """
        self._skill_dir = Path(skill_dir).resolve()
        references_dir = self._skill_dir / "references"

        if not references_dir.exists():
            print(f"Error: References directory not found: {references_dir}")
            return False

        if not api_key:
            print("Error: ANTHROPIC_API_KEY required")
            return False

        self._client = Anthropic(api_key=api_key)

        print(f"Starting agentic enhancement for: {self._skill_dir}")
        print(f"References directory: {references_dir}")
        print("Agent has access to:")
        print("  - Skill creation guide (embedded in system prompt)")
        print("  - File system tools for exploring references/")

        # Initial message to the agent
        initial_message = f"""Create SKILL.md for scraped documentation in: {self._skill_dir.name}

CONTEXT:
- Skill directory: {self._skill_dir.name}
- References location: references/ (contains scraped documentation)

TASK:
Create a lean, high-quality SKILL.md (<500 lines) that serves as a navigation guide to the documentation.

REQUIREMENTS:
- YAML frontmatter with name: '{self._skill_dir.name}' (lowercase), description, version
- 5-8 SHORT code examples (5-20 lines each) extracted from the documentation
- Quick reference section with common patterns
- Navigation section linking to references/
- Progressive disclosure: SKILL.md guides users, references/ has full details

IMPORTANT:
- Follow the Exploration Strategy in your system prompt - be efficient!
- Start with references/index.md to understand structure
- Use grep to find code examples across files
- Don't read every file - sample strategically
- You have 25 iterations total - use them wisely!

Begin by exploring the documentation structure efficiently.
"""

        messages = [{"role": "user", "content": initial_message}]
        skill_md_created = False
        validation_passed = False
        max_iterations = 25  # Increased to allow for fixes

        for iteration in range(max_iterations):
            print(f"\n--- Iteration {iteration + 1}/{max_iterations} ---")

            response = self._client.messages.create(
                model="claude-opus-4-5-20251101",
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                tools=self.TOOLS,
                messages=messages,
                thinking={
                    "type": "enabled",
                    "budget_tokens": 10000
                }
            )

            tool_calls = []
            for block in response.content:
                if block.type == "thinking":
                    preview = block.thinking[:200] + "..." if len(block.thinking) > 200 else block.thinking
                    print(f"[Thinking]: {preview}")
                elif block.type == "text":
                    print(f"[Response]: {block.text[:300]}...")
                elif block.type == "tool_use":
                    tool_calls.append(block)
                    print(f"[Tool Call]: {block.name}({block.input})")

            if not tool_calls:
                # Agent stopped without tool calls
                if skill_md_created and not validation_passed:
                    # Try to validate one more time
                    print("\nAgent stopped, validating SKILL.md...")
                    break
                print("\nAgent completed (no more tool calls)")
                break

            tool_results = []
            for tool_call in tool_calls:
                result = self._execute_tool(tool_call.name, tool_call.input)

                # Print tool result
                preview = result[:200] + "..." if len(result) > 200 else result
                print(f"[Tool Result]: {preview}")

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_call.id,
                    "content": result
                })

                if tool_call.name == "write_tool" and "SKILL.md" in tool_call.input.get("file_path", ""):
                    skill_md_created = True
                    print("✅ SKILL.md written!")

            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})

            # IMMEDIATELY validate after SKILL.md is written (don't wait for agent to stop)
            if skill_md_created and not validation_passed:
                print("\n🔍 Validating SKILL.md...")

                try:
                    from skill_seekers.cli.validator import validate

                    report = validate(self._skill_dir)

                    if report.status == 'PASS':
                        print("✅ Validation passed with no warnings!")
                        validation_passed = True
                        break
                    elif report.status == 'PASS WITH WARNINGS':
                        # Don't accept warnings - ask agent to fix them
                        print("⚠️  Validation passed but has warnings. Asking agent to improve...")
                        print(f"   Found {len(report.warnings)} warnings")

                        # Check if we've tried too many times (avoid infinite loop)
                        if iteration >= max_iterations - 5:
                            print("   (Accepting with warnings - running low on iterations)")
                            validation_passed = True
                            break

                        feedback = f"""VALIDATION WARNINGS. Please improve SKILL.md by fixing these warnings:

WARNINGS:
{chr(10).join(f'- {warning}' for warning in report.warnings)}

RECOMMENDATIONS:
{chr(10).join(f'- {rec}' for rec in report.recommendations)}

INSTRUCTIONS:
1. Use read_tool to read the current SKILL.md
2. Address each warning:
   - If missing Navigation section: Add a "## Navigation" or "## See Also" section
   - If using second-person pronouns: Rewrite in objective style (imperative or passive voice)
   - Follow the style guidelines in your system prompt
3. Use write_tool to save the improved SKILL.md

Keep everything else that's working well - just fix the warnings!
"""

                        # Add feedback as user message to continue the conversation
                        messages.append({
                            "role": "user",
                            "content": feedback
                        })

                        # Reset flag to allow re-validation after improvements
                        skill_md_created = False

                        # DON'T break - continue the loop to let agent improve it
                        continue

                    else:
                        # FAIL - give feedback to agent to fix
                        print("❌ Validation failed! Asking agent to fix...")
                        print(f"   Found {len(report.critical_issues)} critical issues")

                        feedback = f"""VALIDATION FAILED. Please fix the following issues in SKILL.md:

CRITICAL ISSUES:
{chr(10).join(f'- {issue}' for issue in report.critical_issues)}

WARNINGS:
{chr(10).join(f'- {warning}' for warning in report.warnings)}

INSTRUCTIONS:
1. Use read_tool to read the current SKILL.md
2. Fix ALL critical issues:
   - The 'name' field MUST be lowercase and match the directory name exactly
   - Only use lowercase letters, numbers, and hyphens in the name
3. Fix warnings if possible (avoid "you/your", add Navigation section)
4. Use write_tool to save the corrected SKILL.md
"""

                        # Add feedback as user message to continue the conversation
                        messages.append({
                            "role": "user",
                            "content": feedback
                        })

                        # Reset flag to allow re-validation after fix
                        skill_md_created = False

                        # DON'T break - continue the loop to let agent fix it
                        continue

                except Exception as e:
                    print(f"⚠️  Validation error: {e}")
                    # Continue anyway
                    validation_passed = True
                    break

        # Final validation and reporting
        skill_md_path = self._skill_dir / "SKILL.md"
        if skill_md_path.exists():
            print("\n" + "="*60)
            print("Final Validation Report")
            print("="*60)

            try:
                from skill_seekers.cli.validator import validate

                report = validate(self._skill_dir)
                print(report)

                # Always show what was created
                content = skill_md_path.read_text()
                lines = content.count('\n') + 1
                code_blocks = content.count("```") // 2

                print("Basic metrics:")
                print(f"  - Lines: {lines}")
                print(f"  - Code examples: ~{code_blocks}")

                # Return True if not FAIL (allow PASS WITH WARNINGS)
                if report.status == 'FAIL':
                    print("\n⚠️  Critical issues remain. Manual fixes may be required.")
                    print(f"   Agent attempted {max_iterations} iterations but couldn't resolve all issues.")
                    return False

                print("\n✅ SKILL.md created and validated successfully!")
                return True

            except Exception as e:
                # Fallback to basic validation if validator fails
                print(f"\nWarning: Comprehensive validation failed: {e}")
                print("Falling back to basic validation...")

                content = skill_md_path.read_text()
                lines = content.count('\n') + 1
                code_blocks = content.count("```") // 2

                print(f"\nBasic validation:")
                print(f"  - SKILL.md exists: Yes")
                print(f"  - Lines: {lines} (target: <500)")
                print(f"  - Has frontmatter: {'---' in content[:100]}")
                print(f"  - Code examples: ~{code_blocks}")

                return True

        print("\nError: SKILL.md was not created")
        return False

    def _execute_tool(self, tool_name: str, tool_input: dict) -> str:
        """Execute a tool and return the result."""
        try:
            if tool_name == "glob_tool":
                return self._glob_tool(tool_input["pattern"])
            elif tool_name == "read_tool":
                return self._read_tool(
                    tool_input["file_path"],
                    tool_input.get("offset", 0),
                    tool_input.get("limit", 500)
                )
            elif tool_name == "grep_tool":
                return self._grep_tool(
                    tool_input["pattern"],
                    tool_input.get("path", "references/"),
                    tool_input.get("output_mode", "files_with_matches")
                )
            elif tool_name == "write_tool":
                return self._write_tool(
                    tool_input["file_path"],
                    tool_input["content"]
                )
            elif tool_name == "bash_tool":
                return self._bash_tool(tool_input["command"])
            else:
                return f"Unknown tool: {tool_name}"
        except Exception as e:
            return f"Error executing {tool_name}: {str(e)}"

    def _glob_tool(self, pattern: str) -> str:
        """Find files matching a glob pattern."""
        full_pattern = str(self._skill_dir / pattern)
        matches = glob_module.glob(full_pattern, recursive=True)

        relative_matches = []
        for match in matches:
            try:
                rel_path = Path(match).relative_to(self._skill_dir)
                relative_matches.append(str(rel_path))
            except ValueError:
                relative_matches.append(match)

        if not relative_matches:
            return f"No files found matching pattern: {pattern}"

        return "\n".join(sorted(relative_matches))

    def _read_tool(self, file_path: str, offset: int = 0, limit: int = 500) -> str:
        """Read file contents with optional offset and limit."""
        full_path = self._skill_dir / file_path

        if not full_path.exists():
            return f"File not found: {file_path}"

        if not full_path.is_file():
            return f"Not a file: {file_path}"

        try:
            with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()

            selected_lines = lines[offset:offset + limit]
            content = ''.join(selected_lines)

            total_lines = len(lines)
            if offset > 0 or offset + limit < total_lines:
                content += f"\n\n[Showing lines {offset + 1}-{min(offset + limit, total_lines)} of {total_lines}]"

            return content
        except Exception as e:
            return f"Error reading {file_path}: {str(e)}"

    def _grep_tool(self, pattern: str, path: str = "references/", output_mode: str = "files_with_matches") -> str:
        """Search for a pattern in files."""
        full_path = self._skill_dir / path

        if not full_path.exists():
            return f"Path not found: {path}"

        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error as e:
            return f"Invalid regex pattern: {str(e)}"

        results = []

        if full_path.is_file():
            files_to_search = [full_path]
        else:
            files_to_search = list(full_path.rglob("*.md"))

        for file_path in files_to_search:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                    content = f.read()

                if regex.search(content):
                    rel_path = str(file_path.relative_to(self._skill_dir))

                    if output_mode == "files_with_matches":
                        results.append(rel_path)
                    else:
                        lines = content.split('\n')
                        matching_lines = []
                        for i, line in enumerate(lines, 1):
                            if regex.search(line):
                                matching_lines.append(f"{rel_path}:{i}: {line}")
                        results.extend(matching_lines[:10])
            except Exception:
                continue

        if not results:
            return f"No matches found for pattern: {pattern}"

        return "\n".join(results)

    def _write_tool(self, file_path: str, content: str) -> str:
        """Write content to a file."""
        full_path = self._skill_dir / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)

            lines = content.count('\n') + 1
            return f"Successfully wrote {lines} lines to {file_path}"
        except Exception as e:
            return f"Error writing {file_path}: {str(e)}"

    def _bash_tool(self, command: str) -> str:
        """Execute a bash command (only safe commands allowed)."""
        allowed_prefixes = ['ls', 'tree', 'wc', 'cat', 'head', 'tail', 'find', 'grep', 'echo']

        cmd_start = command.strip().split()[0] if command.strip() else ""
        if not any(cmd_start.startswith(prefix) for prefix in allowed_prefixes):
            return f"Command not allowed: {cmd_start}. Allowed: {', '.join(allowed_prefixes)}"

        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self._skill_dir,
                capture_output=True,
                text=True,
                timeout=30
            )

            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            if result.returncode != 0:
                output += f"\n[exit code]: {result.returncode}"

            return output if output.strip() else "(no output)"
        except subprocess.TimeoutExpired:
            return "Command timed out after 30 seconds"
        except Exception as e:
            return f"Error executing command: {str(e)}"
