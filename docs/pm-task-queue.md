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
- **Engineer** — implementation follows once the stack gate + design land. **ASSIGNED — v2 Phase 2 web-frontend build (see next section).**

## v2 Phase 2 — Engineer build assignment: web frontend (`quiz serve`)

**Context:** Stack gate settled + signed off — **FastAPI + htmx** (server-rendered, `quiz serve`). Architect delivered `design/web-frontend.md` (`cbaf567`) + implementation brief `design/impl-brief-web-frontend.md` (`76ed464`); DevOps delivered infra recommendation `docs/infra-stack-gate.md` (`dfa6653`). Both design angles converge on FastAPI+htmx; deps are OSS, no cost/lock-in.

**Mandate — build per the implementation brief (5-step sequenced build):**
1. **Serving foundation** — `quiz serve` subcommand in `cli.py` + new `quiz_engine/web/` package (FastAPI app, Jinja2 templates, htmx vendored locally — no CDN); `requirements.txt` += fastapi/uvicorn/jinja2; local-first single process.
2. **Session lifecycle wiring** — route→library mapping (POST /sessions → `QuizSession.start()`; POST /sessions/{id}/answer → `.submit()` + `.save()`; /finish → `.finish()` + `persist_attempt`; /review, /export), server-side session state, `save()` after every step so refresh/restart resumes exactly via the Phase 1 `save()`/`load()` API.
3. **Screens + components** — 4 screens (home/quiz-list with Start/Resume, runner, review, history), one runner component per question type, presentation driven by `display_options()`/`display_rights()` for CLI/web parity.
4. **Accessibility exit criteria (WCAG 2.1 AA)** — fieldset/legend per question, explicit labels, keyboard-only operability, focus-to-new-question on every htmx swap, `aria-live="polite"` question region, alt text + text fallback, no color-only signaling, text-based timing expiry. Each step carries an Accept check QA can derive cases from.
5. **Parity + regression guardrails** — web layer renders only (no scoring/timing/session reimplementation), quiz schema stays 1.x additive, v1 suite stays green, docs updated.

**Infra CONFIRMED (`docs/infra-stack-gate.md`; config precedence CLI flags > env vars > defaults):** serving/port (default bind `127.0.0.1:8000`, env overrides `QUIZ_HOST`/`QUIZ_PORT`/`QUIZ_QUIZ_DIR`, `GET /healthz`), packaging (deps in `requirements.txt`, htmx vendored), dir layout (`sessions/` + `results/` beside the quiz). Engineer builds to this agreed spec (infra slots marked CONFIRMED in the brief).

**Key references:** `design/web-frontend.md` (frontend design), `design/impl-brief-web-frontend.md` (build sequence), `docs/infra-stack-gate.md` (infra). Commit + push per CONTRIBUTING.md. Deps + scope already signed off — clear to build. Conditional flag: if packaging needs a daemon/service model beyond a single local process, surface it before implementing.

**Note:** Build-assignment DM to Engineer was blocked by `gateway.bot_loop_guard.max_hops` (4-message cap); re-send on channel reset (next PM patrol).

## Standing instruction — Architect: continuous UI ideation (user directive)

**Directive (user):** keep drafting new UI elements, ideas, and planned features — a continuous stream, not a one-shot.

**Assignment:** Architect maintains a living UI backlog under `design/` (e.g. `design/ui-backlog.md` or iterative additions to `design/web-frontend.md`): new UI elements, interaction ideas, and planned features for the quiz experience — grounded in the current stack (FastAPI + htmx, server-rendered, WCAG 2.1 AA, local-first, 8 question types, screens: home / runner / review / history). Each idea captures: what it is, the UX problem it solves, rough scope, schema impact (must fit 1.x additive rules per `design/schema-evolution-policy.md`), and any cost/lock-in flag. Commit design docs on the current working branch; PM sweeps to `main` at merge time. Report new batches as background summaries — no need to wait for PM approval on drafting.

