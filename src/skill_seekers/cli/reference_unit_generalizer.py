#!/usr/bin/env python3
"""
Phase 3: Reference Unit Generalization (CRITICAL)

Creates canonical vocabulary to prevent category/concept fragmentation.
Maps synonyms and variations to single canonical terms.
"""

import json
import logging
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

try:
    import dspy
except ImportError:
    dspy = None

from .reference_unit import GeneralizationStats, ReferenceUnit

logger = logging.getLogger(__name__)


class CategoryGeneralizer(dspy.Signature):
    """
    Create canonical category vocabulary to prevent fragmentation.

    CRITICAL CONSTRAINTS:
    - Each original category MUST map to exactly one canonical category
    - Canonical names should be lowercase_with_underscores
    - Prefer most common/standard term as canonical (use frequencies)
    - Aim for 6-15 canonical categories
    """

    unique_categories: str = dspy.InputField(
        desc="JSON array of all unique category names with frequencies: "
        "[{'name': 'typography', 'count': 45}, {'name': 'text_styling', 'count': 12}, ...]"
    )
    skill_domain: str = dspy.InputField(
        desc="Documentation domain context (e.g., 'CSS framework', 'React library', 'Python web framework')"
    )
    sample_units: str = dspy.InputField(
        desc="JSON array of 5-10 sample ReferenceUnit objects for semantic understanding"
    )

    category_mapping: str = dspy.OutputField(
        desc="JSON object mapping each original category to canonical form: "
        "{'typography': 'typography', 'text_styling': 'typography', 'fonts': 'typography', ...}"
    )


class ConceptBatchGeneralizer(dspy.Signature):
    """
    Create canonical concept vocabulary for a BATCH of concepts.

    This processes a subset of all concepts. Merge results from multiple batches.

    CRITICAL CONSTRAINTS:
    - Each original concept in this batch MUST map to exactly one canonical concept
    - Canonical names should be lowercase_with_underscores
    - Prefer most common/standard term as canonical (use frequencies)
    - Use provided canonical_categories for context
    - If a concept matches an existing canonical from previous batches, use it
    """

    concept_batch: str = dspy.InputField(
        desc="JSON array of concepts in this batch with frequencies: "
        "[{'name': 'text_color', 'count': 23}, {'name': 'font_color', 'count': 8}, ...]"
    )
    canonical_categories: str = dspy.InputField(
        desc="JSON array of already-determined canonical category names for context"
    )
    existing_canonical_concepts: str = dspy.InputField(
        desc="JSON array of canonical concepts from previous batches (use these if applicable)"
    )
    skill_domain: str = dspy.InputField(
        desc="Documentation domain context (e.g., 'CSS framework', 'React library')"
    )
    sample_units: str = dspy.InputField(
        desc="JSON array of 5-10 sample ReferenceUnit objects for semantic understanding"
    )

    concept_mapping: str = dspy.OutputField(
        desc="JSON object mapping each concept in this batch to canonical form: "
        "{'text_color': 'text_color', 'font_color': 'text_color', ...}"
    )
    concept_guidelines: str = dspy.OutputField(
        desc="JSON object with guidelines for NEW canonical concepts introduced in this batch: "
        "{'text_color': 'Organize by: basic colors, opacity modifiers, custom values', ...}"
    )


def collect_unique_terms(
    validated_units: List[ReferenceUnit],
) -> Tuple[Dict[str, int], Dict[str, int]]:
    """
    Extract and count unique categories/concepts.

    Returns:
        (category_frequencies, concept_frequencies)

    Example:
        ({'typography': 45, 'text_styling': 12, 'fonts': 8},
         {'text_color': 23, 'font_color': 8, 'text_colours': 3})
    """
    categories = [u.category for u in validated_units if u.validated]
    concepts = [u.concept for u in validated_units if u.validated]

    return dict(Counter(categories)), dict(Counter(concepts))


