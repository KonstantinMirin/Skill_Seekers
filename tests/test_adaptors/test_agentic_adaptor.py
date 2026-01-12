#!/usr/bin/env python3
"""
Tests for Agentic adaptor
"""

import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import tempfile
import zipfile
import os

from skill_seekers.cli.adaptors import get_adaptor, is_platform_available
from skill_seekers.cli.adaptors.base import SkillMetadata


class TestAgenticAdaptorRegistration(unittest.TestCase):
    """Test that AgenticAdaptor is properly registered."""

    def test_agentic_platform_available(self):
        """Test that agentic platform is registered."""
        self.assertTrue(is_platform_available('agentic'))

    def test_get_agentic_adaptor(self):
        """Test that we can get agentic adaptor."""
        adaptor = get_adaptor('agentic')
        self.assertIsNotNone(adaptor)
        self.assertEqual(adaptor.PLATFORM, 'agentic')


class TestAgenticAdaptor(unittest.TestCase):
    """Test Agentic adaptor functionality."""

    def setUp(self):
        """Set up test adaptor."""
        self.adaptor = get_adaptor('agentic')

    def test_platform_info(self):
        """Test platform identifiers."""
        self.assertEqual(self.adaptor.PLATFORM, 'agentic')
        self.assertIn('Agentic', self.adaptor.PLATFORM_NAME)
        self.assertIsNotNone(self.adaptor.DEFAULT_API_ENDPOINT)

    def test_validate_api_key_valid(self):
        """Test valid Anthropic API keys."""
        self.assertTrue(self.adaptor.validate_api_key('sk-ant-abc123'))
        self.assertTrue(self.adaptor.validate_api_key('sk-ant-api03-test'))
        self.assertTrue(self.adaptor.validate_api_key('  sk-ant-test  '))

    def test_validate_api_key_invalid(self):
        """Test invalid API keys."""
        self.assertFalse(self.adaptor.validate_api_key('AIzaSyABC123'))
        self.assertFalse(self.adaptor.validate_api_key('sk-proj-123'))
        self.assertFalse(self.adaptor.validate_api_key('invalid'))
        self.assertFalse(self.adaptor.validate_api_key(''))

    def test_get_env_var_name(self):
        """Test environment variable name."""
        self.assertEqual(self.adaptor.get_env_var_name(), 'ANTHROPIC_API_KEY')

    def test_supports_enhancement(self):
        """Test enhancement support - this is the primary feature."""
        self.assertTrue(self.adaptor.supports_enhancement())

    def test_format_skill_md_with_frontmatter(self):
        """Test that format includes YAML frontmatter."""
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir)
            (skill_dir / "references").mkdir()
            (skill_dir / "references" / "test.md").write_text("# Test content")

            metadata = SkillMetadata(
                name="test-skill",
                description="Test skill description",
                version="1.0.0"
            )

            formatted = self.adaptor.format_skill_md(skill_dir, metadata)

            self.assertTrue(formatted.startswith('---'))
            self.assertIn('name:', formatted)
            self.assertIn('description:', formatted)
            self.assertIn('version:', formatted)

    def test_package_creates_zip(self):
        """Test that package creates a ZIP file."""
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir) / "test_skill"
            skill_dir.mkdir()

            (skill_dir / "SKILL.md").write_text("# Test Skill\n\nDescription here.")
            refs_dir = skill_dir / "references"
            refs_dir.mkdir()
            (refs_dir / "index.md").write_text("# Index\n\nContent here.")
            (refs_dir / "api.md").write_text("# API\n\nMore content.")

            output_dir = Path(temp_dir) / "output"
            output_dir.mkdir()

            result = self.adaptor.package(skill_dir, output_dir)

            self.assertTrue(result.exists())
            self.assertTrue(result.suffix == '.zip')

            with zipfile.ZipFile(result, 'r') as zf:
                names = zf.namelist()
                self.assertIn('SKILL.md', names)
                self.assertIn('references/index.md', names)
                self.assertIn('references/api.md', names)


