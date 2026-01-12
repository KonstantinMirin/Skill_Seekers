"""
Tests for Phase 1: Exact Deduplication System

Critical tests:
- test_no_information_loss: Ensures all unique content is preserved
- test_exact_deduplication: Verifies exact duplicates are removed
- test_boilerplate_removal: Tests known boilerplate pattern matching
- test_navigation_removal: Tests navigation artifact cleanup
"""

import pytest
import tempfile
from pathlib import Path
from typing import List

from skill_seekers.cli.deduplicator import (
    create_content_hash,
    extract_paragraphs,
    classify_boilerplate,
    deduplicate_exact,
    remove_boilerplate,
    remove_navigation,
    deduplicate_file,
    deduplicate_directory,
    generate_dedup_report,
    is_navigation_artifact,
    Paragraph,
    DedupStats
)


# Sample markdown content with duplicates
SAMPLE_WITH_DUPLICATES = """# Test Documentation

This is a unique paragraph about flexbox.

This is a unique paragraph about flexbox.

Learn more about flexbox in the CSS documentation.

## Grid Layout

This is a different paragraph about grid.

Learn more about grid in the CSS documentation.

Prefix a flex utility with a breakpoint variant like md: to only apply the utility at medium screen sizes and above.

Prefix a grid utility with a breakpoint variant like md: to only apply the utility at medium screen sizes and above.
"""


SAMPLE_WITH_BOILERPLATE = """# API Reference

The flex utility enables flexbox layout.

Learn more about flexbox in the CSS documentation.

The grid utility enables grid layout.

This is just a shorthand for flex: 1 1 0% that adds the flex-grow function.

For more information about layouts, see the layout documentation.
"""


SAMPLE_WITH_NAVIGATION = """Skip to content

Table of Contents

# Main Content

This is the actual documentation content.

On this page:

More content here.

Back to top
"""


class TestContentHashing:
    """Test content hash creation and normalization."""

    def test_create_content_hash_normalization(self):
        """Test that normalization works correctly."""
        text1 = "  This  is   a   test  "
        text2 = "this is a test"
        text3 = "**this** is a *test*"

        hash1 = create_content_hash(text1)
        hash2 = create_content_hash(text2)
        hash3 = create_content_hash(text3)

        # All should produce the same hash after normalization
        assert hash1 == hash2 == hash3

    def test_create_content_hash_different(self):
        """Test that different content produces different hashes."""
        text1 = "This is content A"
        text2 = "This is content B"

        hash1 = create_content_hash(text1)
        hash2 = create_content_hash(text2)

        assert hash1 != hash2

    def test_create_content_hash_markdown(self):
        """Test that markdown formatting is normalized."""
        text1 = "Use `flexbox` for layouts"
        text2 = "Use flexbox for layouts"

        hash1 = create_content_hash(text1)
        hash2 = create_content_hash(text2)

        assert hash1 == hash2


class TestParagraphExtraction:
    """Test paragraph extraction from markdown."""

    def test_extract_paragraphs_basic(self):
        """Test basic paragraph extraction."""
        content = """# Heading

Paragraph 1

Paragraph 2

## Subheading

Paragraph 3"""

        paragraphs = extract_paragraphs(content, "test.md")

        assert len(paragraphs) == 5  # 2 headings + 3 paragraphs
        assert paragraphs[0].content == "# Heading"
        assert paragraphs[1].content == "Paragraph 1"
        assert paragraphs[4].content == "Paragraph 3"

    def test_extract_paragraphs_code_blocks(self):
        """Test that code blocks are treated as single units."""
        content = """Text before

```python
def test():
    return True
```

Text after"""

        paragraphs = extract_paragraphs(content, "test.md")

        assert len(paragraphs) == 3
        assert "```python" in paragraphs[1].content
        assert "def test():" in paragraphs[1].content
        assert "```" in paragraphs[1].content

    def test_extract_paragraphs_line_tracking(self):
        """Test that line numbers are tracked correctly."""
        content = """Line 1

Line 3

Line 5"""

        paragraphs = extract_paragraphs(content, "test.md")

        assert paragraphs[0].line_start == 1
        assert paragraphs[0].line_end == 1
        assert paragraphs[1].line_start == 3
        assert paragraphs[2].line_start == 5


