#!/usr/bin/env python3
"""
Test suite for Phase 3: Reference Unit Generalization

Tests unique term collection, mapping application, grouping by canonical names,
and fragmentation reduction metrics.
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

from skill_seekers.cli.reference_unit import GeneralizationStats, ReferenceUnit
from skill_seekers.cli.reference_unit_generalizer import (
    apply_canonical_mappings,
    collect_unique_terms,
    group_by_canonical,
    load_grouped_units_from_dir,
    save_generalization_artifacts,
    validate_mappings,
)


def create_test_unit(
    code="x",
    explanation="test",
    category="cat1",
    concept="con1",
    validated=True,
    canonical_category=None,
    canonical_concept=None,
):
    """Helper to create ReferenceUnit with minimal boilerplate."""
    unit = ReferenceUnit(
        code=code,
        explanation=explanation,
        category=category,
        concept=concept,
        source_url="https://example.com",
        source_line_start=1,
        source_line_end=1,
    )
    unit.validated = validated
    unit.canonical_category = canonical_category
    unit.canonical_concept = canonical_concept
    return unit


class TestCollectUniqueTerms(unittest.TestCase):
    """Test unique term collection with frequencies."""

    def test_single_unit(self):
        """Test single unit produces single frequency."""
        units = [create_test_unit(category="typography", concept="color")]

        cat_freq, con_freq = collect_unique_terms(units)

        self.assertEqual(cat_freq, {"typography": 1})
        self.assertEqual(con_freq, {"color": 1})

    def test_multiple_same_category(self):
        """Test multiple units with same category."""
        units = [
            create_test_unit(category="typography", concept="color"),
            create_test_unit(category="typography", concept="size"),
            create_test_unit(category="typography", concept="weight"),
        ]

        cat_freq, con_freq = collect_unique_terms(units)

        self.assertEqual(cat_freq["typography"], 3)
        self.assertEqual(len(con_freq), 3)

    def test_multiple_categories(self):
        """Test frequency counting across categories."""
        units = [
            create_test_unit(category="typography", concept="color"),
            create_test_unit(category="typography", concept="color"),
            create_test_unit(category="layout", concept="padding"),
        ]

        cat_freq, con_freq = collect_unique_terms(units)

        self.assertEqual(cat_freq["typography"], 2)
        self.assertEqual(cat_freq["layout"], 1)
        self.assertEqual(con_freq["color"], 2)
        self.assertEqual(con_freq["padding"], 1)

    def test_skips_unvalidated_units(self):
        """Test that unvalidated units are excluded."""
        units = [
            create_test_unit(category="typography", concept="color", validated=True),
            create_test_unit(category="layout", concept="padding", validated=False),
        ]

        cat_freq, con_freq = collect_unique_terms(units)

        self.assertEqual(len(cat_freq), 1)
        self.assertNotIn("layout", cat_freq)

    def test_empty_units(self):
        """Test empty units list."""
        cat_freq, con_freq = collect_unique_terms([])

        self.assertEqual(cat_freq, {})
        self.assertEqual(con_freq, {})


class TestValidateMappings(unittest.TestCase):
    """Test mapping validation and gap filling."""

    def test_complete_mapping(self):
        """Test complete mapping doesn't raise."""
        original = {"a": 5, "b": 3}
        mapping = {"a": "canonical_a", "b": "canonical_b"}

        # Should not raise
        validate_mappings(original, mapping, "category")

    def test_incomplete_mapping_fills_gaps(self):
        """Test incomplete mapping adds identity mappings."""
        original = {"a": 5, "b": 3, "c": 2}
        mapping = {"a": "canonical_a", "b": "canonical_b"}
        # "c" is missing

        validate_mappings(original, mapping, "category")

        # Should have added "c": "c"
        self.assertIn("c", mapping)
        self.assertEqual(mapping["c"], "c")

    def test_empty_mapping(self):
        """Test empty mapping fills all terms."""
        original = {"a": 5, "b": 3}
        mapping = {}

        validate_mappings(original, mapping, "category")

        self.assertEqual(mapping["a"], "a")
        self.assertEqual(mapping["b"], "b")


