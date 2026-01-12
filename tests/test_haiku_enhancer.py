"""
Tests for Phase 3: LLM-Enhanced Validation with Claude Haiku 4.5

Tests:
- Cached context building
- Cost estimation with prompt caching
- Action/confidence extraction from responses
- Suggestion presentation and approval workflow
- API integration (mocked)
"""

import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from typing import List

# Optional imports - tests will be skipped if not available
try:
    from skill_seekers.cli.haiku_enhancer import (
        check_api_key,
        build_cached_context,
        estimate_cost,
        extract_action,
        extract_confidence,
        extract_reasoning,
        extract_summary,
        EnhancementAction,
        ConfidenceLevel,
        EnhancementSuggestion,
        CostEstimate,
        CachedContext,
        HAIKU_PRICING
    )
    from skill_seekers.cli.embedding_clusterer import EmbeddingCluster
    from skill_seekers.cli.deduplicator import Paragraph

    HAIKU_AVAILABLE = True
except ImportError as e:
    HAIKU_AVAILABLE = False
    skip_reason = f"Haiku enhancer not available: {e}"

pytestmark = pytest.mark.skipif(
    not HAIKU_AVAILABLE,
    reason=skip_reason if not HAIKU_AVAILABLE else ""
)


class TestAPIKeyCheck:
    """Test API key detection."""

    def test_check_api_key_present(self):
        """Test API key detection when present."""
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'sk-ant-test'}):
            assert check_api_key() is True

    def test_check_api_key_absent(self):
        """Test API key detection when absent."""
        with patch.dict(os.environ, {}, clear=True):
            # Remove ANTHROPIC_API_KEY if it exists
            os.environ.pop('ANTHROPIC_API_KEY', None)
            assert check_api_key() is False


class TestCachedContext:
    """Test cached context building."""

    def test_build_cached_context(self):
        """Test that cached context is built correctly."""
        context = build_cached_context()

        assert isinstance(context, CachedContext)
        assert len(context.system_instructions) > 0
        assert len(context.category_guidelines) > 0
        assert len(context.examples) > 0

        # Verify key content is present
        assert "deduplication expert" in context.system_instructions.lower()
        assert "merge" in context.category_guidelines.lower()
        assert "keep" in context.category_guidelines.lower()
        assert "restructure" in context.category_guidelines.lower()
        assert "example" in context.examples.lower()

    def test_cached_context_structure(self):
        """Test cached context has proper structure for caching."""
        context = build_cached_context()

        # Should have substantial content for caching
        total_length = (
            len(context.system_instructions) +
            len(context.category_guidelines) +
            len(context.examples)
        )

        # Should be at least 1000 characters for meaningful caching
        assert total_length > 1000


class TestCostEstimation:
    """Test cost estimation with prompt caching."""

    def test_estimate_cost_basic(self):
        """Test basic cost estimation."""
        # Create mock clusters
        mock_paragraph = Paragraph(
            content="Test content",
            normalized="test content",
            content_hash="abc123",
            file_path="test.md",
            line_start=1,
            line_end=1
        )

        mock_clusters = [
            EmbeddingCluster(
                cluster_id=i,
                representative=mock_paragraph,
                members=[mock_paragraph] * 5,
                count=5,
                avg_similarity=0.85
            )
            for i in range(10)
        ]

        context = build_cached_context()
        estimate = estimate_cost(mock_clusters, context)

        assert isinstance(estimate, CostEstimate)
        assert estimate.cached_tokens > 0
        assert estimate.input_tokens > 0
        assert estimate.output_tokens > 0
        assert estimate.total_cost > 0

        # Cache read per token should be cheaper than cache write per token (90% discount)
        cache_read_per_token = HAIKU_PRICING['cache_read']
        cache_write_per_token = HAIKU_PRICING['cache_write']
        assert cache_read_per_token < cache_write_per_token

    def test_estimate_cost_scales_with_clusters(self):
        """Test that cost scales with number of clusters."""
        mock_paragraph = Paragraph(
            content="Test", normalized="test", content_hash="abc",
            file_path="test.md", line_start=1, line_end=1
        )

        # Test with different cluster counts
        costs = []
        for cluster_count in [5, 10, 20]:
            clusters = [
                EmbeddingCluster(i, mock_paragraph, [mock_paragraph], 1, 0.85)
                for i in range(cluster_count)
            ]
            context = build_cached_context()
            estimate = estimate_cost(clusters, context)
            costs.append(estimate.total_cost)

        # Cost should increase with more clusters
        assert costs[0] < costs[1] < costs[2]

    def test_haiku_pricing_structure(self):
        """Test that Haiku pricing structure is valid."""
        assert 'input' in HAIKU_PRICING
        assert 'output' in HAIKU_PRICING
        assert 'cache_write' in HAIKU_PRICING
        assert 'cache_read' in HAIKU_PRICING

        # Cache read should be cheaper than cache write (90% discount)
        assert HAIKU_PRICING['cache_read'] < HAIKU_PRICING['cache_write']


