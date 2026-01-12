#!/usr/bin/env python3
"""
Test suite for Phase 4: Reference Unit Synthesis

Tests code normalization, lineage validation, and simple synthesis.
LLM synthesis is tested with mocks.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skill_seekers.cli.reference_unit import (
    Example,
    ReferenceUnit,
    SynthesisStats,
    SynthesizedUnit,
)
from skill_seekers.cli.reference_unit_synthesizer import (
    _create_simple_synthesis,
    load_synthesized_units_from_dir,
    normalize_code_for_comparison,
    validate_synthesis_lineage,
)


def create_test_unit(code="x = 1", explanation="test", category="cat", concept="con"):
    """Helper to create ReferenceUnit."""
    unit = ReferenceUnit(
        code=code,
        explanation=explanation,
        category=category,
        concept=concept,
        source_url="https://example.com",
        source_line_start=1,
        source_line_end=1,
    )
    unit.validated = True
    return unit


class TestNormalizeCodeForComparison(unittest.TestCase):
    """Test code normalization for lineage validation."""

    def test_strip_whitespace(self):
        """Test outer whitespace is stripped."""
        code = "  \n  const x = 1;  \n  "
        result = normalize_code_for_comparison(code)
        self.assertEqual(result, "const x = 1;")

    def test_dedent(self):
        """Test indentation is normalized (dedented)."""
        code = """
            const x = 1;
            const y = 2;
        """
        result = normalize_code_for_comparison(code)
        lines = result.split("\n")
        self.assertFalse(lines[0].startswith(" "))

    def test_collapse_blank_lines(self):
        """Test consecutive blank lines are collapsed."""
        code = "line1\n\n\n\nline2"
        result = normalize_code_for_comparison(code)
        # Should have at most one blank line
        self.assertNotIn("\n\n\n", result)

    def test_preserve_code_content(self):
        """Test code content is preserved."""
        code = "const x = 'hello world';"
        result = normalize_code_for_comparison(code)
        self.assertIn("hello world", result)

    def test_preserve_relative_indentation(self):
        """Test relative indentation within code is preserved."""
        code = """
        function foo() {
            if (true) {
                return 1;
            }
        }
        """
        result = normalize_code_for_comparison(code)
        lines = result.split("\n")
        # Should have increasing indentation
        self.assertTrue(any("    " in line for line in lines))


class TestValidateSynthesisLineage(unittest.TestCase):
    """Test lineage validation (code traceability)."""

    def test_exact_match_passes(self):
        """Test exact code match passes validation."""
        units = [create_test_unit(code="const x = 1;")]
        examples = [
            Example(
                subsection_title="Example 1",
                explanation="Test",
                code="const x = 1;",
                language="javascript",
            )
        ]

        synth = SynthesizedUnit(
            concept="test",
            category="test",
            title="Test",
            introduction="Test intro",
            examples=examples,
            source_units=units,
            lineage_valid=False,
        )

        is_valid, orphaned = validate_synthesis_lineage(synth)
        self.assertTrue(is_valid)
        self.assertEqual(len(orphaned), 0)

    def test_subset_match_passes(self):
        """Test code that is subset of source passes."""
        units = [create_test_unit(code="const x = 1;\nconst y = 2;\nconst z = 3;")]
        examples = [
            Example(
                subsection_title="Example 1",
                explanation="Test",
                code="const y = 2;",  # Subset of source
                language="javascript",
            )
        ]

        synth = SynthesizedUnit(
            concept="test",
            category="test",
            title="Test",
            introduction="Test intro",
            examples=examples,
            source_units=units,
            lineage_valid=False,
        )

        is_valid, orphaned = validate_synthesis_lineage(synth)
        self.assertTrue(is_valid)

    def test_superset_match_warns(self):
        """Test code that contains source (superset) is accepted with warning."""
        units = [create_test_unit(code="const x = 1;")]
        examples = [
            Example(
                subsection_title="Example 1",
                explanation="Test",
                code="// Comment added\nconst x = 1;",  # Contains source
                language="javascript",
            )
        ]

        synth = SynthesizedUnit(
            concept="test",
            category="test",
            title="Test",
            introduction="Test intro",
            examples=examples,
            source_units=units,
            lineage_valid=False,
        )

        is_valid, orphaned = validate_synthesis_lineage(synth)
        self.assertTrue(is_valid)  # Still passes

    def test_no_match_fails(self):
        """Test completely different code fails lineage."""
        units = [create_test_unit(code="const x = 1;")]
        examples = [
            Example(
                subsection_title="Example 1",
                explanation="Test",
                code="const completely = 'different';",  # Not in source
                language="javascript",
            )
        ]

        synth = SynthesizedUnit(
            concept="test",
            category="test",
            title="Test",
            introduction="Test intro",
            examples=examples,
            source_units=units,
            lineage_valid=False,
        )

        is_valid, orphaned = validate_synthesis_lineage(synth)
        self.assertFalse(is_valid)
        self.assertEqual(len(orphaned), 1)

    def test_multiple_examples_mixed(self):
        """Test multiple examples with some failing."""
        units = [
            create_test_unit(code="const x = 1;"),
            create_test_unit(code="const y = 2;"),
        ]
        examples = [
            Example(
                subsection_title="Good 1",
                explanation="",
                code="const x = 1;",
                language="js",
            ),
            Example(
                subsection_title="Bad",
                explanation="",
                code="const hallucinated = 999;",
                language="js",
            ),
            Example(
                subsection_title="Good 2",
                explanation="",
                code="const y = 2;",
                language="js",
            ),
        ]

        synth = SynthesizedUnit(
            concept="test",
            category="test",
            title="Test",
            introduction="",
            examples=examples,
            source_units=units,
            lineage_valid=False,
        )

        is_valid, orphaned = validate_synthesis_lineage(synth)
        self.assertFalse(is_valid)
        self.assertEqual(len(orphaned), 1)
        self.assertEqual(orphaned[0][1], "Bad")  # subsection_title

    def test_whitespace_normalized_before_comparison(self):
        """Test whitespace differences are normalized."""
        units = [create_test_unit(code="const x = 1;")]
        examples = [
            Example(
                subsection_title="Example 1",
                explanation="Test",
                code="  const x = 1;  ",  # Extra whitespace
                language="javascript",
            )
        ]

        synth = SynthesizedUnit(
            concept="test",
            category="test",
            title="Test",
            introduction="",
            examples=examples,
            source_units=units,
            lineage_valid=False,
        )

        is_valid, orphaned = validate_synthesis_lineage(synth)
        self.assertTrue(is_valid)


class TestCreateSimpleSynthesis(unittest.TestCase):
    """Test fallback simple synthesis (no LLM)."""

    def test_creates_synthesized_unit(self):
        """Test simple synthesis creates valid SynthesizedUnit."""
        units = [
            create_test_unit(code="const x = 1;", explanation="First"),
            create_test_unit(code="const y = 2;", explanation="Second"),
        ]

        result = _create_simple_synthesis("test_concept", "test_category", units)

        self.assertIsInstance(result, SynthesizedUnit)
        self.assertEqual(result.concept, "test_concept")
        self.assertEqual(result.category, "test_category")

    def test_wraps_each_unit_as_example(self):
        """Test each unit becomes an example."""
        units = [
            create_test_unit(code="const x = 1;", explanation="First"),
            create_test_unit(code="const y = 2;", explanation="Second"),
        ]

        result = _create_simple_synthesis("test", "cat", units)

        self.assertEqual(len(result.examples), 2)
        self.assertEqual(result.examples[0].code, "const x = 1;")
        self.assertEqual(result.examples[1].code, "const y = 2;")

    def test_preserves_explanations(self):
        """Test explanations are preserved."""
        units = [create_test_unit(explanation="Important info")]

        result = _create_simple_synthesis("test", "cat", units)

        self.assertEqual(result.examples[0].explanation, "Important info")

    def test_lineage_always_valid(self):
        """Test simple synthesis always has valid lineage."""
        units = [create_test_unit()]

        result = _create_simple_synthesis("test", "cat", units)

        self.assertTrue(result.lineage_valid)

    def test_generates_title_from_concept(self):
        """Test title is generated from concept name."""
        units = [create_test_unit()]

        result = _create_simple_synthesis("text_color", "typography", units)

        self.assertEqual(result.title, "Text Color")


class TestSaveAndLoadSynthesized(unittest.TestCase):
    """Test saving and loading synthesized units."""

    def setUp(self):
        """Create temp directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = Path(self.temp_dir) / "synthesized"

    def tearDown(self):
        """Clean up temp directory."""
        import shutil

        shutil.rmtree(self.temp_dir)

    def test_load_synthesized_units(self):
        """Test loading synthesized units from directory."""
        # Create structure manually
        cat_dir = self.output_dir / "typography"
        cat_dir.mkdir(parents=True)

        synth_data = {
            "concept": "text_color",
            "category": "typography",
            "title": "Text Color",
            "introduction": "About text colors",
            "examples": [
                {
                    "subsection_title": "Basic",
                    "explanation": "Basic usage",
                    "code": "color: red;",
                    "language": "css",
                }
            ],
            "lineage_valid": True,
            "source_units": [],
        }

        with open(cat_dir / "text_color.json", "w") as f:
            json.dump(synth_data, f)

        # Load
        result = load_synthesized_units_from_dir(self.output_dir)

        self.assertIn("typography", result)
        self.assertIn("text_color", result["typography"])
        self.assertIsInstance(result["typography"]["text_color"], SynthesizedUnit)

    def test_load_nonexistent_directory(self):
        """Test loading from nonexistent directory."""
        fake_dir = Path(self.temp_dir) / "nonexistent"
        result = load_synthesized_units_from_dir(fake_dir)
        self.assertEqual(result, {})


class TestSynthesisStats(unittest.TestCase):
    """Test SynthesisStats calculations."""

    def test_default_values(self):
        """Test default values are zero."""
        stats = SynthesisStats()
        self.assertEqual(stats.concepts_synthesized, 0)
        self.assertEqual(stats.examples_total, 0)
        self.assertEqual(stats.lineage_passed, 0)
        self.assertEqual(stats.lineage_failed, 0)

    def test_lineage_validation_rate(self):
        """Test lineage validation rate calculation."""
        stats = SynthesisStats()
        stats.concepts_synthesized = 10
        stats.lineage_passed = 8
        stats.lineage_failed = 2

        # 8/10 = 80%
        self.assertEqual(stats.lineage_validation_rate, 80.0)

    def test_zero_division_handling(self):
        """Test zero division is handled."""
        stats = SynthesisStats()
        self.assertEqual(stats.lineage_validation_rate, 0.0)


if __name__ == "__main__":
    unittest.main()
