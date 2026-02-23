# Contributing to OpenResearcher

This guide is for human contributors and coding agents alike.
Read it fully before opening a PR.

---

## Table of Contents

1. [Philosophy](#1-philosophy)
2. [Getting Started](#2-getting-started)
3. [Branch and PR Discipline](#3-branch-and-pr-discipline)
4. [Commit Messages](#4-commit-messages)
5. [Code Standards](#5-code-standards)
6. [Testing Requirements](#6-testing-requirements)
7. [Documentation Standards](#7-documentation-standards)
8. [Code Review Process](#8-code-review-process)
9. [Release Process](#9-release-process)

---

## 1. Philosophy

> "Engineered enough" — not fragile/hacky, not prematurely abstracted.

Five principles that govern every line of code in this repo:

1. **DRY aggressively.** Any logic appearing twice is a candidate for extraction. Three times is mandatory.
2. **Tests are not optional.** Well-tested code is the baseline, not a bonus. If you are unsure whether to write a test, write it.
3. **Handle edge cases explicitly.** Do not assume the happy path. Identify failure modes before implementing the success case.
4. **Explicit over clever.** Clear, readable, verbose-if-needed code beats terse or magic code every time.
5. **Small, focused changes.** A PR that does one thing is easy to review, easy to revert, and easy to reason about.

---

## 2. Getting Started

### Prerequisites

- Python ≥ 3.11
- `git`
- `uv` (recommended) or `pip`

### Setup

```bash
# Clone
git clone <repo-url>
cd deep_search

# Create virtual environment and install all dependencies
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"

# Install pre-commit hooks (mandatory)
pre-commit install

# Verify setup
pytest tests/ -x -q
mypy src/
```

### Environment variables

Copy `.env.example` to `.env` and fill in values. **Never commit `.env`.**

---

## 3. Branch and PR Discipline

### Branch naming

```
feature/<short-description>   # new functionality
fix/<short-description>       # bug fix
test/<short-description>      # tests only, no production code changes
refactor/<short-description>  # internal restructuring, no behavior change
chore/<short-description>     # tooling, CI, dependency updates
docs/<short-description>      # documentation only
perf/<short-description>      # performance improvement
```

Use lowercase kebab-case. Keep it under 50 characters after the prefix.

### PR size limits

| Metric | Limit |
|---|---|
| Changed lines (excluding tests, generated code) | ≤ 400 |
| Files changed | ≤ 10 |
| Logical concerns addressed | 1 |

If your change is larger, split it into a stack of smaller PRs. Prefer a preparatory refactor PR followed by a feature PR over one giant PR.

### What belongs in one PR

A PR should answer "yes" to: **"Can a reviewer understand and evaluate this change in a single sitting?"**

One PR = one of:
- One new component (e.g., the BM25 indexer)
- One bug fix with its regression test
- One refactor of a bounded module
- One documentation update

Do not bundle unrelated fixes, style cleanups, or dependency bumps into a feature PR.

### Draft PRs

Open a draft PR early if you want feedback on direction before the implementation is complete. Mark it ready for review only when all checks pass.

---

## 4. Commit Messages

Format: `<type>(<scope>): <imperative summary>`

```
feat(crawler):     add per-domain rate limiting
fix(vector_index): handle zero-length query in search
test(reconciler):  cover all-rejected-branches edge case
refactor(schemas): extract shared BaseDocument mixin
chore(ci):         add mypy to GitHub Actions workflow
docs(spec):        clarify budget exhaustion control flow
perf(ingestion):   parallelize MinHash computation with ProcessPoolExecutor
```

Rules:
- Summary is imperative mood, lowercase, no trailing period, ≤ 72 chars.
- Body (optional): wrap at 72 chars, explain *why* not *what*.
- Reference issues: `Closes #42`, `Part of #17`.
- No "WIP", "fix stuff", "update", or "changes" as the entire message.

---

## 5. Code Standards

### Python style

- **Formatter:** `ruff format` (Black-compatible). Non-negotiable.
- **Linter:** `ruff check` with the rule set in `pyproject.toml`.
- **Type checker:** `mypy` in strict mode for `src/`. No untyped functions.
- **Import order:** `ruff` handles this automatically (isort-compatible).

### Type annotations

Every public function signature must be fully annotated:

```python
# Good
def search(self, query: str, top_k: int = 10) -> list[SearchResult]:
    ...

# Bad — missing return type
def search(self, query, top_k=10):
    ...
```

Use `Any` only when genuinely unavoidable; always add a comment explaining why.

### Interfaces

Define `Protocol` classes for every component boundary. Implementations depend on protocols, never on concrete classes from sibling modules.

```python
# src/deep_search/pipeline/indexing/base.py
from typing import Protocol
from deep_search.schemas import MarkdownDocument, SearchResult

class KeywordIndex(Protocol):
    def build(self, documents: Iterable[MarkdownDocument]) -> None: ...
    def search(self, query: str, top_k: int) -> list[SearchResult]: ...
    def save(self, path: Path) -> None: ...
    def load(self, path: Path) -> None: ...
```

### Data schemas

Use `pydantic.BaseModel` for every data object that crosses a component boundary. No raw `dict` at boundaries.

### Logging

```python
import logging
logger = logging.getLogger(__name__)

# Good
logger.info("Built index with %d documents", doc_count)

# Bad
print(f"Built index with {doc_count} documents")
```

### Error handling

```python
# Good — context preserved, specific exception type
try:
    result = external_api_call()
except ExternalAPIError as exc:
    raise IndexBuildError(f"Failed to embed batch {batch_id}") from exc

# Bad — swallows context
try:
    result = external_api_call()
except Exception:
    return None
```

For external I/O, use `tenacity`:

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=2, max=16))
def call_llm(prompt: str) -> str:
    ...
```

### No magic numbers

Name every constant. If it appears in more than one place, put it in `constants.py`.

---

## 6. Testing Requirements

### Coverage targets

| Scope | Minimum line coverage |
|---|---|
| `src/deep_search/schemas/` | 100% |
| `src/deep_search/pipeline/` | 90% |
| `src/deep_search/modeling/` | 85% |
| `src/deep_search/agent/` | 90% |
| Overall `src/` | 90% |

Coverage is enforced in CI. PRs that drop coverage below these thresholds are blocked.

### Test structure

```
tests/
├── conftest.py           # shared fixtures (tmp_path, sample corpus, mock LLM client)
├── unit/                 # fast, no I/O, all externals mocked
│   ├── pipeline/
│   │   ├── crawler/
│   │   │   └── test_crawler.py
│   │   └── indexing/
│   │       ├── test_bm25.py
│   │       └── test_vector.py
│   └── agent/
│       ├── test_orchestrator.py
│       ├── test_reconciler.py
│       └── test_budget.py
├── integration/          # real data, real I/O on fixtures, no network
│   ├── test_pipeline_integration.py
│   └── test_agent_integration.py
└── e2e/                  # full pipeline smoke test on tiny fixture corpus
    └── test_full_pipeline.py
```

Mirror the `src/` structure exactly. One test module per source module.

### Test quality rules

1. **One assertion concept per test.** Split tests that have "and" in their name.
2. **Test the contract, not the implementation.** If the test breaks when you refactor internals without changing behavior, the test is wrong.
3. **All edge cases explicitly tested:** empty inputs, boundary values, error conditions, budget exhaustion.
4. **Property-based tests** with `hypothesis` for all Pydantic schemas and any function with numeric inputs.
5. **No `time.sleep()` in tests.** Use `unittest.mock.patch` or `freezegun`.
6. **No network calls in unit or integration tests.** Use `responses` or `pytest-httpx` to mock HTTP.
7. **Fixtures in `conftest.py`** — never inline large test data inside a test function.

### Running tests

```bash
# All tests with coverage
pytest tests/ --cov=src/deep_search --cov-report=term-missing -q

# Unit only (fast)
pytest tests/unit/ -x -q

# Integration only
pytest tests/integration/ -x -q

# E2E (slow — run before merging to main)
pytest tests/e2e/ -x -q
```

---

## 7. Documentation Standards

### Docstrings

All public classes, methods, and functions require a Google-style docstring:

```python
def search(self, query: str, top_k: int = 10) -> list[SearchResult]:
    """Search the index for documents relevant to the query.

    Args:
        query: Natural-language search query. Must be non-empty.
        top_k: Maximum number of results to return.

    Returns:
        List of SearchResult objects ordered by descending score.
        Returns an empty list if the index is empty or no results match.

    Raises:
        IndexNotLoadedError: If the index has not been built or loaded.
        ValueError: If query is empty or top_k < 1.
    """
```

Rules:
- Private methods (`_name`): docstring optional, but encouraged for complex logic.
- Class docstrings describe the responsibility and invariants of the class, not how to construct it.
- Do not describe *what* the code does if the code already reads clearly — describe *why* or *when*.

### Module-level docstrings

Every `*.py` file in `src/` starts with a one-sentence module docstring:

```python
"""BM25 keyword index implementation using the BM25s library."""
```

### README and SPEC

- `README.md`: project overview, quickstart, links to SPEC and CONTRIBUTING. Keep it short.
- `SPEC.md`: the authoritative technical specification. Update it *before* implementing a design change.
- Do not duplicate content between SPEC and CONTRIBUTING. Cross-reference instead.

### Architecture Decision Records (ADRs)

For significant design decisions (choice of technology, trade-off between approaches), create a file in `docs/adr/`:

```
docs/adr/
└── 0001-use-faiss-for-vector-index.md
```

Template:
```markdown
# ADR-NNNN: <decision title>

**Status:** Accepted | Superseded by ADR-MMMM | Deprecated

## Context
What situation or problem motivated this decision?

## Decision
What was decided?

## Consequences
What are the expected results, trade-offs, and risks?
```

---

## 8. Code Review Process

### Reviewer checklist

Before approving, verify:

- [ ] PR is small and focused on one concern.
- [ ] All CI checks pass (lint, type check, tests, coverage).
- [ ] New code has tests; coverage has not dropped.
- [ ] Public functions and classes have docstrings.
- [ ] No hardcoded secrets, magic numbers, or `print()` statements.
- [ ] Error cases are handled explicitly, not silently.
- [ ] No DRY violations introduced.
- [ ] SPEC.md updated if behavior or interfaces changed.

### Review feedback style

- Be specific: reference file and line number.
- Distinguish blocking (`[blocking]`) from advisory (`[nit]`) comments.
- Suggest the fix, not just the problem.
- Approve with conditions if the fix is mechanical and the direction is correct.

### Merge policy

- **Squash merge** for feature branches (clean history on main).
- **Merge commit** for release branches (preserve release structure).
- Delete branch after merge.
- Do not merge your own PR without at least one approval (except chore/docs with no logic changes).

---

## 9. Release Process

_(To be defined once M1 is complete.)_

Placeholder:
- Semantic versioning: `MAJOR.MINOR.PATCH`.
- Changelog maintained in `CHANGELOG.md` (Keep a Changelog format).
- Releases tagged as `v<version>` on `main`.
- Docker images published on tag.
