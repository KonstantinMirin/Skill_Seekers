#!/usr/bin/env python3
"""
Phase 1: Reference Unit Extraction

Extracts semantic code + explanation pairs from documentation pages using LLM.
Follows async parallel pattern from doc_scraper.py:_llm_categorize_parallel().

Uses DSPy with:
- Pydantic models for typed structured output
- Predict module for reliable parsing (ChainOfThought adds extra fields that complicate parsing)
- ChatAdapter for universal LM compatibility (including Anthropic/Claude)
"""

import asyncio
import hashlib
import json
import logging
import os
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Suppress DSPy/Pydantic serialization warnings about Message field mismatch
# This is a DSPy compatibility issue with newer Anthropic SDK versions
warnings.filterwarnings(
    "ignore",
    message="Pydantic serializer warnings",
    category=UserWarning,
    module="pydantic.main",
)

from dotenv import load_dotenv

# Load .env file from current directory or parents
load_dotenv()

try:
    import dspy
    from pydantic import BaseModel, Field
except ImportError:
    dspy = None
    BaseModel = None
    Field = None

from .reference_unit import ExtractionStats, ReferenceUnit

logger = logging.getLogger(__name__)


# Pydantic model for structured output - DSPy handles JSON schema automatically
class ExtractedUnit(BaseModel):
    """A single reference unit extracted from documentation.

    CRITICAL: Both code and explanation must be EXACT COPIES from the source.
    Do NOT paraphrase, summarize, or modify the text in any way.
    """

    code: str = Field(
        description="EXACT verbatim code from source. Copy character-for-character. Do NOT modify."
    )
    explanation: str = Field(
        description="EXACT verbatim explanation from source. Copy the EXACT sentence(s) that describe this code. Do NOT paraphrase or reword."
    )
    category: str = Field(
        description="High-level semantic category (e.g., 'typography', 'layout', 'forms', 'styling')"
    )
    concept: str = Field(
        description="Specific concept within the category (e.g., 'text_color', 'padding', 'input_validation')"
    )
    source_line_start: int = Field(
        description="Line number where this content starts in the source"
    )
    source_line_end: int = Field(
        description="Line number where this content ends in the source"
    )


class ReferenceUnitSignature(dspy.Signature):
    """Extract code + explanation pairs from a documentation page.

    CRITICAL REQUIREMENTS - READ CAREFULLY:

    1. CODE: Copy the EXACT code from the source. Character-for-character match required.
       Do NOT add, remove, or modify any characters.

    2. EXPLANATION: Copy the EXACT sentence(s) from the page_content that describe this code.
       - Find the text that appears BEFORE or AFTER the code block
       - Copy it EXACTLY as written - same words, same punctuation
       - Do NOT paraphrase (e.g., don't change "for example" to "like")
       - Do NOT summarize or reword
       - If unsure, copy MORE text rather than modifying it

    3. Line numbers must match where the content appears in page_content.

    4. Return an empty list if no valid code + explanation pairs are found.

    VALIDATION: Every extraction will be validated with exact string matching.
    If you paraphrase or modify text, validation WILL FAIL.
    """

    page_url: str = dspy.InputField(desc="URL of the documentation page")
    page_title: str = dspy.InputField(desc="Title of the page")
    page_content: str = dspy.InputField(desc="Full page content with line numbers")
    code_samples: List[dict] = dspy.InputField(
        desc="List of code samples found on the page with their metadata"
    )

    # Typed output field - DSPy handles parsing automatically
    units: List[ExtractedUnit] = dspy.OutputField(
        desc="Extracted reference units. Empty list if no valid pairs found."
    )


def _setup_observability() -> None:
    """Setup LLM observability/tracing.

    Supports two backends (checks in order):
    1. Langfuse (production): Set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY
    2. MLflow (local dev): Set MLFLOW_TRACKING_URI or uses local file storage

    If neither is configured, tracing is disabled with a warning.
    """
    # Option 1: Langfuse (production-grade, cloud or self-hosted)
    if os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"):
        try:
            from langfuse import get_client
            from openinference.instrumentation.dspy import DSPyInstrumentor

            langfuse = get_client()
            if langfuse.auth_check():
                DSPyInstrumentor().instrument()
                logger.info("Langfuse tracing enabled")
                return
            else:
                logger.warning("Langfuse auth failed - check credentials")
        except ImportError:
            logger.warning(
                "Langfuse packages not installed. Install with: "
                "pip install langfuse openinference-instrumentation-dspy"
            )
        except Exception as e:
            logger.warning(f"Langfuse setup failed: {e}")

    # Option 2: MLflow (local development, no signup required)
    try:
        import mlflow

        tracking_uri = os.environ.get("MLFLOW_TRACKING_URI", "file:./mlruns")
        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment("skill-seekers-extraction")
        mlflow.dspy.autolog()
        logger.info(f"MLflow tracing enabled (tracking: {tracking_uri})")
        return
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"MLflow setup failed: {e}")

    # No observability available
    logger.warning(
        "No LLM observability configured. For tracing, either:\n"
        "  - Install MLflow: pip install mlflow\n"
        "  - Or set LANGFUSE_PUBLIC_KEY + LANGFUSE_SECRET_KEY"
    )


