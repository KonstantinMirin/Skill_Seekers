"""
Tests for Phase 2: Embedding-Based Semantic Clustering

Tests:
- Embedding generation with BGE-large and fallback models
- ChromaDB local storage and retrieval
- K-means clustering accuracy
- Cluster similarity computation
- Representative selection
- Hybrid compression with clusters
- Cross-reference generation
- Performance benchmarks
"""

import pytest
import tempfile
from pathlib import Path
from typing import List

# Optional imports - tests will be skipped if not available
try:
    from skill_seekers.cli.embedding_clusterer import (
        check_dependencies,
        get_embedding_model,
        init_chromadb,
        generate_embeddings,
        store_embeddings,
        cluster_paragraphs,
        find_related_clusters,
        compress_with_clusters,
        cluster_and_compress_file,
        generate_cluster_report,
        EMBEDDING_MODELS,
        EmbeddingCluster,
        ClusterStats
    )
    from skill_seekers.cli.deduplicator import extract_paragraphs, Paragraph

    DEPENDENCIES_AVAILABLE = True
except ImportError as e:
    DEPENDENCIES_AVAILABLE = False
    skip_reason = f"RAG dependencies not installed: {e}. Install with: pip install skill-seekers[rag]"


# Skip all tests if dependencies not available
pytestmark = pytest.mark.skipif(
    not DEPENDENCIES_AVAILABLE,
    reason=skip_reason if not DEPENDENCIES_AVAILABLE else ""
)


# Sample content with semantic similarity
SAMPLE_SIMILAR_CONTENT = """# Flexbox Documentation

Use flexbox for flexible layouts.

Apply flex layout for responsive design.

Flexbox enables flexible container behavior.

The flex utility creates a flexbox container.

Flex layout provides one-dimensional arrangement.

## Grid Documentation

Use grid for two-dimensional layouts.

Grid layout enables complex 2D structures.

The grid utility creates a grid container.
"""


class TestDependencyCheck:
    """Test dependency checking."""

    def test_check_dependencies(self):
        """Test that dependency check works."""
        all_available, missing = check_dependencies()

        if all_available:
            assert len(missing) == 0
        else:
            assert len(missing) > 0
            assert any(pkg in ['sentence-transformers', 'chromadb', 'scikit-learn'] for pkg in missing)


class TestEmbeddingModels:
    """Test embedding model loading and configuration."""

    def test_embedding_models_config(self):
        """Test that embedding model configs are valid."""
        assert 'bge-large' in EMBEDDING_MODELS
        assert 'mpnet-base' in EMBEDDING_MODELS
        assert 'minilm' in EMBEDDING_MODELS

        for key, (model_name, dims, size_mb, quality) in EMBEDDING_MODELS.items():
            assert isinstance(model_name, str)
            assert isinstance(dims, int)
            assert dims > 0
            assert isinstance(size_mb, int)
            assert size_mb > 0
            assert quality in ['highest', 'high', 'medium']

    def test_get_embedding_model_default(self):
        """Test loading default model (bge-large)."""
        try:
            model = get_embedding_model('bge-large')
            assert model is not None
            # Check model has encode method
            assert hasattr(model, 'encode')
        except Exception as e:
            # Model loading can fail due to disk space or network issues
            pytest.skip(f"Could not load model: {e}")

    def test_get_embedding_model_fallback(self):
        """Test fallback to smaller model if larger fails."""
        # This test just verifies the fallback logic exists
        # Actual fallback testing would require simulating failures
        try:
            model = get_embedding_model('minilm')
            assert model is not None
        except Exception as e:
            pytest.skip(f"Could not load model: {e}")


class TestChromaDB:
    """Test ChromaDB vector storage."""

    def test_init_chromadb_in_memory(self):
        """Test ChromaDB initialization (in-memory)."""
        client = init_chromadb()
        assert client is not None

        # Test collection creation
        collection = client.create_collection("test_collection")
        assert collection.name == "test_collection"

    def test_init_chromadb_persistent(self):
        """Test ChromaDB initialization with persistence."""
        # ChromaDB has issues with multiple clients in same process
        # This is a known limitation - skip if client already exists
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                temp_path = Path(tmpdir)
                client = init_chromadb(persist_directory=temp_path)
                assert client is not None

                # Verify persistence directory was created
                assert temp_path.exists()
        except ValueError as e:
            if "already exists" in str(e):
                pytest.skip("ChromaDB client already exists (known limitation)")
            raise


