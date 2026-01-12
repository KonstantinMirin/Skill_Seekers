#!/usr/bin/env python3
"""
Test suite for Phase 2: Reference Unit Validation

Tests whitespace normalization, code accuracy validation, prose accuracy validation,
page completeness validation, and the self-correction loop.
"""

import asyncio
import os
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skill_seekers.cli.reference_unit import ReferenceUnit, ValidationStats
from skill_seekers.cli.reference_unit_validator import (
    classify_orphaned_block,
    find_orphaned_blocks,
    normalize_whitespace,
    validate_code_accuracy,
    validate_prose_accuracy,
    validate_reference_unit,
)


class TestNormalizeWhitespace(unittest.TestCase):
    """Test whitespace normalization (safe operations only)."""

    def test_crlf_to_lf(self):
        """Test conversion of \\r\\n to \\n."""
        text = "line1\r\nline2\r\nline3"
        result = normalize_whitespace(text)
        self.assertEqual(result, "line1\nline2\nline3")

    def test_trailing_whitespace_removed(self):
        """Test trailing whitespace is stripped per line."""
        text = "line1   \nline2  \nline3 "
        result = normalize_whitespace(text)
        self.assertEqual(result, "line1\nline2\nline3")

    def test_blank_lines_collapsed(self):
        """Test 3+ consecutive blank lines collapsed to 2."""
        text = "line1\n\n\n\nline2"
        result = normalize_whitespace(text)
        # Implementation keeps up to 2 blank lines (3 newlines)
        self.assertEqual(result, "line1\n\n\nline2")

    def test_two_blank_lines_preserved(self):
        """Test 2 blank lines are preserved."""
        text = "line1\n\nline2"
        result = normalize_whitespace(text)
        self.assertEqual(result, "line1\n\nline2")

    def test_leading_whitespace_preserved(self):
        """Test leading whitespace (indentation) is preserved."""
        text = "    indented line\n        more indent"
        result = normalize_whitespace(text)
        self.assertEqual(result, "    indented line\n        more indent")

    def test_tabs_preserved(self):
        """Test tabs are preserved (critical for Python/Makefile)."""
        text = "\tindented\n\t\tdouble"
        result = normalize_whitespace(text)
        self.assertEqual(result, "\tindented\n\t\tdouble")

    def test_multiple_spaces_preserved(self):
        """Test multiple internal spaces are preserved."""
        text = "word1    word2"
        result = normalize_whitespace(text)
        self.assertEqual(result, "word1    word2")


class TestValidateCodeAccuracy(unittest.TestCase):
    """Test 100% exact substring match for code validation."""

    def test_exact_match(self):
        """Test exact code match passes."""
        unit_code = "const x = 1;"
        source_content = "Here is the code:\nconst x = 1;\nThat's it."
        source_code_blocks = ["const x = 1;"]

        is_valid, error = validate_code_accuracy(
            unit_code, source_content, source_code_blocks
        )
        self.assertTrue(is_valid)
        self.assertIsNone(error)

    def test_substring_match(self):
        """Test code as substring of larger block passes."""
        unit_code = "x = 1"
        source_content = "code here"
        source_code_blocks = ["const x = 1; const y = 2;"]

        is_valid, error = validate_code_accuracy(
            unit_code, source_content, source_code_blocks
        )
        self.assertTrue(is_valid)
        self.assertIsNone(error)

    def test_no_match_fails(self):
        """Test missing code fails validation."""
        unit_code = "const z = 3;"
        source_content = "no code here"
        source_code_blocks = ["const x = 1;"]

        is_valid, error = validate_code_accuracy(
            unit_code, source_content, source_code_blocks
        )
        self.assertFalse(is_valid)
        self.assertIn("not found", error.lower())

    def test_match_in_content_not_code_blocks(self):
        """Test code found in content (inline code) passes."""
        unit_code = "npm install"
        source_content = "Run npm install to set up."
        source_code_blocks = []

        is_valid, error = validate_code_accuracy(
            unit_code, source_content, source_code_blocks
        )
        self.assertTrue(is_valid)
        self.assertIsNone(error)

    def test_whitespace_normalization_applied(self):
        """Test whitespace is normalized before comparison."""
        unit_code = "const x = 1;\nconst y = 2;"
        source_content = ""
        source_code_blocks = ["const x = 1;\r\nconst y = 2;"]

        is_valid, error = validate_code_accuracy(
            unit_code, source_content, source_code_blocks
        )
        self.assertTrue(is_valid)
        self.assertIsNone(error)

    def test_empty_code_blocks_handled(self):
        """Test empty code blocks list doesn't crash."""
        unit_code = "some code"
        source_content = "no code here"
        source_code_blocks = []

        is_valid, error = validate_code_accuracy(
            unit_code, source_content, source_code_blocks
        )
        self.assertFalse(is_valid)


