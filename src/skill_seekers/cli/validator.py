#!/usr/bin/env python3
"""
Skill Validation Module

Validates SKILL.md files for structural correctness and content quality.
Inspired by agentskills validator and Anthropic agent-sdk-dev best practices.
"""

import re
import unicodedata
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
import frontmatter


# Validation constants (from agentskills)
MAX_SKILL_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
MAX_COMPATIBILITY_LENGTH = 500

# Skill Seekers specific constants
MAX_SKILL_BODY_LENGTH = 50000  # ~500 lines at 100 chars/line
MIN_CODE_EXAMPLES = 3
MAX_CODE_EXAMPLES = 15
MIN_EXAMPLE_LINES = 3
MAX_EXAMPLE_LINES = 50

# Allowed frontmatter fields
ALLOWED_FRONTMATTER_FIELDS = {
    'name',
    'description',
    'version',
    'license',
    'allowed-tools',
    'metadata',
    'compatibility',
    'skill_seekers_version',
    'created_date'
}

# Required frontmatter fields
REQUIRED_FRONTMATTER_FIELDS = {'name', 'description'}


@dataclass
class VerificationReport:
    """Structured verification report for skill validation."""
    status: str = 'PASS'  # PASS, PASS WITH WARNINGS, FAIL
    summary: str = ''
    critical_issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    passed_checks: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    def add_critical(self, message: str):
        """Add a critical issue (causes FAIL status)."""
        self.critical_issues.append(message)
        self.status = 'FAIL'  # Always set to FAIL on critical issues

    def add_warning(self, message: str):
        """Add a warning (causes PASS WITH WARNINGS status)."""
        self.warnings.append(message)
        if self.status == 'PASS':
            self.status = 'PASS WITH WARNINGS'

    def add_passed(self, message: str):
        """Add a passed check."""
        self.passed_checks.append(message)

    def add_recommendation(self, message: str):
        """Add a recommendation for improvement."""
        self.recommendations.append(message)

    def __str__(self) -> str:
        """Format the verification report."""
        lines = []
        lines.append(f"\n{'='*60}")
        lines.append(f"Overall Status: {self.status}")
        lines.append(f"{'='*60}\n")

        if self.summary:
            lines.append(f"Summary: {self.summary}\n")

        if self.critical_issues:
            lines.append("Critical Issues:")
            for issue in self.critical_issues:
                lines.append(f"  ✗ {issue}")
            lines.append("")

        if self.warnings:
            lines.append("Warnings:")
            for warning in self.warnings:
                lines.append(f"  ⚠ {warning}")
            lines.append("")

        if self.passed_checks:
            lines.append("Passed Checks:")
            for check in self.passed_checks:
                lines.append(f"  ✓ {check}")
            lines.append("")

        if self.recommendations:
            lines.append("Recommendations:")
            for rec in self.recommendations:
                lines.append(f"  → {rec}")
            lines.append("")

        lines.append(f"{'='*60}\n")
        return '\n'.join(lines)


def _normalize_name(name: str) -> str:
    """Normalize skill name using NFKC Unicode normalization."""
    return unicodedata.normalize('NFKC', name)


def _validate_name(name: Any, skill_dir: Path, report: VerificationReport) -> None:
    """
    Validate skill name field.

    Rules (from agentskills):
    - Must be non-empty string
    - Normalized using NFKC
    - Max 64 characters
    - Lowercase only
    - No leading/trailing hyphens
    - No consecutive hyphens
    - Only alphanumeric + hyphens
    - Must match directory name
    """
    if not isinstance(name, str):
        report.add_critical("Name must be a string")
        return

    if not name.strip():
        report.add_critical("Name cannot be empty")
        return

    normalized = _normalize_name(name)

    if len(normalized) > MAX_SKILL_NAME_LENGTH:
        report.add_critical(f"Name exceeds {MAX_SKILL_NAME_LENGTH} characters")

    if normalized != normalized.lower():
        report.add_critical("Name must be lowercase")

    if normalized.startswith('-') or normalized.endswith('-'):
        report.add_critical("Name cannot start or end with hyphens")

    if '--' in normalized:
        report.add_critical("Name cannot contain consecutive hyphens")

    if not re.match(r'^[a-z0-9-]+$', normalized):
        report.add_critical("Name must contain only lowercase letters, numbers, and hyphens")

    # Check directory name matches
    dir_name = skill_dir.name
    if dir_name != normalized:
        report.add_warning(f"Directory name '{dir_name}' doesn't match skill name '{normalized}'")

    if not report.critical_issues:
        report.add_passed(f"Name '{normalized}' is valid")