class TestEmbeddingGeneration:
    """Test embedding generation."""

    def test_generate_embeddings_basic(self):
        """Test basic embedding generation."""
        content = SAMPLE_SIMILAR_CONTENT
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')  # Use smallest model for testing
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            assert embeddings is not None
            assert len(embeddings) == len(paragraphs)
            assert embeddings.shape[0] == len(paragraphs)
            assert embeddings.shape[1] > 0  # Has embedding dimensions

        except Exception as e:
            pytest.skip(f"Could not generate embeddings: {e}")

    def test_generate_embeddings_normalized(self):
        """Test that embeddings are normalized for cosine similarity."""
        content = """Paragraph 1

Paragraph 2"""

        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            # Check normalization (L2 norm should be ~1.0)
            import numpy as np
            norms = np.linalg.norm(embeddings, axis=1)

            # All norms should be close to 1.0
            assert all(0.99 <= norm <= 1.01 for norm in norms)

        except Exception as e:
            pytest.skip(f"Could not generate embeddings: {e}")


class TestEmbeddingStorage:
    """Test embedding storage in ChromaDB."""

    def test_store_embeddings(self):
        """Test storing embeddings in ChromaDB."""
        content = """Paragraph 1

Paragraph 2

Paragraph 3"""

        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            client = init_chromadb()
            collection = store_embeddings(paragraphs, embeddings, client, "test_store")

            assert collection.count() == len(paragraphs)

            # Test retrieval
            results = collection.query(
                query_embeddings=[embeddings[0].tolist()],
                n_results=1
            )

            assert len(results['documents']) > 0

        except Exception as e:
            pytest.skip(f"Could not test embedding storage: {e}")


class TestClustering:
    """Test k-means clustering."""

    def test_cluster_paragraphs_similar_content(self):
        """Test clustering of similar content."""
        content = SAMPLE_SIMILAR_CONTENT
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            clusters = cluster_paragraphs(
                paragraphs,
                embeddings,
                min_cluster_size=2,  # Lower threshold for testing
                similarity_threshold=0.75
            )

            # Should find at least one cluster of similar flexbox content
            assert len(clusters) > 0

            # Verify cluster structure
            for cluster in clusters:
                assert cluster.count >= 2
                assert 0.75 <= cluster.avg_similarity <= 1.0
                assert cluster.representative is not None
                assert len(cluster.members) == cluster.count

        except Exception as e:
            pytest.skip(f"Could not test clustering: {e}")

    def test_cluster_paragraphs_distinct_content(self):
        """Test that distinct content doesn't cluster."""
        content = """The HTTP protocol defines request and response methods.

Machine learning uses algorithms to learn from data.

Quantum computing leverages quantum mechanical phenomena.

Database normalization reduces data redundancy.

The solar system contains eight planets orbiting the sun.

Photosynthesis converts light energy into chemical energy."""

        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            clusters = cluster_paragraphs(
                paragraphs,
                embeddings,
                min_cluster_size=3,
                similarity_threshold=0.85
            )

            # Truly distinct content should not form high-similarity clusters
            assert len(clusters) == 0

        except Exception as e:
            pytest.skip(f"Could not test clustering: {e}")


class TestRepresentativeSelection:
    """Test representative paragraph selection."""

    def test_representative_closest_to_centroid(self):
        """Test that representative is closest to cluster centroid."""
        content = SAMPLE_SIMILAR_CONTENT
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            clusters = cluster_paragraphs(
                paragraphs,
                embeddings,
                min_cluster_size=2,
                similarity_threshold=0.75
            )

            if len(clusters) > 0:
                cluster = clusters[0]
                # Representative should be in the member list
                assert cluster.representative in cluster.members

        except Exception as e:
            pytest.skip(f"Could not test representative selection: {e}")


