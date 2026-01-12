#!/usr/bin/env python3
"""
Tests for skill validator module.

Tests both structural validation (agentskills-style) and
content quality validation (agent-sdk-dev style).
"""

import pytest
from pathlib import Path
import tempfile
import shutil

from skill_seekers.cli.validator import (
    validate,
    validate_metadata,
    validate_simple,
    VerificationReport,
    _validate_name,
    _validate_description,
    _validate_version,
    _validate_compatibility,
    _validate_frontmatter_fields,
    _validate_body_structure,
    _validate_references
)


@pytest.fixture
def temp_skill_dir():
    """Create a temporary skill directory."""
    temp_dir = tempfile.mkdtemp()
    skill_dir = Path(temp_dir) / "test-skill"
    skill_dir.mkdir()

    yield skill_dir

    # Cleanup
    shutil.rmtree(temp_dir)


@pytest.fixture
def valid_skill(temp_skill_dir):
    """Create a valid skill for testing."""
    # Create SKILL.md with valid frontmatter and content
    skill_md = temp_skill_dir / "SKILL.md"
    skill_md.write_text("""---
name: test-skill
description: Use this skill when working with test frameworks and unit testing
version: 1.0.0
---

# Test Skill

Use this skill when the user asks about testing frameworks.

## Quick Reference

Common testing patterns:

```python
import pytest

def test_example():
    assert 1 + 1 == 2
```

```javascript
describe('Example', () => {
  it('should pass', () => {
    expect(1 + 1).toBe(2);
  });
});
```

```go
func TestExample(t *testing.T) {
    result := 1 + 1
    if result != 2 {
        t.Errorf("Expected 2, got %d", result)
    }
}
```

## Common Patterns

- Test organization
- Mocking and stubbing
- Assertions
- Fixtures and setup

## Navigation

See [references/index.md](references/index.md) for complete documentation.
""")

    # Create references directory
    refs_dir = temp_skill_dir / "references"
    refs_dir.mkdir()

    # Create index.md
    index_md = refs_dir / "index.md"
    index_md.write_text("""# Test Framework Documentation

## Categories

- Getting Started
- API Reference
- Examples
""")

    # Create another reference file
    api_md = refs_dir / "api.md"
    api_md.write_text("""# API Reference

Testing API documentation.
""")

    return temp_skill_dir


class TestNameValidation:
    """Test name field validation."""

    def test_valid_name(self, temp_skill_dir):
        """Test valid skill names."""
        report = VerificationReport()
        _validate_name("test-skill", temp_skill_dir, report)

        assert len(report.critical_issues) == 0
        assert "valid" in " ".join(report.passed_checks).lower()

    def test_empty_name(self, temp_skill_dir):
        """Test empty name."""
        report = VerificationReport()
        _validate_name("", temp_skill_dir, report)

        assert len(report.critical_issues) > 0
        assert any("empty" in issue.lower() for issue in report.critical_issues)

    def test_uppercase_name(self, temp_skill_dir):
        """Test uppercase in name."""
        report = VerificationReport()
        _validate_name("Test-Skill", temp_skill_dir, report)

        assert len(report.critical_issues) > 0
        assert any("lowercase" in issue.lower() for issue in report.critical_issues)

    def test_leading_hyphen(self, temp_skill_dir):
        """Test name with leading hyphen."""
        report = VerificationReport()
        _validate_name("-test-skill", temp_skill_dir, report)

        assert len(report.critical_issues) > 0
        assert any("hyphen" in issue.lower() for issue in report.critical_issues)

    def test_consecutive_hyphens(self, temp_skill_dir):
        """Test name with consecutive hyphens."""
        report = VerificationReport()
        _validate_name("test--skill", temp_skill_dir, report)

        assert len(report.critical_issues) > 0
        assert any("consecutive" in issue.lower() for issue in report.critical_issues)

    def test_invalid_characters(self, temp_skill_dir):
        """Test name with invalid characters."""
        report = VerificationReport()
        _validate_name("test_skill", temp_skill_dir, report)

        assert len(report.critical_issues) > 0

    def test_too_long_name(self, temp_skill_dir):
        """Test name exceeding length limit."""
        report = VerificationReport()
        long_name = "a" * 100
        _validate_name(long_name, temp_skill_dir, report)

        assert len(report.critical_issues) > 0
        assert any("64" in issue for issue in report.critical_issues)


