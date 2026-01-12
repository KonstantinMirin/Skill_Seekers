"""
Reference file deduplication system - Phase 1: Exact Deduplication.

This module implements deterministic, zero-risk deduplication using:
- Content hashing for exact duplicate detection
- Pattern matching for known boilerplate
- Navigation artifact removal

Expected reduction: 10-15% for typical documentation.
"""

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Tuple, Set, Optional


@dataclass
class Paragraph:
    """Represents a paragraph unit for deduplication."""
    content: str
    normalized: str
    content_hash: str
    file_path: str
    line_start: int
    line_end: int
    category: str = "content"  # content | boilerplate | navigation | example


@dataclass
class DedupStats:
    """Statistics from deduplication process."""
    original_lines: int = 0
    original_bytes: int = 0
    final_lines: int = 0
    final_bytes: int = 0
    duplicates_removed: int = 0
    boilerplate_removed: int = 0
    navigation_removed: int = 0
    bytes_saved: int = 0
    files_processed: int = 0

    @property
    def lines_saved(self) -> int:
        return self.original_lines - self.final_lines

    @property
    def reduction_percent(self) -> float:
        if self.original_bytes == 0:
            return 0.0
        return (self.bytes_saved / self.original_bytes) * 100


# Known boilerplate patterns found in documentation
BOILERPLATE_PATTERNS = [
    # "Learn more about X in the Y documentation."
    (r'^Learn more about .+ in the .+ documentation\.?$', 'learn_more'),

    # "This is just a shorthand for X that adds the Y function"
    (r'^This is just a shorthand for .+ that adds the .+ function', 'shorthand'),

    # Responsive design pattern (174 instances in Tailwind)
    (r'^Prefix a .+ utility with a breakpoint variant like \w+:', 'responsive'),

    # "For more information about X, see the Y section"
    (r'^For more information about .+, see the .+ (section|documentation)', 'see_also'),

    # "See the X documentation for more details"
    (r'^See the .+ documentation for more details', 'see_docs'),

    # "Check out the X guide for examples"
    (r'^Check out the .+ guide for examples', 'check_guide'),
]


# Navigation artifacts from web scraping
NAVIGATION_PATTERNS = [
    r'^Skip to content',
    r'^Table of [Cc]ontents',
    r'^On this page:?',
    r'^In this (section|chapter|guide):?',
    r'^Jump to:?',
    r'^Quick navigation:?',
    r'^Sidebar',
    r'^Menu',
    r'^\[Edit this page\]',
    r'^\[View on GitHub\]',
    r'^Back to top',
    r'^Scroll to top',
    r'^Previous: .+',
    r'^Next: .+',
    r'^← .+',
    r'^→ .+',
]


def create_content_hash(text: str) -> str:
    """
    Normalize and hash paragraph content for exact duplicate detection.

    Normalization steps:
    - Convert to lowercase
    - Strip leading/trailing whitespace
    - Collapse multiple spaces to single space
    - Remove markdown formatting: **, __, `, ~, etc.

    Args:
        text: Raw paragraph text

    Returns:
        SHA256 hash of normalized content

    Time: O(n) where n = text length
    Space: O(1)
    """
    # Normalize text
    normalized = text.lower().strip()
    normalized = re.sub(r'\s+', ' ', normalized)  # Collapse whitespace
    normalized = re.sub(r'[*_`~]', '', normalized)  # Remove markdown formatting
    normalized = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', normalized)  # Remove links, keep text

    # Hash normalized content
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def extract_paragraphs(content: str, file_path: str) -> List[Paragraph]:
    """
    Split markdown content into logical paragraph units.

    A paragraph is:
    - One or more consecutive non-empty lines
    - Separated by blank lines
    - Code blocks (```...```) treated as single units
    - Headings treated as separate paragraphs

    Args:
        content: Markdown file content
        file_path: Source file path for tracking

    Returns:
        List of Paragraph objects with line tracking
    """
    paragraphs: List[Paragraph] = []
    lines = content.split('\n')
    current_para: List[str] = []
    current_start = 0
    in_code_block = False
    code_fence = None

    for i, line in enumerate(lines):
        line_num = i + 1

        # Detect code block boundaries
        if line.strip().startswith('```'):
            if not in_code_block:
                # Start of code block
                in_code_block = True
                code_fence = line.strip()
                if current_para:
                    # Save previous paragraph
                    para_text = '\n'.join(current_para)
                    paragraphs.append(_create_paragraph(
                        para_text, file_path, current_start, i
                    ))
                    current_para = []
                current_para = [line]
                current_start = line_num
            else:
                # End of code block
                current_para.append(line)
                para_text = '\n'.join(current_para)
                paragraphs.append(_create_paragraph(
                    para_text, file_path, current_start, line_num
                ))
                current_para = []
                in_code_block = False
                code_fence = None
            continue

        # Inside code block - accumulate
        if in_code_block:
            current_para.append(line)
            continue

        # Blank line - paragraph boundary
        if not line.strip():
            if current_para:
                para_text = '\n'.join(current_para)
                paragraphs.append(_create_paragraph(
                    para_text, file_path, current_start, i
                ))
                current_para = []
            continue

        # Heading - separate paragraph
        if line.strip().startswith('#'):
            if current_para:
                para_text = '\n'.join(current_para)
                paragraphs.append(_create_paragraph(
                    para_text, file_path, current_start, i
                ))
                current_para = []
            paragraphs.append(_create_paragraph(
                line, file_path, line_num, line_num
            ))
            continue

        # Accumulate line into current paragraph
        if not current_para:
            current_start = line_num
        current_para.append(line)

    # Handle final paragraph
    if current_para:
        para_text = '\n'.join(current_para)
        paragraphs.append(_create_paragraph(
            para_text, file_path, current_start, len(lines)
        ))

    return paragraphs


