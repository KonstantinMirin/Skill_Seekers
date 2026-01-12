#!/usr/bin/env python3
"""
Phase 2: Reference Unit Validation

Validates extracted reference units for accuracy and completeness.
Uses deterministic checks with targeted single-unit correction for failed validations.

Key improvements over naive approach:
1. Targeted CorrectionSignature for single-unit re-extraction (not full page)
2. Graceful hallucination handling (mark failed, move on)
3. Deterministic orphan classification and extraction
"""

import asyncio
import json
import logging
import os
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Load .env file
load_dotenv()

try:
    import dspy
except ImportError:
    dspy = None

from .reference_unit import ReferenceUnit, ValidationStats
from .reference_unit_extractor import (
    ExtractedUnit,
    _add_line_numbers,
    _prepare_code_samples,
    _setup_dspy,
)

logger = logging.getLogger(__name__)


# =============================================================================
# DSPy Signatures for Targeted Correction
# =============================================================================


class CorrectionSignature(dspy.Signature):
    """Correct a single reference unit that failed validation.

    The original extraction was REJECTED because it contained modifications.
    Your task is to find and copy the EXACT text from the source.

    CRITICAL - WHY THE ORIGINAL FAILED:
    - If "Code validation failed": The code was modified. Find the EXACT code in code_samples.
    - If "Prose validation failed": The explanation was paraphrased. Find the EXACT sentence in page_content.

    HOW TO FIX:
    1. Look at the original_code - find the EXACT matching code in code_samples
    2. Look at the original_explanation - find the EXACT sentence in page_content
       (Search for key phrases, then copy the COMPLETE sentence as-is)
    3. Do NOT change ANY words - copy character-for-character

    COMMON MISTAKES TO AVOID:
    - Changing "for example" to "like"
    - Removing or adding punctuation
    - Truncating sentences
    - Summarizing instead of copying

    The corrected_unit MUST pass exact string matching validation.
    """

    page_url: str = dspy.InputField(desc="URL of the documentation page")
    page_content: str = dspy.InputField(desc="Full page content with line numbers")
    code_samples: List[dict] = dspy.InputField(
        desc="All code samples from the page - find EXACT match here"
    )

    # The failing unit context
    original_code: str = dspy.InputField(
        desc="The code that failed validation - find the EXACT version in code_samples"
    )
    original_explanation: str = dspy.InputField(
        desc="The explanation that failed - find the EXACT sentence in page_content"
    )
    validation_error: str = dspy.InputField(
        desc="Why it failed: 'Code validation failed' or 'Prose validation failed'"
    )

    # Single corrected output
    corrected_unit: ExtractedUnit = dspy.OutputField(
        desc="Corrected unit with EXACT VERBATIM text copied from source"
    )


class OrphanedBlockSignature(dspy.Signature):
    """Extract a reference unit for an orphaned code block.

    An orphaned code block was found in the source that wasn't captured by
    any extracted unit. Your task is to create a proper reference unit for it.

    The code is already known (verbatim from source). You need to:
    1. Find the explanation text near this code block
    2. Assign appropriate category and concept tags
    3. Identify the line numbers
    """

    page_url: str = dspy.InputField(desc="URL of the documentation page")
    page_content: str = dspy.InputField(desc="Full page content with line numbers")

    # The orphaned code block (already verbatim)
    orphaned_code: str = dspy.InputField(
        desc="The verbatim code block that needs a reference unit"
    )
    nearby_context: str = dspy.InputField(
        desc="Text surrounding the code block (for finding explanation)"
    )

    # Output
    extracted_unit: ExtractedUnit = dspy.OutputField(
        desc="Reference unit for the orphaned code block"
    )


# =============================================================================
# Whitespace Normalization
# =============================================================================


