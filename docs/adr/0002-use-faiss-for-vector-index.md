# ADR-0002: Use FAISS for Vector Index

**Status:** Accepted

## Context

We need a dense vector index for semantic retrieval over document chunks.
Options considered:

- **FAISS**: Meta AI, fully open source, GPU-optional, battle-tested at scale, Python bindings via `faiss-cpu` / `faiss-gpu`.
- **Hnswlib**: fast approximate nearest neighbor, pure C++ with Python bindings, but no GPU support and limited index types.
- **Chroma / Qdrant / Weaviate**: vector database services with additional features (metadata filtering, persistence); add operational complexity and service dependencies.
- **ScaNN**: Google, high performance, but license is more restrictive and ecosystem is smaller.

## Decision

Use **FAISS** with `faiss-cpu` as the default. GPU usage is opt-in via config.

Index type selection:
- `IndexFlatIP` (exact cosine, via L2-normalized vectors) for corpora with <1M chunks.
- `IndexIVFFlat` for larger corpora where approximate search is acceptable.

## Consequences

- No running service required; index is file-based (`*.faiss` + metadata JSONL).
- `faiss-cpu` installs via pip, no CUDA required for development.
- Index files can be content-addressed by hashing the corpus used to build them.
- Swapping to a vector database service later is possible behind the `VectorIndex` Protocol.
- `IndexFlatIP` is exact (no recall loss) but O(n) query time; the IVF transition point needs profiling once real corpus sizes are known.