def _create_paragraph(text: str, file_path: str, start: int, end: int) -> Paragraph:
    """Helper to create Paragraph with normalization and hashing."""
    normalized = text.lower().strip()
    content_hash = create_content_hash(text)
    return Paragraph(
        content=text,
        normalized=normalized,
        content_hash=content_hash,
        file_path=file_path,
        line_start=start,
        line_end=end,
        category='content'
    )


def classify_boilerplate(paragraph: Paragraph) -> str:
    """
    Classify paragraph as boilerplate, navigation, or content.

    Categories:
    - boilerplate_{type}: Known documentation boilerplate
    - navigation: Navigation artifacts from scraping
    - content: Actual documentation content
    - example: Code examples

    Args:
        paragraph: Paragraph to classify

    Returns:
        Category string

    Time: O(p) where p = number of patterns
    """
    text = paragraph.content.strip()

    # Check for navigation artifacts
    for pattern in NAVIGATION_PATTERNS:
        if re.match(pattern, text, re.IGNORECASE):
            return 'navigation'

    # Check for boilerplate patterns
    for pattern, category in BOILERPLATE_PATTERNS:
        if re.match(pattern, text, re.IGNORECASE):
            return f'boilerplate_{category}'

    # Check if it's a code block
    if text.startswith('```'):
        return 'example'

    # Default to content
    return 'content'


def deduplicate_exact(
    paragraphs: List[Paragraph],
    keep_first: bool = True
) -> Tuple[List[Paragraph], DedupStats]:
    """
    Remove exact duplicates using content hashing.

    Algorithm:
    1. Track seen hashes in a set
    2. For each paragraph:
       - If hash not seen: keep and add to set
       - If hash seen: mark as duplicate
    3. Keep first occurrence (default) or last

    Args:
        paragraphs: List of paragraphs to deduplicate
        keep_first: If True, keep first occurrence; if False, keep last

    Returns:
        (deduplicated_paragraphs, statistics)

    Time: O(n) where n = number of paragraphs
    Space: O(n) for hash set
    """
    stats = DedupStats()
    seen_hashes: Set[str] = set()
    unique: List[Paragraph] = []
    duplicates = 0

    # Count original stats
    for p in paragraphs:
        stats.original_lines += (p.line_end - p.line_start + 1)
        stats.original_bytes += len(p.content)

    # Deduplicate
    if keep_first:
        for para in paragraphs:
            if para.content_hash not in seen_hashes:
                seen_hashes.add(para.content_hash)
                unique.append(para)
            else:
                duplicates += 1
                stats.bytes_saved += len(para.content)
    else:
        # Keep last - process in reverse, then reverse result
        for para in reversed(paragraphs):
            if para.content_hash not in seen_hashes:
                seen_hashes.add(para.content_hash)
                unique.append(para)
            else:
                duplicates += 1
                stats.bytes_saved += len(para.content)
        unique.reverse()

    # Count final stats
    for p in unique:
        stats.final_lines += (p.line_end - p.line_start + 1)
        stats.final_bytes += len(p.content)

    stats.duplicates_removed = duplicates

    return unique, stats