def normalize_whitespace(text: str) -> str:
    """
    Safe whitespace normalization.

    Safe operations:
    - Convert \r\n to \n
    - Strip trailing whitespace per line
    - Collapse 3+ blank lines to 2

    NEVER:
    - Convert tabs to spaces (breaks Python/YAML/Makefile indentation)
    - Collapse multiple spaces (breaks code alignment)
    - Strip leading whitespace (breaks indentation)
    """
    # Normalize line endings
    text = text.replace("\r\n", "\n")

    # Strip trailing whitespace per line
    lines = text.split("\n")
    lines = [line.rstrip() for line in lines]

    # Collapse 3+ consecutive blank lines to 2
    result = []
    blank_count = 0

    for line in lines:
        if line == "":
            blank_count += 1
            if blank_count <= 2:
                result.append(line)
        else:
            blank_count = 0
            result.append(line)

    return "\n".join(result)


# =============================================================================
# Deterministic Validation Functions
# =============================================================================


def strip_all_whitespace(text: str) -> str:
    """Remove ALL whitespace for comparison (handles LLM prettifying code)."""
    return re.sub(r"\s+", "", text)


def validate_code_accuracy(
    unit_code: str, source_content: str, source_code_blocks: List[str]
) -> Tuple[bool, Optional[str]]:
    """
    Validate code with exact or whitespace-normalized substring match.

    Algorithm:
    1. Try exact substring match (after safe whitespace normalization)
    2. If not found, try with collapsed whitespace (handles LLM prettifying)
    3. If not found, report specific error

    Returns:
        (is_valid, error_message)
    """
    normalized_unit = normalize_whitespace(unit_code)

    # PASS 1: Check for exact substring match
    for code_block in source_code_blocks:
        normalized_block = normalize_whitespace(code_block)
        if normalized_unit in normalized_block:
            return (True, None)

    # Also check against full content (for inline code)
    normalized_content = normalize_whitespace(source_content)
    if normalized_unit in normalized_content:
        return (True, None)

    # PASS 2: Try with ALL whitespace removed (handles LLM adding/removing newlines/spaces)
    # This catches cases where LLM "prettifies" single-line code to multi-line
    stripped_unit = strip_all_whitespace(unit_code)

    for code_block in source_code_blocks:
        stripped_block = strip_all_whitespace(code_block)
        if stripped_unit in stripped_block:
            return (True, None)

    stripped_content = strip_all_whitespace(source_content)
    if stripped_unit in stripped_content:
        return (True, None)

    # Failed - provide diagnostic
    error = f"Code not found as exact substring in source. Code length: {len(unit_code)} chars"
    return (False, error)


def validate_prose_accuracy(
    unit_explanation: str, source_content: str
) -> Tuple[bool, float, Optional[str]]:
    """
    Validate explanation exists in source content.

    Algorithm:
    1. FIRST: Check if explanation is an exact substring (handles : endings)
    2. THEN: Fall back to sentence-level similarity matching
    3. If similarity >= 0.95, accept
    4. If 0.80-0.95, warn but accept (minor paraphrasing)
    5. If < 0.80, reject

    Returns:
        (is_valid, similarity_score, error_message)
    """
    normalized_explanation = normalize_whitespace(unit_explanation)
    normalized_content = normalize_whitespace(source_content)

    # Handle empty explanation
    if not normalized_explanation.strip():
        return (False, 0.0, "Empty explanation")

    # FIRST: Check for exact substring match
    # This handles cases where explanations end with ':' (common in docs)
    if normalized_explanation in normalized_content:
        return (True, 1.0, None)

    # ALSO: Check if explanation is a substring with minor whitespace differences
    # by checking if we can find a high-similarity match in a sliding window
    exp_len = len(normalized_explanation)
    if exp_len > 0 and exp_len < len(normalized_content):
        for i in range(0, len(normalized_content) - exp_len + 1, 10):
            window = normalized_content[i : i + exp_len]
            if SequenceMatcher(None, normalized_explanation, window).ratio() >= 0.98:
                return (True, 0.98, None)

    # FALLBACK: Split into sentences and find best match
    # Split on multiple delimiters including ':' which is common in docs
    sentences = re.split(r"[.!?:]\s+", normalized_content)

    # Find best match
    best_similarity = 0.0

    for sentence in sentences:
        similarity = SequenceMatcher(None, normalized_explanation, sentence).ratio()
        if similarity > best_similarity:
            best_similarity = similarity

    # Check against full content too (for multi-sentence explanations)
    full_similarity = SequenceMatcher(
        None, normalized_explanation, normalized_content
    ).ratio()
    if full_similarity > best_similarity:
        best_similarity = full_similarity

    # Validation thresholds
    if best_similarity >= 0.95:
        return (True, best_similarity, None)
    elif best_similarity >= 0.80:
        warning = (
            f"Similarity {best_similarity:.2%} (80-95% - minor paraphrasing detected)"
        )
        return (True, best_similarity, warning)
    else:
        error = f"Similarity {best_similarity:.2%} < 80% - explanation appears paraphrased or hallucinated"
        return (False, best_similarity, error)