class TestValidateProseAccuracy(unittest.TestCase):
    """Test 95%+ similarity for prose validation."""

    def test_exact_match(self):
        """Test exact prose match passes with 100% similarity."""
        explanation = "This function returns true."
        source_content = "This function returns true. More content here."

        is_valid, similarity, error = validate_prose_accuracy(
            explanation, source_content
        )
        self.assertTrue(is_valid)
        self.assertGreaterEqual(similarity, 0.95)
        self.assertIsNone(error)

    def test_minor_paraphrasing_warning(self):
        """Test 80-95% similarity passes with warning."""
        # Use very similar text to ensure 80%+ match
        explanation = "This function returns true value."
        source_content = "This function returns true values."

        is_valid, similarity, message = validate_prose_accuracy(
            explanation, source_content
        )
        self.assertTrue(is_valid)
        self.assertGreaterEqual(similarity, 0.80)

    def test_hallucinated_content_fails(self):
        """Test completely different content fails."""
        explanation = "The moon is made of cheese."
        source_content = "This is a technical document about JavaScript."

        is_valid, similarity, error = validate_prose_accuracy(
            explanation, source_content
        )
        self.assertFalse(is_valid)
        self.assertLess(similarity, 0.80)
        self.assertIn("hallucinated", error.lower())

    def test_empty_explanation_handled(self):
        """Test empty explanation doesn't crash."""
        explanation = ""
        source_content = "Some content here."

        is_valid, similarity, error = validate_prose_accuracy(
            explanation, source_content
        )
        # Empty should fail or have low similarity
        self.assertLessEqual(similarity, 0.5)


class TestValidateReferenceUnit(unittest.TestCase):
    """Test combined code + prose validation."""

    def test_valid_unit_passes(self):
        """Test unit with valid code and prose passes."""
        unit = ReferenceUnit(
            code="const x = 1;",
            explanation="Declares a constant.",
            category="basics",
            concept="constants",
            source_url="https://example.com/page",
            source_line_start=10,
            source_line_end=12,
        )

        source_page = {
            "url": "https://example.com/page",
            "content": "Declares a constant. const x = 1;",
            "code_samples": [{"code": "const x = 1;"}],
        }

        is_valid, error = validate_reference_unit(unit, source_page)
        self.assertTrue(is_valid)
        self.assertIsNone(error)

    def test_invalid_code_fails(self):
        """Test unit with invalid code fails."""
        unit = ReferenceUnit(
            code="const z = 999;",
            explanation="Declares a constant.",
            category="basics",
            concept="constants",
            source_url="https://example.com/page",
            source_line_start=10,
            source_line_end=12,
        )

        source_page = {
            "url": "https://example.com/page",
            "content": "Declares a constant.",
            "code_samples": [{"code": "const x = 1;"}],
        }

        is_valid, error = validate_reference_unit(unit, source_page)
        self.assertFalse(is_valid)
        self.assertIn("Code validation failed", error)

    def test_invalid_prose_fails(self):
        """Test unit with invalid prose fails."""
        unit = ReferenceUnit(
            code="const x = 1;",
            explanation="The moon is made of cheese.",
            category="basics",
            concept="constants",
            source_url="https://example.com/page",
            source_line_start=10,
            source_line_end=12,
        )

        source_page = {
            "url": "https://example.com/page",
            "content": "Declares a constant.",
            "code_samples": [{"code": "const x = 1;"}],
        }

        is_valid, error = validate_reference_unit(unit, source_page)
        self.assertFalse(is_valid)
        self.assertIn("Prose validation failed", error)


