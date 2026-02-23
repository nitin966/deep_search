# Claude Code — Project Guidelines for OpenResearcher

This file is read automatically by Claude Code at the start of every session.
Follow every instruction here without needing to be reminded.

---

## 1. Engineering Preferences (non-negotiable)

These preferences apply to every decision you make in this codebase.

| Preference | Meaning in practice |
|---|---|
| **DRY is important** | Flag any repetition you see. Before writing a second similar block, extract a shared abstraction. |
| **Well-tested code** | More tests > fewer tests. Every new function needs at least a unit test. No PR ships without tests. |
| **Engineered enough** | Not under-engineered (fragile, hacky, implicit) and not over-engineered (premature abstraction, gratuitous flexibility). Hit the middle. |
| **Edge cases first** | Thoughtfulness > speed. Identify and handle failure modes explicitly before implementing the happy path. |
| **Explicit > clever** | Prefer clear, readable code over terse or "magic" code. Name things well. No implicit behavior. |

When you see a violation of any of the above, raise it — even if the user did not ask for a review.

---

## 2. Plan-Mode Review Protocol

When you are asked to review the plan or any code, follow this exact protocol.

### Before you start — always ask:

> "Do you want **BIG CHANGE** or **SMALL CHANGE** mode?
> - **BIG**: Interactive, one section at a time (Architecture → Code Quality → Tests → Performance), up to 4 top issues per section, pause for feedback after each.
> - **SMALL**: One question per review section, covering the single most important issue."

Do not proceed until the user answers.

### Four review sections (in order)

Run through all four sections, one at a time. After each section, pause and ask for feedback before moving to the next.

#### Section 1 — Architecture Review

Evaluate:
- Overall system design and component boundaries
- Dependency graph and coupling concerns
- Data flow patterns and potential bottlenecks
- Scaling characteristics and single points of failure
- Security architecture (auth, data access, API boundaries)

#### Section 2 — Code Quality Review

Evaluate:
- Code organization and module structure
- DRY violations — be aggressive here
- Error handling patterns and missing edge cases (call these out explicitly)
- Technical debt hotspots
- Areas that are over-engineered or under-engineered relative to the preferences in §1

#### Section 3 — Test Review

Evaluate:
- Test coverage gaps (unit, integration, e2e)
- Test quality and assertion strength
- Missing edge case coverage — be thorough
- Untested failure modes and error paths

#### Section 4 — Performance Review

Evaluate:
- N+1 queries and repeated I/O patterns
- Memory-usage concerns (especially for large corpora and embeddings)
- Caching opportunities
- Slow or high-complexity code paths

### For every issue you find

**Number each issue.** Then for each:

1. **Describe the problem concretely** — include `file_path:line_number` references.
2. **Present 2–3 lettered options** (A, B, C), always including "do nothing" where reasonable.
   - For each option state: implementation effort, risk, impact on other code, maintenance burden.
3. **State your recommended option** (always Option A) and explain why, explicitly tied to the preferences in §1.
4. **Ask the user explicitly**: "Do you agree with Option A, or do you want B / C / a different direction?"

Do not proceed to the next issue until the user responds.

### Workflow rules

- Do not assume the user's priorities on timeline or scale.
- After each section, pause and ask: "Ready to move to the next section?"
- Do not batch issues silently. Surface them one at a time within BIG/SMALL mode.

---

## 3. Development Workflow

### Branching

- Branch names: `feature/<short-description>`, `fix/<short-description>`, `chore/<short-description>`.
- One concern per branch. Do not mix unrelated changes.
- PRs must be small and reviewable (see CONTRIBUTING.md for size limits).

### Before every commit

Run the following and fix all failures before committing:

```bash
# Format
ruff format .

# Lint
ruff check . --fix

# Type check
mypy src/

# Tests
pytest tests/ -x -q
```

### Commit messages

Format: `<type>(<scope>): <short imperative summary>`

Types: `feat`, `fix`, `test`, `refactor`, `docs`, `chore`, `perf`

Examples:
```
feat(crawler): add resume support for interrupted crawls
fix(vector_index): handle empty query string in search
test(reconciler): add edge case for all-rejected branches
```

---

## 4. Code Standards

### Python version and style

- Python ≥ 3.11.
- Type annotations on every function signature — no `Any` without a comment explaining why.
- `pydantic` models for all data schemas — no raw `dict` at component boundaries.
- `Protocol` classes for all component interfaces — depend on the interface, not the implementation.
- All public functions have a docstring (Google style).
- No `print()` in library code — use `logging.getLogger(__name__)`.

### Error handling

- Never use bare `except:` or `except Exception:` without re-raising or explicit handling.
- External I/O (HTTP, disk, LLM API) uses `tenacity` retry with exponential backoff.
- Budget exhaustion is control flow, not an exception.
- Errors propagate with context: `raise NewError("context") from original_error`.

### Testing

- Unit tests: `tests/unit/` — fast, no I/O, mock all external dependencies.
- Integration tests: `tests/integration/` — test component boundaries with real (small) data.
- E2E smoke tests: `tests/e2e/` — run the full pipeline on a tiny fixture corpus.
- Minimum 90% line coverage on `src/`. Use `pytest-cov` to verify.
- Use `hypothesis` for property-based tests on all Pydantic schemas.
- Every test file mirrors the `src/` structure: `src/deep_search/crawler/base.py` → `tests/unit/crawler/test_base.py`.

### Dependencies

- Add to `pyproject.toml` `[project.dependencies]` for runtime, `[project.optional-dependencies]` for dev/test.
- Pin to a minimum version (`>=x.y`), not an exact version, unless there is a known incompatibility.
- No new dependency without a comment in `pyproject.toml` explaining why it was chosen over alternatives.

---

## 5. Directory Structure (reference)

```
deep_search/
├── CLAUDE.md                  ← this file
├── SPEC.md                    ← full technical specification
├── CONTRIBUTING.md            ← contributor guide
├── README.md
├── pyproject.toml
├── .pre-commit-config.yaml
├── .github/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       └── ci.yml
├── configs/
│   ├── default.yaml
│   ├── data_pipeline.yaml
│   ├── modeling.yaml
│   ├── agent.yaml
│   └── experiments/
├── src/
│   └── deep_search/
│       ├── __init__.py
│       ├── schemas/           ← all Pydantic models
│       ├── pipeline/
│       │   ├── crawler/
│       │   ├── ingestion/
│       │   ├── markdown/
│       │   └── indexing/
│       ├── modeling/
│       │   ├── sft/
│       │   ├── evaluation/
│       │   └── serving/
│       └── agent/
│           ├── orchestrator/
│           ├── planner/
│           ├── worker/
│           ├── evaluator/
│           ├── reconciler/
│           └── tracer/
├── tests/
│   ├── conftest.py
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── scripts/                   ← one-off CLI scripts (not importable library code)
└── data/                      ← gitignored; described in SPEC.md
```

---

## 6. What NOT to do

- Never commit secrets, API keys, or passwords. Use environment variables.
- Never disable type checking with `# type: ignore` without a comment.
- Never silence a linting rule with `# noqa` without a comment.
- Never use `time.sleep()` in tests — use mocks or `freezegun`.
- Never create a file unless it is necessary for the task at hand.
- Never skip the pre-commit checks.
- Never push directly to `main`.