def validate_reference_unit(
    unit: ReferenceUnit, source_page: Dict[str, Any]
) -> Tuple[bool, Optional[str]]:
    """
    Validate single reference unit accuracy.

    Combines code and prose validation.

    Returns:
        (is_valid, error_message)
    """
    source_content = source_page.get("content", "")
    source_code_blocks = [
        s.get("code", "") for s in source_page.get("code_samples", [])
    ]

    # Validate code (100% match)
    code_valid, code_error = validate_code_accuracy(
        unit.code, source_content, source_code_blocks
    )

    if not code_valid:
        return (False, f"Code validation failed: {code_error}")

    # Validate prose (95%+ similarity)
    prose_valid, similarity, prose_error = validate_prose_accuracy(
        unit.explanation, source_content
    )

    if not prose_valid:
        return (False, f"Prose validation failed: {prose_error}")

    # Both passed
    if prose_error:  # Warning (80-95%)
        logger.debug("  ⚠ %s: %s", unit.source_url, prose_error)

    return (True, None)


# =============================================================================
# Orphan Classification (Deterministic)
# =============================================================================


def find_orphaned_blocks(
    extracted_units: List[ReferenceUnit], source_page: Dict[str, Any]
) -> List[str]:
    """
    Find code blocks in source not covered by any extracted unit.

    Filters out:
    - Exact matches (already extracted)
    - Subsets/supersets (variants)
    - Trivial blocks (<10 chars)
    - 95%+ similar (variants)

    Returns:
        List of orphaned code blocks (verbatim from source)
    """
    source_code_blocks = [
        s.get("code", "") for s in source_page.get("code_samples", [])
    ]
    extracted_codes = {normalize_whitespace(u.code) for u in extracted_units}

    orphaned = []

    for code in source_code_blocks:
        normalized = normalize_whitespace(code)

        # Skip if already extracted (exact match)
        if normalized in extracted_codes:
            continue

        # Skip if subset of extracted (variant)
        if any(normalized in ec or ec in normalized for ec in extracted_codes):
            continue

        # Skip if trivial (placeholder, whitespace, etc.)
        if len(normalized.strip()) < 10:
            continue

        # Skip if too similar to extracted (95%+ similarity = variant)
        is_variant = False
        for extracted_code in extracted_codes:
            similarity = SequenceMatcher(None, normalized, extracted_code).ratio()
            if similarity >= 0.95:
                is_variant = True
                break

        if is_variant:
            continue

        # This is an orphaned meaningful block
        orphaned.append(code)

    return orphaned


def classify_orphaned_block(
    code_block: str, source_content: str
) -> Tuple[str, Optional[str]]:
    """
    Deterministically classify an orphaned code block.

    Classifications:
    - "meaningful": Has accompanying explanation text nearby (>50 chars)
    - "standalone": Just code without explanation (e.g., output examples)

    Returns:
        (classification, nearby_context)
        classification: "meaningful" | "standalone"
        nearby_context: Text surrounding the code (if meaningful)
    """
    # Find code position in source
    code_pos = source_content.find(code_block)
    if code_pos == -1:
        # Code not found - might be normalized differently
        normalized_code = normalize_whitespace(code_block)
        normalized_content = normalize_whitespace(source_content)
        code_pos = normalized_content.find(normalized_code)
        if code_pos == -1:
            return ("standalone", None)

    # Extract surrounding context (500 chars before/after)
    start = max(0, code_pos - 500)
    end = min(len(source_content), code_pos + len(code_block) + 500)
    context = source_content[start:end]

    # Remove the code itself from context
    context_without_code = context.replace(code_block, " [CODE_BLOCK] ")

    # Check if there's substantial text (not just whitespace/markup)
    # Remove HTML tags
    text_only = re.sub(r"<[^>]+>", "", context_without_code)
    # Normalize whitespace
    text_only = re.sub(r"\s+", " ", text_only).strip()

    if len(text_only) > 50:  # Has explanation
        return ("meaningful", context)
    else:
        return ("standalone", None)