def remove_boilerplate(
    paragraphs: List[Paragraph],
    categories_to_remove: Optional[List[str]] = None
) -> Tuple[List[Paragraph], int]:
    """
    Remove boilerplate paragraphs by category.

    Args:
        paragraphs: List of paragraphs (already classified)
        categories_to_remove: List of categories to remove, or None for all boilerplate

    Returns:
        (filtered_paragraphs, count_removed)
    """
    if categories_to_remove is None:
        # Remove all boilerplate by default
        categories_to_remove = [
            'boilerplate_learn_more',
            'boilerplate_shorthand',
            'boilerplate_responsive',
            'boilerplate_see_also',
            'boilerplate_see_docs',
            'boilerplate_check_guide',
        ]

    filtered = [
        p for p in paragraphs
        if p.category not in categories_to_remove
    ]

    removed = len(paragraphs) - len(filtered)
    return filtered, removed


def remove_navigation(paragraphs: List[Paragraph]) -> Tuple[List[Paragraph], int]:
    """
    Remove navigation artifacts.

    Args:
        paragraphs: List of paragraphs (already classified)

    Returns:
        (filtered_paragraphs, count_removed)
    """
    filtered = [
        p for p in paragraphs
        if p.category != 'navigation'
    ]

    removed = len(paragraphs) - len(filtered)
    return filtered, removed


def is_navigation_artifact(text: str) -> bool:
    """Check if text matches navigation artifact patterns."""
    for pattern in NAVIGATION_PATTERNS:
        if re.match(pattern, text.strip(), re.IGNORECASE):
            return True
    return False


def deduplicate_file(
    file_path: Path,
    output_path: Optional[Path] = None,
    create_backup: bool = True,
    dry_run: bool = False
) -> DedupStats:
    """
    Deduplicate a single markdown file (Phase 1: Exact deduplication).

    Steps:
    1. Read file content
    2. Extract paragraphs
    3. Classify each paragraph
    4. Remove exact duplicates (by hash)
    5. Remove boilerplate patterns
    6. Remove navigation artifacts
    7. Write deduplicated content

    Args:
        file_path: Input markdown file
        output_path: Output path (defaults to overwriting input)
        create_backup: Create .original backup before modifying
        dry_run: If True, compute stats but don't write

    Returns:
        Deduplication statistics
    """
    stats = DedupStats()
    stats.files_processed = 1

    # Read file
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    stats.original_bytes = len(content)
    stats.original_lines = content.count('\n') + 1

    # Extract paragraphs
    paragraphs = extract_paragraphs(content, str(file_path))

    # Classify paragraphs
    for para in paragraphs:
        para.category = classify_boilerplate(para)

    # Phase 1a: Remove exact duplicates
    paragraphs, dedup_stats = deduplicate_exact(paragraphs)
    stats.duplicates_removed = dedup_stats.duplicates_removed

    # Phase 1b: Remove boilerplate
    paragraphs, boilerplate_count = remove_boilerplate(paragraphs)
    stats.boilerplate_removed = boilerplate_count

    # Phase 1c: Remove navigation
    paragraphs, nav_count = remove_navigation(paragraphs)
    stats.navigation_removed = nav_count

    # Reconstruct content
    deduplicated_content = '\n\n'.join(p.content for p in paragraphs)

    stats.final_bytes = len(deduplicated_content)
    stats.final_lines = deduplicated_content.count('\n') + 1
    stats.bytes_saved = stats.original_bytes - stats.final_bytes

    if not dry_run:
        # Create backup if requested
        if create_backup and output_path is None:
            backup_path = Path(str(file_path) + '.original')
            if not backup_path.exists():  # Don't overwrite existing backups
                import shutil
                shutil.copy2(file_path, backup_path)

        # Write deduplicated content
        target_path = output_path or file_path
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(deduplicated_content)

    return stats