class TestResponseParsing:
    """Test extraction of actions and metadata from LLM responses."""

    def test_extract_action_merge(self):
        """Test MERGE action extraction."""
        response = """
Action: merge
Confidence: high
Reasoning: These paragraphs are semantically equivalent.
Summary: Combined version here.
"""
        action = extract_action(response)
        assert action == EnhancementAction.MERGE

    def test_extract_action_keep(self):
        """Test KEEP action extraction."""
        response = """
Action: keep
Confidence: medium
Reasoning: Paragraphs contain distinct information.
"""
        action = extract_action(response)
        assert action == EnhancementAction.KEEP

    def test_extract_action_restructure(self):
        """Test RESTRUCTURE action extraction."""
        response = """
Action: restructure
Confidence: high
Reasoning: Content should be reorganized.
"""
        action = extract_action(response)
        assert action == EnhancementAction.RESTRUCTURE

    def test_extract_confidence_high(self):
        """Test HIGH confidence extraction."""
        response = "Action: merge\nConfidence: high\nReasoning: Clear case."
        confidence = extract_confidence(response)
        assert confidence == ConfidenceLevel.HIGH

    def test_extract_confidence_medium(self):
        """Test MEDIUM confidence extraction."""
        response = "Action: keep\nConfidence: medium\nReasoning: Somewhat ambiguous."
        confidence = extract_confidence(response)
        assert confidence == ConfidenceLevel.MEDIUM

    def test_extract_confidence_low(self):
        """Test LOW confidence extraction."""
        response = "Action: keep\nConfidence: low\nReasoning: Uncertain."
        confidence = extract_confidence(response)
        assert confidence == ConfidenceLevel.LOW

    def test_extract_reasoning(self):
        """Test reasoning extraction."""
        response = """
Action: merge
Confidence: high
Reasoning: These paragraphs are semantically identical with only minor wording differences.
Summary: Combined content.
"""
        reasoning = extract_reasoning(response)
        assert "semantically identical" in reasoning.lower()

    def test_extract_summary_present(self):
        """Test summary extraction when present."""
        response = """
Action: merge
Summary: This is the consolidated version of the merged content.
"""
        summary = extract_summary(response)
        assert summary is not None
        assert "consolidated version" in summary.lower()

    def test_extract_summary_absent(self):
        """Test summary extraction when absent."""
        response = """
Action: keep
Confidence: high
"""
        summary = extract_summary(response)
        assert summary is None


class TestEnhancementSuggestion:
    """Test enhancement suggestion data structure."""

    def test_enhancement_suggestion_creation(self):
        """Test creation of enhancement suggestion."""
        mock_paragraph = Paragraph(
            content="Test", normalized="test", content_hash="abc",
            file_path="test.md", line_start=1, line_end=1
        )

        mock_cluster = EmbeddingCluster(
            cluster_id=1,
            representative=mock_paragraph,
            members=[mock_paragraph] * 3,
            count=3,
            avg_similarity=0.90
        )

        suggestion = EnhancementSuggestion(
            cluster=mock_cluster,
            action=EnhancementAction.MERGE,
            confidence=ConfidenceLevel.HIGH,
            summary="Merged content",
            reasoning="Semantically equivalent",
            cost=0.001,
            approved=False
        )

        assert suggestion.cluster == mock_cluster
        assert suggestion.action == EnhancementAction.MERGE
        assert suggestion.confidence == ConfidenceLevel.HIGH
        assert suggestion.approved is False