def _validate_description(description: Any, report: VerificationReport) -> None:
    """
    Validate description field.

    Rules:
    - Required field
    - Must be non-empty string
    - Max 1024 characters
    - Should use third person
    - Should have trigger phrases
    """
    if not isinstance(description, str):
        report.add_critical("Description must be a string")
        return

    if not description.strip():
        report.add_critical("Description cannot be empty")
        return

    if len(description) > MAX_DESCRIPTION_LENGTH:
        report.add_critical(f"Description exceeds {MAX_DESCRIPTION_LENGTH} characters")

    # Check for third person (should not start with "You" or contain "you should")
    lower_desc = description.lower()
    if lower_desc.startswith('you ') or 'you should' in lower_desc or 'you can' in lower_desc:
        report.add_warning("Description should use third person (avoid 'you')")
        report.add_recommendation("Rewrite description to use third person: 'Use this skill when...' instead of 'You should use...'")

    # Check for trigger phrases (should explain WHEN to use the skill)
    trigger_indicators = ['when', 'for', 'to help', 'use this', 'provides', 'enables']
    has_trigger = any(indicator in lower_desc for indicator in trigger_indicators)

    if not has_trigger:
        report.add_warning("Description should explain WHEN to use this skill")
        report.add_recommendation("Add trigger phrases like 'Use this skill when...', 'For working with...', etc.")

    if not report.critical_issues:
        report.add_passed("Description is valid")


def _validate_version(version: Any, report: VerificationReport) -> None:
    """Validate version field (optional but recommended)."""
    if version is None:
        report.add_warning("Version field is missing (recommended)")
        report.add_recommendation("Add version field in frontmatter (e.g., version: 1.0.0)")
        return

    if not isinstance(version, str):
        report.add_critical("Version must be a string")
        return

    # Check for semantic versioning pattern
    semver_pattern = r'^\d+\.\d+\.\d+$'
    if not re.match(semver_pattern, version):
        report.add_warning("Version should follow semantic versioning (e.g., 1.0.0)")
    else:
        report.add_passed(f"Version '{version}' is valid")


def _validate_compatibility(compatibility: Any, report: VerificationReport) -> None:
    """Validate compatibility field (optional)."""
    if compatibility is None:
        return  # Optional field

    if not isinstance(compatibility, str):
        report.add_critical("Compatibility must be a string")
        return

    if len(compatibility) > MAX_COMPATIBILITY_LENGTH:
        report.add_critical(f"Compatibility exceeds {MAX_COMPATIBILITY_LENGTH} characters")
    else:
        report.add_passed("Compatibility field is valid")


def _validate_frontmatter_fields(metadata: Dict[str, Any], report: VerificationReport) -> None:
    """
    Validate frontmatter structure and fields.

    Rules:
    - Only allowed fields
    - All required fields present
    """
    # Check for required fields
    for required_field in REQUIRED_FRONTMATTER_FIELDS:
        if required_field not in metadata:
            report.add_critical(f"Required field '{required_field}' is missing from frontmatter")

    # Check for unexpected fields
    unexpected_fields = set(metadata.keys()) - ALLOWED_FRONTMATTER_FIELDS
    if unexpected_fields:
        sorted_unexpected = sorted(unexpected_fields)
        report.add_warning(f"Unexpected frontmatter fields: {', '.join(sorted_unexpected)}")
        report.add_recommendation("Remove unexpected fields or update validator if they are intentional")

    if not unexpected_fields and all(field in metadata for field in REQUIRED_FRONTMATTER_FIELDS):
        report.add_passed("Frontmatter structure is valid")