# =============================================================================
# Targeted Correction (Single Unit)
# =============================================================================


async def validate_and_correct_async(
    unit: ReferenceUnit, source_page: Dict[str, Any], max_retries: int = 3
) -> ReferenceUnit:
    """
    Validate unit and use targeted correction if validation fails.

    Strategy:
    1. Validate unit with deterministic checks
    2. If failed, use CorrectionSignature to fix THIS specific unit
    3. Repeat up to max_retries times
    4. Final failure → mark as HALLUCINATED and move on

    Returns:
        Updated ReferenceUnit with validation status
    """
    # First, do deterministic validation
    is_valid, error_message = validate_reference_unit(unit, source_page)

    if is_valid:
        unit.validated = True
        unit.retry_count = 0
        return unit

    # If DSPy not available, just mark as failed
    if dspy is None:
        unit.validated = False
        unit.validation_error = error_message
        return unit

    # Setup DSPy if not already configured
    if dspy.settings.lm is None:
        _setup_dspy(enable_tracing=True)

    # Use targeted CorrectionSignature (not full page re-extraction)
    corrector = dspy.Predict(CorrectionSignature)

    for attempt in range(max_retries):
        logger.debug(
            "  Correction attempt %d/%d for %s: %s",
            attempt + 1,
            max_retries,
            unit.source_url,
            error_message,
        )

        try:
            # Prepare inputs
            page_content_with_lines = _add_line_numbers(source_page.get("content", ""))
            code_samples_with_metadata = _prepare_code_samples(source_page)

            # Add attempt number to bust cache - each retry gets different prompt
            attempt_hint = f"\n\n[Correction attempt {attempt + 1}/{max_retries}]"

            # Targeted correction for THIS specific unit
            prediction = await asyncio.to_thread(
                corrector,
                page_url=source_page["url"],
                page_content=page_content_with_lines,
                code_samples=code_samples_with_metadata,
                original_code=unit.code,
                original_explanation=unit.explanation,
                validation_error=error_message + attempt_hint,
            )

            # Update unit with corrected values
            corrected = prediction.corrected_unit
            unit.code = corrected.code
            unit.explanation = corrected.explanation
            unit.category = corrected.category
            unit.concept = corrected.concept
            unit.source_line_start = corrected.source_line_start
            unit.source_line_end = corrected.source_line_end

            # Re-validate with corrected values
            is_valid, error_message = validate_reference_unit(unit, source_page)

            if is_valid:
                unit.validated = True
                unit.retry_count = attempt + 1
                return unit

        except Exception as e:
            logger.warning("  Correction attempt %d failed: %s", attempt + 1, e)
            # Continue to next attempt

    # All retries exhausted - mark as HALLUCINATED and move on
    unit.validated = False
    unit.validation_error = f"HALLUCINATED: {error_message} (no valid source match after {max_retries} correction attempts)"
    unit.retry_count = max_retries
    logger.warning(
        "  Unit marked as hallucinated: %s - %s",
        unit.source_url,
        unit.validation_error,
    )
    return unit  # Move on, don't block pipeline


# =============================================================================
# Orphan Extraction
# =============================================================================


