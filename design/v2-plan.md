# Quiz Engine — v2 Implementation Plan

| | |
|---|---|
| **Status** | Draft for PM review — planning only; no code, no v1 blueprint/schema changes |
| **Owner** | Architect |
| **Date** | 2026-12-31 |
| **Baseline** | v0.1.0 released (QA PASS, CI green). Grounded in actual v1 modules: `models.py`, `loader.py`, `session.py`, `graders.py`, `scoring.py`, `export.py`, `cli.py`; schema shipped at `src/quiz_engine/schema/quiz-1.x.schema.json` |
| **Sources** | `design/blueprint.md` (approved v1), `design/roadmap-v2.md` (candidate backlog) |

## 1. Priorities: top-3 validated, with two adjustments

**Verdict: the roadmap top-3 stand, with one sequencing adjustment and one promotion.**

1. **Web/GUI frontend (P1, L) — validated, sequencing adjusted.** Biggest user-value jump and the payoff of v1's frontend-agnostic design (ADR-004): drag-to-order and pair-matching are painful in a terminal, and non-terminal users are currently excluded. *Adjustment:* land the session/persistence foundation (Phase 1) as its own step first — the frontend is its first consumer, and the session API shapes the UI contract. Do not build UI directly on the current in-memory-only `QuizSession`.
2. **Question-bank management (P1, M) — validated.** Solves global item identity (E2), a prerequisite for item analysis and everything adaptive later; eliminates duplication across quizzes. Sequencing note: the bank touches storage/loading, the frontend touches presentation — **parallelizable** after Phase 1.
3. **Item analysis & statistics — adjusted: promoted from P2 stretch to a committed v2 phase (Phase 4).** Rationale: lowest architectural risk of the set (reads existing `results/` attempt data, no schema change), highest differentiation value for "comprehensive testing software," and its cross-quiz mode depends on the bank (Phase 3) which lands inside v2 anyway. Per-quiz analysis works from day one.

**Accessibility** is not a separate phase: it rides with the frontend (Phase 2) as exit criteria — WCAG 2.1 AA targets, keyboard-only operation, enforced alt text, no color-only signaling. Retrofitting after the frontend ships is the expensive path.

## 2. Phases and concrete deliverables

### Phase 1 — v2 foundation (library, backward-compatible) · Size M · Dependencies: none

**Build:** session state serialization + resumable persistence + schema-evolution policy.

**Deliverables (what exists when this lands):**
- `QuizSession` (existing `session.py`) gains state capture/restore: `state() → dict` and `QuizSession.restore(quiz, state)` (or equivalent). Current v1 behavior — seeded RNG order, per-question/per-quiz timing via injected clock, grade-on-submit, auto-finish — is preserved unchanged.
- Resumable persistence (E4): sessions written as JSON under `sessions/` beside each quiz (atomic writes); a session survives process restart; completed sessions roll into `results/` as today.
- Schema-evolution policy doc (E3) in `design/`: additive rules for 1.x, explicit 2.0 triggers (§4 below).
- Everything v1 accepts still validates and runs; CLI `validate/run/history/export/review` unchanged.

**Exit criteria (QA-verifiable):** session state round-trip test (capture → restore → identical report for same answers); persistence across simulated restart; seeded reproducibility preserved; full v1 test suite green.

### Phase 2 — Web frontend + accessibility · Size L · Dependencies: Phase 1

**Build:** local web app over the library; `quiz serve` (name indicative) launches it from a quiz file/dir.

**Deliverables:**
- All 8 question types interactable in browser: click-select, multi-select with partial-credit display, true/false, per-blank fill-in, short answer, matching (pair UI), drag-to-order, numeric input.
- Timing display + enforcement delegated to the session layer (no reimplementation in the web tier); submit → report → review view; JSON/CSV export available for web-submitted attempts (reuses `export.py`).
- Sessions persist across browser refresh (Phase 1 state); randomized order stable per session (seed).
- Accessibility exit criteria: keyboard-only operable, alt text rendered, no color-only signaling, WCAG 2.1 AA targets.
- **Stack decision gate** (§3, E5): options proposed jointly with DevOps at phase start; PM sign-off per charter #6.

**Exit criteria:** full quiz taken end-to-end in browser; refresh-resume tested; review + export work from a web session; keyboard-only pass.

### Phase 3 — Question bank · Size M · Dependencies: Phase 1 (schema policy); parallel with Phase 2

**Build:** bank storage + reference resolution + bank tooling.

**Deliverables:**
- Bank format: `bank.json` (or bank directory) holding full question objects with global IDs (E2, §3).
- Additive schema extension: quiz question slots may carry `{"ref": "<bank-item-id>"}` instead of an inline question; canonical merge rule documented (bank item provides defaults; quiz slot may override `prompt`/`points`/`weight`/`section`/`category` — overrides recorded, bank item never mutated).
- `loader.py` resolves refs at load time; validation reports unresolved/ambiguous refs with question ids.
- CLI/library: `quiz bank list|search` filtered by tag, category, difficulty.
- Backward-compatible: inline-only quizzes unchanged (1.x).

