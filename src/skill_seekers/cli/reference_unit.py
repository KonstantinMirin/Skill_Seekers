#!/usr/bin/env python3
"""
Reference unit data structures for zero-trust extraction system.

This module defines the core data structures used throughout the 5-phase pipeline:
- ReferenceUnit: Extracted and validated units with lineage tracking
- SynthesizedUnit: Synthesized units per concept with multiple examples
- Example: Individual examples within a synthesized unit
- Stats classes: Statistics tracking for each phase
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ReferenceUnit:
    """
    Immutable reference unit with deterministic validation.

    Lifecycle:
    1. Phase 1 (Extraction): Created with raw category/concept tags
    2. Phase 2 (Validation): validated flag set to True if passes
    3. Phase 3 (Generalization): canonical_category/concept fields populated
    4. Phase 4 (Synthesis): Grouped by canonical names and synthesized
    """

    # Content (verbatim from source)
    code: str  # 100% substring match required
    explanation: str  # 95%+ similarity allowed

    # Semantic tags (LLM-generated, will be generalized)
    category: str  # Raw: 'typography', 'text_styling', 'fonts'
    concept: str  # Raw: 'text_color', 'font_color', 'text_colours'

    # Traceability
    source_url: str  # Origin page
    source_line_start: int  # Line numbers in source
    source_line_end: int

    # Validation status
    validated: bool = False  # Passed deterministic check
    validation_error: Optional[str] = None
    retry_count: int = 0

    # Generalized mappings (added in Phase 3)
    canonical_category: Optional[str] = None  # 'typography'
    canonical_concept: Optional[str] = None  # 'text_color'

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary for JSON export."""
        return {
            "code": self.code,
            "explanation": self.explanation,
            "category": self.category,
            "concept": self.concept,
            "source_url": self.source_url,
            "source_line_start": self.source_line_start,
            "source_line_end": self.source_line_end,
            "validated": self.validated,
            "validation_error": self.validation_error,
            "retry_count": self.retry_count,
            "canonical_category": self.canonical_category,
            "canonical_concept": self.canonical_concept,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReferenceUnit":
        """Deserialize from dictionary."""
        return cls(
            code=data["code"],
            explanation=data["explanation"],
            category=data["category"],
            concept=data["concept"],
            source_url=data["source_url"],
            source_line_start=data["source_line_start"],
            source_line_end=data["source_line_end"],
            validated=data.get("validated", False),
            validation_error=data.get("validation_error"),
            retry_count=data.get("retry_count", 0),
            canonical_category=data.get("canonical_category"),
            canonical_concept=data.get("canonical_concept"),
        )

    def save_to_file(self, output_path: Path) -> None:
        """Save single unit to JSON file."""
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load_from_file(cls, input_path: Path) -> "ReferenceUnit":
        """Load single unit from JSON file."""
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)


@dataclass
class Example:
    """
    One example within a synthesized unit.

    Represents a subsection with explanation and code block.
    Used in Option B (coarse-grained) to organize examples under concepts.
    """

    subsection_title: str  # "Basic Usage", "Opacity Modifiers", etc.
    explanation: str  # Description of this example
    code: str  # Code block (must trace to source units)
    language: str  # Code language (css, javascript, python, etc.)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "subsection_title": self.subsection_title,
            "explanation": self.explanation,
            "code": self.code,
            "language": self.language,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Example":
        """Deserialize from dictionary."""
        return cls(
            subsection_title=data["subsection_title"],
            explanation=data["explanation"],
            code=data["code"],
            language=data["language"],
        )