class TestApplyCanonicalMappings(unittest.TestCase):
    """Test applying canonical mappings to units."""

    def test_apply_category_mapping(self):
        """Test category mapping is applied."""
        units = [
            create_test_unit(category="text_styling", concept="color"),
            create_test_unit(category="font_styles", concept="size"),
        ]

        category_mapping = {
            "text_styling": "typography",
            "font_styles": "typography",
        }
        concept_mapping = {
            "color": "text_color",
            "size": "font_size",
        }

        result = apply_canonical_mappings(units, category_mapping, concept_mapping)

        self.assertEqual(result[0].canonical_category, "typography")
        self.assertEqual(result[1].canonical_category, "typography")

    def test_apply_concept_mapping(self):
        """Test concept mapping is applied."""
        units = [
            create_test_unit(category="typography", concept="font_color"),
            create_test_unit(category="typography", concept="text_colour"),
        ]

        category_mapping = {"typography": "typography"}
        concept_mapping = {
            "font_color": "text_color",
            "text_colour": "text_color",
        }

        result = apply_canonical_mappings(units, category_mapping, concept_mapping)

        self.assertEqual(result[0].canonical_concept, "text_color")
        self.assertEqual(result[1].canonical_concept, "text_color")

    def test_fallback_to_original(self):
        """Test unmapped terms fall back to original."""
        units = [
            create_test_unit(category="unknown_cat", concept="unknown_con"),
        ]

        category_mapping = {"typography": "typography"}
        concept_mapping = {"color": "text_color"}

        result = apply_canonical_mappings(units, category_mapping, concept_mapping)

        self.assertEqual(result[0].canonical_category, "unknown_cat")
        self.assertEqual(result[0].canonical_concept, "unknown_con")

    def test_skips_unvalidated(self):
        """Test unvalidated units are skipped."""
        units = [
            create_test_unit(category="typography", concept="color", validated=False),
        ]

        category_mapping = {"typography": "type"}
        concept_mapping = {"color": "col"}

        result = apply_canonical_mappings(units, category_mapping, concept_mapping)

        # Should remain None since not validated
        self.assertIsNone(result[0].canonical_category)
        self.assertIsNone(result[0].canonical_concept)


class TestGroupByCanonical(unittest.TestCase):
    """Test grouping units by canonical names."""

    def test_single_category_concept(self):
        """Test grouping with single category/concept."""
        unit = create_test_unit(
            category="typography",
            concept="color",
            canonical_category="typography",
            canonical_concept="text_color",
        )

        grouped = group_by_canonical([unit])

        self.assertIn("typography", grouped)
        self.assertIn("text_color", grouped["typography"])
        self.assertEqual(len(grouped["typography"]["text_color"]), 1)

    def test_merge_synonyms(self):
        """Test synonyms are merged under canonical name."""
        units = [
            create_test_unit(
                category="text_styling",
                concept="font_color",
                canonical_category="typography",
                canonical_concept="text_color",
            ),
            create_test_unit(
                category="fonts",
                concept="text_colours",
                canonical_category="typography",
                canonical_concept="text_color",
            ),
            create_test_unit(
                category="typography",
                concept="color",
                canonical_category="typography",
                canonical_concept="text_color",
            ),
        ]

        grouped = group_by_canonical(units)

        # All should be under typography -> text_color
        self.assertEqual(len(grouped), 1)
        self.assertEqual(len(grouped["typography"]), 1)
        self.assertEqual(len(grouped["typography"]["text_color"]), 3)

    def test_multiple_categories(self):
        """Test multiple categories are preserved."""
        units = [
            create_test_unit(
                category="typography",
                concept="color",
                canonical_category="typography",
                canonical_concept="text_color",
            ),
            create_test_unit(
                category="layout",
                concept="padding",
                canonical_category="layout",
                canonical_concept="spacing",
            ),
        ]

        grouped = group_by_canonical(units)

        self.assertEqual(len(grouped), 2)
        self.assertIn("typography", grouped)
        self.assertIn("layout", grouped)

    def test_fallback_to_raw_names(self):
        """Test fallback when canonical names not set."""
        unit = create_test_unit(
            category="typography",
            concept="color",
            canonical_category=None,  # Not set
            canonical_concept=None,  # Not set
        )

        grouped = group_by_canonical([unit])

        # Should use raw names
        self.assertIn("typography", grouped)
        self.assertIn("color", grouped["typography"])

    def test_skips_unvalidated(self):
        """Test unvalidated units are excluded."""
        units = [
            create_test_unit(
                category="typography",
                concept="color",
                canonical_category="typography",
                canonical_concept="text_color",
            ),
            create_test_unit(category="layout", concept="padding", validated=False),
        ]

        grouped = group_by_canonical(units)

        self.assertEqual(len(grouped), 1)
        self.assertNotIn("layout", grouped)