**Exit criteria:** bank-composed quiz loads/validates/runs; mixed inline+ref quiz works; unresolved ref rejected with a clear error; bank search returns correct filtered sets.

### Phase 4 — Item analysis & statistics · Size M · Dependencies: attempt data (exists); Phase 3 for cross-quiz mode

**Build:** analytics module + command.

**Deliverables:**
- New `analytics.py`: per-item difficulty (p-value), discrimination (point-biserial), distractor analysis for selection types, optional reliability (Cronbach's α); every statistic reported with `n` and a low-sample caveat.
- `quiz analyze <quiz.json>`: reads `results/` attempts, outputs JSON + human-readable table. Per-quiz mode works from day one on existing v1 data; cross-quiz mode activates once bank IDs exist (Phase 3).
- No schema change (consumes existing attempt records).

**Exit criteria:** statistics verifiable against hand-computed values on a seeded fixture (QA); low-n caveat present; works on v1-era attempt data (backward-compat proof).

### Later (from roadmap-v2.md, not committed here)

Authoring GUI (after Phase 2), rubric scoring, media generalization, i18n, adaptive/SR, LMS/accounts (PM escalation for cost/lock-in). See `roadmap-v2.md` §2.4–2.10.

## 3. Architectural decisions & enablers (what must extend v1)

| Enabler | What exists in v1 | What v2 must add | Decision needed (owner) |
|---|---|---|---|
| **E1. Session state** | `QuizSession`: stateful single-pass runner, seeded RNG, injected clock, grade-on-submit | State capture/restore (`state()`/`restore()`), session ID, persistence hooks. Grading stays in `graders.py`; session remains the single source of run truth | API shape: Architect proposes, Engineer finalizes names |
| **E2. Global item identity** | Question `id` unique only within a quiz | Bank-level global IDs. **Recommendation:** human-readable namespaced slugs (e.g., `chem-sodium-01`) over ULIDs — local-first, diffable, no infra; content-hash fallback for promoting inline questions into a bank | ID convention: finalize in Phase 3 design |
| **E3. Schema evolution** | Fixed 1.x schema, `additionalProperties: false` | Policy: additive optional fields = 1.x minor (update shipped schema file; existing files unaffected); breaking changes → 2.0 + migration note. Policy doc is a Phase 1 deliverable | Policy doc: Architect writes, PM awareness |
| **E4. In-progress persistence** | Attempt records written on completion only | `sessions/` directory beside quizzes; atomic JSON writes; cleanup policy (prune completed sessions after ~30 days, keep open ones) | Storage location/convention: Phase 1 design |
| **E5. Frontend stack** | CLI-only surface (stdlib argparse) | Web tier over the library. Constraints: local-first, no cloud requirement, thin dependencies. Options: **FastAPI + htmx** (server-rendered, minimal JS) vs **static SPA + JSON API** (richer drag/match interactions, more JS). Parity rule: scoring/timing logic stays in the library — the web tier must not reimplement it | Stack choice: joint Architect+DevOps proposal at Phase 2 gate, PM sign-off (charter #6) |

**Cross-cutting risk mitigations:** (a) two presentation surfaces (CLI + web) must stay behaviorally consistent — shared library logic is the mitigation, parity rule E5 is the guard; (b) session persistence must not leak into quiz-file format (session state is runtime data, not schema); (c) bank merge rules must be documented in the schema contract or authors will drift.

## 4. Schema compatibility: 1.x vs 2.x

**Headline: every committed v2 phase fits within schema_version 1.x via additive evolution. No 2.x schema is needed for this plan.**

| Feature | Compatibility | Notes |
|---|---|---|
| Session state / persistence (Ph1) | **1.x — no schema change** | Runtime data, not quiz format |
| Bank references (Ph3) | **1.x — additive** | Optional `ref` field on question slots; schema minor update to shipped file; inline-only quizzes unaffected |
| Item analysis (Ph4) | **1.x — no schema change** | Consumes existing attempt records |
| Rubric scoring (later) | 1.x — additive | Optional rubric field on `short_answer` |
| Media generalization (later) | 1.x — additive | Optional `media` alongside `image`; 2.0 only if `image` is replaced |
| i18n (later) | 1.x — additive | Optional locale map; 2.0 if localization replaces plain strings |

**Explicit 2.0 triggers** (write into the E3 policy doc): renaming or removing an existing field; making an optional field required; changing an `answer` shape's semantics. Any of these ships with a migration note and a new schema file.

## 5. Recommended first deliverable

**Phase 1 — v2 foundation**, first slice for the Engineer: **`QuizSession` state capture/restore + resumable `sessions/` persistence, with round-trip and restart tests** (plus the E3 schema-evolution policy doc as the phase's documentation deliverable).

Rationale: it unblocks the frontend (its largest consumer), fixes the one real v1 gap (in-memory-only sessions), shapes the data model the bank and analytics build on, and is fully backward-compatible — no v1 behavior or schema changes required to land it.