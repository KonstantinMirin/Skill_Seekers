#!/usr/bin/env python3
"""
Phase 5: Reference Unit Consolidation

Generates final markdown files by grouping synthesized concepts by category.
Creates clean TOC and organized documentation structure.

ENHANCEMENT: Smart file splitting to prevent large files (3,000+ lines).
Automatically splits categories into focused subcategory files when needed.
"""

import logging
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple
from dataclasses import dataclass, field

from .reference_unit import SynthesizedUnit, ConsolidationStats

logger = logging.getLogger(__name__)


def estimate_category_lines(concepts: Dict[str, SynthesizedUnit]) -> int:
    """
    Estimate total markdown lines for a category.

    Formula:
    - Title: 1 line
    - TOC: len(concepts) + 2 lines
    - Per concept:
        - Heading: 2 lines
        - Introduction: ~5 lines (if present)
        - Per example: title (2) + explanation (~3-5) + code (~10-15) + separator (2)
        - Separator: 2 lines

    Args:
        concepts: Dictionary of SynthesizedUnit objects

    Returns:
        Estimated total lines
    """
    total_lines = 1 + len(concepts) + 2  # Title + TOC

    for synth_unit in concepts.values():
        total_lines += 2  # Concept heading
        total_lines += 5 if synth_unit.introduction else 0

        # Estimate per example
        for example in synth_unit.examples:
            total_lines += 2  # Subsection title
            total_lines += len(example.explanation.split('\n')) if example.explanation else 3
            total_lines += len(example.code.split('\n'))
            total_lines += 3  # Code fence + blank line

        total_lines += 2  # Separator

    return total_lines


def detect_concept_prefixes(concept_names: List[str]) -> Dict[str, List[str]]:
    """
    Detect common prefixes in concept names to identify subcategories.

    Examples:
        ["flexbox_direction", "flexbox_wrap", "grid_template", "grid_gap"]
        → {"flexbox": ["flexbox_direction", "flexbox_wrap"],
           "grid": ["grid_template", "grid_gap"]}

    Args:
        concept_names: List of concept names

    Returns:
        Dictionary mapping prefix to list of concept names
    """
    prefixes = defaultdict(list)

    for concept in concept_names:
        # Split by underscore and use first part as potential prefix
        parts = concept.split('_')
        if len(parts) > 1:
            prefix = parts[0]
            prefixes[prefix].append(concept)
        else:
            # No prefix, put in "other"
            prefixes["other"].append(concept)

    # Filter out single-item prefixes (not worth splitting)
    filtered_prefixes = {
        prefix: concepts
        for prefix, concepts in prefixes.items()
        if len(concepts) >= 2
    }

    # If filtering removed everything, return all as "other"
    if not filtered_prefixes:
        return {"other": concept_names}

    # Merge remaining single items into "other"
    merged_prefixes = dict(filtered_prefixes)
    other_concepts = []
    for prefix, concepts in prefixes.items():
        if len(concepts) == 1:
            other_concepts.extend(concepts)

    if other_concepts:
        if "other" in merged_prefixes:
            merged_prefixes["other"].extend(other_concepts)
        else:
            merged_prefixes["other"] = other_concepts

    return merged_prefixes


def split_alphabetically(
    category: str,
    concepts: Dict[str, SynthesizedUnit],
    max_lines: int
) -> Dict[str, Dict[str, SynthesizedUnit]]:
    """
    Split concepts alphabetically into chunks that fit max_lines.

    Args:
        category: Category name
        concepts: Dictionary of SynthesizedUnit objects
        max_lines: Maximum lines per file

    Returns:
        Dictionary mapping subcategory name to concept groups
    """
    sorted_concepts = sorted(concepts.items())

    groups = {}
    current_group_name = f"{category}-part1"
    current_group = {}
    current_lines = 0
    group_index = 1

    for concept_name, synth_unit in sorted_concepts:
        # Estimate lines for this concept
        concept_lines = 7  # Heading + introduction baseline
        concept_lines += len(synth_unit.examples) * 20  # ~20 lines per example

        if current_lines + concept_lines > max_lines and current_group:
            # Start new group
            groups[current_group_name] = current_group
            group_index += 1
            current_group_name = f"{category}-part{group_index}"
            current_group = {}
            current_lines = 0

        current_group[concept_name] = synth_unit
        current_lines += concept_lines

    # Add final group
    if current_group:
        groups[current_group_name] = current_group

    return groups


