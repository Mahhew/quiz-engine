# Quiz Engine — v2 Roadmap (Draft)

| | |
|---|---|
| **Status** | Draft for PM review — planning only; no code, no v1 blueprint/schema changes |
| **Owner** | Architect |
| **Date** | 2026-12-31 |
| **Baseline** | Approved v1 blueprint (`design/blueprint.md`): library + CLI, local-first JSON, 8 question types, results/ attempt history |

## 1. Cross-cutting architectural themes (enablers)

These recur across candidates; solving them once unblocks many features. They are the main "what changes in v1 architecture" answers.

- **E1. Session state.** v1 scores in batch (`score_attempt(quiz, responses)` at the end). Interactive features need a run-session object (start → present → answer incrementally → submit) with persisted intermediate state so refresh/crash doesn't lose progress. *Needed by: frontend, authoring preview, adaptive difficulty.*
- **E2. Global item identity.** v1 question `id`s are unique only within a quiz. Reuse, cross-quiz analytics, and spaced repetition need stable global item identity (bank-level IDs, or content-hash fallback). *Needed by: question bank, item analysis, adaptive/SR.*
- **E3. Schema evolution policy.** v1 schema is 1.x. Define now: additive optional fields ship as minor evolution; breaking changes go to 2.0 with a migration note. *Needed by: media, i18n, rubrics, bank references.*
- **E4. Persistence beyond end-of-run.** v1 writes attempt records only on completion. In-progress state (session, per-question timing, partial answers) needs a home — e.g., `sessions/` beside `results/`. *Needed by: frontend, adaptive/SR.*

## 2. Feature candidates

Priority legend: **P1** = v2 core · **P2** = v2 stretch / early v3 · **P3** = later, gated on demand or sign-off. Sizes: S (<1 wk Engineer) / M (1–3 wk) / L (>3 wk).

### 2.1 Web/GUI frontend — **P1, L**
A local web app rendering quizzes from the same JSON files, with the CLI remaining a first-class interface. Scope: quiz presentation, all 8 interaction patterns (click-select, drag-to-order, pair-matching), timing display, submission, review view. User value: reaches non-terminal users and enables rich interactions (drag/ordering are painful in a terminal); this is the payoff of v1's frontend-agnostic design (ADR-004). Dependencies: E1, E4; stack choice proposed jointly with DevOps (keep local-first, no cloud requirement). **Architecture changes:** introduce session abstraction (E1/E4); expose library via thin HTTP layer or local app + JS; keep scoring/reporting untouched. **Risks:** (a) scope creep into accounts/multi-user — keep v2 single-user local; (b) randomization state must persist per session or refresh reshuffles mid-quiz; (c) two presentation surfaces (CLI + web) must stay behaviorally consistent — shared library logic is the mitigation.

### 2.2 Accessibility — **P1, M (cross-cutting)**
WCAG 2.1 AA targets for the frontend; keyboard-only operation; enforced alt text; screen-reader-friendly CLI output; answers never marked by color alone. User value: inclusive testing is a core quality attribute of "comprehensive testing software," and retrofitting after the frontend ships is the expensive path. Dependencies: rides on 2.1 (frontend) plus small CLI/doc work. **Architecture changes:** mostly frontend design concerns; schema already carries `image.alt` — extend the pattern to future media (E3). **Risks:** if treated as an afterthought rather than a frontend requirement, retrofit cost is high; verify with keyboard-only and screen-reader passes in QA acceptance criteria.

### 2.3 Question-bank management — **P1, M**
A reusable question pool independent of any single quiz: bank file(s) with full question objects + global IDs; quizzes compose from the bank by reference or inline; search/filter by tag, category, difficulty. User value: eliminates duplication, enables consistent question reuse across quizzes, prerequisite for analytics and adaptive features. Dependencies: E2, E3. **Architecture changes:** add bank storage format + reference resolution at load (`{ref: "bank-item-id"}` vs inline question); loader must merge/dedupe with a canonical rule (inline wins on conflict). **Risks:** format fragmentation — two ways to express one question; the canonical resolution rule must be documented in the schema contract, or authors will drift.

### 2.4 Authoring GUI — **P2, L**
Form-based quiz editor with live preview and schema validation on save; builds on the frontend. User value: lowers the barrier from hand-written JSON to point-and-click authoring; speeds iteration. Dependencies: 2.1 (frontend), 2.3 (bank for pick-and-place authoring). **Architecture changes:** editor writes schema-valid JSON; validation reuses the 1.x contract (JS-side validator or library call via API). **Risks:** editor drift from the schema if it hardcodes its own model — mitigate by deriving forms from the schema or sharing the contract; keep the JSON file as the source of truth, editor as a view.

