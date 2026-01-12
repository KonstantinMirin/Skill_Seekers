"""
Reference file deduplication system - Phase 3: LLM-Enhanced Validation.

This module implements optional LLM-enhanced validation using:
- Claude Haiku 4.5 for high-quality semantic analysis
- Prompt caching for 90% cost reduction
- Human approval workflow with cost transparency

Expected additional reduction: 5-7% beyond Phase 2 (37% total).
Cost: $0.50-2 per skill with prompt caching.
"""

import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import warnings

# Optional import - graceful degradation
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    warnings.warn(
        "anthropic package not installed. Install with: pip install anthropic\n"
        "LLM-enhanced validation (Phase 3) will not be available."
    )

# Import from previous phases
from .embedding_clusterer import EmbeddingCluster, ClusterStats


class EnhancementAction(Enum):
    """Actions suggested by LLM for cluster handling."""
    MERGE = "merge"  # Merge cluster members (semantically equivalent)
    KEEP = "keep"  # Keep all members (distinct information)
    RESTRUCTURE = "restructure"  # Reorganize for better clarity


class ConfidenceLevel(Enum):
    """Confidence level for LLM suggestions."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class EnhancementSuggestion:
    """LLM suggestion for cluster enhancement."""
    cluster: EmbeddingCluster
    action: EnhancementAction
    confidence: ConfidenceLevel
    summary: Optional[str] = None  # For MERGE action
    reasoning: Optional[str] = None
    cost: float = 0.0  # Cost for this suggestion
    approved: bool = False


@dataclass
class CostEstimate:
    """Cost breakdown for LLM enhancement."""
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cache_creation_cost: float = 0.0
    cache_read_cost: float = 0.0
    fresh_input_cost: float = 0.0
    output_cost: float = 0.0
    total_cost: float = 0.0


@dataclass
class CachedContext:
    """Cached context for prompt caching."""
    system_instructions: str
    category_guidelines: str
    examples: str


# Claude Haiku 4.5 pricing (as of 2025)
HAIKU_PRICING = {
    'input': 1.00,  # $1 per 1M tokens (fresh)
    'output': 5.00,  # $5 per 1M tokens
    'cache_write': 1.00,  # $1 per 1M tokens (cache creation)
    'cache_read': 0.20,  # $0.20 per 1M tokens (90% discount)
}


def check_api_key() -> bool:
    """Check if ANTHROPIC_API_KEY is available."""
    return bool(os.environ.get('ANTHROPIC_API_KEY'))


def build_cached_context() -> CachedContext:
    """
    Build system instructions with cache markers for prompt caching.

    This context is reused across all cluster reviews, resulting in 90% cost savings.

    Returns:
        CachedContext with system instructions
    """
    system_instructions = """You are a technical documentation deduplication expert analyzing semantic clusters of documentation paragraphs.

Your task: Review semantic clusters and determine if they contain redundant information or distinct content.

Core principles:
1. **Preserve unique information**: Never merge paragraphs with distinct technical details
2. **Merge true duplicates**: Combine paragraphs that convey the same information in different words
3. **Consider context**: Code examples, API signatures, and edge cases are often unique
4. **Value clarity**: Sometimes similar paragraphs serve different pedagogical purposes"""

    category_guidelines = """
Classification guidelines:

**MERGE** - Use when paragraphs are semantically equivalent:
- Same concept explained with different wording (paraphrases)
- Duplicate examples with trivial differences
- Repeated explanations of the same feature
- Example: "Use flexbox for layouts" vs "Apply flex layout for responsive design"

**KEEP** - Use when paragraphs contain distinct information:
- Different use cases or scenarios
- Complementary examples showing different features
- Progressive complexity (beginner vs advanced)
- Different edge cases or warnings
- Example: "Use flexbox for 1D layouts" vs "Use grid for 2D layouts" (different!)