def deduplicate_directory(
    directory: Path,
    pattern: str = "*.md",
    create_backup: bool = True,
    dry_run: bool = False
) -> Dict[str, DedupStats]:
    """
    Deduplicate all markdown files in a directory.

    Args:
        directory: Directory containing markdown files
        pattern: Glob pattern for files to process
        create_backup: Create .original backups
        dry_run: Compute stats without writing

    Returns:
        Dictionary mapping file paths to statistics
    """
    results: Dict[str, DedupStats] = {}

    for file_path in directory.glob(pattern):
        if file_path.suffix == '.md' and not str(file_path).endswith('.original'):
            stats = deduplicate_file(
                file_path,
                create_backup=create_backup,
                dry_run=dry_run
            )
            results[str(file_path)] = stats

    return results


def generate_dedup_report(stats_dict: Dict[str, DedupStats]) -> str:
    """
    Generate a human-readable report of deduplication results.

    Args:
        stats_dict: Dictionary mapping file paths to statistics

    Returns:
        Formatted report string
    """
    if not stats_dict:
        return "No files processed."

    # Aggregate statistics
    total_stats = DedupStats()
    for stats in stats_dict.values():
        total_stats.original_lines += stats.original_lines
        total_stats.original_bytes += stats.original_bytes
        total_stats.final_lines += stats.final_lines
        total_stats.final_bytes += stats.final_bytes
        total_stats.duplicates_removed += stats.duplicates_removed
        total_stats.boilerplate_removed += stats.boilerplate_removed
        total_stats.navigation_removed += stats.navigation_removed
        total_stats.bytes_saved += stats.bytes_saved
        total_stats.files_processed += stats.files_processed

    # Build report
    lines = [
        "=" * 70,
        "REFERENCE FILE DEDUPLICATION REPORT - PHASE 1 (Exact Deduplication)",
        "=" * 70,
        "",
        f"Files Processed: {total_stats.files_processed}",
        "",
        "BEFORE:",
        f"  Lines:  {total_stats.original_lines:>8,}",
        f"  Bytes:  {total_stats.original_bytes:>8,} ({total_stats.original_bytes / 1024:.1f} KB)",
        "",
        "AFTER:",
        f"  Lines:  {total_stats.final_lines:>8,}",
        f"  Bytes:  {total_stats.final_bytes:>8,} ({total_stats.final_bytes / 1024:.1f} KB)",
        "",
        "REMOVED:",
        f"  Exact duplicates:     {total_stats.duplicates_removed:>6,} paragraphs",
        f"  Boilerplate patterns: {total_stats.boilerplate_removed:>6,} paragraphs",
        f"  Navigation artifacts: {total_stats.navigation_removed:>6,} paragraphs",
        f"  Total lines saved:    {total_stats.lines_saved:>6,} lines",
        f"  Total bytes saved:    {total_stats.bytes_saved:>6,} bytes ({total_stats.bytes_saved / 1024:.1f} KB)",
        "",
        f"REDUCTION: {total_stats.reduction_percent:.1f}%",
        "",
        "=" * 70,
        "PER-FILE BREAKDOWN:",
        "=" * 70,
    ]

    # Per-file details
    for file_path, stats in sorted(stats_dict.items()):
        file_name = Path(file_path).name
        lines.extend([
            "",
            f"File: {file_name}",
            f"  Before: {stats.original_lines:>5,} lines ({stats.original_bytes / 1024:>6.1f} KB)",
            f"  After:  {stats.final_lines:>5,} lines ({stats.final_bytes / 1024:>6.1f} KB)",
            f"  Saved:  {stats.lines_saved:>5,} lines ({stats.bytes_saved / 1024:>6.1f} KB) - {stats.reduction_percent:.1f}%",
            f"  Removed: {stats.duplicates_removed} duplicates, {stats.boilerplate_removed} boilerplate, {stats.navigation_removed} navigation",
        ])

    lines.append("")
    lines.append("=" * 70)

    return '\n'.join(lines)


if __name__ == '__main__':
    import sys

    if len(sys.argv) < 2:
        print("Usage: python deduplicator.py <file_or_directory> [--dry-run]")
        sys.exit(1)

    path = Path(sys.argv[1])
    dry_run = '--dry-run' in sys.argv

    if path.is_file():
        stats = deduplicate_file(path, dry_run=dry_run)
        print(generate_dedup_report({str(path): stats}))
    elif path.is_dir():
        stats_dict = deduplicate_directory(path, dry_run=dry_run)
        print(generate_dedup_report(stats_dict))
    else:
        print(f"Error: {path} is not a file or directory")
        sys.exit(1)
