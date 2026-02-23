# ADR-0003: Use Protocol Classes for All Component Interfaces

**Status:** Accepted

## Context

The system has many swappable components (crawler, keyword index, vector index, LLM client, etc.).
We need a way to express these interfaces that:

1. Enforces that implementations satisfy the interface without requiring inheritance.
2. Keeps downstream code decoupled from implementation details.
3. Works well with mypy strict type checking.

Options:
- **Abstract Base Classes (ABC)**: explicit inheritance required; couples implementations to the interface class.
- **`typing.Protocol`**: structural subtyping — any class that implements the required methods satisfies the protocol, with no inheritance needed.
- **Duck typing with no formal interface**: no enforcement; type checker cannot verify correctness.

## Decision

Use `typing.Protocol` for all component interfaces defined in `src/deep_search/*/base.py` files.

Implementations are registered (via `runtime_checkable` if needed) but do not inherit from the Protocol.

## Consequences

- Third-party libraries can satisfy our interfaces without modification (e.g., a hypothetical community BM25 implementation would work if it exposes the right methods).
- mypy enforces protocol conformance at static analysis time.
- No import-time coupling between components: a module that uses a `KeywordIndex` imports only the Protocol, never the concrete `BM25Index` class.
- The trade-off is that IDEs may have slightly weaker "go to implementation" support compared to ABC — acceptable given the benefits.