def cluster_concepts_by_similarity(
    category: str,
    concepts: Dict[str, SynthesizedUnit],
    max_lines: int
) -> Dict[str, Dict[str, SynthesizedUnit]]:
    """
    Cluster concepts into groups that fit within max_lines.

    Strategy:
    1. Try to detect subcategory prefixes (e.g., flexbox_*, grid_*)
    2. Group by detected prefixes
    3. If any group is still too large, split alphabetically
    4. If no clear prefixes, fall back to alphabetical chunking

    Args:
        category: Category name
        concepts: Dictionary of SynthesizedUnit objects
        max_lines: Maximum lines per file

    Returns:
        Dictionary mapping subcategory name to concept groups
        e.g., {"layout-flexbox": {...}, "layout-grid": {...}}
    """
    concept_names = list(concepts.keys())

    # Try prefix-based grouping
    prefix_groups = detect_concept_prefixes(concept_names)

    # Check if prefix grouping creates reasonable splits
    if len(prefix_groups) > 1:
        # Build subcategory groups
        groups = {}

        for prefix, concept_list in prefix_groups.items():
            subcategory = f"{category}-{prefix}" if prefix != "other" else f"{category}-misc"
            group_concepts = {
                name: concepts[name] for name in concept_list
            }

            # Check if this group is too large
            estimated_lines = estimate_category_lines(group_concepts)

            if estimated_lines > max_lines:
                # Further split alphabetically
                logger.info(
                    f"    Subcategory {subcategory} would be {estimated_lines} lines. "
                    f"Splitting further..."
                )
                sub_groups = split_alphabetically(subcategory, group_concepts, max_lines)
                groups.update(sub_groups)
            else:
                groups[subcategory] = group_concepts

        return groups

    # No good prefixes found, split alphabetically
    logger.info(f"    No clear prefixes detected. Using alphabetical splitting...")
    return split_alphabetically(category, concepts, max_lines)


def consolidate_category_to_markdown(
    category: str,
    synthesized_concepts: Dict[str, SynthesizedUnit],
    output_path: Path
) -> ConsolidationStats:
    """
    Generate markdown file for a category.

    Structure:
        # Category Title

        ## Table of Contents
        - [Concept 1](#concept-1)
        - [Concept 2](#concept-2)

        ## Concept 1
        {introduction}

        ### Subsection 1
        {explanation}
        ```{language}
        {code}
        ```

        ---

        ## Concept 2
        ...

    Args:
        category: Category name (e.g., 'typography')
        synthesized_concepts: {concept: SynthesizedUnit}
        output_path: Output file path

    Returns:
        ConsolidationStats for this category
    """
    sections = []
    stats = ConsolidationStats()
    lineage_failed_concepts = []

    # Header
    category_title = category.replace('_', ' ').title()
    sections.append(f"# {category_title}\n")

    # Generate TOC
    toc_lines = ["## Table of Contents\n"]
    for concept_name in sorted(synthesized_concepts.keys()):
        synth_unit = synthesized_concepts[concept_name]
        anchor = synth_unit.title.lower().replace(' ', '-').replace('_', '-')
        toc_lines.append(f"- [{synth_unit.title}](#{anchor})")
        stats.concepts_count += 1

    sections.append('\n'.join(toc_lines))
    sections.append("\n")

    # Generate concept sections
    for concept_name in sorted(synthesized_concepts.keys()):
        synth_unit = synthesized_concepts[concept_name]

        # Concept heading
        sections.append(f"## {synth_unit.title}\n")

        # Introduction
        if synth_unit.introduction:
            sections.append(synth_unit.introduction)
            sections.append("\n")

        # Examples (subsections)
        for example in synth_unit.examples:
            sections.append(f"### {example.subsection_title}\n")

            if example.explanation:
                sections.append(example.explanation)
                sections.append("\n")

            sections.append(f"```{example.language}")
            sections.append(example.code)
            sections.append("```\n")

            stats.examples_count += 1
            stats.code_blocks_count += 1

        # Separator between concepts
        sections.append("---\n")

        # Track lineage failures
        if not synth_unit.lineage_valid:
            lineage_failed_concepts.append(synth_unit.title)

    markdown_content = '\n'.join(sections)

    # Add warning header if lineage failures
    if lineage_failed_concepts:
        stats.lineage_failures.extend(lineage_failed_concepts)
        warning = (
            "> **⚠️ WARNING**: Some code blocks could not be traced to source units.\n"
            f"> Concepts with validation issues: {', '.join(lineage_failed_concepts)}\n"
            "> Manual review required.\n\n"
        )
        markdown_content = warning + markdown_content

    # Write file
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(markdown_content)

    stats.files_generated = 1

    status_icon = "⚠️ " if lineage_failed_concepts else "✅"
    logger.info(
        f"  {status_icon} {category}.md: {stats.concepts_count} concepts, "
        f"{stats.code_blocks_count} code blocks"
    )

    return stats


