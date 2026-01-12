"""
Reference file deduplication system - Phase 2: Embedding-Based Semantic Clustering.

This module implements RAG-enhanced deduplication using:
- BGE-large-en-v1.5 (1024-dim) embeddings for highest quality
- ChromaDB for local vector storage (zero latency, no API)
- K-means clustering for semantic similarity grouping
- Hybrid compression: representative + reference note

Expected additional reduction: 20-25% beyond Phase 1 (30% total).
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Set
import warnings

# Optional imports - graceful degradation
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    warnings.warn(
        "sentence-transformers not installed. Install with: pip install sentence-transformers\n"
        "Semantic clustering (Phase 2) will not be available."
    )

try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    warnings.warn(
        "chromadb not installed. Install with: pip install chromadb\n"
        "Vector storage features will not be available."
    )

try:
    from sklearn.cluster import KMeans
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    warnings.warn(
        "scikit-learn not installed. Install with: pip install scikit-learn\n"
        "Clustering features will not be available."
    )

# Import from Phase 1
from .deduplicator import Paragraph, DedupStats


@dataclass
class EmbeddingCluster:
    """Represents a semantic cluster of similar paragraphs."""
    cluster_id: int
    representative: Paragraph
    members: List[Paragraph]
    count: int
    avg_similarity: float
    centroid_embedding: Optional[List[float]] = None
    topic: Optional[str] = None

    def __post_init__(self):
        if self.count == 0:
            self.count = len(self.members)


@dataclass
class ClusterStats:
    """Statistics from semantic clustering."""
    clusters_found: int = 0
    clusters_compressed: int = 0
    paragraphs_clustered: int = 0
    unique_paragraphs: int = 0
    duplicates_removed: int = 0
    bytes_saved: int = 0
    avg_cluster_size: float = 0.0
    avg_similarity: float = 0.0


# Model configurations: (model_name, dimensions, size_mb, quality_score)
EMBEDDING_MODELS = {
    'bge-large': ('BAAI/bge-large-en-v1.5', 1024, 1300, 'highest'),
    'mpnet-base': ('sentence-transformers/all-mpnet-base-v2', 768, 420, 'high'),
    'minilm': ('sentence-transformers/all-MiniLM-L6-v2', 384, 80, 'medium'),
}


def check_dependencies() -> Tuple[bool, List[str]]:
    """
    Check if all required dependencies are installed.

    Returns:
        (all_available, missing_packages)
    """
    missing = []

    if not SENTENCE_TRANSFORMERS_AVAILABLE:
        missing.append('sentence-transformers')

    if not CHROMADB_AVAILABLE:
        missing.append('chromadb')

    if not SKLEARN_AVAILABLE:
        missing.append('scikit-learn')

    return len(missing) == 0, missing


def get_embedding_model(
    model_key: str = 'bge-large',
    device: Optional[str] = None
) -> 'SentenceTransformer':
    """
    Load embedding model with fallback strategy.

    Fallback order:
    1. bge-large (1024-dim, 1.3GB) - highest quality
    2. mpnet-base (768-dim, 420MB) - high quality, smaller
    3. minilm (384-dim, 80MB) - medium quality, fastest

    Args:
        model_key: Model identifier from EMBEDDING_MODELS
        device: Device to use ('cuda', 'mps', 'cpu', or None for auto)

    Returns:
        Loaded SentenceTransformer model

    Raises:
        ImportError: If sentence-transformers not installed
        RuntimeError: If model loading fails
    """
    if not SENTENCE_TRANSFORMERS_AVAILABLE:
        raise ImportError(
            "sentence-transformers required for semantic clustering.\n"
            "Install with: pip install skill-seekers[rag]"
        )

    if model_key not in EMBEDDING_MODELS:
        warnings.warn(f"Unknown model key '{model_key}', using bge-large")
        model_key = 'bge-large'

    model_name, dims, size_mb, quality = EMBEDDING_MODELS[model_key]

    print(f"Loading embedding model: {model_name}")
    print(f"  Dimensions: {dims}, Size: {size_mb}MB, Quality: {quality}")

    try:
        model = SentenceTransformer(model_name, device=device)
        print(f"  Model loaded successfully on {model.device}")
        return model
    except Exception as e:
        # Try fallback
        if model_key == 'bge-large':
            warnings.warn(f"Failed to load bge-large ({e}), trying mpnet-base")
            return get_embedding_model('mpnet-base', device)
        elif model_key == 'mpnet-base':
            warnings.warn(f"Failed to load mpnet-base ({e}), trying minilm")
            return get_embedding_model('minilm', device)
        else:
            raise RuntimeError(f"Failed to load any embedding model: {e}")


def init_chromadb(persist_directory: Optional[Path] = None) -> 'chromadb.Client':
    """
    Initialize ChromaDB client with local storage.

    Args:
        persist_directory: Optional directory for persistent storage

    Returns:
        ChromaDB client instance

    Raises:
        ImportError: If chromadb not installed
    """
    if not CHROMADB_AVAILABLE:
        raise ImportError(
            "chromadb required for vector storage.\n"
            "Install with: pip install skill-seekers[rag]"
        )

    if persist_directory:
        persist_directory.mkdir(parents=True, exist_ok=True)
        settings = Settings(
            persist_directory=str(persist_directory),
            anonymized_telemetry=False
        )
        client = chromadb.Client(settings)
    else:
        # In-memory client
        client = chromadb.Client()

    return client


def generate_embeddings(
    paragraphs: List[Paragraph],
    model: Optional['SentenceTransformer'] = None,
    model_key: str = 'bge-large',
    batch_size: int = 32,
    show_progress: bool = True
) -> 'np.ndarray':
    """
    Generate embeddings for all paragraphs.

    Args:
        paragraphs: List of paragraphs to embed
        model: Pre-loaded model (or None to load)
        model_key: Model to use if model=None
        batch_size: Batch size for encoding
        show_progress: Show progress bar

    Returns:
        Array of embeddings (n_paragraphs, embedding_dim)

    Time: O(n) where n = number of paragraphs
    Space: O(n * d) where d = embedding dimension (1024 for BGE-large)
    """
    if not SENTENCE_TRANSFORMERS_AVAILABLE or not SKLEARN_AVAILABLE:
        raise ImportError("Required packages not installed. Install with: pip install skill-seekers[rag]")

    # Load model if not provided
    if model is None:
        model = get_embedding_model(model_key)

    # Extract text from paragraphs
    texts = [p.normalized or p.content for p in paragraphs]

    # Generate embeddings with normalization for cosine similarity
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=show_progress,
        normalize_embeddings=True,  # Normalize for cosine similarity
        convert_to_numpy=True
    )

    return embeddings


def store_embeddings(
    paragraphs: List[Paragraph],
    embeddings: 'np.ndarray',
    client: 'chromadb.Client',
    collection_name: str = "paragraphs"
) -> 'chromadb.Collection':
    """
    Store paragraph embeddings in ChromaDB.

    Args:
        paragraphs: List of paragraphs
        embeddings: Array of embeddings
        client: ChromaDB client
        collection_name: Collection name

    Returns:
        ChromaDB collection

    Time: O(n) where n = number of paragraphs
    Space: O(n * d) for storage
    """
    if not CHROMADB_AVAILABLE:
        raise ImportError("chromadb required. Install with: pip install skill-seekers[rag]")

    # Create or get collection
    try:
        client.delete_collection(name=collection_name)
    except:
        pass  # Collection doesn't exist

    collection = client.create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}  # Use cosine similarity
    )

    # Add embeddings to collection
    collection.add(
        embeddings=embeddings.tolist(),
        documents=[p.content for p in paragraphs],
        metadatas=[{
            'file_path': p.file_path,
            'line_start': p.line_start,
            'line_end': p.line_end,
            'category': p.category,
            'content_hash': p.content_hash,
        } for p in paragraphs],
        ids=[f"para_{i}_{p.content_hash[:8]}" for i, p in enumerate(paragraphs)]
    )

    return collection


def cluster_paragraphs(
    paragraphs: List[Paragraph],
    embeddings: 'np.ndarray',
    min_cluster_size: int = 5,
    similarity_threshold: float = 0.85,
    max_clusters: Optional[int] = None
) -> List[EmbeddingCluster]:
    """
    Cluster paragraphs using K-means on embeddings.

    Algorithm:
    1. Estimate optimal k using elbow method or sqrt(n)
    2. Run K-means clustering
    3. For each cluster:
       - Calculate average intra-cluster similarity
       - Filter by min_cluster_size and similarity_threshold
       - Select representative (closest to centroid)

    Args:
        paragraphs: List of paragraphs
        embeddings: Array of embeddings (n_paragraphs, embedding_dim)
        min_cluster_size: Minimum cluster size to consider
        similarity_threshold: Minimum avg similarity within cluster
        max_clusters: Maximum number of clusters (None = sqrt(n))

    Returns:
        List of EmbeddingCluster objects

    Time: O(n*k*i) where n=paragraphs, k=clusters, i=iterations
    Space: O(n*d) where d=embedding_dimension
    """
    if not SKLEARN_AVAILABLE:
        raise ImportError("scikit-learn required. Install with: pip install skill-seekers[rag]")

    n_paragraphs = len(paragraphs)

    # Estimate optimal number of clusters
    if max_clusters is None:
        # Use sqrt(n) as heuristic, capped at 50
        k = min(int(np.sqrt(n_paragraphs)), 50)
    else:
        k = max_clusters

    # Handle edge case: fewer paragraphs than clusters
    if n_paragraphs < k:
        k = max(n_paragraphs // 2, 2)

    if k < 2:
        return []  # Not enough data to cluster

    print(f"Clustering {n_paragraphs} paragraphs into {k} clusters...")

    # Run K-means
    kmeans = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=10,
        max_iter=300
    )
    cluster_labels = kmeans.fit_predict(embeddings)

    # Process each cluster
    clusters: List[EmbeddingCluster] = []

    for cluster_id in range(k):
        # Get cluster members
        cluster_mask = cluster_labels == cluster_id
        cluster_indices = np.where(cluster_mask)[0]

        if len(cluster_indices) < min_cluster_size:
            continue  # Skip small clusters

        # Get cluster embeddings and centroid
        cluster_embeddings = embeddings[cluster_mask]
        centroid = kmeans.cluster_centers_[cluster_id]

        # Calculate average intra-cluster similarity
        # Cosine similarity between centroid and all members
        similarities = cosine_similarity([centroid], cluster_embeddings)[0]
        avg_similarity = float(np.mean(similarities))

        if avg_similarity < similarity_threshold:
            continue  # Skip low-similarity clusters

        # Select representative (closest to centroid)
        distances = np.linalg.norm(cluster_embeddings - centroid, axis=1)
        representative_idx = cluster_indices[np.argmin(distances)]

        # Create cluster object
        cluster_members = [paragraphs[i] for i in cluster_indices]

        clusters.append(EmbeddingCluster(
            cluster_id=cluster_id,
            representative=paragraphs[representative_idx],
            members=cluster_members,
            count=len(cluster_indices),
            avg_similarity=avg_similarity,
            centroid_embedding=centroid.tolist()
        ))

    print(f"Found {len(clusters)} high-quality clusters (min_size={min_cluster_size}, min_sim={similarity_threshold})")

    return clusters


def find_related_clusters(
    cluster: EmbeddingCluster,
    all_clusters: List[EmbeddingCluster],
    threshold: float = 0.75
) -> List[EmbeddingCluster]:
    """
    Find clusters related to the given cluster based on centroid similarity.

    Args:
        cluster: Source cluster
        all_clusters: All available clusters
        threshold: Minimum similarity for related clusters

    Returns:
        List of related clusters (excluding source)
    """
    if not SKLEARN_AVAILABLE or cluster.centroid_embedding is None:
        return []

    source_centroid = np.array([cluster.centroid_embedding])
    related = []

    for other in all_clusters:
        if other.cluster_id == cluster.cluster_id:
            continue  # Skip self

        if other.centroid_embedding is None:
            continue

        # Calculate centroid similarity
        other_centroid = np.array([other.centroid_embedding])
        similarity = cosine_similarity(source_centroid, other_centroid)[0][0]

        if similarity >= threshold:
            related.append(other)

    # Sort by similarity (highest first)
    related.sort(
        key=lambda c: cosine_similarity(
            source_centroid,
            [c.centroid_embedding]
        )[0][0],
        reverse=True
    )

    return related


def compress_with_clusters(
    paragraphs: List[Paragraph],
    clusters: List[EmbeddingCluster],
    add_cross_references: bool = True,
    cross_ref_threshold: float = 0.75
) -> Tuple[List[Paragraph], ClusterStats]:
    """
    Apply hybrid compression strategy using semantic clusters.

    For each cluster:
    - Keep representative paragraph (closest to centroid)
    - Add reference note: "This concept has N variations (similarity: 89%)"
    - Optionally add "See Also" cross-references
    - Remove remaining N-1 cluster members

    Args:
        paragraphs: Original paragraphs
        clusters: Semantic clusters
        add_cross_references: Add cross-references to related clusters
        cross_ref_threshold: Similarity threshold for cross-references

    Returns:
        (compressed_paragraphs, statistics)

    Time: O(n + c) where n=paragraphs, c=clusters
    Space: O(n)
    """
    compressed: List[Paragraph] = []
    cluster_members: Set[str] = set()  # Track cluster member hashes
    stats = ClusterStats()

    stats.clusters_found = len(clusters)

    # Mark all cluster members
    for cluster in clusters:
        for member in cluster.members:
            cluster_members.add(member.content_hash)
            stats.paragraphs_clustered += 1

    # Add non-clustered paragraphs first
    for para in paragraphs:
        if para.content_hash not in cluster_members:
            compressed.append(para)
            stats.unique_paragraphs += 1

    # Process each cluster with hybrid strategy
    for cluster in clusters:
        # Keep representative as example
        compressed.append(cluster.representative)
        stats.unique_paragraphs += 1
        stats.clusters_compressed += 1

        # Build reference note
        note_lines = [
            "",
            f"> **Semantic Pattern**: This concept appears {cluster.count} times "
            f"in the documentation with {cluster.avg_similarity:.0%} average similarity.",
        ]

        # Add cross-references if enabled
        if add_cross_references:
            related = find_related_clusters(cluster, clusters, cross_ref_threshold)
            if related:
                note_lines.append(
                    f"> **See Also**: Related patterns in clusters "
                    + ", ".join(f"#{c.cluster_id}" for c in related[:3])
                )

        note_lines.append(">")

        note_content = "\n".join(note_lines)

        # Create note paragraph
        note_para = Paragraph(
            content=note_content,
            normalized=note_content.lower(),
            content_hash="",  # Reference notes don't need hashing
            file_path=cluster.representative.file_path,
            line_start=cluster.representative.line_end + 1,
            line_end=cluster.representative.line_end + len(note_lines),
            category="reference_note"
        )
        compressed.append(note_para)

        # Track savings
        stats.duplicates_removed += (cluster.count - 1)
        for member in cluster.members[1:]:  # Skip representative
            stats.bytes_saved += len(member.content)

    # Calculate averages
    if stats.clusters_compressed > 0:
        stats.avg_cluster_size = stats.paragraphs_clustered / stats.clusters_compressed
        total_sim = sum(c.avg_similarity for c in clusters)
        stats.avg_similarity = total_sim / stats.clusters_compressed

    return compressed, stats


def cluster_and_compress_file(
    file_path: Path,
    paragraphs: List[Paragraph],
    output_path: Optional[Path] = None,
    model_key: str = 'bge-large',
    min_cluster_size: int = 5,
    similarity_threshold: float = 0.85,
    add_cross_references: bool = True,
    dry_run: bool = False
) -> Tuple[ClusterStats, Optional[str]]:
    """
    Cluster and compress a file's paragraphs (Phase 2).

    Args:
        file_path: Source file path
        paragraphs: Pre-extracted paragraphs (after Phase 1)
        output_path: Output path (None = overwrite input)
        model_key: Embedding model to use
        min_cluster_size: Minimum cluster size
        similarity_threshold: Minimum similarity within cluster
        add_cross_references: Add "See Also" links
        dry_run: Don't write output

    Returns:
        (statistics, compressed_content)
    """
    # Check dependencies
    all_available, missing = check_dependencies()
    if not all_available:
        raise ImportError(
            f"Missing required packages: {', '.join(missing)}\n"
            f"Install with: pip install skill-seekers[rag]"
        )

    # Generate embeddings
    print(f"Generating embeddings for {len(paragraphs)} paragraphs...")
    model = get_embedding_model(model_key)
    embeddings = generate_embeddings(paragraphs, model=model, show_progress=True)

    # Cluster paragraphs
    clusters = cluster_paragraphs(
        paragraphs,
        embeddings,
        min_cluster_size=min_cluster_size,
        similarity_threshold=similarity_threshold
    )

    # Compress with hybrid strategy
    compressed, stats = compress_with_clusters(
        paragraphs,
        clusters,
        add_cross_references=add_cross_references
    )

    # Reconstruct content
    compressed_content = '\n\n'.join(p.content for p in compressed)

    if not dry_run and output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(compressed_content)

    return stats, compressed_content if dry_run else None


def generate_cluster_report(stats: ClusterStats) -> str:
    """
    Generate a human-readable report of clustering results.

    Args:
        stats: Clustering statistics

    Returns:
        Formatted report string
    """
    lines = [
        "=" * 70,
        "PHASE 2: SEMANTIC CLUSTERING REPORT",
        "=" * 70,
        "",
        f"Clusters Found:      {stats.clusters_found:>6}",
        f"Clusters Compressed: {stats.clusters_compressed:>6}",
        f"Paragraphs Clustered: {stats.paragraphs_clustered:>6}",
        f"Unique Paragraphs:   {stats.unique_paragraphs:>6}",
        "",
        f"Duplicates Removed:  {stats.duplicates_removed:>6} paragraphs",
        f"Bytes Saved:         {stats.bytes_saved:>6} bytes ({stats.bytes_saved / 1024:.1f} KB)",
        "",
        f"Avg Cluster Size:    {stats.avg_cluster_size:>6.1f} paragraphs",
        f"Avg Similarity:      {stats.avg_similarity:>6.1%}",
        "",
        "=" * 70,
    ]

    return '\n'.join(lines)


if __name__ == '__main__':
    import sys
    from .deduplicator import extract_paragraphs, deduplicate_exact

    if len(sys.argv) < 2:
        print("Usage: python embedding_clusterer.py <markdown_file> [--dry-run] [--model bge-large|mpnet-base|minilm]")
        sys.exit(1)

    file_path = Path(sys.argv[1])
    dry_run = '--dry-run' in sys.argv

    # Parse model argument
    model_key = 'bge-large'
    if '--model' in sys.argv:
        idx = sys.argv.index('--model')
        if idx + 1 < len(sys.argv):
            model_key = sys.argv[idx + 1]

    # Check dependencies
    all_available, missing = check_dependencies()
    if not all_available:
        print(f"ERROR: Missing required packages: {', '.join(missing)}")
        print("Install with: pip install skill-seekers[rag]")
        sys.exit(1)

    # Read and extract paragraphs
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    paragraphs = extract_paragraphs(content, str(file_path))

    # Apply Phase 1 first (remove exact duplicates)
    paragraphs, _ = deduplicate_exact(paragraphs)

    # Apply Phase 2 (semantic clustering)
    stats, compressed = cluster_and_compress_file(
        file_path,
        paragraphs,
        model_key=model_key,
        dry_run=dry_run
    )

    print(generate_cluster_report(stats))

    if dry_run and compressed:
        print("\nCompressed content preview (first 1000 chars):")
        print(compressed[:1000])