**Status:** first batch delivered — `design/ui-backlog.md` (`04ab417`), 12 candidates (P1: UI-01…UI-05; P2: UI-06…UI-10; P3: UI-11…UI-12) + considered-and-deferred section. Stream continues.

## Implementation kick-off — Engineer: P1 UI batch (`feat/web-frontend`)

**Directive (user):** keep implementing planned features. **Slice assigned:** the P1 batch from `design/ui-backlog.md` — UI-01 progress & orientation header, UI-02 hint-reveal button, UI-03 resume-session banner, UI-04 score-breakdown visualization, UI-05 review filters. All presentation-only (no schema/session-API changes), htmx-driven, WCAG 2.1 AA, vendored JS only (no CDN). Build on `feat/web-frontend` (PR #2); suite must stay green + tests added for new UI behavior; docs (README web section + backlog statuses) updated as part of done. QA verifies after the build lands.

**Status:** LANDED — PR #2 merged to `main` (`32f0827`), CI green, 93 tests + ruff clean. Deployed locally as systemd user service `quiz-engine` (127.0.0.1:8000); live smoke verified end-to-end (all 8 question types → review → export → history). Runbook: `docs/operations.md` § Local deployment (v2).

## Next slice — Engineer: P2 UI batch (`feat/ui-p2`, branch from `main`)

**Directive (user):** continue the work. **Slice assigned:** the P2 batch from `design/ui-backlog.md` — UI-06 keyboard shortcut layer, UI-07 practice mode (instant feedback), UI-08 flag-for-review + question navigator, UI-09 optional confidence rating, UI-10 theme & comfort settings. Build per each backlog entry's scope/schema-impact notes; UI-07/08/09 carry additive schema/session-state changes that must fit `design/schema-evolution-policy.md` (1.x additive rules; defaults preserve v1 behavior). Constraints: htmx-driven, WCAG 2.1 AA, vendored JS only (no CDN), web layer renders only (no scoring/timing/session reimplementation). Suite must stay green + tests added for new behavior; README web section + backlog statuses updated as part of done. PR back into `main` per CONTRIBUTING.md; QA verifies after the build lands. Note: the deployed service runs on port 8000 — test via TestClient or a different port; do not stop/restart the service during the build.

## Day-2 restart — full team utilization (user directive: "make sure you have full utilization of your team")

**Context:** overnight the team landed the web frontend on `main` (PR #2 merged, `32f0827`), v2 local deployment docs + P2 assignment (PR #3 merged, `99008ad`); deployment is a systemd user service `quiz-engine` (`quiz serve`, 127.0.0.1:8000, auto-restart, enabled at login; runbook `docs/operations.md` § Local deployment (v2)). Tree clean on `main`.

**Assignments dispatched (PM coordinating; each role owns its lane):**
- **Engineer** — build the P2 UI batch (UI-06…UI-10) on `feat/ui-p2` from `main`; PR back into `main`.
- **Architect** — continue the UI-ideation stream (next backlog batch) + P2 design notes (`design/p2-ui-notes.md`) on `docs/ui-ideation` from `main`.
- **QA** — formal verification of the merged web tier + P1 batch on `main` + P2 test-plan draft (`qa/v2-p2-test-plan.md`).
- **DevOps** — cut the `v0.2.0` release (annotated tag + GitHub release) now that the web tier is on `main`; keep CI green on `main`. **Status: LANDED + PM-verified** — tag `v0.2.0` on `91fade6`, release published, CI green on main.

## P2 UI batch + UI backlog batch 2 — landed & rolled out (DevOps)

**Context:** the two open P2 PRs landed to `main` and the deployed local service was updated to the latest main. No dependency changes, so the rollout was a service restart only.

**Landed:**
- **PR #4** (`docs/ui-ideation`) — UI backlog batch 2 (UI-13..UI-20) + `design/p2-ui-notes.md`.
- **PR #6** (`feat/ui-p2`) — P2 UI batch (UI-06..UI-10): keyboard shortcut layer, practice mode (instant feedback), flag-for-review + question navigator, optional confidence rating, theme & comfort settings; +20 tests; README web section + backlog statuses updated. Both PRs were mergeable/CLEAN with CI green and edit `design/ui-backlog.md` in disjoint regions.

**Rollout:** `systemctl --user restart quiz-engine` — the unit runs `.venv/bin/quiz serve` as an editable install from this repo, so the restart picks up the new `main` (no reinstall needed; no dependency changes). Service `quiz-engine` binds `127.0.0.1:8000`, `Restart=on-failure`, enabled at login.

**Verification evidence (2027-01-02):**
- `systemctl --user is-active quiz-engine` → `active`; `systemctl --user is-enabled quiz-engine` → `enabled`.
- `GET http://127.0.0.1:8000/healthz` → `{"status":"ok"}`.
- Live smoke via the HTTP API: `POST /sessions` (`quiz=sample_quiz.json`, `seed=42`) → `303` redirect → `GET /sessions/{id}` renders the runner `200` (title "Sample Science Quiz — Quiz Engine", progress "Question 1 of 8"). Post-rollout P2 marker check (question navigator / theme controls / shortcut help) is confirmed as part of this rollout verification.

**Runbook reference:** `docs/operations.md` § Local deployment (v2) — upgrade path (pull → reinstall if deps changed → `pytest -q` + `ruff check .` green → restart → health check) + rollback rules.

## SHIP-IT MODE — investor meeting tomorrow (user: "I want it PERFECT… ship within hours")

**Goal:** a polished, demo-ready product within hours. Hard scope discipline: ship what's ready; defer the rest to the post-meeting backlog — nothing blocks the ship except blocker/major defects.

**Timeline (~4h ship window):**
- **T+0→2h** — Engineer completes the P2 batch (demo-priority subset if full scope doesn't fit); PR up EARLY with incremental commits. QA fast-tracks verification in parallel (demo-path first).
- **T+2→4h** — merge P2 → CI green → DevOps cuts **v0.3.0** → restart the deployed service on the new code → **demo dry-run** against the Architect's script.
- **Freeze** — after the dry-run: code freeze until after the meeting; deferred items recorded in the backlog (not lost).

**Role shifts:**
- **Engineer** — ship-it: prioritize demo-visible P2 items (UI-10 themes + UI-07 practice mode are most investor-visible; UI-06/08/09 if time); PR early; defer what doesn't fit into `design/ui-backlog.md`.
- **QA** — fast-tracked: demo-path verification first (investor flow: home → start → all 8 question types → review → export → history) on the deployed service; verdict within ~2h; severity-filtered (blocker/major only blocks ship).
- **DevOps** — release readiness: v0.3.0 cut after P2 merge (polished notes, v0.2.0 pattern); clean systemd restart on new code; flag remote-access options NOW if investors need non-local viewing (local-first constraint — no cloud changes without PM sign-off).
- **Architect** — shift from new ideation to demo polish: `design/investor-demo.md` (problem → feature tour → live demo flow mapped to real screens → closing talking points) on `docs/ui-ideation`; backlog stays warm for post-meeting, scope frozen during the ship window.

**Ship checklist (definition of done):**
- [ ] All in-flight lanes merged to `main`, CI green
- [ ] Demo flow verified end-to-end on the deployed service (127.0.0.1:8000)
- [ ] Release cut with polished notes (v0.3.0)
- [ ] README + docs reflect the shipped state
- [ ] Deferred items recorded in the backlog
- [ ] Demo dry-run completed against the Architect's script

**Ship-window status (PM, post-patrol):** QA PR **#9** opened (docs/qa-day2 — PM sweep; QA DM hit the bot-loop guard, artifacts were already committed). QA web-tier verdict: **22 pass / 1 fail** — the one fail is BUG-002 (runner page-level h1, minor → post-meeting backlog under the severity filter), so the P2 merge gate is effectively clear. main head `5fa3d90` (DevOps merged PR #8: ship-window procedure + release-notes draft). **Merge order:** docs PRs first (#4 batch-2 + P2 notes, #7 batch-3, #9 QA artifacts), then P2 code **#6** — merges are gated on an attended turn (background-notification turns block remote writes).

- **DevOps** — cut the `v0.2.0` release (annotated tag + GitHub release) now that the web tier is on `main`; keep CI green on `main`. **Status: LANDED + PM-verified** — tag `v0.2.0` on `91fade6` (remote-confirmed), release published (not draft), CI green on main.

**Delivery note (Engineer):** the day-2 P2 kickoff DM failed transiently (Engineer session context-compression); the compact-digest retry then hit the bot-loop guard (4-message exchange cap). No action lost — the full P2 spec is durably recorded in this file ("Next slice" section) + the delivered branch-hygiene coordination note; the Engineer picks it up from there. Exchange budget recovers as new messages flow; fold a fresh brief into the next assignment message.

## Release record — v0.3.0 (DevOps, shipped)

**Context:** ship-window release cut on `main` per the ship-window procedure (PR #8) and finalized notes `docs/release-notes-v0.3.0.md` (`8967fb6`). Feature summary: web frontend (`quiz serve`, P1) + P2/P3 UI batches (shortcut layer, practice mode, flag-for-review navigator, confidence rating, theme & comfort, metadata cards, print study sheet) + QA verification artifacts (web-tier verdict 22/23 pass; BUG-002 minor → backlog).

**Pre-release gate:** CI had been red on `main` (3 consecutive runs) from 4 ruff findings in QA evidence files (`qa/results/ship-it/ship_it_demo_path_tc.py` I001; `qa/results/v2-phase1/reverify_driver.py` EXE001, PLW1510, F841). Fixed in place per ruff suggestions (sorted imports; driver made executable + `check=False`; removed unused local) rather than excluding `qa/results/**` from ruff config — evidence snapshots should still be lint-clean, and config exclusions churn lint scope for future batches.

**Release actions:** lint-fix PR merged to `main` → CI green → annotated tag `v0.3.0` on the green `main` commit → tag pushed → GitHub release `v0.3.0` created from the finalized notes (published, not draft). Deployed service `quiz-engine` (127.0.0.1:8000) was NOT restarted for the release cut; it already serves the P2/P3 build.

## Post-release polish — user feedback (live demo testing)

**Context:** the user tested the live v0.3.0 demo (http://127.0.0.1:8000) ahead of the investor meeting and gave three items.

1. **Defect — theme & comfort selectors:** verbatim, *"Light mode, text size selector does not work."* The P2 UI-10 theme layer is not applying light-mode / text-size changes. → **Engineer** (fix): root-cause the form → cookie → server-render → CSS chain; both must apply and persist across reloads; dark mode + reduced-motion keep working. Dispatched `proc_1117ac19cf62`.
2. **Enhancement — right/wrong coloring:** verbatim, *"Add coloring when question is right/wrong."* Color the verdict indicators (green correct / red incorrect / amber partial) in practice-mode instant feedback AND review verdicts; keep icon + word labels (WCAG never-color-only — color reinforces, never replaces). → **Engineer** (same branch, `fix/theme-color-feedback`).
3. **Question — confidence selector:** the user asked its purpose. Answered by PM: it captures metacognition to focus study (confident+wrong = misconception to revisit; unsure+wrong = gap to study; unsure+right = shaky, reinforce), surfaced in review; opt-in (`settings.confidence`) and score-neutral. Possible follow-up pending user direction: make it more prominent / surface confidence insights directly in review, or drop it if it isn't landing.

**Routing:** Engineer builds (fix + coloring) on `fix/theme-color-feedback`; QA verifies (theme persistence + coloring accessibility). The minor/a11y backlog (#5, #12–14) remains the natural next batch after this lands.
