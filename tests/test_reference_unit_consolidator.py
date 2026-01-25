#!/usr/bin/env python3
"""
Test suite for Phase 5: Reference Unit Consolidation

Tests markdown generation, TOC creation, index file generation,
and warning headers for lineage failures.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skill_seekers.cli.reference_unit import (
    ConsolidationStats,
    Example,
    ReferenceUnit,
    SynthesizedUnit,
)
from skill_seekers.cli.reference_unit_consolidator import (
    consolidate_all_categories,
    consolidate_category_to_markdown,
    generate_hierarchical_index,
)


def create_test_synthesized_unit(
    concept="test_concept",
    category="test_category",
    title="Test Concept",
    lineage_valid=True,
    examples=None,
):
    """Helper to create SynthesizedUnit."""
    if examples is None:
        examples = [
            Example(
                subsection_title="Basic Usage",
                explanation="How to use this feature.",
                code="const x = 1;",
                language="javascript",
            )
        ]

    return SynthesizedUnit(
        concept=concept,
        category=category,
        title=title,
        introduction="An introduction paragraph.",
        examples=examples,
        source_units=[],
        lineage_valid=lineage_valid,
    )


class TestConsolidateCategoryToMarkdown(unittest.TestCase):
    """Test markdown generation for a single category."""

    def setUp(self):
        """Create temp directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = Path(self.temp_dir)

    def tearDown(self):
        """Clean up temp directory."""
        import shutil

        shutil.rmtree(self.temp_dir)

    def test_generates_markdown_file(self):
        """Test markdown file is generated."""
        concepts = {
            "text_color": create_test_synthesized_unit(
                concept="text_color", title="Text Color"
            )
        }

        output_path = self.output_dir / "typography.md"
        stats = consolidate_category_to_markdown("typography", concepts, output_path)

        self.assertTrue(output_path.exists())
        self.assertEqual(stats.files_generated, 1)

    def test_contains_category_header(self):
        """Test markdown contains category header."""
        concepts = {"color": create_test_synthesized_unit(title="Color")}
        output_path = self.output_dir / "typography.md"

        consolidate_category_to_markdown("typography", concepts, output_path)

        content = output_path.read_text()
        self.assertIn("# Typography", content)

    def test_contains_toc(self):
        """Test markdown contains table of contents."""
        concepts = {
            "color": create_test_synthesized_unit(title="Color"),
            "size": create_test_synthesized_unit(title="Size"),
        }
        output_path = self.output_dir / "typography.md"

        consolidate_category_to_markdown("typography", concepts, output_path)

        content = output_path.read_text()
        self.assertIn("## Table of Contents", content)
        self.assertIn("[Color]", content)
        self.assertIn("[Size]", content)

    def test_contains_concept_sections(self):
        """Test markdown contains concept sections."""
        concepts = {
            "color": create_test_synthesized_unit(
                title="Text Color",
                examples=[
                    Example(
                        subsection_title="Basic",
                        explanation="Basic colors",
                        code="color: red;",
                        language="css",
                    )
                ],
            )
        }
        output_path = self.output_dir / "typography.md"

        consolidate_category_to_markdown("typography", concepts, output_path)

        content = output_path.read_text()
        self.assertIn("## Text Color", content)
        self.assertIn("### Basic", content)
        self.assertIn("```css", content)
        self.assertIn("color: red;", content)

    def test_contains_introduction(self):
        """Test markdown contains concept introduction."""
        synth = create_test_synthesized_unit()
        synth.introduction = "This is a detailed introduction."
        concepts = {"test": synth}
        output_path = self.output_dir / "test.md"

        consolidate_category_to_markdown("test", concepts, output_path)

        content = output_path.read_text()
        self.assertIn("This is a detailed introduction.", content)

    def test_returns_stats(self):
        """Test returns correct statistics."""
        concepts = {
            "color": create_test_synthesized_unit(
                examples=[
                    Example("Sub1", "Exp1", "code1", "js"),
                    Example("Sub2", "Exp2", "code2", "js"),
                ]
            ),
            "size": create_test_synthesized_unit(
                examples=[
                    Example("Sub1", "Exp1", "code1", "js"),
                ]
            ),
        }
        output_path = self.output_dir / "test.md"

        stats = consolidate_category_to_markdown("test", concepts, output_path)

        self.assertEqual(stats.concepts_count, 2)
        self.assertEqual(stats.examples_count, 3)
        self.assertEqual(stats.code_blocks_count, 3)

    def test_lineage_failure_warning_header(self):
        """Test warning header is added for lineage failures."""
        concepts = {
            "bad_concept": create_test_synthesized_unit(
                title="Bad Concept",
                lineage_valid=False,  # Failed lineage
            )
        }
        output_path = self.output_dir / "test.md"

        stats = consolidate_category_to_markdown("test", concepts, output_path)

        content = output_path.read_text()
        self.assertIn("WARNING", content)
        self.assertIn("Bad Concept", content)
        self.assertEqual(len(stats.lineage_failures), 1)

    def test_no_warning_when_all_valid(self):
        """Test no warning when all lineage is valid."""
        concepts = {"good": create_test_synthesized_unit(lineage_valid=True)}
        output_path = self.output_dir / "test.md"

        consolidate_category_to_markdown("test", concepts, output_path)

        content = output_path.read_text()
        self.assertNotIn("WARNING", content)