def _setup_dspy(enable_tracing: bool = True) -> None:
    """Configure DSPy with Claude and observability.

    Args:
        enable_tracing: If True, enables MLflow tracing for observability.
                       Set MLFLOW_TRACKING_URI env var to customize server location.
    """
    if dspy is None:
        raise ImportError(
            "dspy is required for reference unit extraction. "
            "Install with: pip install dspy-ai"
        )

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY environment variable not set")

    # Setup observability/tracing if enabled
    if enable_tracing:
        _setup_observability()

    # Use claude-sonnet-4 (latest)
    # Increased max_tokens to 8000 to avoid truncation on large pages
    lm = dspy.LM(
        model="anthropic/claude-sonnet-4-20250514",
        max_tokens=8000,
        temperature=0.0,
        cache=True,
    )

    # Use ChatAdapter (default) - works with all LMs including Anthropic/Claude
    # JSONAdapter requires response_format parameter which Claude doesn't support
    # ChatAdapter uses field markers and includes JSON schema for complex types
    dspy.settings.configure(lm=lm, adapter=dspy.ChatAdapter())
    logger.info("DSPy configured with Claude Sonnet 4 and ChatAdapter")


def _add_line_numbers(content: str) -> str:
    """Add line numbers to content for traceability."""
    lines = content.split("\n")
    return "\n".join(f"{i + 1:4d}: {line}" for i, line in enumerate(lines))


