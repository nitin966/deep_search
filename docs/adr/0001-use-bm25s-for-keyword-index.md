# ADR-0001: Use BM25s for Keyword Index

**Status:** Accepted

## Context

The pipeline needs a BM25 keyword index over potentially millions of Markdown documents.
Options considered:

- **Elasticsearch / OpenSearch**: full-featured, battle-tested, but requires a JVM and a running service, which complicates local development and reproducibility.
- **Whoosh**: pure Python, but unmaintained and slow on large corpora.
- **BM25s**: pure Python, actively maintained, vectorized via NumPy/SciPy, no JVM. Produces serializable index files.
- **Tantivy (via PyO3 bindings)**: Rust-based, very fast, but adds a Rust toolchain dependency.

## Decision

Use **BM25s** as the default keyword index implementation.

## Consequences

- No JVM or Rust toolchain required for local development or CI.
- Index serializes to a directory of NumPy arrays — easily content-addressed and version-controlled (the index snapshot hash can be embedded in downstream artifact names).
- Performance is acceptable for corpora up to ~10M documents on a single machine; if we scale beyond that, we can swap to Tantivy or Elasticsearch behind the `KeywordIndex` Protocol without touching downstream code.
- Incremental updates require re-tokenizing new documents but not rebuilding the full matrix; this is acceptable for our update frequency.