def generate_hierarchical_index(
    all_categories: Dict[str, Dict[str, SynthesizedUnit]],
    category_file_mapping: Dict[str, List[str]],
    output_dir: Path
) -> None:
    """
    Generate index.md with hierarchical structure.

    Structure (when category is split):
        ### Layout
        - **Flexbox** ([layout-flexbox.md](layout-flexbox.md))
          - [Flex Direction](layout-flexbox.md#flex-direction)
          - [Flex Wrap](layout-flexbox.md#flex-wrap)
        - **Grid** ([layout-grid.md](layout-grid.md))
          - [Grid Template Columns](layout-grid.md#grid-template-columns)

    Structure (when category is single file):
        ### Typography
        - [Text Color](typography.md#text-color)
        - [Font Size](typography.md#font-size)

    Args:
        all_categories: {category: {concept: SynthesizedUnit}}
        category_file_mapping: {category: [file1, file2, ...]}
        output_dir: Output directory
    """
    sections = []

    sections.append("# Reference Documentation\n")
    sections.append("## Categories\n")

    for category in sorted(all_categories.keys()):
        category_title = category.replace('_', ' ').title()
        sections.append(f"### {category_title}\n")

        files = category_file_mapping[category]
        concepts = all_categories[category]

        if len(files) == 1 and files[0] == category:
            # Single file, flat list
            for concept_name in sorted(concepts.keys()):
                synth_unit = concepts[concept_name]
                anchor = synth_unit.title.lower().replace(' ', '-').replace('_', '-')
                sections.append(
                    f"- [{synth_unit.title}]({category}.md#{anchor})"
                )
        else:
            # Multiple files, hierarchical structure
            # Build mapping of file → concepts
            file_concept_map = defaultdict(list)
            for concept_name, synth_unit in concepts.items():
                # Find which file this concept belongs to
                assigned_file = None
                for file_name in files:
                    # Extract prefix from file name (e.g., "layout-flexbox" → "flexbox")
                    file_prefix = file_name.replace(f"{category}-", "")

                    # Check if concept starts with this prefix
                    if concept_name.startswith(file_prefix.replace('-', '_')):
                        assigned_file = file_name
                        break

                if not assigned_file:
                    # No clear match, assign to first file (shouldn't happen often)
                    assigned_file = files[0]

                file_concept_map[assigned_file].append((concept_name, synth_unit))

            # Generate hierarchical structure
            for file_name in sorted(files):
                # Extract subcategory name (e.g., "layout-flexbox" → "Flexbox")
                subcategory = file_name.replace(f"{category}-", "").replace('_', ' ').replace('-', ' ').title()
                sections.append(f"- **{subcategory}** ([{file_name}.md]({file_name}.md))")

                # List concepts under this file
                file_concepts = file_concept_map.get(file_name, [])
                for concept_name, synth_unit in sorted(file_concepts, key=lambda x: x[1].title):
                    anchor = synth_unit.title.lower().replace(' ', '-').replace('_', '-')
                    sections.append(
                        f"  - [{synth_unit.title}]({file_name}.md#{anchor})"
                    )

        sections.append("\n")

    index_content = '\n'.join(sections)

    index_path = output_dir / 'index.md'
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(index_content)

    total_files = sum(len(files) for files in category_file_mapping.values())
    logger.info(
        f"Generated hierarchical index.md with {len(all_categories)} categories "
        f"across {total_files} files"
    )