def _prepare_code_samples(page: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Prepare code samples with metadata.

    Estimates line numbers based on content position.
    """
    code_samples = []
    content = page.get("content", "")

    for sample in page.get("code_samples", []):
        code = sample.get("code", "")
        language = sample.get("language", "text")

        # Estimate line numbers by finding position in content
        try:
            code_preview = code[:50] if len(code) > 50 else code
            line_start = content.find(code_preview)
            if line_start == -1:
                line_start = 0

            line_start = content[:line_start].count("\n") + 1
            line_end = line_start + code.count("\n")
        except Exception:
            line_start = 0
            line_end = 0

        code_samples.append(
            {
                "code": code,
                "language": language,
                "line_start": line_start,
                "line_end": line_end,
            }
        )

    return code_samples


async def extract_reference_units_async(
    pages: List[Dict[str, Any]],
    output_dir: Path,
    workers: int = 10,
    verbose: bool = False,
) -> ExtractionStats:
    """
    Extract reference units from all pages in parallel.

    Pattern: Follows doc_scraper.py:_llm_categorize_parallel()
    - Async with semaphore (10 concurrent)
    - DSPy automatic caching
    - Progress reporting every 10 pages
    - Per-page JSON output for crash recovery

    Args:
        pages: List of page dicts from scraper (loaded via load_scraped_data())
        output_dir: Directory for output (creates {output_dir}/reference_units/)
        workers: Number of concurrent workers (default 10)
        verbose: Enable verbose logging

    Returns:
        ExtractionStats with counts and errors

    Output Structure:
        {output_dir}/reference_units/
            page_{url_hash}.json     # Per-page units
            _extraction_stats.json   # Final statistics
    """
    # Setup DSPy with JSONAdapter
    _setup_dspy()

    # Use Predict for extraction - simpler output format than ChainOfThought
    # ChainOfThought adds reasoning field which can confuse parsing with complex outputs
    extractor = dspy.Predict(ReferenceUnitSignature)

    # Create output directory
    units_dir = output_dir / "reference_units"
    units_dir.mkdir(parents=True, exist_ok=True)

    # Statistics
    stats = ExtractionStats()
    error_messages = []

    # Track page-to-result mapping for correct file saving
    page_results: Dict[str, Tuple[Optional[List[ReferenceUnit]], Optional[str]]] = {}

    async def extract_from_page_async(
        page: Dict[str, Any], semaphore: asyncio.Semaphore
    ) -> Tuple[str, Optional[List[ReferenceUnit]], Optional[str]]:
        """Extract units from single page with concurrency control."""
        page_url = page.get("url", "unknown")

        async with semaphore:
            try:
                # Prepare inputs
                page_content_with_lines = _add_line_numbers(page.get("content", ""))
                code_samples_with_metadata = _prepare_code_samples(page)

                # Skip pages with no code samples
                if not code_samples_with_metadata:
                    return (
                        page_url,
                        None,
                        f"{page_url}: No code samples found on page",
                    )

                # Call DSPy with Predict (runs in thread pool to avoid blocking)
                prediction = await asyncio.to_thread(
                    extractor,
                    page_url=page_url,
                    page_title=page.get("title", "Untitled"),
                    page_content=page_content_with_lines,
                    code_samples=code_samples_with_metadata,
                )

                # DSPy with typed output returns parsed Pydantic models directly
                extracted_units = prediction.units

                if not extracted_units:
                    return (
                        page_url,
                        None,
                        f"{page_url}: No units extracted (empty list)",
                    )

                # Convert ExtractedUnit Pydantic models to ReferenceUnit dataclasses
                units = []
                for ext_unit in extracted_units:
                    try:
                        unit = ReferenceUnit(
                            code=ext_unit.code,
                            explanation=ext_unit.explanation,
                            category=ext_unit.category,
                            concept=ext_unit.concept,
                            source_url=page_url,
                            source_line_start=ext_unit.source_line_start,
                            source_line_end=ext_unit.source_line_end,
                        )
                        units.append(unit)
                    except Exception as e:
                        logger.warning(f"  Skipping unit due to error: {e}")
                        continue

                if not units:
                    return (
                        page_url,
                        None,
                        f"{page_url}: All units failed conversion",
                    )

                return (page_url, units, None)

            except Exception as e:
                error_msg = f"{page_url}: {type(e).__name__}: {e}"
                logger.debug("Extraction error: %s", error_msg)
                return (page_url, None, error_msg)

    async def process_all():
        """Process all pages with concurrency limit."""
        semaphore = asyncio.Semaphore(workers)
        tasks = [extract_from_page_async(page, semaphore) for page in pages]

        total = len(tasks)
        completed = 0

        for future in asyncio.as_completed(tasks):
            page_url, units, error = await future
            completed += 1

            # Progress reporting
            if completed % 10 == 0 or completed == total:
                print(f"    [{completed}/{total} pages processed]")

            # Update statistics
            stats.pages_processed += 1

            if units:
                # Save per-page units using URL hash
                url_hash = hashlib.md5(page_url.encode()).hexdigest()[:10]
                output_path = units_dir / f"page_{url_hash}.json"

                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(
                        [u.to_dict() for u in units], f, indent=2, ensure_ascii=False
                    )

                stats.units_extracted += len(units)

                if verbose:
                    logger.info(f"  ✓ {page_url}: Extracted {len(units)} units")
            else:
                stats.errors += 1
                if error:
                    error_messages.append(error)
                    # Only log as warning for actual errors, not empty pages
                    if (
                        "No code samples" not in error
                        and "No units extracted" not in error
                    ):
                        logger.warning(f"  ✗ {error}")
                    else:
                        logger.debug(f"  - {error}")

    # Run async processing
    logger.info(
        "Extracting reference units from %d pages (concurrency=%d)...",
        len(pages),
        workers,
    )
    await process_all()

    # Save statistics
    stats_path = units_dir / "_extraction_stats.json"
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "pages_processed": stats.pages_processed,
                "units_extracted": stats.units_extracted,
                "errors": stats.errors,
                "error_messages": error_messages[:50],  # Limit to 50 errors
            },
            f,
            indent=2,
        )

    logger.info("\n%s", stats)
    return stats


def load_extracted_units(units_dir: Path) -> List[ReferenceUnit]:
    """Load all extracted units from directory."""
    units = []

    if not units_dir.exists():
        logger.warning(f"Units directory does not exist: {units_dir}")
        return units

    for json_file in sorted(units_dir.glob("page_*.json")):
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                units_data = json.load(f)
                for unit_dict in units_data:
                    units.append(ReferenceUnit.from_dict(unit_dict))
        except Exception as e:
            logger.warning(f"Failed to load {json_file}: {e}")
            continue

    logger.info(f"Loaded {len(units)} reference units from {units_dir}")
    return units