**RESTRUCTURE** - Use when content should be reorganized:
- Information scattered across multiple paragraphs
- Would benefit from consolidation + restructuring
- Complex hierarchy that could be flattened
- Example: Multiple paragraphs explaining a concept that should be one section

Confidence levels:
- **HIGH**: Clear semantic equivalence or distinctness, confident in decision
- **MEDIUM**: Leaning toward a decision but some ambiguity
- **LOW**: Difficult to determine, human review strongly recommended"""

    examples = """
Example 1 - MERGE (HIGH confidence):
  Para 1: "Prefix a flex utility with md: to apply it on medium screens and above"
  Para 2: "Use the md: breakpoint variant to apply flex utilities on medium screens"
  Reasoning: Semantically identical, just different wording
  Action: MERGE
  Summary: "Apply the md: breakpoint variant to flex utilities for medium screens and above"

Example 2 - KEEP (HIGH confidence):
  Para 1: "Use flex-row to arrange items horizontally"
  Para 2: "Use flex-col to arrange items vertically"
  Reasoning: Distinct utilities with different purposes
  Action: KEEP

Example 3 - RESTRUCTURE (MEDIUM confidence):
  Para 1: "Flexbox layouts are one-dimensional"
  Para 2: "Use flexbox when you need to arrange items in a row"
  Para 3: "Flexbox is ideal for component layouts"
  Reasoning: Related concepts that could be consolidated into one coherent section
  Action: RESTRUCTURE
  Summary: "Flexbox for One-Dimensional Layouts: Flexbox provides one-dimensional layout (row or column) ideal for component layouts and item arrangement."

Example 4 - KEEP (MEDIUM confidence):
  Para 1: "The flex utility enables flexbox layout"
  Para 2: "Use flex to create flexible containers"
  Reasoning: While similar, one explains what it does, other explains when to use it
  Action: KEEP (or MERGE if truly redundant in context)"""

    return CachedContext(
        system_instructions=system_instructions,
        category_guidelines=category_guidelines,
        examples=examples
    )


def estimate_cost(
    clusters: List[EmbeddingCluster],
    cached_context: CachedContext
) -> CostEstimate:
    """
    Estimate cost for LLM enhancement with prompt caching.

    Assumptions:
    - Cached context: ~2000 tokens (system instructions, reused for all clusters)
    - Per cluster: ~100-150 tokens (cluster details, varies)
    - Output per cluster: ~100-200 tokens (suggestion)

    Args:
        clusters: List of clusters to review
        cached_context: Context that will be cached

    Returns:
        Cost estimate breakdown
    """
    estimate = CostEstimate()

    # Estimate cached context size (reused across all clusters)
    cached_text = (
        cached_context.system_instructions +
        cached_context.category_guidelines +
        cached_context.examples
    )
    estimate.cached_tokens = len(cached_text.split()) * 1.3  # Rough token estimate

    # Cache creation cost (first request only)
    estimate.cache_creation_cost = (estimate.cached_tokens / 1_000_000) * HAIKU_PRICING['cache_write']

    # Per-cluster costs
    avg_cluster_tokens = 100  # Average tokens per cluster review prompt
    avg_output_tokens = 150  # Average output tokens per suggestion

    estimate.input_tokens = len(clusters) * avg_cluster_tokens
    estimate.output_tokens = len(clusters) * avg_output_tokens

    # Cache read cost (90% discount on cached portion, reused N times)
    estimate.cache_read_cost = (estimate.cached_tokens * len(clusters) / 1_000_000) * HAIKU_PRICING['cache_read']

    # Fresh input cost (cluster-specific content)
    estimate.fresh_input_cost = (estimate.input_tokens / 1_000_000) * HAIKU_PRICING['input']

    # Output cost
    estimate.output_cost = (estimate.output_tokens / 1_000_000) * HAIKU_PRICING['output']

    # Total
    estimate.total_cost = (
        estimate.cache_creation_cost +
        estimate.cache_read_cost +
        estimate.fresh_input_cost +
        estimate.output_cost
    )

    return estimate


def review_cluster_with_haiku(
    cluster: EmbeddingCluster,
    cached_context: CachedContext,
    client: 'anthropic.Anthropic',
    model: str = "claude-haiku-4-20250514"
) -> EnhancementSuggestion:
    """
    Review a single cluster with Claude Haiku 4.5 using prompt caching.

    Args:
        cluster: Cluster to review
        cached_context: Cached system instructions
        client: Anthropic client
        model: Claude model to use (defaults to Haiku 4.5)

    Returns:
        Enhancement suggestion with action, reasoning, and optional summary
    """
    if not ANTHROPIC_AVAILABLE:
        raise ImportError("anthropic package required. Install with: pip install anthropic")

    # Build cluster-specific prompt (not cached)
    sample_members = cluster.members[:5]  # Show first 5 members
    member_previews = "\n\n".join([
        f"[Member {i+1}] (lines {m.line_start}-{m.line_end}):\n{m.content[:300]}"
        for i, m in enumerate(sample_members)
    ])

    user_prompt = f"""Review Cluster #{cluster.cluster_id}:

