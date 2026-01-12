"""
Agentic skill enhancer using Anthropic SDK with extended thinking.
"""

import os
import glob as glob_module
import subprocess
from pathlib import Path
from typing import Optional

from anthropic import Anthropic

from .prompts import SYSTEM_PROMPT


class AgenticEnhancer:
    """Enhance SKILL.md files using an agentic approach."""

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

    def __init__(self, skill_dir: Path, api_key: Optional[str] = None):
        """
        Initialize the agentic enhancer.

        Args:
            skill_dir: Path to skill directory (e.g., output/react/)
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
        """
        self.skill_dir = Path(skill_dir).resolve()
        self.api_key = api_key or os.getenv('ANTHROPIC_API_KEY')

        if not self.api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY environment variable required. "
                "Set with: export ANTHROPIC_API_KEY=sk-ant-..."
            )

        self.client = Anthropic(api_key=self.api_key)
        self.references_dir = self.skill_dir / "references"

        if not self.references_dir.exists():
            raise FileNotFoundError(
                f"References directory not found: {self.references_dir}"
            )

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
        full_pattern = str(self.skill_dir / pattern)
        matches = glob_module.glob(full_pattern, recursive=True)

        # Convert to relative paths
        relative_matches = []
        for match in matches:
            try:
                rel_path = Path(match).relative_to(self.skill_dir)
                relative_matches.append(str(rel_path))
            except ValueError:
                relative_matches.append(match)

        if not relative_matches:
            return f"No files found matching pattern: {pattern}"

        return "\n".join(sorted(relative_matches))

    def _read_tool(self, file_path: str, offset: int = 0, limit: int = 500) -> str:
        """Read file contents with optional offset and limit."""
        full_path = self.skill_dir / file_path

        if not full_path.exists():
            return f"File not found: {file_path}"

        if not full_path.is_file():
            return f"Not a file: {file_path}"

        try:
            with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()

            # Apply offset and limit
            selected_lines = lines[offset:offset + limit]
            content = ''.join(selected_lines)

            # Add info about truncation
            total_lines = len(lines)
            if offset > 0 or offset + limit < total_lines:
                content += f"\n\n[Showing lines {offset + 1}-{min(offset + limit, total_lines)} of {total_lines}]"

            return content
        except Exception as e:
            return f"Error reading {file_path}: {str(e)}"

    def _grep_tool(self, pattern: str, path: str = "references/", output_mode: str = "files_with_matches") -> str:
        """Search for a pattern in files."""
        import re

        full_path = self.skill_dir / path

        if not full_path.exists():
            return f"Path not found: {path}"

        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error as e:
            return f"Invalid regex pattern: {str(e)}"

        results = []

        # If it's a file, search just that file
        if full_path.is_file():
            files_to_search = [full_path]
        else:
            # Search all .md files in the directory
            files_to_search = list(full_path.rglob("*.md"))

        for file_path in files_to_search:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                    content = f.read()

                if regex.search(content):
                    rel_path = str(file_path.relative_to(self.skill_dir))

                    if output_mode == "files_with_matches":
                        results.append(rel_path)
                    else:  # content mode
                        lines = content.split('\n')
                        matching_lines = []
                        for i, line in enumerate(lines, 1):
                            if regex.search(line):
                                matching_lines.append(f"{rel_path}:{i}: {line}")
                        results.extend(matching_lines[:10])  # Limit to 10 matches per file
            except Exception:
                continue

        if not results:
            return f"No matches found for pattern: {pattern}"

        return "\n".join(results)

    def _write_tool(self, file_path: str, content: str) -> str:
        """Write content to a file."""
        full_path = self.skill_dir / file_path

        # Ensure parent directory exists
        full_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)

            lines = content.count('\n') + 1
            return f"Successfully wrote {lines} lines to {file_path}"
        except Exception as e:
            return f"Error writing {file_path}: {str(e)}"

    def _bash_tool(self, command: str) -> str:
        """Execute a bash command."""
        # Only allow safe commands
        allowed_prefixes = ['ls', 'tree', 'wc', 'cat', 'head', 'tail', 'find', 'grep', 'echo']

        cmd_start = command.strip().split()[0] if command.strip() else ""
        if not any(cmd_start.startswith(prefix) for prefix in allowed_prefixes):
            return f"Command not allowed for safety: {cmd_start}. Allowed: {', '.join(allowed_prefixes)}"

        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self.skill_dir,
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

    def run(self, max_iterations: int = 20, verbose: bool = True) -> bool:
        """
        Run the agentic enhancement process.

        Args:
            max_iterations: Maximum number of agent iterations
            verbose: Print progress messages

        Returns:
            True if enhancement succeeded, False otherwise
        """
        if verbose:
            print(f"Starting agentic enhancement for: {self.skill_dir}")
            print(f"References directory: {self.references_dir}")

        # Initial message to the agent
        initial_message = f"""Please enhance the SKILL.md for this scraped documentation.

Skill directory: {self.skill_dir.name}
References location: references/

Start by exploring the references/ directory to understand the existing documentation structure.
Then create a concise SKILL.md (<500 lines) that navigates the existing structure.

Remember:
- PRESERVE the existing documentation structure
- Create 5-8 SHORT code examples (5-20 lines each)
- Focus on navigation, not summarization
- Use progressive disclosure pattern
"""

        messages = [{"role": "user", "content": initial_message}]

        skill_md_created = False

        for iteration in range(max_iterations):
            if verbose:
                print(f"\n--- Iteration {iteration + 1}/{max_iterations} ---")

            # Call the API with extended thinking
            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                tools=self.TOOLS,
                messages=messages,
                thinking={
                    "type": "enabled",
                    "budget_tokens": 10000
                }
            )

            # Process the response
            tool_calls = []
            text_responses = []

            for block in response.content:
                if block.type == "thinking":
                    if verbose:
                        # Show abbreviated thinking
                        thinking_preview = block.thinking[:200] + "..." if len(block.thinking) > 200 else block.thinking
                        print(f"[Thinking]: {thinking_preview}")
                elif block.type == "text":
                    text_responses.append(block.text)
                    if verbose:
                        print(f"[Response]: {block.text[:300]}...")
                elif block.type == "tool_use":
                    tool_calls.append(block)
                    if verbose:
                        print(f"[Tool Call]: {block.name}({block.input})")

            # If no tool calls, agent is done
            if not tool_calls:
                if verbose:
                    print("\nAgent completed (no more tool calls)")
                break

            # Execute tool calls and collect results
            tool_results = []
            for tool_call in tool_calls:
                result = self._execute_tool(tool_call.name, tool_call.input)

                if verbose:
                    result_preview = result[:200] + "..." if len(result) > 200 else result
                    print(f"[Tool Result]: {result_preview}")

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_call.id,
                    "content": result
                })

                # Check if SKILL.md was written
                if tool_call.name == "write_tool" and "SKILL.md" in tool_call.input.get("file_path", ""):
                    skill_md_created = True

            # Add assistant response and tool results to messages
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})

            # If SKILL.md was created and agent seems done, we can break
            if skill_md_created and response.stop_reason == "end_turn":
                if verbose:
                    print("\nSKILL.md created, enhancement complete!")
                break

        # Validate the result
        skill_md_path = self.skill_dir / "SKILL.md"
        if skill_md_path.exists():
            content = skill_md_path.read_text()
            lines = content.count('\n') + 1

            if verbose:
                print(f"\nValidation:")
                print(f"  - SKILL.md exists: Yes")
                print(f"  - Lines: {lines} (target: <500)")
                print(f"  - Has frontmatter: {'---' in content[:100]}")

                # Count code blocks
                code_blocks = content.count("```")
                examples = code_blocks // 2  # Each example has opening and closing
                print(f"  - Code examples: ~{examples}")

            return True
        else:
            if verbose:
                print("\nError: SKILL.md was not created")
            return False