class TestBoilerplateClassification:
    """Test boilerplate pattern matching."""

    def test_classify_learn_more(self):
        """Test 'Learn more' pattern detection."""
        para = Paragraph(
            content="Learn more about flexbox in the CSS documentation.",
            normalized="learn more about flexbox in the css documentation.",
            content_hash="test",
            file_path="test.md",
            line_start=1,
            line_end=1
        )

        category = classify_boilerplate(para)
        assert category == 'boilerplate_learn_more'

    def test_classify_shorthand(self):
        """Test 'shorthand' pattern detection."""
        para = Paragraph(
            content="This is just a shorthand for flex: 1 1 0% that adds the flex-grow function",
            normalized="this is just a shorthand for flex: 1 1 0% that adds the flex-grow function",
            content_hash="test",
            file_path="test.md",
            line_start=1,
            line_end=1
        )

        category = classify_boilerplate(para)
        assert category == 'boilerplate_shorthand'

    def test_classify_responsive_pattern(self):
        """Test responsive design pattern detection."""
        para = Paragraph(
            content="Prefix a flex utility with a breakpoint variant like md: to apply",
            normalized="prefix a flex utility with a breakpoint variant like md: to apply",
            content_hash="test",
            file_path="test.md",
            line_start=1,
            line_end=1
        )

        category = classify_boilerplate(para)
        assert category == 'boilerplate_responsive'

    def test_classify_navigation(self):
        """Test navigation artifact detection."""
        para = Paragraph(
            content="Skip to content",
            normalized="skip to content",
            content_hash="test",
            file_path="test.md",
            line_start=1,
            line_end=1
        )

        category = classify_boilerplate(para)
        assert category == 'navigation'

    def test_classify_content(self):
        """Test that normal content is not classified as boilerplate."""
        para = Paragraph(
            content="This is normal documentation content about flexbox.",
            normalized="this is normal documentation content about flexbox.",
            content_hash="test",
            file_path="test.md",
            line_start=1,
            line_end=1
        )

        category = classify_boilerplate(para)
        assert category == 'content'


class TestExactDeduplication:
    """Test exact duplicate removal."""

    def test_deduplicate_exact_removes_duplicates(self):
        """Test that exact duplicates are removed."""
        paragraphs = extract_paragraphs(SAMPLE_WITH_DUPLICATES, "test.md")
        deduplicated, stats = deduplicate_exact(paragraphs)

        # Should remove at least one duplicate
        assert len(deduplicated) < len(paragraphs)
        assert stats.duplicates_removed > 0

    def test_deduplicate_exact_keeps_first(self):
        """Test that first occurrence is kept by default."""
        content = """Paragraph 1

Duplicate

Paragraph 2

Duplicate

Paragraph 3"""

        paragraphs = extract_paragraphs(content, "test.md")
        deduplicated, _ = deduplicate_exact(paragraphs, keep_first=True)

        # Find the duplicate paragraph
        duplicate_indices = [i for i, p in enumerate(deduplicated) if "Duplicate" in p.content]
        assert len(duplicate_indices) == 1  # Only one instance kept

    def test_deduplicate_exact_preserves_unique(self):
        """Test that unique paragraphs are preserved."""
        content = """Unique 1

Unique 2

Unique 3"""

        paragraphs = extract_paragraphs(content, "test.md")
        original_count = len(paragraphs)

        deduplicated, stats = deduplicate_exact(paragraphs)

        assert len(deduplicated) == original_count
        assert stats.duplicates_removed == 0


class TestBoilerplateRemoval:
    """Test boilerplate removal."""

    def test_remove_boilerplate(self):
        """Test that boilerplate paragraphs are removed."""
        paragraphs = extract_paragraphs(SAMPLE_WITH_BOILERPLATE, "test.md")

        # Classify paragraphs
        for para in paragraphs:
            para.category = classify_boilerplate(para)

        filtered, removed_count = remove_boilerplate(paragraphs)

        assert removed_count > 0
        assert len(filtered) < len(paragraphs)

        # Verify no boilerplate remains
        for para in filtered:
            assert not para.category.startswith('boilerplate_')

    def test_remove_navigation(self):
        """Test that navigation artifacts are removed."""
        paragraphs = extract_paragraphs(SAMPLE_WITH_NAVIGATION, "test.md")

        # Classify paragraphs
        for para in paragraphs:
            para.category = classify_boilerplate(para)

        filtered, removed_count = remove_navigation(paragraphs)

        assert removed_count > 0
        assert len(filtered) < len(paragraphs)

        # Verify no navigation remains
        for para in filtered:
            assert para.category != 'navigation'


class TestFileDeduplication:
    """Test file-level deduplication."""

    def test_deduplicate_file_reduces_size(self):
        """Test that deduplication reduces file size."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(SAMPLE_WITH_DUPLICATES)
            temp_file = Path(f.name)

        try:
            stats = deduplicate_file(temp_file, dry_run=False, create_backup=True)

            assert stats.bytes_saved > 0
            assert stats.reduction_percent > 0
            assert stats.duplicates_removed > 0

            # Check backup was created
            backup_path = Path(str(temp_file) + '.original')
            assert backup_path.exists()

            # Cleanup
            backup_path.unlink()

        finally:
            temp_file.unlink()

    def test_deduplicate_file_dry_run(self):
        """Test that dry run doesn't modify file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(SAMPLE_WITH_DUPLICATES)
            temp_file = Path(f.name)

        try:
            original_content = temp_file.read_text()
            stats = deduplicate_file(temp_file, dry_run=True)

            # File should not be modified
            assert temp_file.read_text() == original_content

            # Stats should still be computed
            assert stats.duplicates_removed > 0

        finally:
            temp_file.unlink()