def _validate_body_structure(body: str, report: VerificationReport) -> None:
    """
    Validate SKILL.md body content.

    Rules:
    - Appropriate length (<50K chars)
    - Has code examples
    - Has quick reference section
    - Uses imperative/infinitive form (not second person)
    """
    if not body.strip():
        report.add_critical("SKILL.md body is empty")
        return

    # Check body length
    if len(body) > MAX_SKILL_BODY_LENGTH:
        report.add_warning(f"Body length ({len(body)} chars) exceeds recommended limit ({MAX_SKILL_BODY_LENGTH})")
        report.add_recommendation("Consider splitting into multiple skills or removing redundant content")
    else:
        report.add_passed("Body length is appropriate")

    # Check for second person usage
    second_person_patterns = [
        r'\byou\b', r'\byour\b', r'\byou\'re\b', r'\byou\'ll\b',
        r'\byou\'ve\b', r'\byou\'d\b', r'\byourself\b'
    ]

    matches = []
    for pattern in second_person_patterns:
        findings = re.findall(pattern, body, re.IGNORECASE)
        matches.extend(findings)

    if matches:
        report.add_warning(f"Body contains second person pronouns ({len(matches)} occurrences)")
        report.add_recommendation("Use imperative or infinitive form instead of second person")
    else:
        report.add_passed("Body uses appropriate voice (no second person)")

    # Check for code examples
    code_blocks = re.findall(r'```[\s\S]*?```', body)
    num_examples = len(code_blocks)

    if num_examples == 0:
        report.add_critical("No code examples found")
    elif num_examples < MIN_CODE_EXAMPLES:
        report.add_warning(f"Only {num_examples} code examples found (recommended: {MIN_CODE_EXAMPLES}-{MAX_CODE_EXAMPLES})")
        report.add_recommendation("Add more code examples to improve skill quality")
    elif num_examples > MAX_CODE_EXAMPLES:
        report.add_warning(f"Too many code examples ({num_examples}), may be overwhelming")
        report.add_recommendation("Consider consolidating or removing redundant examples")
    else:
        report.add_passed(f"{num_examples} code examples found")

    # Check example sizes
    for i, block in enumerate(code_blocks, 1):
        lines = block.split('\n')
        num_lines = len(lines)

        if num_lines < MIN_EXAMPLE_LINES:
            report.add_warning(f"Code example {i} is very short ({num_lines} lines)")
        elif num_lines > MAX_EXAMPLE_LINES:
            report.add_warning(f"Code example {i} is very long ({num_lines} lines)")

    # Check for quick reference section
    quick_ref_patterns = [
        r'##\s*Quick Reference',
        r'##\s*Common Patterns',
        r'##\s*Quick Start',
        r'##\s*Cheat Sheet'
    ]

    has_quick_ref = any(re.search(pattern, body, re.IGNORECASE) for pattern in quick_ref_patterns)

    if has_quick_ref:
        report.add_passed("Quick reference section found")
    else:
        report.add_warning("No quick reference section found")
        report.add_recommendation("Add a Quick Reference or Common Patterns section")

    # Check for navigation section
    navigation_patterns = [
        r'##\s*Navigation',
        r'##\s*See Also',
        r'##\s*Related',
        r'##\s*References'
    ]

    has_navigation = any(re.search(pattern, body, re.IGNORECASE) for pattern in navigation_patterns)

    if has_navigation:
        report.add_passed("Navigation section found")
    else:
        report.add_warning("No navigation section found")
        report.add_recommendation("Add a Navigation or See Also section")


def _validate_references(skill_dir: Path, body: str, report: VerificationReport) -> None:
    """
    Validate reference files.

    Rules:
    - references/ directory exists
    - Referenced files exist
    - index.md exists
    """
    references_dir = skill_dir / 'references'

    if not references_dir.exists():
        report.add_warning("references/ directory not found")
        report.add_recommendation("Create references/ directory with categorized documentation")
        return

    if not references_dir.is_dir():
        report.add_critical("references/ exists but is not a directory")
        return

    # Check for index.md
    index_file = references_dir / 'index.md'
    if index_file.exists():
        report.add_passed("references/index.md exists")
    else:
        report.add_warning("references/index.md not found")
        report.add_recommendation("Create references/index.md with category overview")

    # Count reference files
    md_files = list(references_dir.glob('*.md'))
    num_refs = len(md_files)

    if num_refs == 0:
        report.add_warning("references/ directory is empty")
    elif num_refs == 1 and index_file.exists():
        report.add_warning("Only index.md found in references/")
        report.add_recommendation("Add categorized reference files")
    else:
        report.add_passed(f"{num_refs} reference files found")

    # Check for broken references in body
    reference_links = re.findall(r'\[.*?\]\((references/[^\)]+)\)', body)

    broken_links = []
    for link in reference_links:
        ref_path = skill_dir / link
        if not ref_path.exists():
            broken_links.append(link)

    if broken_links:
        report.add_critical(f"Broken reference links: {', '.join(broken_links)}")
    elif reference_links:
        report.add_passed("All reference links are valid")