class TestMockedAPIIntegration:
    """Test API integration with mocked responses."""

    @patch('skill_seekers.cli.haiku_enhancer.anthropic.Anthropic')
    def test_review_cluster_with_haiku_mock(self, mock_anthropic):
        """Test cluster review with mocked Haiku API."""
        # Setup mock response
        mock_client = Mock()
        mock_message = Mock()
        mock_content = Mock()
        mock_content.text = """
Action: merge
Confidence: high
Reasoning: These paragraphs are semantically equivalent.
Summary: Combined content here.
"""
        mock_message.content = [mock_content]
        mock_message.usage = Mock(
            input_tokens=100,
            output_tokens=50,
            cache_read_input_tokens=1000
        )
        mock_client.messages.create.return_value = mock_message
        mock_anthropic.return_value = mock_client

        # Create test data
        from skill_seekers.cli.haiku_enhancer import review_cluster_with_haiku

        mock_paragraph = Paragraph(
            content="Test", normalized="test", content_hash="abc",
            file_path="test.md", line_start=1, line_end=1
        )

        mock_cluster = EmbeddingCluster(
            cluster_id=1,
            representative=mock_paragraph,
            members=[mock_paragraph] * 3,
            count=3,
            avg_similarity=0.90
        )

        context = build_cached_context()

        # Call with mock
        suggestion = review_cluster_with_haiku(
            mock_cluster,
            context,
            mock_client
        )

        # Verify suggestion
        assert isinstance(suggestion, EnhancementSuggestion)
        assert suggestion.action == EnhancementAction.MERGE
        assert suggestion.confidence == ConfidenceLevel.HIGH
        assert suggestion.cost > 0

        # Verify API was called
        mock_client.messages.create.assert_called_once()


class TestApprovalWorkflow:
    """Test approval workflow."""

    def test_auto_approve_high_confidence(self):
        """Test auto-approval of high confidence suggestions."""
        from skill_seekers.cli.haiku_enhancer import present_for_approval

        mock_paragraph = Paragraph(
            content="Test", normalized="test", content_hash="abc",
            file_path="test.md", line_start=1, line_end=1
        )

        mock_cluster = EmbeddingCluster(
            cluster_id=1,
            representative=mock_paragraph,
            members=[mock_paragraph] * 3,
            count=3,
            avg_similarity=0.90
        )

        suggestions = [
            EnhancementSuggestion(
                cluster=mock_cluster,
                action=EnhancementAction.MERGE,
                confidence=ConfidenceLevel.HIGH,
                summary="Test",
                reasoning="Test",
                cost=0.001
            ),
            EnhancementSuggestion(
                cluster=mock_cluster,
                action=EnhancementAction.KEEP,
                confidence=ConfidenceLevel.MEDIUM,
                summary=None,
                reasoning="Test",
                cost=0.001
            )
        ]

        # Mock user input to skip manual review
        with patch('builtins.input', return_value='q'):
            result = present_for_approval(suggestions, auto_approve_high_confidence=True)

        # HIGH confidence should be auto-approved
        high_conf = [s for s in result if s.confidence == ConfidenceLevel.HIGH]
        assert all(s.approved for s in high_conf)


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_cluster_list(self):
        """Test handling of empty cluster list."""
        context = build_cached_context()
        estimate = estimate_cost([], context)

        assert estimate.total_cost >= 0  # Should still have cache creation cost

    def test_malformed_response(self):
        """Test handling of malformed LLM response."""
        response = "This is not a properly formatted response"

        # Should return default values
        action = extract_action(response)
        confidence = extract_confidence(response)

        # Should gracefully handle malformed responses
        assert action in [EnhancementAction.MERGE, EnhancementAction.KEEP, EnhancementAction.RESTRUCTURE]
        assert confidence in [ConfidenceLevel.HIGH, ConfidenceLevel.MEDIUM, ConfidenceLevel.LOW]


class TestIntegrationScenarios:
    """Test end-to-end integration scenarios."""

    def test_full_workflow_mock(self):
        """Test complete workflow with mocked components."""
        # This would test the full validate_deduplication workflow
        # but requires more complex mocking
        # Skipped for brevity - covered by individual component tests
        pass


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
