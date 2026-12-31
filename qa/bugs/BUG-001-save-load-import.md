# BUG-001 — `save()`/`load()` raise ImportError: `sessions_dir` missing from `export.py`

**Project:** Quiz Engine — v2 Phase 1 (session persistence)
**Severity:** major
**Status:** RESOLVED — filed against commit cd7ec6d; fixed in c93ec05
**Component:** `src/quiz_engine/session.py` — `QuizSession.save()` / `QuizSession.load()`
**Found by:** QA independent verification, 2026-12-31
**GitHub:** [#1 — save()/load() raise ImportError: sessions_dir missing from export.py](https://github.com/Mahhew/quiz-engine/issues/1) (label: `major`)

## Summary

`QuizSession.save()` and `QuizSession.load()` — the v2 Phase 1 resumable-persistence API — both raise `ImportError: cannot import name 'sessions_dir' from 'quiz_engine.export'`. The persistence layer (session state written as JSON under `sessions/` beside the quiz) is unusable as landed at cd7ec6d. The in-process capture/restore API (`state()`/`restore()`) is unaffected and works correctly.

## Repro steps

```python
from quiz_engine import load_quiz, QuizSession

quiz = load_quiz("qa/fixtures/edge_all_correct.json")
s = QuizSession(quiz, seed=42)
s.start()
s.submit(True)
s.save()    # ImportError: cannot import name 'sessions_dir' from 'quiz_engine.export'
```

`QuizSession.load(quiz, "<session_id>")` fails identically — it performs the same broken import.

## Expected

- `save()` atomically writes the session state JSON under `sessions/` beside the quiz (temp file + `os.replace`), returning the path.
- `load()` reads the file back and rebuilds the session via `restore()`.

## Actual

Both raise `ImportError: cannot import name 'sessions_dir' from 'quiz_engine.export'`. The Phase 1 diff (d2ed09e..cd7ec6d) touches only `session.py` (+ `.gitignore`); `export.py` defines `results_dir` but never defines `sessions_dir`, which `session.py` imports inside `save()` (~line 403) and `load()` (~line 432).

## Root cause

`session.py` calls `from .export import sessions_dir` in both `save()` and `load()`, but `src/quiz_engine/export.py` has no such symbol. The helper was evidently intended to mirror the existing `results_dir(quiz)` but was not added in the Phase 1 slice.

## Suggested fix

Add a `sessions_dir(quiz)` helper to `src/quiz_engine/export.py` mirroring `results_dir`'s path derivation (quiz's directory + `/sessions`). Commit bd80d25 already gitignores `sessions/`. This is a ~3-line addition; no other Phase 1 code depends on the missing symbol.

## Impact

- Blocks the E4 "resumable persistence" exit criterion (sessions surviving a process restart).
- QA verification cases blocked: PR-01 (session persisted under sessions/), PR-02 (two-process restart), PR-04 (atomic-write integrity), EC-05 (corrupt session file handling).
- All other 20 Phase 1 checks pass at cd7ec6d (state/restore round-trip, backward compatibility, edge cases).

## Evidence

- Probe output (ImportError traceback) captured in verification run: `qa/results/v2-phase1/`.
- Phase 1 diffstat: `git diff --stat d2ed09e..cd7ec6d` → only `.gitignore` + `src/quiz_engine/session.py` changed.
- Environment: Python 3.14.9, `.venv`, commit cd7ec6d.

## Resolution

Fixed in c93ec05 (`fix(v2): add sessions_dir helper; add round-trip/restart tests`) — the suggested `sessions_dir(quiz)` helper was added to `src/quiz_engine/export.py`, mirroring `results_dir`. Re-verified by QA on 2026-12-31 15:07: all 4 v2 Phase 1 checks pass at b6e640e (PR-01, PR-02, PR-04, EC-05 unblocked and green). Evidence: `qa/results/v2-phase1/`. GitHub issue #1 closed.