class TestDescriptionValidation:
    """Test description field validation."""

    def test_valid_description(self):
        """Test valid description."""
        report = VerificationReport()
        _validate_description("Use this skill when working with React", report)

        assert len(report.critical_issues) == 0

    def test_empty_description(self):
        """Test empty description."""
        report = VerificationReport()
        _validate_description("", report)

        assert len(report.critical_issues) > 0
        assert any("empty" in issue.lower() for issue in report.critical_issues)

    def test_second_person_description(self):
        """Test description with second person."""
        report = VerificationReport()
        _validate_description("You should use this skill when working with React", report)

        assert len(report.warnings) > 0
        assert any("third person" in warning.lower() for warning in report.warnings)

    def test_missing_trigger_phrase(self):
        """Test description without trigger phrases."""
        report = VerificationReport()
        _validate_description("React is a JavaScript library", report)

        assert len(report.warnings) > 0
        assert any("when" in warning.lower() for warning in report.warnings)

    def test_too_long_description(self):
        """Test description exceeding length limit."""
        report = VerificationReport()
        long_desc = "a" * 2000
        _validate_description(long_desc, report)

        assert len(report.critical_issues) > 0
        assert any("1024" in issue for issue in report.critical_issues)


class TestVersionValidation:
    """Test version field validation."""

    def test_valid_version(self):
        """Test valid semantic version."""
        report = VerificationReport()
        _validate_version("1.0.0", report)

        assert len(report.critical_issues) == 0
        assert any("valid" in check.lower() for check in report.passed_checks)

    def test_missing_version(self):
        """Test missing version field."""
        report = VerificationReport()
        _validate_version(None, report)

        assert len(report.warnings) > 0
        assert any("missing" in warning.lower() for warning in report.warnings)

    def test_invalid_version_format(self):
        """Test invalid version format."""
        report = VerificationReport()
        _validate_version("v1.0", report)

        assert len(report.warnings) > 0
        assert any("semantic" in warning.lower() for warning in report.warnings)


class TestFrontmatterValidation:
    """Test frontmatter structure validation."""

    def test_valid_frontmatter(self, temp_skill_dir):
        """Test valid frontmatter."""
        metadata = {
            'name': 'test-skill',
            'description': 'Use this skill when testing',
            'version': '1.0.0'
        }
        report = VerificationReport()
        _validate_frontmatter_fields(metadata, report)

        assert len(report.critical_issues) == 0

    def test_missing_required_fields(self, temp_skill_dir):
        """Test missing required fields."""
        metadata = {'name': 'test-skill'}
        report = VerificationReport()
        _validate_frontmatter_fields(metadata, report)

        assert len(report.critical_issues) > 0
        assert any("description" in issue.lower() for issue in report.critical_issues)

    def test_unexpected_fields(self, temp_skill_dir):
        """Test unexpected frontmatter fields."""
        metadata = {
            'name': 'test-skill',
            'description': 'Test description',
            'unexpected_field': 'value'
        }
        report = VerificationReport()
        _validate_frontmatter_fields(metadata, report)

        assert len(report.warnings) > 0
        assert any("unexpected" in warning.lower() for warning in report.warnings)


class TestBodyValidation:
    """Test SKILL.md body content validation."""

    def test_valid_body(self):
        """Test valid body content."""
        body = """# Test Skill

## Quick Reference

```python
def test():
    pass
```

```javascript
test();
```

```go
func test() {}
```

## Navigation

See references/
"""
        report = VerificationReport()
        _validate_body_structure(body, report)

        assert len(report.critical_issues) == 0

    def test_empty_body(self):
        """Test empty body."""
        report = VerificationReport()
        _validate_body_structure("", report)

        assert len(report.critical_issues) > 0
        assert any("empty" in issue.lower() for issue in report.critical_issues)

    def test_second_person_in_body(self):
        """Test body with second person."""
        body = "You should use this when you need testing."
        report = VerificationReport()
        _validate_body_structure(body, report)

        assert len(report.warnings) > 0
        assert any("second person" in warning.lower() for warning in report.warnings)

    def test_no_code_examples(self):
        """Test body without code examples."""
        body = "# Test\n\nNo code here."
        report = VerificationReport()
        _validate_body_structure(body, report)

        assert len(report.critical_issues) > 0
        assert any("code example" in issue.lower() for issue in report.critical_issues)

    def test_too_few_examples(self):
        """Test body with too few examples."""
        body = """# Test

```python
test()
```
"""
        report = VerificationReport()
        _validate_body_structure(body, report)

        assert len(report.warnings) > 0

    def test_too_many_examples(self):
        """Test body with too many examples."""
        body = "# Test\n\n" + "```python\ntest()\n```\n" * 20
        report = VerificationReport()
        _validate_body_structure(body, report)

        assert len(report.warnings) > 0

    def test_missing_quick_reference(self):
        """Test body without quick reference section."""
        body = """# Test

```python
test()
```

```javascript
test();
```

```go
test()
```
"""
        report = VerificationReport()
        _validate_body_structure(body, report)

        assert len(report.warnings) > 0
        assert any("quick reference" in warning.lower() for warning in report.warnings)