class TestAgenticAdaptorTools(unittest.TestCase):
    """Test the tool methods of AgenticAdaptor."""

    def setUp(self):
        """Set up test adaptor with a skill directory."""
        self.adaptor = get_adaptor('agentic')
        self.temp_dir = tempfile.mkdtemp()
        self.skill_dir = Path(self.temp_dir) / "test_skill"
        self.skill_dir.mkdir()

        refs_dir = self.skill_dir / "references"
        refs_dir.mkdir()
        (refs_dir / "test.md").write_text("# Test\n\nSome content here.")
        (refs_dir / "api.md").write_text("# API\n\n```python\ndef example():\n    pass\n```")

        # Set the skill_dir on the adaptor for tool execution
        self.adaptor._skill_dir = self.skill_dir

    def tearDown(self):
        """Clean up temp directory."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_glob_tool_finds_files(self):
        """Test glob tool finds matching files."""
        result = self.adaptor._glob_tool("references/*.md")
        self.assertIn("references/test.md", result)
        self.assertIn("references/api.md", result)

    def test_glob_tool_no_matches(self):
        """Test glob tool handles no matches."""
        result = self.adaptor._glob_tool("references/*.xyz")
        self.assertIn("No files found", result)

    def test_read_tool_reads_file(self):
        """Test read tool reads file content."""
        result = self.adaptor._read_tool("references/test.md")
        self.assertIn("# Test", result)
        self.assertIn("Some content here", result)

    def test_read_tool_missing_file(self):
        """Test read tool handles missing files."""
        result = self.adaptor._read_tool("references/nonexistent.md")
        self.assertIn("File not found", result)

    def test_read_tool_with_limit(self):
        """Test read tool respects line limit."""
        # Create file with many lines
        refs_dir = self.skill_dir / "references"
        (refs_dir / "large.md").write_text("\n".join([f"Line {i}" for i in range(100)]))

        result = self.adaptor._read_tool("references/large.md", limit=5)
        self.assertIn("Line 0", result)
        self.assertIn("Line 4", result)
        self.assertNotIn("Line 10", result)

    def test_grep_tool_finds_pattern(self):
        """Test grep tool finds patterns."""
        result = self.adaptor._grep_tool("```python", "references/")
        self.assertIn("api.md", result)

    def test_grep_tool_no_matches(self):
        """Test grep tool handles no matches."""
        result = self.adaptor._grep_tool("nonexistent_pattern_xyz", "references/")
        self.assertIn("No matches found", result)

    def test_write_tool_creates_file(self):
        """Test write tool creates files."""
        content = "# New SKILL.md\n\nTest content"
        result = self.adaptor._write_tool("SKILL.md", content)

        self.assertIn("Successfully wrote", result)
        skill_md = self.skill_dir / "SKILL.md"
        self.assertTrue(skill_md.exists())
        self.assertEqual(skill_md.read_text(), content)

    def test_bash_tool_runs_safe_commands(self):
        """Test bash tool runs allowed commands."""
        result = self.adaptor._bash_tool("ls references/")
        self.assertIn("test.md", result)
        self.assertIn("api.md", result)

    def test_bash_tool_blocks_unsafe_commands(self):
        """Test bash tool blocks disallowed commands."""
        result = self.adaptor._bash_tool("rm -rf /")
        self.assertIn("Command not allowed", result)



class TestAgenticAdaptorEnhance(unittest.TestCase):
    """Test the enhance method of AgenticAdaptor."""

    def setUp(self):
        """Set up test adaptor."""
        self.adaptor = get_adaptor('agentic')

    def test_enhance_requires_references_dir(self):
        """Test that enhance fails without references directory."""
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir) / "test_skill"
            skill_dir.mkdir()
            # No references directory

            result = self.adaptor.enhance(skill_dir, "sk-ant-test-key")
            self.assertFalse(result)

    def test_enhance_requires_api_key(self):
        """Test that enhance fails without API key."""
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir) / "test_skill"
            skill_dir.mkdir()
            (skill_dir / "references").mkdir()

            result = self.adaptor.enhance(skill_dir, "")
            self.assertFalse(result)

    @patch('skill_seekers.cli.adaptors.agentic.Anthropic')
    def test_enhance_creates_skill_md(self, mock_anthropic_class):
        """Test enhance creates SKILL.md via agent."""
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir) / "test_skill"
            skill_dir.mkdir()
            refs_dir = skill_dir / "references"
            refs_dir.mkdir()
            (refs_dir / "test.md").write_text("# Test\n\nContent here.")

            # Mock the API response
            mock_client = MagicMock()
            mock_anthropic_class.return_value = mock_client

            # First response: agent calls write_tool
            mock_tool_use = MagicMock()
            mock_tool_use.type = "tool_use"
            mock_tool_use.name = "write_tool"
            mock_tool_use.id = "tool_1"
            mock_tool_use.input = {
                "file_path": "SKILL.md",
                "content": "---\nname: test\ndescription: Test\n---\n\n# Test\n\n## Quick Reference\n\n```python\nprint('hello')\n```"
            }

            mock_response = MagicMock()
            mock_response.stop_reason = "end_turn"
            mock_response.content = [mock_tool_use]

            # Second response: agent is done
            mock_done_response = MagicMock()
            mock_done_response.stop_reason = "end_turn"
            mock_done_response.content = []

            mock_client.messages.create.side_effect = [mock_response, mock_done_response]

            # Run enhancement
            result = self.adaptor.enhance(skill_dir, "sk-ant-test-key")

            self.assertTrue(result)
            skill_md = skill_dir / "SKILL.md"
            self.assertTrue(skill_md.exists())


if __name__ == '__main__':
    unittest.main()
