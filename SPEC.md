# OpenResearcher: Technical Specification

**Version:** 0.1.0-draft
**Status:** Living document — update as design decisions are finalized

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Goals and Non-Goals](#2-goals-and-non-goals)
3. [System Architecture](#3-system-architecture)
4. [Phase 1 — Data Pipeline](#4-phase-1--data-pipeline)
5. [Phase 2 — Modeling Pipeline](#5-phase-2--modeling-pipeline)
6. [Phase 3 — Agentic Scaffolding](#6-phase-3--agentic-scaffolding)
7. [Cross-Cutting Concerns](#7-cross-cutting-concerns)
8. [Data Schemas](#8-data-schemas)
9. [Configuration](#9-configuration)
10. [Evaluation and Metrics](#10-evaluation-and-metrics)
11. [Roadmap and Milestones](#11-roadmap-and-milestones)
12. [Glossary](#12-glossary)

---

## 1. Project Overview

**OpenResearcher** is a fully open, end-to-end pipeline for long-horizon deep research. It covers every stage from raw web crawl to a self-improving agentic researcher:

```
Web / Corpus
    │
    ▼
┌─────────────────────┐
│   Data Pipeline      │  crawl → ingest → markdown → keyword index + vector index
└──────────┬──────────┘
           │
    ▼
┌─────────────────────┐
│   Modeling Pipeline  │  SFT on reasoning traces → evaluation → hosted model
└──────────┬──────────┘
           │
    ▼
┌─────────────────────┐
│  Agentic Scaffolding │  query → tree search (wide + deep) → evaluate →
│                      │  reconcile → accept or refine hypothesis → log trace
└─────────────────────┘
           │
    ▼  (trace loop)
Improved training data → re-SFT
```

**Guiding principle:** complete reproducibility. Every artifact (raw pages, parsed markdown, index snapshots, training splits, model checkpoints, agent trace trees) must be versioned and reproducible from a single config file.

---

## 2. Goals and Non-Goals

### Goals

- **Reproducibility** — a single config + seed reproduces every artifact end-to-end.
- **Full open-source stack** — no closed dependencies for any core stage.
- **Modularity** — each phase (crawl, index, SFT, agent) is independently runnable and testable.
- **Self-improvement loop** — agent trace trees feed back into SFT training data.
- **Cost / accuracy / latency balance** — budget constraints are first-class citizens, not afterthoughts.
- **Observability** — every agent decision, search result, and evaluation score is logged at trace level.

### Non-Goals

- A production-grade multi-tenant SaaS.
- Support for proprietary closed-source models as the core reasoning engine (they may be used as evaluators in experiments).
- Real-time web crawling during agent inference (index is pre-built; live crawl is a future extension).

---

## 3. System Architecture

### 3.1 High-Level Component Map

```
┌──────────────────────────────────────────────────────────────────┐
│                        Configuration Layer                        │
│            (configs/  — YAML, validated with Pydantic)           │
└──────────────────────────────────────────────────────────────────┘
         │                   │                    │
         ▼                   ▼                    ▼
┌────────────────┐  ┌─────────────────┐  ┌─────────────────────┐
│  Data Pipeline │  │ Model Pipeline  │  │ Agentic Scaffolding │
│                │  │                 │  │                     │
│ • Crawler      │  │ • SFT Trainer   │  │ • Orchestrator      │
│ • Ingestion    │  │ • Evaluator     │  │ • Tree Planner      │
│ • MD Converter │  │ • Model Server  │  │ • Leaf Evaluator    │
│ • KW Indexer   │  │                 │  │ • Reconciler        │
│ • Vec Indexer  │  │                 │  │ • Budget Manager    │
└───────┬────────┘  └────────┬────────┘  │ • Trace Logger      │
        │                    │           └──────────┬──────────┘
        ▼                    ▼                      ▼
┌────────────────┐  ┌─────────────────┐  ┌─────────────────────┐
│  Artifact Store│  │ Model Registry  │  │  Trace Store        │
│  (raw/, md/,   │  │ (checkpoints/,  │  │  (traces/ — JSONL)  │
│   indexes/)    │  │  evals/)        │  │                     │
└────────────────┘  └─────────────────┘  └─────────────────────┘
```

### 3.2 Interface Contracts

Each component exposes a typed Python interface. Downstream components depend only on the interface, never on implementation internals. This enables component-level swapping (e.g., swap BM25 for another keyword engine) without touching dependent code.

### 3.3 Technology Choices (defaults, all swappable via config)

| Concern | Default Choice | Rationale |
|---|---|---|
| HTTP crawl | `scrapy` | Mature, async, robots.txt-aware |
| HTML→Markdown | `trafilatura` | High accuracy on editorial content |
| Keyword index | `BM25s` (pure-Python) | No JVM dependency |
| Vector index | `faiss` (flat + IVF) | Fully open, GPU-optional |
| Embeddings | `sentence-transformers` | Open weights, good quality |
| SFT framework | `trl` + `transformers` | HuggingFace ecosystem |
| Model serving | `vllm` | High-throughput, open source |
| Experiment tracking | `mlflow` | Self-hostable |
| Task queue | `celery` + `redis` | Reliable distributed tasks |
| Config validation | `pydantic-settings` | Type-safe YAML/env configs |

---

## 4. Phase 1 — Data Pipeline

### 4.1 Crawler

**Responsibility:** Fetch raw HTML (and PDF) pages from a seed list of URLs or domains. Respect robots.txt and rate limits.

**Interface:**
```python
class Crawler(Protocol):
    def crawl(self, seeds: list[str], config: CrawlConfig) -> Iterator[RawPage]:
        ...
```

**`RawPage` schema** — see [§8.1](#81-rawpage).

**Key behaviors:**
- Deduplication by URL (normalized) and content hash.
- Politeness: configurable delay, per-domain concurrency limit.
- Resume support: stores frontier state so interrupted crawls continue.
- Output: one JSONL file per crawl shard, gzipped, in `data/raw/`.

**Configuration knobs:** `seeds`, `max_pages`, `max_depth`, `user_agent`, `delay_seconds`, `allowed_domains`, `blocked_patterns`.

### 4.2 Ingestion

**Responsibility:** Validate, deduplicate, and normalize raw pages into a canonical intermediate form before conversion.

**Interface:**
```python
class Ingestor(Protocol):
    def ingest(self, raw_pages: Iterable[RawPage]) -> Iterator[IngestedPage]:
        ...
```

**Key behaviors:**
- Schema validation (required fields, byte-length sanity checks).
- Language detection; filter to configured target languages (default: `en`).
- Content deduplication using MinHash LSH.
- Tracks provenance: source URL, crawl timestamp, shard ID.

### 4.3 Markdown Converter

**Responsibility:** Convert HTML/PDF to clean, structured Markdown. Preserve headings, lists, tables, and code blocks. Strip boilerplate (nav, footers, ads).

**Interface:**
```python
class MarkdownConverter(Protocol):
    def convert(self, page: IngestedPage) -> MarkdownDocument:
        ...
```

**Key behaviors:**
- Uses `trafilatura` as primary extractor with fallback to `readability-lxml`.
- Normalizes Unicode (NFC), collapses excessive whitespace.
- Outputs `MarkdownDocument` with: `doc_id`, `url`, `title`, `body_md`, `metadata`.
- Stored in `data/md/` as JSONL shards.

### 4.4 Keyword Index (BM25)

**Responsibility:** Build a BM25 index over the markdown corpus for fast lexical retrieval.

**Interface:**
```python
class KeywordIndex(Protocol):
    def build(self, documents: Iterable[MarkdownDocument]) -> None: ...
    def search(self, query: str, top_k: int) -> list[SearchResult]: ...
    def save(self, path: Path) -> None: ...
    def load(self, path: Path) -> None: ...
```

**Key behaviors:**
- Tokenization: whitespace + punctuation split, lowercased, stopword removal optional.
- Field-weighted: title tokens weighted 3×, headings 2×, body 1×.
- Index stored in `data/indexes/bm25/`.
- Supports incremental updates (new docs appended without full rebuild).

### 4.5 Vector Index

**Responsibility:** Build a dense vector index using sentence embeddings for semantic retrieval.

**Interface:**
```python
class VectorIndex(Protocol):
    def build(self, documents: Iterable[MarkdownDocument]) -> None: ...
    def search(self, query: str, top_k: int) -> list[SearchResult]: ...
    def save(self, path: Path) -> None: ...
    def load(self, path: Path) -> None: ...
```

**Key behaviors:**
- Chunking: split `body_md` into ~512-token overlapping chunks with stride 128.
- Embedding model: configurable; default `sentence-transformers/all-MiniLM-L6-v2`.
- FAISS index type: `IndexFlatIP` for small corpora, `IndexIVFFlat` for >1M chunks.
- Metadata store (chunk → doc_id, offset) stored alongside FAISS file.
- Index stored in `data/indexes/vector/`.

### 4.6 Hybrid Retriever

**Responsibility:** Combine keyword and vector results using Reciprocal Rank Fusion (RRF).

```python
class HybridRetriever(Protocol):
    def retrieve(self, query: str, top_k: int) -> list[SearchResult]: ...
```

RRF score: `score(d) = Σ_r 1 / (k + rank_r(d))` where `k=60` by default.

---

## 5. Phase 2 — Modeling Pipeline

### 5.1 Training Data — Reasoning Traces

SFT training data consists of **research trajectories**: structured traces of an agent solving a research question step by step. Each trajectory is a tree path from root question to final answer, including:

- The initial query
- Each sub-query issued
- Retrieved documents (top-k snippets)
- The model's chain-of-thought reasoning at each step
- The final synthesized answer
- An outcome label (accepted / rejected / partial)

**Schema** — see [§8.4](#84-trainingtrajectory).

Trajectories are initially bootstrapped by running a capable teacher model (e.g., large open-weights LLM) with structured prompting, then filtered by quality scoring.

### 5.2 SFT Trainer

**Responsibility:** Fine-tune a base open-weights LLM on the reasoning trajectory dataset.

**Interface:**
```python
class SFTTrainer(Protocol):
    def train(self, config: SFTConfig) -> TrainingResult: ...
```

**Key behaviors:**
- Uses `trl.SFTTrainer` with `transformers` and `peft` (LoRA by default for memory efficiency).
- Input format: trajectory rendered as a structured chat template.
- Gradient checkpointing enabled by default.
- Saves checkpoints to `models/checkpoints/<run_id>/`.
- Logs metrics (loss, grad norm, lr) to MLflow.
- Supports resuming from checkpoint.

**SFTConfig knobs:** `base_model`, `lora_rank`, `lora_alpha`, `learning_rate`, `batch_size`, `max_seq_len`, `num_epochs`, `warmup_ratio`, `dataset_path`, `output_dir`, `seed`.

### 5.3 Model Evaluator

**Responsibility:** Evaluate a checkpoint on held-out research questions using automatic metrics and (optionally) LLM-as-judge.

**Metrics:**
- **ROUGE-L** vs. reference answers
- **BERTScore** (semantic similarity)
- **Citation accuracy**: fraction of cited documents that actually support the claim
- **Hallucination rate**: factual claims not grounded in retrieved context (LLM-as-judge)
- **Search efficiency**: average number of retrieval steps to reach acceptable answer

**Interface:**
```python
class ModelEvaluator(Protocol):
    def evaluate(self, model_path: str, eval_set: Path, config: EvalConfig) -> EvalResult: ...
```

Results stored in `models/evals/<run_id>/eval_results.json`.

### 5.4 Model Server

**Responsibility:** Serve the fine-tuned model via an OpenAI-compatible REST API for use by the agentic scaffolding.

**Implementation:** `vllm` OpenAI-compatible server. Launched as a managed subprocess or separate service.

**Interface consumed by scaffolding:**
```
POST /v1/chat/completions
```
Standard OpenAI Chat Completions format. The scaffolding is model-agnostic: any endpoint implementing this spec works.

---

## 6. Phase 3 — Agentic Scaffolding

This is the core research engine. It takes a user query and produces a grounded, synthesized answer by iteratively searching, reasoning, evaluating, and refining.

### 6.1 Overview — Research Tree

The agent maintains a **research tree**:

```
Root: User Query
│
├── Hypothesis A (wide exploration)
│   ├── Sub-query A1 → [retrieved docs] → reasoning → partial answer
│   ├── Sub-query A2 → [retrieved docs] → reasoning → partial answer
│   └── Synthesis A → score(A)
│
├── Hypothesis B
│   └── Sub-query B1 → ...
│
└── Reconciler
    ├── Accept best-scored synthesis
    └── OR: generate refined Hypothesis C, D ... (iterate)
```

Tree traversal balances **width** (explore diverse hypotheses) and **depth** (drill into a promising hypothesis) guided by the model's reasoning trace and budget constraints.

### 6.2 Orchestrator

**Responsibility:** Top-level controller. Manages the research tree, dispatches tasks, enforces budget, and returns the final answer.

```python
class Orchestrator:
    def research(self, query: str, budget: Budget) -> ResearchResult: ...
```

**Budget** is a first-class object:
```python
@dataclass
class Budget:
    max_steps: int          # total tree nodes
    max_tokens: int         # total LLM tokens (input + output)
    max_latency_seconds: float
    max_cost_usd: float     # estimated from token pricing
```

The orchestrator tracks consumption against all budget dimensions and signals termination when any limit is approached.

### 6.3 Tree Planner

**Responsibility:** Given the current tree state and the model's reasoning, decide whether to go **wide** (new hypothesis branch) or **deep** (extend an existing branch), or **terminate**.

Decision inputs:
- Current node's partial answer quality score
- Number of active branches
- Remaining budget fractions
- Model's explicit "confidence" signal in its reasoning trace

Decision outputs: `Expand(node_id)`, `NewBranch(hypothesis)`, `Terminate`.

### 6.4 Leaf Worker

**Responsibility:** Execute a single research step at a leaf node:
1. Issue a sub-query to the hybrid retriever.
2. Format retrieved snippets into a context window.
3. Call the hosted LLM with a structured prompt (system prompt + context + current reasoning so far).
4. Parse the model's response: extract reasoning chain, sub-answer, confidence, and next sub-query suggestions.

```python
class LeafWorker:
    def step(self, node: TreeNode, context: ResearchContext) -> StepResult: ...
```

### 6.5 Leaf Evaluator

**Responsibility:** Score a leaf node's partial answer for quality, factual grounding, and relevance.

Scoring dimensions (all 0–1):
- **Relevance**: cosine similarity of answer embedding to query embedding.
- **Groundedness**: fraction of answer claims attributable to retrieved snippets (checked by a small extraction model or regex heuristics).
- **Completeness**: estimated by asking the LLM "does this fully answer the original query?".

```python
class LeafEvaluator:
    def score(self, node: TreeNode, query: str) -> NodeScore: ...
```

### 6.6 Reconciler

**Responsibility:** Merge results from multiple branches into a single synthesized answer, or decide that further exploration is needed.

Algorithm:
1. Collect all leaf nodes with score ≥ threshold.
2. If none meet threshold and budget remains → signal Tree Planner to open new branches.
3. If ≥1 meets threshold → synthesize: concatenate top-k partial answers, call LLM with synthesis prompt, produce final answer with citations.
4. Score final answer; if score ≥ acceptance threshold → emit `ResearchResult`. Else → refine.

```python
class Reconciler:
    def reconcile(self, nodes: list[TreeNode], query: str, budget: Budget) -> ReconcilerDecision: ...
```

`ReconcilerDecision` is one of `Accept(answer)`, `Refine(new_hypotheses)`, `Exhaust(best_answer)`.

### 6.7 Trace Logger

**Responsibility:** Record the complete research tree at every step in a structured, queryable format.

- Writes JSONL to `data/traces/<session_id>.jsonl`.
- Each event: `{timestamp, session_id, node_id, parent_id, event_type, payload}`.
- Event types: `query`, `retrieve`, `llm_call`, `score`, `branch`, `reconcile`, `accept`, `terminate`.
- Traces are the primary source of new SFT training data (the self-improvement loop).

### 6.8 Self-Improvement Loop

After an agent session:
1. Trace Logger outputs are post-processed into `TrainingTrajectory` objects.
2. Trajectories from accepted paths are labeled as positive; terminated/rejected paths as negative or filtered out.
3. Positive trajectories are appended to the SFT training dataset.
4. Periodic re-SFT runs incorporate new trajectories to improve the model.

---

## 7. Cross-Cutting Concerns

### 7.1 Logging

- Standard Python `logging` with structured JSON formatter in production.
- Log levels: `DEBUG` (full trace), `INFO` (step summaries), `WARNING`, `ERROR`.
- Every module uses `logging.getLogger(__name__)`.
- No `print()` statements in library code.

### 7.2 Error Handling

- External calls (HTTP, LLM API, index I/O) use explicit retry with exponential backoff (`tenacity`).
- Errors do not silently swallow exceptions; they propagate with context via `raise ... from e`.
- Budget exhaustion is a normal control-flow condition, not an exception.

### 7.3 Observability

- MLflow for experiment tracking (training runs, eval runs).
- OpenTelemetry spans for agent step timing (exported to Jaeger or stdout).
- Prometheus metrics endpoint on the model server.

### 7.4 Reproducibility

- All randomness seeded via `config.seed`.
- Data pipeline outputs are content-addressed (SHA-256 hash in filename).
- Model checkpoints include the full config used to produce them.
- Index snapshots versioned by corpus content hash.

### 7.5 Testing Strategy

See `CONTRIBUTING.md` for full testing guidelines. Summary:

| Layer | Type | Tool | Target Coverage |
|---|---|---|---|
| Unit | per-function | `pytest` | ≥90% line coverage |
| Integration | component boundaries | `pytest` + fixtures | All public interfaces |
| End-to-end | full pipeline smoke | `pytest` + small corpus | One full run per PR to main |
| Property | data schema invariants | `hypothesis` | Critical schemas |

### 7.6 Security

- No secrets in code or configs committed to the repo. Use environment variables.
- Crawler respects `robots.txt` and rate limits by default; disabling either requires explicit config opt-in.
- Model server does not expose internal file paths in error responses.

---

## 8. Data Schemas

All schemas defined as `pydantic` models in `src/deep_search/schemas/`.

### 8.1 RawPage

```python
class RawPage(BaseModel):
    url: str                    # normalized URL
    fetched_at: datetime
    status_code: int
    content_type: str           # e.g. "text/html"
    raw_bytes: bytes
    shard_id: str
    crawl_config_hash: str      # SHA-256 of CrawlConfig
```

### 8.2 MarkdownDocument

```python
class MarkdownDocument(BaseModel):
    doc_id: str                 # SHA-256(url + fetched_at)
    url: str
    title: str
    body_md: str
    word_count: int
    language: str               # ISO 639-1
    fetched_at: datetime
    processed_at: datetime
    metadata: dict[str, Any]
```

### 8.3 SearchResult

```python
class SearchResult(BaseModel):
    doc_id: str
    url: str
    title: str
    snippet: str                # relevant passage
    score: float
    retrieval_method: Literal["bm25", "vector", "hybrid"]
```

### 8.4 TrainingTrajectory

```python
class TrajectoryStep(BaseModel):
    step_id: str
    sub_query: str
    retrieved: list[SearchResult]
    reasoning: str              # model chain-of-thought
    partial_answer: str
    confidence: float           # 0–1

class TrainingTrajectory(BaseModel):
    trajectory_id: str
    session_id: str
    root_query: str
    steps: list[TrajectoryStep]
    final_answer: str
    outcome: Literal["accepted", "rejected", "partial"]
    quality_score: float        # 0–1
    created_at: datetime
```

### 8.5 TreeNode

```python
class TreeNode(BaseModel):
    node_id: str
    parent_id: str | None
    depth: int
    hypothesis: str
    steps: list[TrajectoryStep]
    score: NodeScore | None
    status: Literal["active", "accepted", "terminated", "pruned"]
```

### 8.6 ResearchResult

```python
class ResearchResult(BaseModel):
    session_id: str
    query: str
    answer: str
    citations: list[SearchResult]
    tree_summary: dict          # node counts by status
    budget_used: Budget
    quality_score: float
    created_at: datetime
```

---

## 9. Configuration

All configuration lives in `configs/`. The hierarchy:

```
configs/
├── default.yaml          # base defaults for all components
├── data_pipeline.yaml    # overrides for data pipeline
├── modeling.yaml         # overrides for modeling pipeline
├── agent.yaml            # overrides for agentic scaffolding
└── experiments/
    └── <exp_name>.yaml   # experiment-specific full overrides
```

Configuration is loaded via `pydantic-settings`, supporting YAML files + environment variable overrides. Environment variables take precedence over files.

Example `default.yaml`:
```yaml
seed: 42
data_dir: ./data
models_dir: ./models
log_level: INFO

crawler:
  max_pages: 100000
  delay_seconds: 1.0
  max_depth: 3

vector_index:
  model: sentence-transformers/all-MiniLM-L6-v2
  chunk_size: 512
  chunk_stride: 128

agent:
  budget:
    max_steps: 20
    max_tokens: 100000
    max_latency_seconds: 120.0
    max_cost_usd: 1.0
  score_threshold: 0.7
  acceptance_threshold: 0.8
```

---

## 10. Evaluation and Metrics

### 10.1 Retrieval Quality

- **Recall@k**: fraction of relevant documents in top-k results (requires annotated query-document pairs).
- **nDCG@k**: normalized discounted cumulative gain.
- **MRR**: mean reciprocal rank of first relevant result.

### 10.2 Research Quality

- **ROUGE-L** vs. reference answer.
- **BERTScore F1** (semantic similarity to reference).
- **Citation precision/recall**: do cited passages support the answer?
- **Factual accuracy**: LLM-as-judge against reference facts.

### 10.3 Agent Efficiency

- **Steps to answer**: mean tree nodes expanded per resolved query.
- **Token efficiency**: answer quality per 1k tokens used.
- **Budget utilization**: fraction of budget consumed at acceptance.

### 10.4 Model Training

- Training loss curve.
- Perplexity on held-out trajectories.
- Delta in research quality metrics before/after SFT.

---

## 11. Roadmap and Milestones

| Milestone | Description | Key Deliverables |
|---|---|---|
| **M1: Data Foundation** | Build and validate data pipeline end-to-end | Crawler, Ingestion, MD Converter, BM25 index, Vector index, unit + integration tests |
| **M2: Retrieval Baseline** | Benchmark retrieval quality | Hybrid retriever, eval harness, annotated query set, retrieval metrics report |
| **M3: Trajectory Bootstrap** | Generate initial SFT training data | Teacher-model prompted trajectories, quality filter, dataset v1 |
| **M4: SFT v1** | First fine-tuned model | SFT trainer, model server, eval baseline |
| **M5: Agent v1** | Working agentic scaffolding | Orchestrator, Tree Planner, Leaf Worker, Evaluator, Reconciler, Trace Logger |
| **M6: Self-Improvement Loop** | Close the feedback loop | Trace→trajectory pipeline, re-SFT tooling, before/after quality comparison |
| **M7: Cost/Latency Optimization** | Production-readiness | Budget-aware pruning, caching, batching, latency profiling |

---

## 12. Glossary

| Term | Definition |
|---|---|
| **Trajectory** | A recorded sequence of agent steps (sub-queries, retrievals, reasoning) leading to a final answer |
| **Tree Node** | One branch of the research tree; a single hypothesis being explored |
| **Hypothesis** | A framing of the research question that guides sub-query generation |
| **Wide** | Expanding breadth: opening a new hypothesis branch |
| **Deep** | Expanding depth: adding more steps to an existing branch |
| **Reconciler** | The component that merges branch results or triggers further exploration |
| **SFT** | Supervised Fine-Tuning: training the model on labeled trajectory examples |
| **BM25** | Best Match 25: probabilistic keyword ranking function |
| **RRF** | Reciprocal Rank Fusion: rank combination method for hybrid retrieval |
| **Budget** | A multi-dimensional resource constraint (steps, tokens, latency, cost) |
