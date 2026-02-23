# OpenResearcher

A fully open, end-to-end pipeline for long-horizon deep research.

**Status:** Early development — see [Roadmap](SPEC.md#11-roadmap-and-milestones).

---

## What it does

OpenResearcher covers the complete stack from raw web crawl to a self-improving agentic researcher:

1. **Data pipeline** — crawl → ingest → Markdown → keyword index + vector index
2. **Modeling pipeline** — SFT on reasoning traces → evaluation → hosted model
3. **Agentic scaffolding** — query → tree search (wide + deep) → evaluate → reconcile → answer

The agent logs every decision as a structured trace tree. Accepted traces feed back into the SFT training data, creating a self-improvement loop.

**Guiding principle:** complete reproducibility. Every artifact is versioned and reproducible from a single config file.

---

## Documentation

| Document | Purpose |
|---|---|
| [`SPEC.md`](SPEC.md) | Full technical specification (architecture, schemas, interfaces) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Contributor guide (branching, testing, code standards, review process) |
| [`CLAUDE.md`](CLAUDE.md) | Engineering preferences and plan-mode review protocol for Claude Code |
| [`configs/default.yaml`](configs/default.yaml) | Default configuration for all components |

---

## Quickstart

```bash
# Clone and set up
git clone <repo-url>
cd deep_search

# Create virtual environment (Python ≥ 3.11 required)
python -m venv .venv && source .venv/bin/activate

# Install with dev dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install

# Run tests
pytest tests/unit/ -q
```

---

## Project structure

```
src/deep_search/
├── schemas/       Pydantic data models (shared across all components)
├── pipeline/      Data pipeline: crawler, ingestion, markdown, indexing
├── modeling/      SFT training, evaluation, model serving
└── agent/         Agentic scaffolding: orchestrator, planner, worker, evaluator, reconciler, tracer
```

---

## License

Apache 2.0