@dataclass
class SynthesizedUnit:
    """
    One synthesized unit per concept with multiple examples.

    Created in Phase 4 (Synthesis) by combining all validated reference units
    for a single canonical concept. Uses Option B (coarse-grained) structure
    with subsections for different aspects.
    """

    concept: str  # Canonical concept name
    category: str  # Canonical category name

    # Synthesized content
    title: str  # Display title
    introduction: str  # Overview paragraph
    examples: List[Example]  # Multiple examples with subsections

    # Lineage validation
    source_units: List[ReferenceUnit]  # Original units (for lineage tracking)
    lineage_valid: bool  # All code blocks traced to source

    def to_dict(self, include_source_units: bool = False) -> Dict[str, Any]:
        """
        Serialize to dictionary for JSON export.

        Args:
            include_source_units: If True, include full source units for debugging.
                                 If False, only include count for file size.
        """
        result = {
            "concept": self.concept,
            "category": self.category,
            "title": self.title,
            "introduction": self.introduction,
            "examples": [ex.to_dict() for ex in self.examples],
            "lineage_valid": self.lineage_valid,
        }

        if include_source_units:
            result["source_units"] = [u.to_dict() for u in self.source_units]
        else:
            result["source_units_count"] = len(self.source_units)

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SynthesizedUnit":
        """Deserialize from dictionary."""
        examples = [Example.from_dict(ex) for ex in data["examples"]]

        # Handle both formats (with full units or just count)
        if "source_units" in data:
            source_units = [ReferenceUnit.from_dict(u) for u in data["source_units"]]
        else:
            source_units = []  # Placeholder if not included

        return cls(
            concept=data["concept"],
            category=data["category"],
            title=data["title"],
            introduction=data["introduction"],
            examples=examples,
            source_units=source_units,
            lineage_valid=data.get("lineage_valid", False),
        )

    def save_to_file(
        self, output_path: Path, include_source_units: bool = True
    ) -> None:
        """Save synthesized unit to JSON file."""
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(
                self.to_dict(include_source_units=include_source_units),
                f,
                indent=2,
                ensure_ascii=False,
            )

    @classmethod
    def load_from_file(cls, input_path: Path) -> "SynthesizedUnit":
        """Load synthesized unit from JSON file."""
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)


# Statistics classes for tracking progress


@dataclass
class ExtractionStats:
    """Statistics for Phase 1 (Extraction)."""

    pages_processed: int = 0
    units_extracted: int = 0
    errors: int = 0
    error_messages: List[str] = field(default_factory=list)

    def __str__(self) -> str:
        return (
            f"Extraction Stats:\n"
            f"  Pages processed: {self.pages_processed}\n"
            f"  Units extracted: {self.units_extracted}\n"
            f"  Errors: {self.errors}\n"
        )


@dataclass
class ValidationStats:
    """Statistics for Phase 2 (Validation)."""

    units_total: int = 0
    units_validated: int = 0
    units_failed: int = 0
    units_recovered: int = 0  # Orphaned blocks successfully extracted
    hallucinations: int = 0  # Units with no valid source match
    retries_attempted: int = 0
    code_failures: int = 0  # Failed 100% substring match
    prose_failures: int = 0  # Failed 95%+ similarity
    # Page completeness tracking
    pages_total: int = 0
    pages_complete: int = 0
    pages_incomplete: int = 0
    orphaned_blocks_total: int = 0  # Standalone code blocks (no explanation)

    @property
    def validation_rate(self) -> float:
        """Calculate validation success rate."""
        return (
            (self.units_validated / self.units_total * 100)
            if self.units_total > 0
            else 0.0
        )

    @property
    def completeness_rate(self) -> float:
        """Calculate page completeness rate."""
        return (
            (self.pages_complete / self.pages_total * 100)
            if self.pages_total > 0
            else 0.0
        )

    def __str__(self) -> str:
        return (
            f"Validation Stats:\n"
            f"  Total units: {self.units_total}\n"
            f"  Validated: {self.units_validated} ({self.validation_rate:.1f}%)\n"
            f"  Failed: {self.units_failed}\n"
            f"  Recovered (orphans): {self.units_recovered}\n"
            f"  Hallucinations: {self.hallucinations}\n"
            f"  Retries: {self.retries_attempted}\n"
            f"  Code failures: {self.code_failures}\n"
            f"  Prose failures: {self.prose_failures}\n"
            f"  Pages: {self.pages_complete}/{self.pages_total} complete ({self.completeness_rate:.1f}%)\n"
            f"  Orphaned blocks (standalone): {self.orphaned_blocks_total}\n"
        )