class TestReferencesValidation:
    """Test reference files validation."""

    def test_valid_references(self, valid_skill):
        """Test valid references directory."""
        body = "See [references/index.md](references/index.md)"
        report = VerificationReport()
        _validate_references(valid_skill, body, report)

        assert len(report.critical_issues) == 0
        assert any("index.md" in check for check in report.passed_checks)

    def test_missing_references_dir(self, temp_skill_dir):
        """Test missing references directory."""
        body = ""
        report = VerificationReport()
        _validate_references(temp_skill_dir, body, report)

        assert len(report.warnings) > 0
        assert any("not found" in warning.lower() for warning in report.warnings)

    def test_broken_reference_links(self, valid_skill):
        """Test broken reference links."""
        body = "[broken link](references/nonexistent.md)"
        report = VerificationReport()
        _validate_references(valid_skill, body, report)

        assert len(report.critical_issues) > 0
        assert any("broken" in issue.lower() for issue in report.critical_issues)


class TestFullValidation:
    """Test complete skill validation."""

    def test_valid_skill(self, valid_skill):
        """Test validation of a completely valid skill."""
        report = validate(valid_skill)

        assert report.status in ['PASS', 'PASS WITH WARNINGS']
        assert len(report.critical_issues) == 0

    def test_skill_md_path(self, valid_skill):
        """Test validation with SKILL.md file path."""
        skill_md = valid_skill / "SKILL.md"
        report = validate(skill_md)

        assert report.status in ['PASS', 'PASS WITH WARNINGS']

    def test_nonexistent_directory(self):
        """Test validation of nonexistent directory."""
        report = validate(Path("/nonexistent/path"))

        assert report.status == 'FAIL'
        assert len(report.critical_issues) > 0

    def test_missing_skill_md(self, temp_skill_dir):
        """Test validation without SKILL.md."""
        report = validate(temp_skill_dir)

        assert report.status == 'FAIL'
        assert any("SKILL.md" in issue for issue in report.critical_issues)

    def test_invalid_frontmatter(self, temp_skill_dir):
        """Test skill with invalid frontmatter."""
        skill_md = temp_skill_dir / "SKILL.md"
        skill_md.write_text("""---
name: INVALID-NAME
---

Body content
""")

        report = validate(temp_skill_dir)

        assert report.status == 'FAIL'
        assert len(report.critical_issues) > 0

    def test_simple_validation(self, valid_skill):
        """Test simple validation interface."""
        errors = validate_simple(valid_skill)

        assert len(errors) == 0

    def test_simple_validation_with_errors(self, temp_skill_dir):
        """Test simple validation with errors."""
        skill_md = temp_skill_dir / "SKILL.md"
        skill_md.write_text("""---
name: INVALID
---

No code
""")

        errors = validate_simple(temp_skill_dir)

        assert len(errors) > 0


class TestVerificationReport:
    """Test VerificationReport class."""

    def test_initial_status(self):
        """Test initial status is PASS."""
        report = VerificationReport()
        assert report.status == 'PASS'

    def test_add_critical_changes_status(self):
        """Test adding critical issue changes status to FAIL."""
        report = VerificationReport()
        report.add_critical("Critical error")

        assert report.status == 'FAIL'
        assert len(report.critical_issues) == 1

    def test_add_warning_changes_status(self):
        """Test adding warning changes status."""
        report = VerificationReport()
        report.add_warning("Warning message")

        assert report.status == 'PASS WITH WARNINGS'
        assert len(report.warnings) == 1

    def test_critical_overrides_warning(self):
        """Test critical issue overrides warning status."""
        report = VerificationReport()
        report.add_warning("Warning")
        report.add_critical("Critical")

        assert report.status == 'FAIL'

    def test_report_string_format(self):
        """Test report string formatting."""
        report = VerificationReport()
        report.summary = "Test summary"
        report.add_passed("Check passed")
        report.add_warning("Warning message")
        report.add_critical("Critical issue")
        report.add_recommendation("Recommendation")

        output = str(report)

        assert "Test summary" in output
        assert "Check passed" in output
        assert "Warning message" in output
        assert "Critical issue" in output
        assert "Recommendation" in output
        assert "FAIL" in output


class TestMetadataValidation:
    """Test metadata-only validation."""

    def test_valid_metadata(self, temp_skill_dir):
        """Test valid metadata validation."""
        metadata = {
            'name': 'test-skill',
            'description': 'Use this skill when testing',
            'version': '1.0.0'
        }

        report = validate_metadata(metadata, temp_skill_dir)

        assert report.status in ['PASS', 'PASS WITH WARNINGS']

    def test_invalid_metadata(self, temp_skill_dir):
        """Test invalid metadata validation."""
        metadata = {
            'name': 'INVALID-NAME',
            'description': ''
        }

        report = validate_metadata(metadata, temp_skill_dir)

        assert report.status == 'FAIL'
        assert len(report.critical_issues) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
