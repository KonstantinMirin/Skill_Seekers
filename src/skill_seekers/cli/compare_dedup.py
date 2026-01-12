#!/usr/bin/env python3
"""
Compare reference files before and after deduplication.

This script helps evaluate the quality of deduplication by:
1. Comparing file sizes (bytes and lines)
2. Showing content removed (what was deduplicated)
3. Verifying no unique content was lost
4. Generating side-by-side diffs

Usage:
    python3 -m skill_seekers.cli.compare_dedup output/tailwind/references/
"""

import argparse
import sys
from pathlib import Path
from typing import List, Tuple, Dict, Set
import difflib
from collections import Counter


def extract_unique_sentences(text: str) -> Set[str]:
    """Extract unique non-empty sentences from text."""
    # Split on common sentence boundaries
    import re
    sentences = re.split(r'[.!?\n]+', text)

    # Normalize and filter
    unique = set()
    for sent in sentences:
        normalized = sent.strip().lower()
        if normalized and len(normalized) > 10:  # Skip very short fragments
            unique.add(normalized)

    return unique


def compare_files(original: Path, current: Path) -> Dict:
    """Compare original and deduplicated files."""
    # Read files
    original_text = original.read_text(encoding='utf-8')
    current_text = current.read_text(encoding='utf-8')

    # Basic metrics
    original_bytes = len(original_text.encode('utf-8'))
    current_bytes = len(current_text.encode('utf-8'))
    bytes_saved = original_bytes - current_bytes
    percent_saved = (bytes_saved / original_bytes * 100) if original_bytes > 0 else 0

    original_lines = len(original_text.splitlines())
    current_lines = len(current_text.splitlines())
    lines_saved = original_lines - current_lines

    # Content analysis
    original_sentences = extract_unique_sentences(original_text)
    current_sentences = extract_unique_sentences(current_text)

    # Check for information loss
    lost_sentences = original_sentences - current_sentences
    new_sentences = current_sentences - original_sentences  # Reference notes, etc.

    # Find removed content (in original but not in current)
    diff = difflib.unified_diff(
        original_text.splitlines(keepends=True),
        current_text.splitlines(keepends=True),
        fromfile=str(original),
        tofile=str(current),
        lineterm=''
    )

    removed_lines = []
    added_lines = []
    for line in diff:
        if line.startswith('-') and not line.startswith('---'):
            removed_lines.append(line[1:])
        elif line.startswith('+') and not line.startswith('+++'):
            added_lines.append(line[1:])

    return {
        'original_bytes': original_bytes,
        'current_bytes': current_bytes,
        'bytes_saved': bytes_saved,
        'percent_saved': percent_saved,
        'original_lines': original_lines,
        'current_lines': current_lines,
        'lines_saved': lines_saved,
        'original_sentences': len(original_sentences),
        'current_sentences': len(current_sentences),
        'lost_sentences': lost_sentences,
        'new_sentences': new_sentences,
        'removed_lines': removed_lines,
        'added_lines': added_lines,
    }


def format_bytes(bytes_val: int) -> str:
    """Format bytes as human-readable string."""
    for unit in ['B', 'KB', 'MB']:
        if bytes_val < 1024.0:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024.0
    return f"{bytes_val:.1f} GB"