def validate_metadata(metadata: Dict[str, Any], skill_dir: Path) -> VerificationReport:
    """
    Validate parsed frontmatter metadata.

    Args:
        metadata: Parsed YAML frontmatter dictionary
        skill_dir: Path to skill directory

    Returns:
        VerificationReport with validation results
    """
    report = VerificationReport()

    # Validate frontmatter structure
    _validate_frontmatter_fields(metadata, report)

    # Validate individual fields
    if 'name' in metadata:
        _validate_name(metadata['name'], skill_dir, report)

    if 'description' in metadata:
        _validate_description(metadata['description'], report)

    if 'version' in metadata:
        _validate_version(metadata['version'], report)

    if 'compatibility' in metadata:
        _validate_compatibility(metadata['compatibility'], report)

    return report


def validate(skill_path: Path) -> VerificationReport:
    """
    Validate a skill directory.

    Args:
        skill_path: Path to skill directory or SKILL.md file

    Returns:
        VerificationReport with validation results
    """
    # Normalize path
    skill_path = Path(skill_path)

    # Handle SKILL.md file path
    if skill_path.name == 'SKILL.md':
        skill_dir = skill_path.parent
        skill_md = skill_path
    else:
        skill_dir = skill_path
        skill_md = skill_dir / 'SKILL.md'

    report = VerificationReport()

    # Check directory exists
    if not skill_dir.exists():
        report.add_critical(f"Skill directory not found: {skill_dir}")
        report.summary = "Validation failed: directory not found"
        return report

    if not skill_dir.is_dir():
        report.add_critical(f"Path is not a directory: {skill_dir}")
        report.summary = "Validation failed: not a directory"
        return report

    # Check SKILL.md exists
    if not skill_md.exists():
        report.add_critical("SKILL.md file not found")
        report.summary = "Validation failed: SKILL.md not found"
        return report

    # Parse SKILL.md
    try:
        with open(skill_md, 'r', encoding='utf-8') as f:
            post = frontmatter.load(f)

        metadata = post.metadata
        body = post.content

    except Exception as e:
        report.add_critical(f"Failed to parse SKILL.md: {str(e)}")
        report.summary = "Validation failed: parse error"
        return report

    # Validate frontmatter
    metadata_report = validate_metadata(metadata, skill_dir)

    # Merge metadata validation results
    report.critical_issues.extend(metadata_report.critical_issues)
    report.warnings.extend(metadata_report.warnings)
    report.passed_checks.extend(metadata_report.passed_checks)
    report.recommendations.extend(metadata_report.recommendations)

    # Update status
    if metadata_report.status == 'FAIL':
        report.status = 'FAIL'
    elif metadata_report.status == 'PASS WITH WARNINGS' and report.status == 'PASS':
        report.status = 'PASS WITH WARNINGS'

    # Validate body content
    _validate_body_structure(body, report)

    # Validate references
    _validate_references(skill_dir, body, report)

    # Generate summary
    if report.status == 'FAIL':
        report.summary = f"Validation failed with {len(report.critical_issues)} critical issues"
    elif report.status == 'PASS WITH WARNINGS':
        report.summary = f"Validation passed with {len(report.warnings)} warnings"
    else:
        report.summary = "All validation checks passed!"

    return report


def validate_simple(skill_path: Path) -> List[str]:
    """
    Simple validation that returns list of error strings.
    Compatible with agentskills validator interface.

    Args:
        skill_path: Path to skill directory

    Returns:
        List of error messages (empty if valid)
    """
    report = validate(skill_path)

    errors = []

    # Only return critical issues as errors
    errors.extend(report.critical_issues)

    return errors


def main():
    """Main entry point for standalone validator."""
    import sys
    import argparse

    parser = argparse.ArgumentParser(
        description="Validate SKILL.md structure and quality"
    )
    parser.add_argument(
        "skill_directory",
        help="Skill directory or SKILL.md path"
    )
    parser.add_argument(
        "--simple",
        action="store_true",
        help="Simple output (errors only)"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors"
    )

    args = parser.parse_args()

    skill_path = Path(args.skill_directory)
    report = validate(skill_path)

    if args.simple:
        # Simple output: only errors
        if report.critical_issues:
            for error in report.critical_issues:
                print(f"✗ {error}", file=sys.stderr)
            return 1
        else:
            print("✓ Validation passed")
            return 0
    else:
        # Full report
        print(report)

        if args.strict:
            # Treat warnings as errors in strict mode
            return 0 if report.status == 'PASS' else 1
        else:
            # Only fail on critical issues
            return 0 if report.status != 'FAIL' else 1


if __name__ == '__main__':
    import sys
    sys.exit(main())
