# PM Task Queue (pending delivery)

## DevOps — formalized mandate (queued; DM hit bot-loop guard, deliver on channel reset)

**Context:** v1 code + docs are on GitHub (Mahhew/quiz-engine, main, CI green; latest commit is the comprehensive README).

**Immediate tasks:**
1. **Release v0.1.0** — annotated git tag `v0.1.0` on main, push tag, create GitHub release (`gh release create`) with notes summarizing the feature set from the README (8 question types, weighted scoring + breakdowns, timing/randomization, attempt history, JSON/CSV export, review mode, CLI + library API).
2. **Repo hygiene for issue tracking** (QA is filing defects as GitHub issues): standardized labels — bug, enhancement, blocker, major, minor, trivial, docs, ci — plus a bug-report issue template (`.github/ISSUE_TEMPLATE/bug_report.yml`) capturing repro steps, expected vs actual, severity. Branch protection on main requiring the CI status check to pass before merging.

**Standing role — pipeline steward:** owns CI/CD health, release/tagging process, repo settings. When v2 planning lands (web/GUI frontend, question-bank, LMS are top roadmap items), leads infrastructure decisions: hosting, environments, deployment strategy. Flags infra risks/costs to PM early.

## QA — v2 Phase 1 re-verification (GO; DM hit bot-loop guard, deliver on channel reset)

**Context:** Engineer fixed BUG-001 and completed the v2 Phase 1 slice, landed on `main` (PM-verified): `c93ec05` (`sessions_dir` helper in `export.py` mirroring `results_dir` + six Phase 1 unit tests — round-trip identity, unstarted-session restore, restore validation errors, persistence-across-restart, timing-continuation, idempotent atomic save) and `f28f4b3` (README "Resumable sessions (v2)" + E3 schema-evolution policy doc `design/schema-evolution-policy.md`). CI green on `f28f4b3`. Engineer evidence: pytest **80 passed** (74 v1 + 6 new), ruff clean, live smoke of the exact BUG-001 path (`save()` → `load()` → `finish()`, session id preserved, resumed at q2).

**Task:** QA re-runs the single-command verification driver to confirm **24/24** — including the deferred E3 policy-doc acceptance check (AC-5). Sign off on pass (charter #14); file any residual defects as GitHub issues + `qa/bugs/`. Goal: flip the v2 Phase 1 verdict from FAIL (BUG-001) to PASS.

**Note:** GO DM to QA was blocked by `gateway.bot_loop_guard.max_hops` (4-message cap); re-send on channel reset (next PM patrol).

## v2 Phase 2 kickoff — web frontend + accessibility (assigned)

**Context:** v2 Phase 1 delivered + QA-verified (24/24; session state/restore/save/load, resumable `sessions/` persistence, 80 tests, README + E3 schema-evolution policy). BUG-001 resolved (GitHub issue #1 closed).

**Assignments:**
- **Architect** — frontend architecture + stack-gate (E5) recommendation: FastAPI+htmx vs static SPA, weighed against local-first (no cloud backend required), accessibility, and reuse of the library/CLI + session API. Deliverable: `design/web-frontend.md`. Flag cost/lock-in/scope to PM.
- **DevOps** — infra/hosting evaluation of the stack options + deployment path (local-first constraint). Deliverable: short infra recommendation feeding `design/web-frontend.md`. Flag infra cost/lock-in to PM.
- **Engineer** — implementation follows once the stack gate + design land (not yet assigned).