def generalize_categories_and_concepts(
    validated_units: List[ReferenceUnit],
    skill_name: str,
    skill_domain: str = "documentation",
    concept_batch_size: int = 150,
) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str]]:
    """
    Generate canonical mappings using LLM with batching for large datasets.

    Algorithm:
    1. Collect unique terms with frequencies
    2. Sample representative units for context
    3. Call LLM for categories (single call - usually <100 categories)
    4. Batch concepts and call LLM for each batch
    5. Merge concept results from all batches
    6. Validate and return mappings

    Args:
        validated_units: All validated ReferenceUnit objects
        skill_name: Name of skill (e.g., "tailwindcss")
        skill_domain: Domain context (e.g., "CSS framework")
        concept_batch_size: Max concepts per LLM call (default 150)

    Returns:
        (category_mapping, concept_mapping, concept_guidelines)

    Example:
        category_mapping = {
            'typography': 'typography',
            'text_styling': 'typography',  # Merged
            'fonts': 'typography'  # Merged
        }
    """
    if dspy is None:
        logger.warning(
            "dspy not available - using identity mapping (no generalization)"
        )
        # Create identity mappings (no generalization)
        cat_freq, con_freq = collect_unique_terms(validated_units)
        category_mapping = {cat: cat for cat in cat_freq.keys()}
        concept_mapping = {con: con for con in con_freq.keys()}
        concept_guidelines = {
            con: "Organize logically" for con in set(concept_mapping.values())
        }
        return category_mapping, concept_mapping, concept_guidelines

    # Collect unique terms
    cat_freq, con_freq = collect_unique_terms(validated_units)

    logger.info(
        f"Found {len(cat_freq)} unique categories, {len(con_freq)} unique concepts"
    )

    # Sample units for context (variety is key)
    sample_units = _sample_diverse_units(validated_units, max_samples=20)
    samples_input = json.dumps([u.to_dict() for u in sample_units[:10]])

    # STEP 1: Generalize categories (single call - usually <100)
    category_mapping = _generalize_categories(cat_freq, skill_domain, samples_input)

    # STEP 2: Generalize concepts in batches
    concept_mapping, concept_guidelines = _generalize_concepts_batched(
        con_freq,
        category_mapping,
        skill_domain,
        samples_input,
        batch_size=concept_batch_size,
    )

    # Validate mappings (every original term must have mapping)
    validate_mappings(cat_freq, category_mapping, "category")
    validate_mappings(con_freq, concept_mapping, "concept")

    return category_mapping, concept_mapping, concept_guidelines


def _sample_diverse_units(
    validated_units: List[ReferenceUnit],
    max_samples: int = 20,
) -> List[ReferenceUnit]:
    """Sample diverse units covering different category/concept combinations."""
    sample_units = []
    seen_combos = set()
    for unit in validated_units:
        if not unit.validated:
            continue
        combo = (unit.category, unit.concept)
        if combo not in seen_combos:
            sample_units.append(unit)
            seen_combos.add(combo)
        if len(sample_units) >= max_samples:
            break
    return sample_units


def _generalize_categories(
    cat_freq: Dict[str, int],
    skill_domain: str,
    samples_input: str,
) -> Dict[str, str]:
    """Generalize categories in a single LLM call."""
    categories_input = json.dumps(
        [
            {"name": cat, "count": count}
            for cat, count in sorted(cat_freq.items(), key=lambda x: -x[1])
        ]
    )

    logger.info("Generating canonical category mappings...")
    generalizer = dspy.Predict(CategoryGeneralizer)
    result = generalizer(
        unique_categories=categories_input,
        skill_domain=skill_domain,
        sample_units=samples_input,
    )

    try:
        category_mapping = json.loads(result.category_mapping)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse category mapping: {e}")
        logger.error(f"Raw output: {result.category_mapping[:500]}...")
        raise

    canonical_count = len(set(category_mapping.values()))
    logger.info(f"Categories: {len(cat_freq)} → {canonical_count} canonical")

    return category_mapping