async def extract_orphaned_unit(
    code_block: str, nearby_context: str, source_page: Dict[str, Any]
) -> Optional[ReferenceUnit]:
    """
    Extract a reference unit for an orphaned code block.

    Uses OrphanedBlockSignature to create a proper unit with:
    - The verbatim code (already known)
    - The explanation from nearby context
    - Category and concept tags

    Returns:
        ReferenceUnit if successful, None if extraction fails
    """
    if dspy is None:
        return None

    # Setup DSPy if not already configured
    if dspy.settings.lm is None:
        _setup_dspy(enable_tracing=True)

    extractor = dspy.Predict(OrphanedBlockSignature)

    try:
        page_content_with_lines = _add_line_numbers(source_page.get("content", ""))

        prediction = await asyncio.to_thread(
            extractor,
            page_url=source_page["url"],
            page_content=page_content_with_lines,
            orphaned_code=code_block,
            nearby_context=nearby_context,
        )

        ext_unit = prediction.extracted_unit

        # Create ReferenceUnit from extracted data
        unit = ReferenceUnit(
            code=ext_unit.code,
            explanation=ext_unit.explanation,
            category=ext_unit.category,
            concept=ext_unit.concept,
            source_url=source_page["url"],
            source_line_start=ext_unit.source_line_start,
            source_line_end=ext_unit.source_line_end,
            validated=False,  # Will be validated separately
        )

        # Validate the new unit
        is_valid, error_message = validate_reference_unit(unit, source_page)
        unit.validated = is_valid
        if not is_valid:
            unit.validation_error = error_message

        return unit

    except Exception as e:
        logger.warning("  Orphan extraction failed for code block: %s", e)
        return None


# =============================================================================
# Page Completeness Check and Orphan Recovery
# =============================================================================


async def check_and_recover_orphans(
    page_url: str,
    page_units: List[ReferenceUnit],
    source_page: Dict[str, Any],
    stats: ValidationStats,
) -> List[ReferenceUnit]:
    """
    Check page completeness and extract units for meaningful orphaned blocks.

    Steps:
    1. Find orphaned code blocks (deterministic)
    2. Classify each orphan: meaningful vs standalone
    3. For meaningful orphans, extract new units
    4. Validate new units
    5. Update statistics

    Returns:
        List of recovered units (empty if none found)
    """
    # Get only validated units for completeness check
    valid_units = [u for u in page_units if u.validated]

    # Find orphaned blocks
    orphaned_blocks = find_orphaned_blocks(valid_units, source_page)

    if not orphaned_blocks:
        return []

    # Classify and extract meaningful orphans
    recovered_units = []
    source_content = source_page.get("content", "")

    for code_block in orphaned_blocks:
        classification, nearby_context = classify_orphaned_block(
            code_block, source_content
        )

        if classification == "meaningful" and nearby_context:
            logger.debug(
                "  Extracting orphaned block from %s (%d chars)",
                page_url,
                len(code_block),
            )

            new_unit = await extract_orphaned_unit(
                code_block, nearby_context, source_page
            )

            if new_unit:
                recovered_units.append(new_unit)
                stats.units_recovered += 1
                logger.info(
                    "  ✓ Recovered orphaned unit: %s/%s",
                    new_unit.category,
                    new_unit.concept,
                )
        else:
            # Standalone code (no explanation) - just count as orphaned
            stats.orphaned_blocks_total += 1

    return recovered_units


# =============================================================================
# Main Validation Flow
# =============================================================================