class TestGenerateIndexFile(unittest.TestCase):
    """Test index.md generation."""

    def setUp(self):
        """Create temp directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = Path(self.temp_dir)

    def tearDown(self):
        """Clean up temp directory."""
        import shutil

        shutil.rmtree(self.temp_dir)

    def test_generates_index_file(self):
        """Test index.md is generated."""
        all_categories = {
            "typography": {"color": create_test_synthesized_unit(title="Color")}
        }
        category_file_mapping = {"typography": ["typography"]}

        generate_hierarchical_index(all_categories, category_file_mapping, self.output_dir)

        index_path = self.output_dir / "index.md"
        self.assertTrue(index_path.exists())

    def test_contains_category_sections(self):
        """Test index contains category sections."""
        all_categories = {
            "typography": {"color": create_test_synthesized_unit(title="Color")},
            "layout": {"padding": create_test_synthesized_unit(title="Padding")},
        }
        category_file_mapping = {
            "typography": ["typography"],
            "layout": ["layout"]
        }

        generate_hierarchical_index(all_categories, category_file_mapping, self.output_dir)

        content = (self.output_dir / "index.md").read_text()
        self.assertIn("### Typography", content)
        self.assertIn("### Layout", content)

    def test_contains_concept_links(self):
        """Test index contains links to concepts."""
        all_categories = {
            "typography": {"color": create_test_synthesized_unit(title="Text Color")}
        }
        category_file_mapping = {"typography": ["typography"]}

        generate_hierarchical_index(all_categories, category_file_mapping, self.output_dir)

        content = (self.output_dir / "index.md").read_text()
        self.assertIn("[Text Color]", content)
        self.assertIn("typography.md#", content)


class TestConsolidateAllCategories(unittest.TestCase):
    """Test consolidating all categories."""

    def setUp(self):
        """Create temp directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = Path(self.temp_dir) / "references"

    def tearDown(self):
        """Clean up temp directory."""
        import shutil

        shutil.rmtree(self.temp_dir)

    def test_creates_output_directory(self):
        """Test output directory is created."""
        synthesized = {"typography": {"color": create_test_synthesized_unit()}}

        consolidate_all_categories(synthesized, self.output_dir)

        self.assertTrue(self.output_dir.exists())

    def test_generates_category_files(self):
        """Test generates markdown file per category."""
        synthesized = {
            "typography": {"color": create_test_synthesized_unit()},
            "layout": {"padding": create_test_synthesized_unit()},
        }

        consolidate_all_categories(synthesized, self.output_dir)

        self.assertTrue((self.output_dir / "typography.md").exists())
        self.assertTrue((self.output_dir / "layout.md").exists())

    def test_generates_index(self):
        """Test generates index.md."""
        synthesized = {"typography": {"color": create_test_synthesized_unit()}}

        consolidate_all_categories(synthesized, self.output_dir)

        self.assertTrue((self.output_dir / "index.md").exists())

    def test_returns_aggregated_stats(self):
        """Test returns aggregated statistics."""
        synthesized = {
            "cat1": {
                "con1": create_test_synthesized_unit(
                    examples=[Example("S1", "E1", "c1", "js")]
                )
            },
            "cat2": {
                "con2": create_test_synthesized_unit(
                    examples=[Example("S1", "E1", "c1", "js")]
                ),
                "con3": create_test_synthesized_unit(
                    examples=[Example("S1", "E1", "c1", "js")]
                ),
            },
        }

        stats = consolidate_all_categories(synthesized, self.output_dir)

        self.assertEqual(stats.files_generated, 3)  # 2 category files + index
        self.assertEqual(stats.concepts_count, 3)


class TestConsolidationStats(unittest.TestCase):
    """Test ConsolidationStats dataclass."""

    def test_default_values(self):
        """Test default values."""
        stats = ConsolidationStats()
        self.assertEqual(stats.files_generated, 0)
        self.assertEqual(stats.concepts_count, 0)
        self.assertEqual(stats.examples_count, 0)
        self.assertEqual(stats.code_blocks_count, 0)
        self.assertEqual(stats.lineage_failures, [])

    def test_str_representation(self):
        """Test string representation."""
        stats = ConsolidationStats()
        stats.files_generated = 5
        stats.concepts_count = 20
        stats.code_blocks_count = 100

        result = str(stats)
        self.assertIn("5", result)
        self.assertIn("20", result)
        self.assertIn("100", result)


if __name__ == "__main__":
    unittest.main()