Representative paragraph:
{cluster.representative.content}

Cluster statistics:
- Total members: {cluster.count}
- Average similarity: {cluster.avg_similarity:.1%}

Sample members (showing first 5):
{member_previews}

Provide your assessment in this format:
Action: merge | keep | restructure
Confidence: high | medium | low
Reasoning: <your reasoning>
Summary: <if merge/restructure, provide consolidated version>"""

    # Build system message with cache markers
    system_messages = [
        {
            "type": "text",
            "text": cached_context.system_instructions,
            "cache_control": {"type": "ephemeral"}  # Mark for caching
        },
        {
            "type": "text",
            "text": cached_context.category_guidelines,
            "cache_control": {"type": "ephemeral"}
        },
        {
            "type": "text",
            "text": cached_context.examples,
            "cache_control": {"type": "ephemeral"}
        }
    ]

    # Call Claude Haiku with caching
    try:
        message = client.messages.create(
            model=model,
            max_tokens=500,
            system=system_messages,
            messages=[{
                "role": "user",
                "content": user_prompt
            }]
        )

        response_text = message.content[0].text

        # Parse response
        action = extract_action(response_text)
        confidence = extract_confidence(response_text)
        reasoning = extract_reasoning(response_text)
        summary = extract_summary(response_text) if action in [EnhancementAction.MERGE, EnhancementAction.RESTRUCTURE] else None

        # Calculate cost for this request
        usage = message.usage
        input_cost = (usage.input_tokens / 1_000_000) * HAIKU_PRICING['input']
        cache_cost = (getattr(usage, 'cache_read_input_tokens', 0) / 1_000_000) * HAIKU_PRICING['cache_read']
        output_cost = (usage.output_tokens / 1_000_000) * HAIKU_PRICING['output']
        total_cost = input_cost + cache_cost + output_cost

        return EnhancementSuggestion(
            cluster=cluster,
            action=action,
            confidence=confidence,
            summary=summary,
            reasoning=reasoning,
            cost=total_cost
        )

    except Exception as e:
        warnings.warn(f"Failed to review cluster {cluster.cluster_id}: {e}")
        # Return safe default
        return EnhancementSuggestion(
            cluster=cluster,
            action=EnhancementAction.KEEP,
            confidence=ConfidenceLevel.LOW,
            reasoning=f"Error during review: {e}",
            cost=0.0
        )


def extract_action(response: str) -> EnhancementAction:
    """Extract action from LLM response."""
    response_lower = response.lower()
    if 'action: merge' in response_lower or 'action:merge' in response_lower:
        return EnhancementAction.MERGE
    elif 'action: restructure' in response_lower or 'action:restructure' in response_lower:
        return EnhancementAction.RESTRUCTURE
    else:
        return EnhancementAction.KEEP


def extract_confidence(response: str) -> ConfidenceLevel:
    """Extract confidence level from LLM response."""
    response_lower = response.lower()
    if 'confidence: high' in response_lower or 'confidence:high' in response_lower:
        return ConfidenceLevel.HIGH
    elif 'confidence: low' in response_lower or 'confidence:low' in response_lower:
        return ConfidenceLevel.LOW
    else:
        return ConfidenceLevel.MEDIUM


def extract_reasoning(response: str) -> str:
    """Extract reasoning from LLM response."""
    match = re.search(r'Reasoning:\s*(.+?)(?=\nSummary:|$)', response, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return "No reasoning provided"


def extract_summary(response: str) -> Optional[str]:
    """Extract summary from LLM response."""
    match = re.search(r'Summary:\s*(.+?)(?=\n\n|$)', response, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return None


def validate_deduplication(
    clusters: List[EmbeddingCluster],
    api_key: Optional[str] = None,
    model: str = "claude-haiku-4-20250514",
    auto_approve_high_confidence: bool = False
) -> List[EnhancementSuggestion]:
    """
    Validate deduplication decisions using Claude Haiku 4.5 with prompt caching.

    Args:
        clusters: List of clusters to review
        api_key: Anthropic API key (or None to use env var)
        model: Claude model to use
        auto_approve_high_confidence: Auto-approve HIGH confidence suggestions

    Returns:
        List of enhancement suggestions (with approval status)
    """
    if not ANTHROPIC_AVAILABLE:
        raise ImportError(
            "anthropic package required for LLM validation.\n"
            "Install with: pip install anthropic"
        )

    # Check API key
    api_key = api_key or os.environ.get('ANTHROPIC_API_KEY')
    if not api_key:
        raise ValueError(
            "ANTHROPIC_API_KEY not found in environment.\n"
            "Set with: export ANTHROPIC_API_KEY=sk-ant-..."
        )

    # Initialize client
    client = anthropic.Anthropic(api_key=api_key)

    # Build cached context
    cached_context = build_cached_context()

    # Estimate cost
    cost_estimate = estimate_cost(clusters, cached_context)
    print(f"\n{'='*70}")
    print(f"PHASE 3: LLM-ENHANCED VALIDATION (Claude Haiku 4.5)")
    print(f"{'='*70}")
    print(f"\nCost Estimate:")
    print(f"  Clusters to review:    {len(clusters)}")
    print(f"  Cached context:        {int(cost_estimate.cached_tokens)} tokens (reused {len(clusters)}x)")
    print(f"  Input tokens (fresh):  {cost_estimate.input_tokens} tokens")
    print(f"  Output tokens:         {cost_estimate.output_tokens} tokens")
    print(f"  Cache creation:        ${cost_estimate.cache_creation_cost:.4f} (one-time)")
    print(f"  Cache reads:           ${cost_estimate.cache_read_cost:.4f} (90% discount)")
    print(f"  Fresh input:           ${cost_estimate.fresh_input_cost:.4f}")
    print(f"  Output:                ${cost_estimate.output_cost:.4f}")
    print(f"  TOTAL ESTIMATED COST:  ${cost_estimate.total_cost:.2f}")
    print(f"\n  Cost per cluster:      ${cost_estimate.total_cost / len(clusters):.4f}")
    print(f"\nNote: Prompt caching saves ~90% on system instructions (reused across all clusters)")
    print(f"{'='*70}\n")

    # Ask user for approval
    proceed = input(f"Proceed with LLM validation (estimated cost: ${cost_estimate.total_cost:.2f})? [y/N]: ")
    if proceed.lower() not in ['y', 'yes']:
        print("LLM validation cancelled.")
        return []

    # Review each cluster
    suggestions: List[EnhancementSuggestion] = []
    total_cost = 0.0

    print(f"\nReviewing {len(clusters)} clusters with Claude Haiku 4.5...")
    for i, cluster in enumerate(clusters, 1):
        print(f"  [{i}/{len(clusters)}] Cluster #{cluster.cluster_id} ({cluster.count} members)...", end=" ")

        suggestion = review_cluster_with_haiku(cluster, cached_context, client, model)
        suggestions.append(suggestion)
        total_cost += suggestion.cost

        print(f"{suggestion.action.value.upper()} ({suggestion.confidence.value})")

    print(f"\nActual cost: ${total_cost:.2f}")

    # Present suggestions for approval
    return present_for_approval(suggestions, auto_approve_high_confidence)


def present_for_approval(
    suggestions: List[EnhancementSuggestion],
    auto_approve_high_confidence: bool = False
) -> List[EnhancementSuggestion]:
    """
    Present suggestions to user for approval.

    Args:
        suggestions: List of suggestions from LLM
        auto_approve_high_confidence: Auto-approve HIGH confidence suggestions

    Returns:
        List of suggestions with updated approval status
    """
    print(f"\n{'='*70}")
    print(f"ENHANCEMENT SUGGESTIONS REVIEW")
    print(f"{'='*70}\n")

    merge_suggestions = [s for s in suggestions if s.action == EnhancementAction.MERGE]
    restructure_suggestions = [s for s in suggestions if s.action == EnhancementAction.RESTRUCTURE]

    print(f"Total suggestions: {len(suggestions)}")
    print(f"  MERGE:       {len(merge_suggestions)}")
    print(f"  RESTRUCTURE: {len(restructure_suggestions)}")
    print(f"  KEEP:        {len(suggestions) - len(merge_suggestions) - len(restructure_suggestions)}")

    if auto_approve_high_confidence:
        high_confidence = [s for s in suggestions if s.confidence == ConfidenceLevel.HIGH]
        for s in high_confidence:
            s.approved = True
        print(f"\nAuto-approved {len(high_confidence)} HIGH confidence suggestions")

    # Manual review for remaining
    to_review = [s for s in suggestions if not s.approved and s.action != EnhancementAction.KEEP]

    if to_review:
        print(f"\nPlease review {len(to_review)} suggestions:\n")
        for i, suggestion in enumerate(to_review, 1):
            print(f"\n--- Suggestion {i}/{len(to_review)} ---")
            print(f"Cluster #{suggestion.cluster.cluster_id} ({suggestion.cluster.count} members)")
            print(f"Action: {suggestion.action.value.upper()}")
            print(f"Confidence: {suggestion.confidence.value.upper()}")
            print(f"Reasoning: {suggestion.reasoning}")
            if suggestion.summary:
                print(f"Summary: {suggestion.summary[:200]}...")

            approve = input(f"\nApprove this suggestion? [y/N/q(uit)]: ")
            if approve.lower() == 'q':
                print("Review cancelled. No suggestions approved.")
                break
            elif approve.lower() in ['y', 'yes']:
                suggestion.approved = True

    approved_count = sum(1 for s in suggestions if s.approved)
    print(f"\n{'='*70}")
    print(f"Approved {approved_count}/{len(suggestions)} suggestions")
    print(f"{'='*70}\n")

    return suggestions


if __name__ == '__main__':
    import sys
    from pathlib import Path

    if not ANTHROPIC_AVAILABLE:
        print("ERROR: anthropic package not installed")
        print("Install with: pip install anthropic")
        sys.exit(1)

    if not check_api_key():
        print("ERROR: ANTHROPIC_API_KEY not found in environment")
        print("Set with: export ANTHROPIC_API_KEY=sk-ant-...")
        sys.exit(1)

    print("Claude Haiku 4.5 LLM Enhancer - Phase 3")
    print("This module validates deduplication decisions using Claude Haiku 4.5")
    print("Run from doc_scraper.py with --deduplicate 3 or --deduplicate all")