class TestSaveAndLoad(unittest.TestCase):
    """Test saving and loading generalized units."""

    def setUp(self):
        """Create temp directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = Path(self.temp_dir) / "generalized"

    def tearDown(self):
        """Clean up temp directory."""
        import shutil

        shutil.rmtree(self.temp_dir)

    def test_save_grouped_units(self):
        """Test saving grouped units creates correct structure."""
        unit = create_test_unit(
            category="typography",
            concept="color",
            canonical_category="typography",
            canonical_concept="text_color",
        )
        grouped = {"typography": {"text_color": [unit]}}

        save_generalization_artifacts(
            grouped_units=grouped,
            category_mapping={"typography": "typography"},
            concept_mapping={"color": "text_color"},
            concept_guidelines={"text_color": "Guide"},
            output_dir=self.output_dir,
        )

        # Check structure
        self.assertTrue((self.output_dir / "typography").exists())
        self.assertTrue((self.output_dir / "typography" / "text_color.json").exists())
        self.assertTrue((self.output_dir / "mappings.json").exists())

    def test_load_grouped_units(self):
        """Test loading grouped units from directory."""
        # Create structure manually
        cat_dir = self.output_dir / "typography"
        cat_dir.mkdir(parents=True)

        unit_data = [
            {
                "code": "x",
                "explanation": "test",
                "category": "typography",
                "concept": "color",
                "source_url": "https://example.com",
                "source_line_start": 1,
                "source_line_end": 1,
                "validated": True,
                "validation_error": None,
                "retry_count": 0,
                "canonical_category": "typography",
                "canonical_concept": "text_color",
            }
        ]

        with open(cat_dir / "text_color.json", "w") as f:
            json.dump(unit_data, f)

        # Load
        grouped = load_grouped_units_from_dir(self.output_dir)

        self.assertIn("typography", grouped)
        self.assertIn("text_color", grouped["typography"])
        self.assertEqual(len(grouped["typography"]["text_color"]), 1)

    def test_load_nonexistent_directory(self):
        """Test loading from nonexistent directory."""
        fake_dir = Path(self.temp_dir) / "nonexistent"
        grouped = load_grouped_units_from_dir(fake_dir)
        self.assertEqual(grouped, {})


class TestGeneralizationStats(unittest.TestCase):
    """Test GeneralizationStats calculations."""

    def test_category_fragmentation_reduction(self):
        """Test category fragmentation reduction calculation."""
        stats = GeneralizationStats()
        stats.unique_categories_raw = 10
        stats.canonical_categories = 4

        # (10-4)/10 = 60%
        self.assertEqual(stats.category_fragmentation_reduction, 60.0)

    def test_concept_fragmentation_reduction(self):
        """Test concept fragmentation reduction calculation."""
        stats = GeneralizationStats()
        stats.unique_concepts_raw = 100
        stats.canonical_concepts = 50

        # (100-50)/100 = 50%
        self.assertEqual(stats.concept_fragmentation_reduction, 50.0)

    def test_zero_division_handling(self):
        """Test zero division is handled."""
        stats = GeneralizationStats()
        # All zeros
        self.assertEqual(stats.category_fragmentation_reduction, 0.0)
        self.assertEqual(stats.concept_fragmentation_reduction, 0.0)


if __name__ == "__main__":
    unittest.main()