### 2.5 Item analysis & statistics — **P2, M**
Per-item difficulty (p-value), discrimination (point-biserial correlation), distractor analysis for selection types, optional reliability (Cronbach's α), computed across accumulated attempts. User value: evidence-based quiz improvement — the differentiator between "quiz runner" and "testing software"; builds entirely on data v1 already collects. Dependencies: attempt history (exists); E2 for cross-quiz aggregation. **Architecture changes:** analytics module reading `results/` records; no schema change (lowest-risk candidate). **Risks:** small samples mislead — always report `n` alongside statistics and caveat low-n results; analysis-only, so QA can verify against hand-computed values.

### 2.6 Grading rubrics for subjective types — **P2, M**
Rubric-based scoring for `short_answer` (and future essay-style types): criteria × levels with deterministic point mapping, optional keyword anchors. User value: fairer, more transparent grading of open responses than accept-list matching alone. Dependencies: E3 (additive `scoring`/`rubric` field on short_answer). **Architecture changes:** new scoring strategy alongside the existing accept-list matcher (ADR-003 strategy pattern absorbs it cleanly); report shows criterion-level breakdown. **Risks:** rubric scoring is inherently subjective — keep the v2 rule deterministic (points per criterion) so QA stays able to verify; AI-assisted grading is an optional later extension and is **flagged to PM** (vendor cost/lock-in — not assumed in the v2 baseline).

### 2.7 Audio/video media — **P2, M**
Generalize question media beyond images: audio (listening comprehension, pronunciation-adjacent prompts) and video (scenario-based questions). User value: new question modalities; makes quizzes feel like real assessment software. Dependencies: E3 (schema: additive `media` array or generalized `image` → `media`); full value depends on 2.1 (players); CLI degrades to file paths + text. **Architecture changes:** loader resolves/verifies media files like images (relative paths, missing-file policy); scoring unchanged. **Risks:** schema evolution — plan as additive 1.x minor or 2.0, decide under E3 before building; media file management (naming, size) needs a convention or banks get messy.

### 2.8 i18n / multilingual quizzes — **P3, M**
Localized prompts/options per locale (e.g., `prompt` as string or `{en, es, …}` map), RTL support, locale-aware answer normalization. User value: non-English and multilingual classrooms. Dependencies: E3; frontend locale switching (2.1) for full UX. **Architecture changes:** schema gains optional localization structure (additive under E3); scoring normalization becomes locale-aware. **Risks:** (a) breaking-change risk if localization replaces plain strings — design as additive optional fields; (b) casefolding/normalization differs by language (e.g., Turkish İ/i) — the fill-in-the-blank normalization rule must be locale-parameterized, not hardcoded English.

### 2.9 Adaptive difficulty & spaced repetition — **P3, L**
Adaptive: next-question difficulty chosen from running performance. Spaced repetition: schedule review of missed items across attempts/sessions. User value: stronger learning outcomes and retention — the "smart" tier of testing software. Dependencies: E1, E2, E4; question bank (2.3) is effectively prerequisite for stable cross-quiz item identity. **Architecture changes:** per-attempt decision engine + item-level cross-quiz history store (extends `results/` or adds an index); settings gain adaptive modes. **Risks:** biggest behavioral leap after the frontend — v1 settings are static per quiz; adaptive needs runtime decisions, which complicates reproducibility (seeded randomization vs adaptive selection must coexist deterministically); sequence after bank + analytics so the data model exists.

### 2.10 LMS integration & user accounts — **P3, L**
Standards-based LMS interop (xAPI/SCORM export-import, LMS webhooks) and user accounts for multi-user deployments. User value: institutional deployment, grade tracking, roster management. Dependencies: identity/persistence layer, hosting (DevOps), API design. **Architecture changes:** breaks the local-first single-user assumption (ADR-001) — needs a persistence layer (SQLite or service) and auth. **Risks / PM flags:** this is the highest cost/scope/lock-in candidate — **escalate before design work**: hosting cost, auth vendor choices, and LMS-connector lock-in all need PM decisions; recommend standards-first (xAPI) to limit lock-in, and treat as v3 or a separate "institutional" variant unless demand exists.

## 3. Recommended sequencing

| Phase | Candidates | Rationale |
|---|---|---|
| **Phase 1 — experience & content foundation** | 2.1 frontend, 2.2 accessibility, 2.3 question bank | Biggest user-value jump; enablers E1–E4 get solved here; everything later builds on them |
| **Phase 2 — authoring & insight** | 2.4 authoring GUI, 2.5 item analysis, 2.6 rubrics, 2.7 media | Compounds Phase 1: easier authoring + data-driven improvement + richer question forms |
| **Phase 3 — scale & integration (gated)** | 2.8 i18n, 2.9 adaptive/SR, 2.10 LMS/accounts | Each gated on demand or PM sign-off (2.10 explicitly: cost/scope/lock-in escalation) |

## 4. Items flagged for PM (cost / scope / lock-in)

1. **2.10 LMS & accounts** — hosting/auth cost, potential vendor lock-in; needs decisions before any design work.
2. **AI-assisted grading** (optional extension of 2.6) — vendor LLM cost + lock-in; not in the v2 baseline, flagged for awareness.
3. **Frontend stack choice** (2.1) — to be proposed jointly with DevOps at design time; constraint from this roadmap: local-first, no cloud dependency required.