def print_comparison_report(comparisons: Dict[str, Dict]) -> None:
    """Print detailed comparison report."""
    print("\n" + "=" * 80)
    print("DEDUPLICATION EVALUATION REPORT")
    print("=" * 80)

    # Overall statistics
    total_original_bytes = sum(c['original_bytes'] for c in comparisons.values())
    total_current_bytes = sum(c['current_bytes'] for c in comparisons.values())
    total_bytes_saved = sum(c['bytes_saved'] for c in comparisons.values())
    total_percent_saved = (total_bytes_saved / total_original_bytes * 100) if total_original_bytes > 0 else 0

    total_original_lines = sum(c['original_lines'] for c in comparisons.values())
    total_current_lines = sum(c['current_lines'] for c in comparisons.values())
    total_lines_saved = sum(c['lines_saved'] for c in comparisons.values())

    print(f"\nOverall Statistics:")
    print(f"  Files processed:     {len(comparisons)}")
    print(f"  Original size:       {format_bytes(total_original_bytes)} ({total_original_lines:,} lines)")
    print(f"  Current size:        {format_bytes(total_current_bytes)} ({total_current_lines:,} lines)")
    print(f"  Reduction:           {format_bytes(total_bytes_saved)} ({total_bytes_saved / total_original_bytes * 100:.1f}%)")
    print(f"  Lines removed:       {total_lines_saved:,} ({total_lines_saved / total_original_lines * 100:.1f}%)")

    # Per-file breakdown
    print(f"\nPer-File Breakdown:")
    print(f"{'File':<30} {'Original':<15} {'Current':<15} {'Saved':<15} {'% Saved':<10}")
    print("-" * 85)

    for filename, stats in sorted(comparisons.items()):
        print(f"{filename:<30} {format_bytes(stats['original_bytes']):<15} "
              f"{format_bytes(stats['current_bytes']):<15} "
              f"{format_bytes(stats['bytes_saved']):<15} "
              f"{stats['percent_saved']:.1f}%")

    # Information loss check
    print(f"\nInformation Loss Analysis:")
    total_lost = sum(len(c['lost_sentences']) for c in comparisons.values())

    if total_lost == 0:
        print("  ✅ NO INFORMATION LOSS DETECTED - All unique content preserved!")
    else:
        print(f"  ⚠️  WARNING: {total_lost} unique sentences may have been lost:")
        for filename, stats in comparisons.items():
            if stats['lost_sentences']:
                print(f"\n  {filename}:")
                for sent in list(stats['lost_sentences'])[:5]:  # Show first 5
                    print(f"    - {sent[:80]}...")
                if len(stats['lost_sentences']) > 5:
                    print(f"    ... and {len(stats['lost_sentences']) - 5} more")

    # Reference notes added
    total_new = sum(len(c['new_sentences']) for c in comparisons.values())
    print(f"\n  New content added (reference notes, etc.): {total_new} sentences")

    print("\n" + "=" * 80)


def print_sample_removals(comparisons: Dict[str, Dict], max_samples: int = 5) -> None:
    """Print sample of removed content for manual review."""
    print("\n" + "=" * 80)
    print("SAMPLE REMOVED CONTENT (for manual review)")
    print("=" * 80)

    for filename, stats in list(comparisons.items())[:max_samples]:
        if stats['removed_lines']:
            print(f"\n{filename}:")
            print("-" * 80)
            # Show first 10 removed lines
            for line in stats['removed_lines'][:10]:
                print(f"  - {line.strip()}")
            if len(stats['removed_lines']) > 10:
                print(f"  ... and {len(stats['removed_lines']) - 10} more lines")

    print("\n" + "=" * 80)


def main():
    parser = argparse.ArgumentParser(description='Compare reference files before and after deduplication')
    parser.add_argument('references_dir', type=Path,
                       help='Path to references directory (e.g., output/tailwind/references/)')
    parser.add_argument('--show-samples', action='store_true',
                       help='Show sample removed content for manual review')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Show detailed diff for each file')

    args = parser.parse_args()

    if not args.references_dir.exists():
        print(f"❌ Error: Directory not found: {args.references_dir}")
        return 1

    # Find all .original files
    original_files = list(args.references_dir.glob("*.original"))

    if not original_files:
        print(f"❌ No .original files found in {args.references_dir}")
        print("   Deduplication must be run first to create backups.")
        return 1

    print(f"Found {len(original_files)} original files for comparison")

    # Compare each file
    comparisons = {}
    for original_file in original_files:
        # Get current file (remove .original extension)
        current_file = original_file.parent / original_file.stem

        if not current_file.exists():
            print(f"⚠️  Warning: Current file not found: {current_file}")
            continue

        print(f"Comparing {current_file.name}...")
        comparisons[current_file.name] = compare_files(original_file, current_file)

    # Print report
    print_comparison_report(comparisons)

    if args.show_samples:
        print_sample_removals(comparisons)

    # Detailed diffs
    if args.verbose:
        print("\n" + "=" * 80)
        print("DETAILED DIFFS")
        print("=" * 80)

        for original_file in original_files:
            current_file = original_file.parent / original_file.stem
            if current_file.exists():
                print(f"\n{current_file.name}:")
                print("-" * 80)

                original_text = original_file.read_text(encoding='utf-8')
                current_text = current_file.read_text(encoding='utf-8')

                diff = difflib.unified_diff(
                    original_text.splitlines(keepends=True),
                    current_text.splitlines(keepends=True),
                    fromfile=str(original_file.name),
                    tofile=str(current_file.name),
                    lineterm=''
                )

                print(''.join(diff))

    return 0


if __name__ == '__main__':
    sys.exit(main())