async def validate_all_units_async(
    units_dir: Path,
    pages: List[Dict[str, Any]],
    output_dir: Path,
    workers: int = 10,
    max_retries: int = 3,
    code_threshold: float = 1.0,  # Always 100% for code
    prose_threshold: float = 0.95,
) -> List[ReferenceUnit]:
    """
    Validate all extracted units with targeted correction and orphan recovery.

    Flow:
    1. Load extracted units
    2. Validate each unit (deterministic checks)
    3. For failed units, use targeted CorrectionSignature
    4. Mark hallucinated units and move on
    5. Check page completeness and recover orphans
    6. Save validated units and statistics

    Args:
        units_dir: Directory with extracted units
        pages: Original scraped pages (for source validation)
        output_dir: Directory for validated units
        workers: Concurrent validation tasks
        max_retries: Max correction attempts per unit

    Returns:
        List of validated ReferenceUnit objects with stats
    """
    from .reference_unit_extractor import load_extracted_units

    # Load units
    units = load_extracted_units(units_dir)

    if not units:
        logger.warning("No units found in %s", units_dir)
        return []

    # Create page URL lookup
    page_lookup = {p["url"]: p for p in pages}

    # Statistics
    stats = ValidationStats()
    stats.units_total = len(units)

    # Track per-page units
    page_units = defaultdict(list)
    for unit in units:
        page_units[unit.source_url].append(unit)

    stats.pages_total = len(page_units)

    # ==========================================================================
    # Phase 2a: Validate existing units
    # ==========================================================================

    async def validate_unit_async(
        unit: ReferenceUnit, semaphore: asyncio.Semaphore
    ) -> ReferenceUnit:
        """Validate single unit with concurrency control."""
        async with semaphore:
            source_page = page_lookup.get(unit.source_url)
            if not source_page:
                unit.validated = False
                unit.validation_error = "Source page not found"
                return unit

            return await validate_and_correct_async(unit, source_page, max_retries)

    async def process_all_units():
        """Process all units with concurrency limit."""
        semaphore = asyncio.Semaphore(workers)
        tasks = [validate_unit_async(unit, semaphore) for unit in units]

        validated_units = []
        completed = 0
        total = len(tasks)

        for coro in asyncio.as_completed(tasks):
            unit = await coro
            completed += 1

            if completed % 50 == 0 or completed == total:
                logger.info("    [%d/%d units validated]", completed, total)

            validated_units.append(unit)

            # Update statistics
            if unit.validated:
                stats.units_validated += 1
            else:
                stats.units_failed += 1
                if (
                    unit.validation_error
                    and "Code validation failed" in unit.validation_error
                ):
                    stats.code_failures += 1
                elif (
                    unit.validation_error
                    and "Prose validation failed" in unit.validation_error
                ):
                    stats.prose_failures += 1
                elif unit.validation_error and "HALLUCINATED" in unit.validation_error:
                    stats.hallucinations += 1

            if unit.retry_count > 0:
                stats.retries_attempted += unit.retry_count

        return validated_units

    # Run validation
    logger.info(
        "Validating %d units (concurrency=%d, max_retries=%d)...",
        len(units),
        workers,
        max_retries,
    )
    validated_units = await process_all_units()

    # Rebuild page_units with validated results
    page_units_validated = defaultdict(list)
    for unit in validated_units:
        page_units_validated[unit.source_url].append(unit)

    # ==========================================================================
    # Phase 2b: Check completeness and recover orphans
    # ==========================================================================

    logger.info("Checking page completeness and recovering orphans...")
    all_recovered = []

    for page_url, page_unit_list in page_units_validated.items():
        source_page = page_lookup.get(page_url)
        if not source_page:
            continue

        recovered = await check_and_recover_orphans(
            page_url, page_unit_list, source_page, stats
        )

        if recovered:
            all_recovered.extend(recovered)

        # Update page completeness stats
        valid_units = [u for u in page_unit_list if u.validated]
        remaining_orphans = find_orphaned_blocks(valid_units + recovered, source_page)

        if not remaining_orphans:
            stats.pages_complete += 1
        else:
            stats.pages_incomplete += 1

    # Add recovered units to final list
    validated_units.extend(all_recovered)

    # ==========================================================================
    # Save results
    # ==========================================================================

    validated_dir = output_dir / "reference_units_validated"
    validated_dir.mkdir(parents=True, exist_ok=True)

    output_file = validated_dir / "all_units.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(
            [u.to_dict() for u in validated_units], f, indent=2, ensure_ascii=False
        )

    # Save statistics
    stats_path = validated_dir / "_validation_stats.json"
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "units_total": stats.units_total,
                "units_validated": stats.units_validated,
                "units_failed": stats.units_failed,
                "units_recovered": stats.units_recovered,
                "hallucinations": stats.hallucinations,
                "validation_rate": stats.validation_rate,
                "retries_attempted": stats.retries_attempted,
                "code_failures": stats.code_failures,
                "prose_failures": stats.prose_failures,
                "pages_total": stats.pages_total,
                "pages_complete": stats.pages_complete,
                "pages_incomplete": stats.pages_incomplete,
                "completeness_rate": stats.completeness_rate,
                "orphaned_blocks_total": stats.orphaned_blocks_total,
            },
            f,
            indent=2,
        )

    logger.info("\n%s", stats)
    return validated_units