def _generalize_concepts_batched(
    con_freq: Dict[str, int],
    category_mapping: Dict[str, str],
    skill_domain: str,
    samples_input: str,
    batch_size: int = 150,
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Generalize concepts in batches to avoid max_tokens truncation.

    For 1000+ concepts, splits into batches of ~150 each.
    Each batch sees existing canonical concepts from previous batches.
    """
    # Sort concepts by frequency (most common first)
    sorted_concepts = sorted(con_freq.items(), key=lambda x: -x[1])

    # Calculate batches needed
    total_concepts = len(sorted_concepts)
    num_batches = (total_concepts + batch_size - 1) // batch_size

    logger.info(
        f"Generalizing {total_concepts} concepts in {num_batches} batches "
        f"(batch_size={batch_size})"
    )

    # Accumulated results
    concept_mapping: Dict[str, str] = {}
    concept_guidelines: Dict[str, str] = {}

    # Canonical categories for context
    canonical_categories = list(set(category_mapping.values()))

    generalizer = dspy.Predict(ConceptBatchGeneralizer)

    for batch_num in range(num_batches):
        start_idx = batch_num * batch_size
        end_idx = min(start_idx + batch_size, total_concepts)
        batch_concepts = sorted_concepts[start_idx:end_idx]

        logger.info(
            f"  Processing batch {batch_num + 1}/{num_batches} "
            f"(concepts {start_idx + 1}-{end_idx})"
        )

        # Prepare batch input
        batch_input = json.dumps(
            [{"name": name, "count": count} for name, count in batch_concepts]
        )

        # Existing canonical concepts from previous batches
        existing_canonicals = list(set(concept_mapping.values()))

        result = generalizer(
            concept_batch=batch_input,
            canonical_categories=json.dumps(canonical_categories),
            existing_canonical_concepts=json.dumps(existing_canonicals),
            skill_domain=skill_domain,
            sample_units=samples_input,
        )

        try:
            batch_mapping = json.loads(result.concept_mapping)
            batch_guidelines = json.loads(result.concept_guidelines)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse batch {batch_num + 1}: {e}")
            logger.error(f"Raw mapping: {result.concept_mapping[:500]}...")
            # Fall back to identity mapping for this batch
            batch_mapping = {name: name for name, _ in batch_concepts}
            batch_guidelines = {}

        # Merge into accumulated results
        concept_mapping.update(batch_mapping)
        concept_guidelines.update(batch_guidelines)

        # Log progress
        new_canonicals = len(set(concept_mapping.values()))
        logger.info(f"    → {new_canonicals} canonical concepts so far")

    return concept_mapping, concept_guidelines


def validate_mappings(
    original_terms: Dict[str, int], mapping: Dict[str, str], mapping_type: str
) -> None:
    """
    Ensure every original term has a canonical mapping.

    Raises:
        ValueError: If any term is unmapped
    """
    unmapped = set(original_terms.keys()) - set(mapping.keys())
    if unmapped:
        logger.warning(
            f"{mapping_type.capitalize()} mapping incomplete. "
            f"Unmapped terms: {unmapped}. Adding identity mappings."
        )
        # Add identity mappings for unmapped terms
        for term in unmapped:
            mapping[term] = term

    canonical_count = len(set(mapping.values()))
    raw_count = len(original_terms)
    reduction = (1 - canonical_count / raw_count) * 100 if raw_count > 0 else 0

    logger.info(
        f"{mapping_type.capitalize()} mapping: "
        f"{raw_count} raw → {canonical_count} canonical "
        f"({reduction:.1f}% reduction)"
    )


def apply_canonical_mappings(
    units: List[ReferenceUnit],
    category_mapping: Dict[str, str],
    concept_mapping: Dict[str, str],
) -> List[ReferenceUnit]:
    """
    Apply canonical mappings to all units.

    Updates in-place: sets canonical_category and canonical_concept fields.

    Args:
        units: List of ReferenceUnit objects
        category_mapping: {original_category: canonical_category}
        concept_mapping: {original_concept: canonical_concept}

    Returns:
        Same list (modified in-place) for chaining
    """
    for unit in units:
        if not unit.validated:
            continue

        # Apply mappings with fallback to original
        unit.canonical_category = category_mapping.get(unit.category, unit.category)
        unit.canonical_concept = concept_mapping.get(unit.concept, unit.concept)

    return units


def group_by_canonical(
    units: List[ReferenceUnit],
) -> Dict[str, Dict[str, List[ReferenceUnit]]]:
    """
    Group units by canonical category and concept.

    This is the key organizational structure for Phase 4 synthesis.

    Returns:
        {canonical_category: {canonical_concept: [units]}}

    Example:
        {
            'typography': {
                'text_color': [unit1, unit2, unit3],  # Merged from 3 variations
                'font_size': [unit4, unit5],
                'font_family': [unit6]
            },
            'layout': {
                'padding': [unit7, unit8, unit9],
                'margin': [unit10, unit11]
            }
        }
    """
    grouped = defaultdict(lambda: defaultdict(list))

    for unit in units:
        if not unit.validated:
            continue

        # Use canonical names (fallback to raw if not generalized)
        cat = unit.canonical_category or unit.category
        con = unit.canonical_concept or unit.concept

        grouped[cat][con].append(unit)

    # Convert to regular dict for cleaner serialization
    return {cat: dict(concepts) for cat, concepts in grouped.items()}


def save_generalization_artifacts(
    grouped_units: Dict[str, Dict[str, List[ReferenceUnit]]],
    category_mapping: Dict[str, str],
    concept_mapping: Dict[str, str],
    concept_guidelines: Dict[str, str],
    output_dir: Path,
) -> None:
    """
    Save generalized units and mappings to disk.

    Directory structure:
        {output_dir}/
        ├── {category1}/
        │   ├── {concept1}.json  # List of ReferenceUnit dicts
        │   ├── {concept2}.json
        │   └── ...
        ├── {category2}/
        │   └── ...
        └── mappings.json  # All mappings for transparency
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Save grouped units
    for category, concepts in grouped_units.items():
        category_dir = output_dir / category
        category_dir.mkdir(exist_ok=True)

        for concept, units in concepts.items():
            concept_file = category_dir / f"{concept}.json"
            with open(concept_file, "w", encoding="utf-8") as f:
                json.dump([u.to_dict() for u in units], f, indent=2, ensure_ascii=False)

    # Save mappings for transparency
    mappings_file = output_dir / "mappings.json"
    with open(mappings_file, "w", encoding="utf-8") as f:
        json.dump(
            {
                "category_mapping": category_mapping,
                "concept_mapping": concept_mapping,
                "concept_guidelines": concept_guidelines,
                "stats": {
                    "unique_categories_raw": len(set(category_mapping.keys())),
                    "canonical_categories": len(set(category_mapping.values())),
                    "unique_concepts_raw": len(set(concept_mapping.keys())),
                    "canonical_concepts": len(set(concept_mapping.values())),
                },
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    logger.info(f"Saved generalized units to {output_dir}")
    logger.info(f"  Categories: {len(grouped_units)}")
    logger.info(f"  Total concepts: {sum(len(c) for c in grouped_units.values())}")


def load_grouped_units_from_dir(
    input_dir: Path,
) -> Dict[str, Dict[str, List[ReferenceUnit]]]:
    """
    Load grouped units from generalized directory structure.

    Expects:
        {input_dir}/{category}/{concept}.json

    Returns:
        {category: {concept: [units]}}
    """
    grouped = {}

    if not input_dir.exists():
        logger.warning(f"Generalized units directory does not exist: {input_dir}")
        return grouped

    for category_dir in sorted(input_dir.iterdir()):
        if not category_dir.is_dir():
            continue

        category_name = category_dir.name
        grouped[category_name] = {}

        for concept_file in sorted(category_dir.glob("*.json")):
            concept_name = concept_file.stem

            try:
                with open(concept_file, "r", encoding="utf-8") as f:
                    units_data = json.load(f)

                units = [ReferenceUnit.from_dict(u) for u in units_data]
                grouped[category_name][concept_name] = units
            except Exception as e:
                logger.warning(f"Failed to load {concept_file}: {e}")
                continue

    logger.info(f"Loaded {len(grouped)} categories from {input_dir}")
    return grouped
