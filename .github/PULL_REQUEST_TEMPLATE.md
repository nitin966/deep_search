## Summary

<!-- One paragraph describing what this PR does and why. Not the "what" of the diff — the "why" of the change. -->

## Type of change

- [ ] `feat` — new feature
- [ ] `fix` — bug fix
- [ ] `test` — tests only, no production code change
- [ ] `refactor` — no behavior change, internal restructuring
- [ ] `perf` — performance improvement
- [ ] `chore` — tooling, CI, dependency update
- [ ] `docs` — documentation only

## Checklist

### Code quality
- [ ] This PR addresses exactly **one** concern (no bundled unrelated fixes).
- [ ] No DRY violations introduced or left unaddressed.
- [ ] All edge cases identified in the summary are handled explicitly.
- [ ] No `print()` statements, hardcoded magic numbers, or commented-out code.
- [ ] No `# type: ignore` without an explanatory comment.
- [ ] No `# noqa` without an explanatory comment.

### Tests
- [ ] New code has unit tests covering the happy path and at least 2 edge/error cases.
- [ ] Integration tests updated if component boundaries changed.
- [ ] `pytest tests/ --cov=src/deep_search` passes with ≥90% line coverage.
- [ ] No network calls in unit or integration tests.

### Typing and linting
- [ ] `ruff format .` applied (no diff).
- [ ] `ruff check . --fix` clean.
- [ ] `mypy src/` passes with no new errors.

### Documentation
- [ ] Public functions and classes added/modified have docstrings.
- [ ] `SPEC.md` updated if interfaces or data schemas changed.
- [ ] ADR added to `docs/adr/` if a significant design decision was made.

### Review readiness
- [ ] PR is ≤400 changed lines (excluding tests and generated code).
- [ ] PR changes ≤10 files.
- [ ] Draft status removed — all CI checks pass.

## Testing notes

<!-- Describe how a reviewer can verify the change works correctly. Include any commands to run. -->

## Related issues

<!-- Closes #NNN -->