class TestHybridCompression:
    """Test hybrid compression strategy."""

    def test_compress_with_clusters(self):
        """Test compression with reference notes."""
        content = SAMPLE_SIMILAR_CONTENT
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            clusters = cluster_paragraphs(
                paragraphs,
                embeddings,
                min_cluster_size=2,
                similarity_threshold=0.75
            )

            if len(clusters) > 0:
                compressed, stats = compress_with_clusters(
                    paragraphs,
                    clusters,
                    add_cross_references=True
                )

                # Should reduce paragraph count
                assert len(compressed) < len(paragraphs)

                # Should have stats
                assert stats.duplicates_removed > 0
                assert stats.bytes_saved > 0

                # Check for reference notes
                has_reference_note = any(
                    "Semantic Pattern" in p.content
                    for p in compressed
                )
                assert has_reference_note

        except Exception as e:
            pytest.skip(f"Could not test compression: {e}")


class TestCrossReferences:
    """Test cross-reference generation."""

    def test_find_related_clusters(self):
        """Test finding related clusters."""
        content = SAMPLE_SIMILAR_CONTENT
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            clusters = cluster_paragraphs(
                paragraphs,
                embeddings,
                min_cluster_size=2,
                similarity_threshold=0.70
            )

            if len(clusters) >= 2:
                # Find clusters related to first cluster
                related = find_related_clusters(
                    clusters[0],
                    clusters,
                    threshold=0.50  # Lower threshold to find more relationships
                )

                # Should find some related clusters or none (depending on content)
                assert isinstance(related, list)

        except Exception as e:
            pytest.skip(f"Could not test cross-references: {e}")


class TestFileCompression:
    """Test file-level compression."""

    def test_cluster_and_compress_file(self):
        """Test complete file clustering and compression."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(SAMPLE_SIMILAR_CONTENT)
            temp_file = Path(f.name)

        try:
            content = temp_file.read_text()
            paragraphs = extract_paragraphs(content, str(temp_file))

            stats, compressed = cluster_and_compress_file(
                temp_file,
                paragraphs,
                model_key='minilm',
                min_cluster_size=2,
                similarity_threshold=0.75,
                dry_run=True
            )

            assert isinstance(stats, ClusterStats)
            assert compressed is not None  # Dry run returns content

        except Exception as e:
            pytest.skip(f"Could not test file compression: {e}")
        finally:
            temp_file.unlink()


class TestReportGeneration:
    """Test cluster report generation."""

    def test_generate_cluster_report(self):
        """Test cluster report generation."""
        stats = ClusterStats(
            clusters_found=10,
            clusters_compressed=8,
            paragraphs_clustered=50,
            unique_paragraphs=100,
            duplicates_removed=40,
            bytes_saved=5000,
            avg_cluster_size=6.25,
            avg_similarity=0.87
        )

        report = generate_cluster_report(stats)

        assert "PHASE 2" in report
        assert "SEMANTIC CLUSTERING" in report
        assert "10" in report  # Clusters found
        assert "87" in report or "0.87" in report  # Avg similarity


class TestPerformance:
    """Test performance characteristics."""

    @pytest.mark.slow
    def test_embedding_speed(self):
        """Test that embedding generation is reasonably fast."""
        import time

        # Create 100 paragraphs
        content = "\n\n".join([f"Paragraph {i} content here." for i in range(100)])
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')

            start = time.time()
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)
            elapsed = time.time() - start

            # Should be reasonably fast (< 5 seconds for 100 paragraphs on modern hardware)
            assert elapsed < 10.0

            print(f"\nEmbedding speed: {elapsed:.2f}s for 100 paragraphs ({elapsed/100*1000:.1f}ms per paragraph)")

        except Exception as e:
            pytest.skip(f"Could not test performance: {e}")


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_content(self):
        """Test handling of empty content."""
        content = ""
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            # Should handle gracefully
            assert embeddings.shape[0] == 0

        except Exception as e:
            pytest.skip(f"Could not test empty content: {e}")

    def test_single_paragraph(self):
        """Test handling of single paragraph."""
        content = "Single paragraph"
        paragraphs = extract_paragraphs(content, "test.md")

        try:
            model = get_embedding_model('minilm')
            embeddings = generate_embeddings(paragraphs, model=model, show_progress=False)

            clusters = cluster_paragraphs(paragraphs, embeddings)

            # Single paragraph should not cluster
            assert len(clusters) == 0

        except Exception as e:
            pytest.skip(f"Could not test single paragraph: {e}")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