class TestFindOrphanedBlocks(unittest.TestCase):
    """Test orphaned code block detection."""

    def test_no_orphans_when_all_extracted(self):
        """Test no orphans when all code blocks extracted."""
        units = [
            ReferenceUnit(
                code="const x = 1;",
                explanation="First constant",
                category="basics",
                concept="constants",
                source_url="https://example.com/page",
                source_line_start=10,
                source_line_end=12,
            ),
            ReferenceUnit(
                code="const y = 2;",
                explanation="Second constant",
                category="basics",
                concept="constants",
                source_url="https://example.com/page",
                source_line_start=15,
                source_line_end=17,
            ),
        ]

        source_page = {
            "url": "https://example.com/page",
            "content": "Two constants.",
            "code_samples": [{"code": "const x = 1;"}, {"code": "const y = 2;"}],
        }

        orphaned = find_orphaned_blocks(units, source_page)
        self.assertEqual(len(orphaned), 0)

    def test_detects_orphaned_blocks(self):
        """Test detects missing code blocks."""
        units = [
            ReferenceUnit(
                code="const x = 1;",
                explanation="First constant",
                category="basics",
                concept="constants",
                source_url="https://example.com/page",
                source_line_start=10,
                source_line_end=12,
            )
        ]

        source_page = {
            "url": "https://example.com/page",
            "content": "Two constants.",
            "code_samples": [
                {"code": "const x = 1;"},
                {"code": "function doSomething() { return true; }"},  # Orphaned
            ],
        }

        orphaned = find_orphaned_blocks(units, source_page)
        self.assertEqual(len(orphaned), 1)
        self.assertIn("function doSomething", orphaned[0])

    def test_trivial_code_ignored(self):
        """Test trivial code blocks (<10 chars) are ignored."""
        units = [
            ReferenceUnit(
                code="const x = 1;",
                explanation="Constant",
                category="basics",
                concept="constants",
                source_url="https://example.com/page",
                source_line_start=10,
                source_line_end=12,
            )
        ]

        source_page = {
            "url": "https://example.com/page",
            "content": "Content",
            "code_samples": [
                {"code": "const x = 1;"},
                {"code": "..."},  # Trivial placeholder
            ],
        }

        orphaned = find_orphaned_blocks(units, source_page)
        self.assertEqual(len(orphaned), 0)

    def test_variant_code_not_orphaned(self):
        """Test code variants (subset/superset) are not counted as orphaned."""
        units = [
            ReferenceUnit(
                code="const x = 1;",
                explanation="Constant",
                category="basics",
                concept="constants",
                source_url="https://example.com/page",
                source_line_start=10,
                source_line_end=12,
            )
        ]

        source_page = {
            "url": "https://example.com/page",
            "content": "Content",
            "code_samples": [
                {"code": "const x = 1;"},
                {"code": "const x = 1; // with comment"},  # Superset variant
            ],
        }

        orphaned = find_orphaned_blocks(units, source_page)
        self.assertEqual(len(orphaned), 0)


class TestClassifyOrphanedBlock(unittest.TestCase):
    """Test deterministic orphan classification."""

    def test_meaningful_with_explanation(self):
        """Test code with nearby explanation is classified as meaningful."""
        code_block = "const x = 1;"
        source_content = """
        This is how you declare a constant in JavaScript.
        It creates an immutable binding that cannot be reassigned.

        const x = 1;

        After declaration, x will always be 1.
        """

        classification, context = classify_orphaned_block(code_block, source_content)
        self.assertEqual(classification, "meaningful")
        self.assertIsNotNone(context)
        self.assertIn("declare a constant", context)

    def test_standalone_without_explanation(self):
        """Test code without nearby explanation is classified as standalone."""
        code_block = "const x = 1;"
        source_content = """
        const x = 1;
        """

        classification, context = classify_orphaned_block(code_block, source_content)
        self.assertEqual(classification, "standalone")
        self.assertIsNone(context)

    def test_code_not_found_is_standalone(self):
        """Test code not found in source is classified as standalone."""
        code_block = "const z = 999;"
        source_content = "const x = 1;"

        classification, context = classify_orphaned_block(code_block, source_content)
        self.assertEqual(classification, "standalone")
        self.assertIsNone(context)

    def test_html_stripped_from_context(self):
        """Test HTML tags don't count toward explanation text."""
        code_block = "const x = 1;"
        source_content = """
        <div><span>const x = 1;</span></div>
        """

        classification, context = classify_orphaned_block(code_block, source_content)
        # Only HTML markup, no real explanation
        self.assertEqual(classification, "standalone")


class TestValidationStats(unittest.TestCase):
    """Test ValidationStats dataclass."""

    def test_validation_rate_calculation(self):
        """Test validation rate property."""
        stats = ValidationStats()
        stats.units_total = 100
        stats.units_validated = 95

        self.assertEqual(stats.validation_rate, 95.0)

    def test_completeness_rate_calculation(self):
        """Test completeness rate property."""
        stats = ValidationStats()
        stats.pages_total = 10
        stats.pages_complete = 8

        self.assertEqual(stats.completeness_rate, 80.0)

    def test_zero_total_handling(self):
        """Test zero division is handled."""
        stats = ValidationStats()

        self.assertEqual(stats.validation_rate, 0.0)
        self.assertEqual(stats.completeness_rate, 0.0)

    def test_str_representation(self):
        """Test string representation includes all fields."""
        stats = ValidationStats()
        stats.units_total = 100
        stats.units_validated = 95
        stats.units_recovered = 5
        stats.hallucinations = 3
        stats.pages_total = 10
        stats.pages_complete = 8

        result = str(stats)
        self.assertIn("100", result)
        self.assertIn("95", result)
        self.assertIn("8/10", result)
        self.assertIn("Recovered", result)
        self.assertIn("Hallucinations", result)

    def test_new_fields_exist(self):
        """Test new fields units_recovered and hallucinations exist."""
        stats = ValidationStats()
        stats.units_recovered = 10
        stats.hallucinations = 5

        self.assertEqual(stats.units_recovered, 10)
        self.assertEqual(stats.hallucinations, 5)


if __name__ == "__main__":
    unittest.main()
