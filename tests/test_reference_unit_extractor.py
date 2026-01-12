#!/usr/bin/env python3
"""
Test suite for Phase 1: Reference Unit Extraction

Tests line numbering, code sample preparation, and extraction loading.
DSPy extraction is tested with mocks to avoid API calls.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skill_seekers.cli.reference_unit import ExtractionStats, ReferenceUnit
from skill_seekers.cli.reference_unit_extractor import (
    _add_line_numbers,
    _prepare_code_samples,
    load_extracted_units,
)


class TestAddLineNumbers(unittest.TestCase):
    """Test line number addition to content."""

    def test_single_line(self):
        """Test single line gets line number."""
        content = "Hello world"
        result = _add_line_numbers(content)
        self.assertEqual(result, "   1: Hello world")

    def test_multiple_lines(self):
        """Test multiple lines get sequential numbers."""
        content = "Line 1\nLine 2\nLine 3"
        result = _add_line_numbers(content)
        lines = result.split("\n")
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].endswith("Line 1"))
        self.assertTrue(lines[1].endswith("Line 2"))
        self.assertTrue(lines[2].endswith("Line 3"))
        self.assertIn("1:", lines[0])
        self.assertIn("2:", lines[1])
        self.assertIn("3:", lines[2])

    def test_empty_content(self):
        """Test empty content produces single numbered line."""
        content = ""
        result = _add_line_numbers(content)
        self.assertEqual(result, "   1: ")

    def test_line_number_padding(self):
        """Test line numbers are right-padded to 4 chars."""
        content = "A\n" * 10  # 10 lines
        result = _add_line_numbers(content)
        lines = result.split("\n")
        # Check padding consistency
        self.assertTrue(lines[0].startswith("   1:"))
        self.assertTrue(lines[9].startswith("  10:"))


class TestPrepareCodeSamples(unittest.TestCase):
    """Test code sample preparation with metadata."""

    def test_single_code_sample(self):
        """Test single code sample is prepared correctly."""
        page = {
            "content": "Before\nconst x = 1;\nAfter",
            "code_samples": [{"code": "const x = 1;", "language": "javascript"}],
        }

        result = _prepare_code_samples(page)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["code"], "const x = 1;")
        self.assertEqual(result[0]["language"], "javascript")
        self.assertIn("line_start", result[0])
        self.assertIn("line_end", result[0])

    def test_multiple_code_samples(self):
        """Test multiple code samples are prepared."""
        page = {
            "content": "Code 1: const a = 1;\nCode 2: const b = 2;",
            "code_samples": [
                {"code": "const a = 1;", "language": "javascript"},
                {"code": "const b = 2;", "language": "javascript"},
            ],
        }

        result = _prepare_code_samples(page)
        self.assertEqual(len(result), 2)

    def test_empty_code_samples(self):
        """Test empty code samples list."""
        page = {"content": "No code here", "code_samples": []}

        result = _prepare_code_samples(page)
        self.assertEqual(len(result), 0)

    def test_missing_language(self):
        """Test missing language defaults to 'text'."""
        page = {"content": "Some code", "code_samples": [{"code": "echo hello"}]}

        result = _prepare_code_samples(page)
        self.assertEqual(result[0]["language"], "text")

    def test_code_not_in_content(self):
        """Test handling when code is not found in content."""
        page = {
            "content": "Different content here",
            "code_samples": [{"code": "not in content", "language": "text"}],
        }

        result = _prepare_code_samples(page)
        # Should not crash, returns 0 for line numbers
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["line_start"], 1)  # Falls back to 1


class TestLoadExtractedUnits(unittest.TestCase):
    """Test loading extracted units from directory."""

    def setUp(self):
        """Create temp directory for test files."""
        self.temp_dir = tempfile.mkdtemp()
        self.units_dir = Path(self.temp_dir) / "reference_units"
        self.units_dir.mkdir(parents=True)

    def tearDown(self):
        """Clean up temp directory."""
        import shutil

        shutil.rmtree(self.temp_dir)

    def test_load_single_file(self):
        """Test loading units from single file."""
        units_data = [
            {
                "code": "const x = 1;",
                "explanation": "A constant",
                "category": "basics",
                "concept": "constants",
                "source_url": "https://example.com/page",
                "source_line_start": 10,
                "source_line_end": 12,
                "validated": False,
                "validation_error": None,
                "retry_count": 0,
                "canonical_category": None,
                "canonical_concept": None,
            }
        ]

        with open(self.units_dir / "page_abc123.json", "w") as f:
            json.dump(units_data, f)

        result = load_extracted_units(self.units_dir)
        self.assertEqual(len(result), 1)
        self.assertIsInstance(result[0], ReferenceUnit)
        self.assertEqual(result[0].code, "const x = 1;")

    def test_load_multiple_files(self):
        """Test loading units from multiple files."""
        for i in range(3):
            units_data = [
                {
                    "code": f"const x{i} = {i};",
                    "explanation": f"Constant {i}",
                    "category": "basics",
                    "concept": "constants",
                    "source_url": f"https://example.com/page{i}",
                    "source_line_start": 10,
                    "source_line_end": 12,
                    "validated": False,
                    "validation_error": None,
                    "retry_count": 0,
                    "canonical_category": None,
                    "canonical_concept": None,
                }
            ]
            with open(self.units_dir / f"page_{i:06d}.json", "w") as f:
                json.dump(units_data, f)

        result = load_extracted_units(self.units_dir)
        self.assertEqual(len(result), 3)

    def test_load_empty_directory(self):
        """Test loading from directory with no page files."""
        result = load_extracted_units(self.units_dir)
        self.assertEqual(len(result), 0)

    def test_load_nonexistent_directory(self):
        """Test loading from nonexistent directory."""
        fake_dir = Path(self.temp_dir) / "nonexistent"
        result = load_extracted_units(fake_dir)
        self.assertEqual(len(result), 0)

    def test_skip_stats_file(self):
        """Test that _extraction_stats.json is skipped."""
        # Create a stats file (should be ignored)
        with open(self.units_dir / "_extraction_stats.json", "w") as f:
            json.dump({"pages_processed": 10}, f)

        # Create an actual units file
        units_data = [
            {
                "code": "x = 1",
                "explanation": "A variable",
                "category": "basics",
                "concept": "vars",
                "source_url": "https://example.com",
                "source_line_start": 1,
                "source_line_end": 1,
                "validated": False,
                "validation_error": None,
                "retry_count": 0,
                "canonical_category": None,
                "canonical_concept": None,
            }
        ]
        with open(self.units_dir / "page_xyz.json", "w") as f:
            json.dump(units_data, f)

        result = load_extracted_units(self.units_dir)
        self.assertEqual(len(result), 1)

    def test_handle_malformed_json(self):
        """Test graceful handling of malformed JSON files."""
        with open(self.units_dir / "page_bad.json", "w") as f:
            f.write("not valid json {{{")

        # Should not crash, returns empty or skips bad file
        result = load_extracted_units(self.units_dir)
        self.assertEqual(len(result), 0)


class TestExtractionStats(unittest.TestCase):
    """Test ExtractionStats dataclass."""

    def test_default_values(self):
        """Test default values are zero."""
        stats = ExtractionStats()
        self.assertEqual(stats.pages_processed, 0)
        self.assertEqual(stats.units_extracted, 0)
        self.assertEqual(stats.errors, 0)

    def test_str_representation(self):
        """Test string representation."""
        stats = ExtractionStats()
        stats.pages_processed = 100
        stats.units_extracted = 500
        stats.errors = 5

        result = str(stats)
        self.assertIn("100", result)
        self.assertIn("500", result)
        self.assertIn("5", result)


class TestDspySetup(unittest.TestCase):
    """Test DSPy setup configuration."""

    @patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}, clear=True)
    def test_missing_api_key_raises(self):
        """Test missing API key raises ValueError."""
        # Remove the key entirely
        if "ANTHROPIC_API_KEY" in os.environ:
            del os.environ["ANTHROPIC_API_KEY"]

        from skill_seekers.cli.reference_unit_extractor import _setup_dspy

        with self.assertRaises(ValueError) as ctx:
            _setup_dspy()

        self.assertIn("ANTHROPIC_API_KEY", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
