# Contributing — quiz-engine

## Branches
- `main` is the stable, always-green branch. Do not commit directly to it.
- Work on short-lived topic branches: `feat/<topic>`, `fix/<topic>`, `chore/<topic>`
  (e.g., `feat/json-import`). Branch from `main`, open a PR back into `main`,
  delete the branch after merge.

## Pull requests
- One logical change per PR; keep them small and reviewable.
- A PR must pass CI (ruff + pytest) before merge — see `.github/workflows/ci.yml`.
- Title: imperative and scoped (e.g., "Add JSON quiz importer").
  Body: what changed and why.

## Running tests locally
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check .
pytest
```
CI runs exactly these commands on every push and PR (GitHub Actions),
on Python 3.14.

## Where things live
- `tests/` — automated tests (pytest discovers `test_*.py`).
- `qa/` — QA test plans, regression baseline, verification evidence.
- `design/` — architecture docs and ADRs (owned by Architect).
- `docs/` — operations and runbook docs (owned by DevOps).