@dataclass
class GeneralizationStats:
    """Statistics for Phase 3 (Generalization)."""

    unique_categories_raw: int = 0
    unique_concepts_raw: int = 0
    canonical_categories: int = 0
    canonical_concepts: int = 0
    category_mapping: Dict[str, str] = field(default_factory=dict)
    concept_mapping: Dict[str, str] = field(default_factory=dict)

    @property
    def category_fragmentation_reduction(self) -> float:
        """Calculate category fragmentation reduction percentage."""
        if self.unique_categories_raw == 0:
            return 0.0
        reduction = self.unique_categories_raw - self.canonical_categories
        return reduction / self.unique_categories_raw * 100

    @property
    def concept_fragmentation_reduction(self) -> float:
        """Calculate concept fragmentation reduction percentage."""
        if self.unique_concepts_raw == 0:
            return 0.0
        reduction = self.unique_concepts_raw - self.canonical_concepts
        return reduction / self.unique_concepts_raw * 100

    def __str__(self) -> str:
        return (
            f"Generalization Stats:\n"
            f"  Raw categories: {self.unique_categories_raw} → Canonical: {self.canonical_categories}\n"
            f"  Category fragmentation reduction: {self.category_fragmentation_reduction:.1f}%\n"
            f"  Raw concepts: {self.unique_concepts_raw} → Canonical: {self.canonical_concepts}\n"
            f"  Concept fragmentation reduction: {self.concept_fragmentation_reduction:.1f}%\n"
        )


@dataclass
class SynthesisStats:
    """Statistics for Phase 4 (Synthesis)."""

    concepts_synthesized: int = 0
    examples_total: int = 0
    code_blocks_total: int = 0
    lineage_passed: int = 0
    lineage_failed: int = 0
    lineage_failures: List[str] = field(default_factory=list)  # concept names

    @property
    def lineage_validation_rate(self) -> float:
        """Calculate lineage validation success rate."""
        total = self.lineage_passed + self.lineage_failed
        return (self.lineage_passed / total * 100) if total > 0 else 0.0

    def __str__(self) -> str:
        return (
            f"Synthesis Stats:\n"
            f"  Concepts synthesized: {self.concepts_synthesized}\n"
            f"  Examples: {self.examples_total}\n"
            f"  Code blocks: {self.code_blocks_total}\n"
            f"  Lineage validation: {self.lineage_passed}/{self.lineage_passed + self.lineage_failed} "
            f"({self.lineage_validation_rate:.1f}%)\n"
            f"  Failed concepts: {', '.join(self.lineage_failures) if self.lineage_failures else 'None'}\n"
        )


@dataclass
class ConsolidationStats:
    """Statistics for Phase 5 (Consolidation)."""

    files_generated: int = 0
    concepts_count: int = 0
    examples_count: int = 0
    code_blocks_count: int = 0
    lineage_failures: List[str] = field(default_factory=list)  # concept names

    def __str__(self) -> str:
        return (
            f"Consolidation Stats:\n"
            f"  Files generated: {self.files_generated}\n"
            f"  Concepts: {self.concepts_count}\n"
            f"  Examples: {self.examples_count}\n"
            f"  Code blocks: {self.code_blocks_count}\n"
            f"  Warning headers: {len(self.lineage_failures)}\n"
        )


# Utility functions for working with reference units


def save_units_to_file(units: List[ReferenceUnit], output_path: Path) -> None:
    """Save list of reference units to JSON file."""
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump([u.to_dict() for u in units], f, indent=2, ensure_ascii=False)


def load_units_from_file(input_path: Path) -> List[ReferenceUnit]:
    """Load list of reference units from JSON file."""
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [ReferenceUnit.from_dict(u) for u in data]


def save_synthesized_units_to_file(
    units: Dict[str, Dict[str, SynthesizedUnit]],
    output_dir: Path,
    include_source_units: bool = True,
) -> None:
    """
    Save synthesized units to directory structure.

    Creates: {output_dir}/{category}/{concept}.json

    Args:
        units: {category: {concept: synthesized_unit}}
        output_dir: Output directory
        include_source_units: Whether to include full source units
    """
    for category, concepts in units.items():
        category_dir = output_dir / category
        category_dir.mkdir(parents=True, exist_ok=True)

        for concept, synth_unit in concepts.items():
            output_path = category_dir / f"{concept}.json"
            synth_unit.save_to_file(output_path, include_source_units)


def load_synthesized_units_from_dir(
    input_dir: Path,
) -> Dict[str, Dict[str, SynthesizedUnit]]:
    """
    Load synthesized units from directory structure.

    Expects: {input_dir}/{category}/{concept}.json

    Returns: {category: {concept: synthesized_unit}}
    """
    result = {}

    for category_dir in input_dir.iterdir():
        if not category_dir.is_dir():
            continue

        category_name = category_dir.name
        result[category_name] = {}

        for concept_file in category_dir.glob("*.json"):
            concept_name = concept_file.stem
            synth_unit = SynthesizedUnit.load_from_file(concept_file)
            result[category_name][concept_name] = synth_unit

    return result