def consolidate_all_categories(
    synthesized_units: Dict[str, Dict[str, SynthesizedUnit]],
    output_dir: Path,
    max_lines_per_file: int = 1000
) -> ConsolidationStats:
    """
    Generate markdown files for all categories with smart splitting.

    ENHANCEMENT: Automatically splits large categories into focused files.

    Args:
        synthesized_units: {category: {concept: SynthesizedUnit}}
        output_dir: Output directory (typically skill_dir/references/)
        max_lines_per_file: Maximum lines per file before splitting (default: 1000)

    Returns:
        Aggregated ConsolidationStats
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    all_stats = {}
    category_file_mapping = {}  # Track which files belong to which category

    logger.info(
        f"Consolidating {len(synthesized_units)} categories "
        f"(max {max_lines_per_file} lines per file)..."
    )

    for category, concepts in synthesized_units.items():
        # Estimate file size
        estimated_lines = estimate_category_lines(concepts)

        if estimated_lines > max_lines_per_file:
            # SPLIT NEEDED
            logger.info(
                f"Category '{category}' would be ~{estimated_lines} lines. "
                f"Splitting into subcategories..."
            )

            # Cluster concepts into subcategories
            subcategory_groups = cluster_concepts_by_similarity(
                category, concepts, max_lines_per_file
            )

            logger.info(
                f"  Split '{category}' into {len(subcategory_groups)} files: "
                f"{', '.join(subcategory_groups.keys())}"
            )

            # Generate file for each subcategory
            category_files = []
            for subcategory, subgroup_concepts in subcategory_groups.items():
                output_path = output_dir / f"{subcategory}.md"
                category_files.append(subcategory)

                subcat_lines = estimate_category_lines(subgroup_concepts)
                logger.info(
                    f"    Generating {subcategory}.md "
                    f"({len(subgroup_concepts)} concepts, ~{subcat_lines} lines)..."
                )

                stats = consolidate_category_to_markdown(
                    subcategory,
                    subgroup_concepts,
                    output_path
                )
                all_stats[subcategory] = stats

            category_file_mapping[category] = category_files
        else:
            # NO SPLIT NEEDED
            output_path = output_dir / f"{category}.md"
            category_file_mapping[category] = [category]

            logger.info(
                f"Consolidating {category}.md "
                f"({len(concepts)} concepts, ~{estimated_lines} lines)..."
            )

            stats = consolidate_category_to_markdown(
                category,
                concepts,
                output_path
            )
            all_stats[category] = stats

    # Generate hierarchical index
    generate_hierarchical_index(
        synthesized_units,
        category_file_mapping,
        output_dir
    )

    # Aggregate stats
    total_stats = ConsolidationStats(
        files_generated=len(all_stats) + 1,  # +1 for index.md
        concepts_count=sum(s.concepts_count for s in all_stats.values()),
        examples_count=sum(s.examples_count for s in all_stats.values()),
        code_blocks_count=sum(s.code_blocks_count for s in all_stats.values()),
        lineage_failures=[
            f for s in all_stats.values() for f in s.lineage_failures
        ]
    )

    logger.info("\n" + str(total_stats))

    if total_stats.lineage_failures:
        logger.warning(
            f"\n⚠️  {len(total_stats.lineage_failures)} concepts failed lineage validation."
            "\nReview the following concepts manually:"
        )
        for concept in total_stats.lineage_failures:
            logger.warning(f"  - {concept}")

    return total_stats