class TestNoInformationLoss:
    """CRITICAL: Test that no unique information is lost during deduplication."""

    def test_no_information_loss_simple(self):
        """Test that all unique sentences are preserved (simple case)."""
        content = """# Documentation

Unique sentence 1.

Unique sentence 2.

Unique sentence 1.

Unique sentence 3.
"""

        # Extract unique sentences from original
        original_unique = set(
            line.strip()
            for line in content.split('\n')
            if line.strip() and not line.strip().startswith('#')
        )

        # Deduplicate
        paragraphs = extract_paragraphs(content, "test.md")
        for para in paragraphs:
            para.category = classify_boilerplate(para)

        deduplicated, _ = deduplicate_exact(paragraphs)
        deduplicated, _ = remove_boilerplate(deduplicated)

        # Extract sentences from deduplicated
        dedup_sentences = set()
        for para in deduplicated:
            for line in para.content.split('\n'):
                if line.strip() and not line.strip().startswith('#'):
                    dedup_sentences.add(line.strip())

        # Verify all unique sentences are preserved
        for sentence in original_unique:
            assert sentence in dedup_sentences, f"Lost unique sentence: {sentence}"

    def test_no_information_loss_with_boilerplate(self):
        """Test that unique content is preserved even when removing boilerplate."""
        content = SAMPLE_WITH_BOILERPLATE

        # Extract unique content (non-boilerplate) from original
        original_unique_content = [
            "The flex utility enables flexbox layout.",
            "The grid utility enables grid layout.",
        ]

        # Deduplicate
        paragraphs = extract_paragraphs(content, "test.md")
        for para in paragraphs:
            para.category = classify_boilerplate(para)

        deduplicated, _ = remove_boilerplate(paragraphs)

        # Verify all unique content is preserved
        dedup_content = ' '.join(p.content for p in deduplicated)
        for unique_item in original_unique_content:
            assert unique_item in dedup_content, f"Lost unique content: {unique_item}"


class TestDirectoryDeduplication:
    """Test directory-level deduplication."""

    def test_deduplicate_directory(self):
        """Test deduplication across multiple files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_dir = Path(tmpdir)

            # Create test files
            (temp_dir / "file1.md").write_text(SAMPLE_WITH_DUPLICATES)
            (temp_dir / "file2.md").write_text(SAMPLE_WITH_BOILERPLATE)

            # Deduplicate directory
            stats_dict = deduplicate_directory(temp_dir, pattern="*.md", dry_run=False)

            assert len(stats_dict) == 2  # Both files processed
            for stats in stats_dict.values():
                assert stats.bytes_saved > 0


class TestReportGeneration:
    """Test deduplication report generation."""

    def test_generate_dedup_report(self):
        """Test that report is generated correctly."""
        stats = DedupStats(
            original_lines=1000,
            original_bytes=50000,
            final_lines=850,
            final_bytes=42500,
            duplicates_removed=50,
            boilerplate_removed=30,
            navigation_removed=10,
            bytes_saved=7500,
            files_processed=1
        )

        stats_dict = {"test.md": stats}
        report = generate_dedup_report(stats_dict)

        assert "DEDUPLICATION REPORT" in report
        assert "1,000" in report  # Original lines (comma-formatted)
        assert "850" in report   # Final lines
        assert "15.0%" in report  # Reduction percent


class TestNavigationArtifacts:
    """Test navigation artifact detection."""

    def test_is_navigation_artifact_skip_to_content(self):
        """Test 'Skip to content' detection."""
        assert is_navigation_artifact("Skip to content")
        assert is_navigation_artifact("  Skip to content  ")

    def test_is_navigation_artifact_table_of_contents(self):
        """Test 'Table of Contents' detection."""
        assert is_navigation_artifact("Table of Contents")
        assert is_navigation_artifact("Table of contents")

    def test_is_navigation_artifact_back_to_top(self):
        """Test 'Back to top' detection."""
        assert is_navigation_artifact("Back to top")
        assert is_navigation_artifact("← Previous Section")
        assert is_navigation_artifact("→ Next Section")

    def test_is_navigation_artifact_not_navigation(self):
        """Test that normal content is not classified as navigation."""
        assert not is_navigation_artifact("This is normal content")
        assert not is_navigation_artifact("The table shows the results")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
