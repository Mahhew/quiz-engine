# UI Backlog — Quiz Engine (living document)

| | |
|---|---|
| **Purpose** | Continuous UI ideation stream (standing mandate): candidate UI elements, ideas, and planned features for the quiz experience. Living doc — new ideas are appended and re-prioritized as the product evolves. |
| **Owner** | Architect |
| **Status** | Active — batch 1 (UI-01…UI-12) drafted 2026-12-31; batch 3 (UI-21…UI-32) drafted 2027-01-02; batch 2 (UI-13…UI-20) in flight as PR #4 |

| **Status** | Active — batch 1 (UI-01…UI-12) + batch 2 (UI-13…UI-20) drafted |
| **Grounding** | Current stack: FastAPI + htmx, server-rendered, WCAG 2.1 AA, local-first (single `quiz serve` process, plain JSON on disk). Screens: home / runner / review / history. 8 question types. |
| **Schema rules** | Every idea's schema impact is checked against `design/schema-evolution-policy.md` (additive 1.x rules; session-state keys evolve the same way). |

**Entry fields:** what it is · UX problem it solves · scope (S/M/L) · schema impact · cost/vendor-lock-in flag · priority · status.

**Priority legend:** P1 = build next (high value, low cost) · P2 = valuable, moderate effort · P3 = later / conditional.

**Defect-fix batch (2027-01-02, `fix/a11y-ux-polish`):** QA-filed runner polish folded into existing items — BUG-002 (#5, page-level `h1` in the runner → UI-01 orientation), BUG-003 (#12, active feedback mode surfaced in the orientation header → UI-07), BUG-004 (#13, OS `prefers-color-scheme` / `prefers-reduced-motion` as theme & motion defaults → UI-10), BUG-005 (#14, Esc-dismissible shortcut help + `aria-keyshortcuts` → UI-06). All additive / presentation-only; no schema impact.

---

## P1 — quick wins (no schema impact, small scope)

### UI-01 · Progress & orientation header — **P1, S — implemented (PR #2)**
- **What:** Sticky runner header: quiz title, "Question n of N", slim progress bar; persists across question swaps.
- **UX problem:** Test-takers lose track of position and remaining length mid-quiz; orientation anxiety suppresses performance.
- **Schema impact:** None (presentation of existing session state).
- **Cost/lock-in:** None.

### UI-02 · Hint reveal button — **P1, S — implemented (PR #2)**
- **What:** Optional "Show hint" disclosure on the runner question; uses the existing `hint` field.
- **UX problem:** One-size prompts stall learners who need scaffolding; hiding hints behind a click keeps them available without spoiling.
- **Schema impact:** None — `hint` already exists in 1.x.
- **Cost/lock-in:** None.

### UI-03 · Resume-session banner — **P1, S — implemented (PR #2)**
- **What:** "Continue where you left off" banner on home (and on re-entry) for open sessions, with progress %; complements the existing Resume action.
- **UX problem:** Interrupted sessions are invisible; resuming feels risky/friction-heavy when the user can't see progress.
- **Schema impact:** None — session state is runtime data (`sessions/`).
- **Cost/lock-in:** None.

### UI-04 · Score-breakdown visualization — **P1, S–M — implemented (PR #2)**
- **What:** Review screen: horizontal earned-vs-possible bars per category and section; server-rendered CSS bars (no chart library).
- **UX problem:** Raw numbers don't reveal strengths/weaknesses at a glance; visual comparison drives the "what should I study next" reaction.
- **Schema impact:** None — report already carries `by_category` / `by_section`.
- **Cost/lock-in:** None.

### UI-05 · Review filters — **P1, S — implemented (PR #2)**
- **What:** Filter the review screen by incorrect/missed, by category, by difficulty; htmx-driven, no page reloads.
- **UX problem:** Reviewing every question is wasteful; learners want to focus on weak areas first.
- **Schema impact:** None — uses existing report + question metadata.
- **Cost/lock-in:** None.

### UI-29 · Live-region feedback announcements — **P1, S — proposed**
- **What:** In practice mode (UI-07), announce correctness and explanation availability via an `aria-live="polite"` region; also announce flag/navigator state changes (UI-08) and question-swap focus moves.
- **UX problem:** Instant feedback is visual-first; screen-reader and switch users miss the core practice loop without programmatic announcements — lifts UI-07 from WCAG-adequate to WCAG-excellent.
- **Schema impact:** None — presentation/behavior only; no new fields.
- **Cost/lock-in:** None (native ARIA; no assistive-tech vendor).

### UI-30 · Review-screen keyboard navigation — **P1, S — proposed**
- **What:** Extend the UI-06 shortcut layer beyond the runner: arrows/j-k move between review questions, filter keys cycle the UI-05 filters, Enter opens the focused question's detail; reuse the existing visible shortcut help.
- **UX problem:** Review is where study time concentrates but is currently mouse-only; keyboard parity speeds long review sessions and matches runner ergonomics.
- **Schema impact:** None.
- **Cost/lock-in:** None (extends the vendored JS layer from UI-06).

### UI-13 · Onboarding & empty states — **P1, S**
- **What:** First-run guidance and graceful empty states: a "no quizzes found yet" prompt with a hint to add JSON, plus a lightweight first-session checklist (start → answer → review).
- **UX problem:** New users landing on an empty home don't know what Quiz Engine does or how to begin; empty states prevent dead-end confusion.
- **Schema impact:** None — presentation + derived state only.
- **Cost/lock-in:** None.

### UI-14 · Pre-submit answer preview — **P1, S**
- **What:** A "review all answers before submitting" confirmation step listing each question with its answer (and blank/flag state), with jump-to-question links.
- **UX problem:** Linear flow can end in an accidental or incomplete submission; a preview prevents regret and encourages checking work.
- **Schema impact:** None — composes existing session state.
- **Cost/lock-in:** None.

### UI-15 · Inline answer validation — **P1, S**
- **What:** Live format checks before submit: numeric fields parse as numbers, fill-in-the-blank shows the right number of inputs, required selection made; inline error messaging.
- **UX problem:** Invalid submissions (non-numeric, missing selection) waste attempts and frustrate; catching them at input time reduces friction.
- **Schema impact:** None — client-side validation over existing fields.
- **Cost/lock-in:** None.

## P2 — valuable, moderate effort

### UI-06 · Keyboard shortcut layer — **P2, S–M — implemented**
- **What:** Number keys select options, Enter submits/advances, arrows reorder (ordering type); visible shortcut help (`?`). Small vendored vanilla JS — complements, never replaces, keyboard accessibility.
- **UX problem:** Power users want speed; mouse-only interaction slows repeated quiz-taking.
- **Schema impact:** None.
- **Cost/lock-in:** None (vendored JS, no CDN).

### UI-07 · Practice mode (instant feedback) — **P2, M — implemented**
- **What:** Optional per-question feedback toggle: `immediate` (grade + explanation after each answer) vs `end` (current behavior).
- **UX problem:** v1 gives feedback only at the end; practice sessions benefit from immediate correction, exam mode stays assessment-clean.
- **Schema impact:** Additive optional settings key (e.g., `settings.feedback_mode`: `end` | `immediate`, default `end` preserves v1) — fits additive 1.x rule 3.
- **Cost/lock-in:** None.

### UI-08 · Flag-for-review + question navigator — **P2, M — implemented**
- **What:** Flag a question to revisit; a navigator (answered / unanswered / flagged) allows jumping before final submit.
- **UX problem:** The linear single-pass flow forces early commitment; non-linear test-taking reduces anxiety and improves coverage.
- **Schema impact:** Additive session-state keys (flagged set, navigator state) — runtime data; quiz format untouched (additive session-state rule).
- **Cost/lock-in:** None.

### UI-09 · Optional confidence rating — **P2, M — implemented**
- **What:** After answering, an optional low/med/high confidence pick per question; surfaced in review; feeds future calibration analysis.
- **UX problem:** No metacognitive layer — pairing self-assessment with correctness is the richest signal for study prioritization and later item analysis.
- **Schema impact:** Additive — optional response-level field (session state) + optional settings key to enable (`settings.confidence`, default off preserves v1).
- **Cost/lock-in:** None.

### UI-10 · Theme & comfort settings — **P2, S–M — implemented**
- **What:** Dark-mode toggle + text-size + reduced-motion controls; client-side preference (cookie), server-rendered CSS variants.
- **UX problem:** Comfort across environments/lighting; personalization is part of inclusive design beyond baseline WCAG.
- **Schema impact:** None — runtime preference, not quiz format.
- **Cost/lock-in:** None (system fonts, inline SVG icons — no web-font/CDN dependencies).

### UI-21 · Pacing timer options — **P2, M — proposed**
- **What:** Optional timing modes chosen at session start — none / per-question countdown / whole-quiz budget — with a visible timing chip in the runner and auto-submit on per-question timeout; complements exam mode (UI-07's `end` feedback).
- **UX problem:** Without pacing signals learners rush or linger; light time pressure mirrors real assessment conditions and improves time management.
- **Schema impact:** Additive optional settings key (e.g., `settings.timing`: `none` | `per_question` | `whole_quiz`, default `none` preserves v1 — policy rule 3); timer state as additive session-state keys (rule 4). Quiz format untouched.
- **Cost/lock-in:** None (server-rendered + small vendored JS countdown; no CDN).

### UI-22 · Focus mode — **P2, S–M — proposed**
- **What:** One-key distraction-free runner (runner toggle + shortcut, building on the UI-06 layer): hide chrome, center the question, optional dimmed background; preference persisted in the same cookie as UI-10 themes.
- **UX problem:** Long sessions suffer visual clutter and peripheral distraction; focus mode reduces extraneous load for deep practice blocks.
- **Schema impact:** None — runtime/UI preference (cookie), not quiz format.
- **Cost/lock-in:** None (CSS only; respects UI-10 reduced-motion).

### UI-23 · Per-question notes (scratchpad) — **P2, M — proposed**
- **What:** A collapsible note field per runner question for keywords, eliminated options, or mnemonics; notes travel with the session and surface in review beside the answer. Complements UI-08: flag = revisit later, note = remember now.
- **UX problem:** Transient reasoning is lost between questions; in-session externalization improves recall and makes review richer.
- **Schema impact:** Additive session-state key (notes map keyed by question id — policy rule 4) — runtime data, quiz format untouched.
- **Cost/lock-in:** None.

### UI-24 · Calibration insight panel — **P2, M — proposed**
- **What:** Review-screen panel shown when UI-09 confidence is on: a compact confidence × correctness matrix (highlighting "high confidence & wrong") plus a one-line takeaway (e.g., "overconfident on ordering"); server-rendered grid, no chart library.
- **UX problem:** Confidence data is collected but not interpreted; surfacing mis-calibration tells learners directly where to recalibrate guessing vs knowing.
- **Schema impact:** None — derived from the existing report + UI-09's response-level confidence field.
- **Cost/lock-in:** None.

### UI-25 · Mistake drill launcher — **P2, S–M — proposed**
- **What:** A "Drill missed questions" action on review and in the UI-19 next-actions panel: starts a new session scoped to missed/unanswered questions only (optionally with UI-32 shuffling); the progress header reflects drill length.
- **UX problem:** The highest-value follow-up after review — retrying mistakes — currently means re-taking the whole quiz; a scoped drill tightens the practice loop.
- **Schema impact:** Additive optional session-state keys (drill source/subset — policy rule 4) — runtime data; reuses existing grading, quiz format untouched.
- **Cost/lock-in:** None.

### UI-26 · Score trend on history — **P2, S–M — proposed**
- **What:** History-screen enhancement: a small per-quiz trend strip (last N attempts as CSS/SVG dots or bars) with a delta vs the previous attempt. Complements UI-11 metadata cards (last/best score) with direction of travel.
- **UX problem:** Single last/best scores hide trajectory; visible improvement or plateau sustains motivation and flags when re-study is needed.
- **Schema impact:** None — derived from existing `results/` attempt records.
- **Cost/lock-in:** None (server-rendered CSS/SVG; no chart library).

### UI-31 · Progressive answer reveal (practice mode) — **P2, S–M — proposed**
- **What:** Two-stage instant feedback: correctness first (+ partial credit where applicable), then a "Show explanation" disclosure reusing the UI-02 hint pattern; an optional setting reveals everything at once.
- **UX problem:** Full explanations on answer dump detail before the learner commits to reasoning; staged reveal encourages self-explanation before correction.
- **Schema impact:** Additive optional settings key (e.g., `settings.feedback_reveal`: `staged` | `full`; absent preserves UI-07's current behavior — policy rule 3).
- **Cost/lock-in:** None.

### UI-32 · Answer-order randomization toggle — **P2, M — proposed**
- **What:** Per-session option to shuffle question order and/or option order (single/multi select, matching, ordering), chosen at session start; the shuffle seed persists in session state so resume reproduces the same order.
- **UX problem:** Fixed order invites position memorization ("the answer is always B"); randomization supports recall-based practice on retakes.
- **Schema impact:** Additive session-start key + shuffled order as additive session-state keys (policy rules 3–4); quiz JSON untouched.

### UI-16 · Streak & consistency dashboard — **P2, S–M**
- **What:** Local-first streaks and daily activity summary derived from `results/` attempt timestamps (current streak, best streak, quizzes taken this week).
- **UX problem:** Motivation and habit formation — visible consistency encourages regular practice without any cloud tracking.
- **Schema impact:** None — derived from existing attempt records.
- **Cost/lock-in:** None.

### UI-17 · Question palette grid — **P2, S–M**
- **What:** A compact grid of all questions color/shape-coded by status (current / answered / flagged / unanswered) with jump-to-question; complements the UI-08 navigator with an at-a-glance overview.
- **UX problem:** Non-linear test-takers want a spatial overview of coverage and remaining work, not just a linear list.
- **Schema impact:** Additive session-state keys (derived status; no new required fields) — runtime data, quiz format untouched.
- **Cost/lock-in:** None.

### UI-18 · Difficulty & category chips — **P2, S**
- **What:** Difficulty badges (easy/medium/hard) and category/tag chips shown on runner questions and home cards.
- **UX problem:** Test-takers can't calibrate effort or browse by topic; surfacing existing metadata aids pacing and selection.
- **Schema impact:** None — `difficulty`, `category`, `tags` already exist in 1.x.
- **Cost/lock-in:** None.

### UI-19 · Post-quiz next-actions panel — **P2, S**
- **What:** After review, a panel of next actions: retake, review-mistakes-only, export (JSON/CSV), pick another quiz.
- **UX problem:** The review screen is currently a dead end; explicit next actions drive the practice loop and reduce drop-off.
- **Schema impact:** None — links to existing routes/exports.
- **Cost/lock-in:** None.

## P3 — later / conditional

### UI-11 · Quiz-picker metadata cards — **P3, S–M — implemented**
- **What:** Richer home cards: question count, categories, estimated time, pass threshold, last/best score (derived from `results/`).
- **UX problem:** Home is currently bare; metadata enables informed "which quiz, when" decisions and shows progress at a glance.
- **Schema impact:** None — derived from quiz JSON + existing attempt records.
- **Cost/lock-in:** None.

### UI-12 · Print-friendly study sheet — **P3, S — implemented**
- **What:** Print CSS turning the review screen into a clean study sheet (question, your answer, correct answer, explanation).
- **UX problem:** Offline/annotatable study without new export plumbing; complements JSON/CSV export.
- **Schema impact:** None.
- **Cost/lock-in:** None.

### UI-27 · Personal-best celebration — **P3, S — proposed**
- **What:** A subtle review-screen flourish when an attempt beats the previous best for that quiz: "New best!" chip + gentle animation gated behind UI-10 reduced-motion; derives from `results/`.
- **UX problem:** Improvement goes unnoticed; small recognition moments reinforce the practice loop (complements UI-16 streaks and UI-19 next actions).
- **Schema impact:** None — derived from existing attempt records.
- **Cost/lock-in:** None (CSS only).

### UI-28 · Mistake notebook — **P3, M — proposed**
- **What:** A persistent local collection of missed questions across sessions: auto-add on miss, optional per-entry annotation, filter by category/difficulty, print/export hook complementing UI-12's study sheet.
- **UX problem:** Mistakes are reviewed once then forgotten; a durable notebook turns repeated misses into a targeted study list without cloud tracking.
- **Schema impact:** None to quiz format — a new local persistence file (runtime data alongside `results/`/`sessions/`); policy headline rule: persistence is runtime data.
- **Cost/lock-in:** None (plain JSON on disk, per ADR-001 local-first).

### UI-20 · Section-aware navigation — **P3, S–M**
- **What:** When a quiz uses `section`, group the navigator/progress by section (e.g., "Basics 2/3"), respecting the author's structure.
- **UX problem:** Large multi-section quizzes feel monolithic; section grouping gives structural orientation.
- **Schema impact:** None — `section` already exists in 1.x.
- **Cost/lock-in:** None.

---

## Considered & deferred (with rationale)

- **Adaptive-difficulty UI** — depends on roadmap-v2 item 2.9 (adaptive engine + bank); revisit once Phase 3 data model lands.
- **Audio/video question media UI** — depends on roadmap-v2 item 2.7 (media generalization, additive 1.x); players are frontend work but the schema decision comes first.
- **Multi-user / social features** (leaderboards, shared quizzes) — out of v2 single-user local scope; would require the accounts/persistence leap (roadmap 2.10).

## Process note (living doc)

New ideas are appended with the next UI-nn ID, checked against `schema-evolution-policy.md` (additive 1.x), scoped S/M/L, and re-prioritized in place. Drafts are committed on the working branch; PM sweeps to main at merge time. No PM approval needed to draft; batches are reported as short summaries. Batch 3 (UI-21…UI-32) builds directly on the just-implemented P2 layer (shortcuts, practice mode, flags/navigator, confidence, themes) and the open P3 items UI-11/UI-12; its IDs deliberately continue past batch 2's range (UI-13…UI-20, PR #4 in flight) so the two in-flight branches merge without ID collisions.
---

## Batch 4 (UI-33…UI-41) — drafted 2027-01-02

**Batch theme: reach and authoring.** Batches 1–3 deepened the single-take experience (orientation, feedback, practice, review). Batch 4 widens the product: working on any screen, at library scale, and making it easy to grow the quiz collection — while staying additive 1.x and local-first. Grounding: current CSS has no width breakpoints (desktop-first layout despite the viewport meta); home is an unfiltered list that degrades past ~10 quizzes; authoring is hand-written JSON only; `results/` attempt records (including per-question `time_seconds`) are collected but under-analyzed; the defect-fix batch (BUG-002…005: auto theme, partial-credit verdict coloring) shipped, so theme/a11y foundations are solid.

### P1 — quick wins

#### UI-33 · Responsive/mobile layout — **P1, M — proposed**
- **What:** Width breakpoints so every screen works on a phone: quiz cards stack single-column, runner controls become thumb-reach (sticky bottom action bar), the question navigator collapses into a toggleable sheet, and tables (review, history) switch to stacked card rows under ~640px. CSS-only additions on top of the existing layout; no markup restructuring required.
- **UX problem:** The layout is desktop-first today — on a phone, long option lists, the navigator chips, and wide review tables overflow or require pinch-zoom, blocking the most portable self-hosted use case (study on a phone against a home-server).
- **Schema impact:** None — presentation/CSS only.
- **Cost/lock-in:** None (plain CSS media queries; no framework, no CDN).

#### UI-34 · Quiz-library search & filter — **P1, S — proposed**
- **What:** A search box plus filter chips (category, difficulty, tags) on the home library, htmx-driven with server-side filtering — the same pattern already proven by the UI-05 review filters, applied to quiz selection. Results stay keyboard-operable and announce via the existing live-region pattern.
- **UX problem:** Home is a flat list that scales poorly: past ~10 quizzes, finding "the hard biology one" means scanning every card; search/filter turns the library into a browsable collection.
- **Schema impact:** None — filters derive from existing quiz metadata (`title`, `category`, `tags`, `difficulty`).
- **Cost/lock-in:** None (reuses the UI-05 htmx filtering pattern).

### P2 — valuable, moderate effort

#### UI-35 · Item analytics panel — **P2, M — proposed**
- **What:** A per-item analysis view (roadmap 2.5, scoped down): across accumulated `results/` attempts, show each question's difficulty (p-value = share correct), mean time spent, and attempt count `n`, sortable by weakest/hardest; server-rendered table with the standard low-`n` caveat ("based on N attempts"). Analysis-only — no engine changes.
- **UX problem:** Aggregate scores hide which individual questions are hard or slow; authors and motivated learners can't tell whether a quiz needs rework or which items to drill (feeds UI-25/UI-28 naturally).
- **Schema impact:** None — derived entirely from existing attempt records; quiz format untouched.
- **Cost/lock-in:** None (pure read-side aggregation over `results/`).

#### UI-36 · Quiz authoring scaffold — **P2, M — proposed**
- **What:** A "start a new quiz" helper that generates a schema-valid starter JSON from a template choice (e.g., "mixed 8 types", "quick 5-question", "flashcard-style true/false + short answer"), pre-filling common fields (`points`, `category`, `difficulty` placeholders) and running it through `quiz validate` before saving. JSON stays the source of truth; the scaffold is a starting point, not an editor (full authoring GUI remains roadmap 2.4).
- **UX problem:** Hand-writing quiz JSON is the highest barrier in the product; a validated scaffold lowers it from blank file to editable skeleton in one step and demonstrates the 1.x contract in practice.
- **Schema impact:** None — output conforms to the existing 1.x schema; no new fields.
- **Cost/lock-in:** None (templates are static JSON + the existing validator).

#### UI-37 · CSV/Markdown quiz import — **P2, M — proposed**
- **What:** An import path that converts a simple CSV (question, type, options, answer, category…) or Markdown outline (headings = questions, bullets = options) into a schema-valid 1.x quiz file, with a preview step and `quiz validate` error reporting before writing. Import is additive: it produces standard quiz JSON, never a new format.
- **UX problem:** Authors with content in spreadsheets or notes currently must hand-transcribe to JSON; a forgiving import path (with validation feedback) makes bulk quiz creation realistic.
- **Schema impact:** None — import targets the existing 1.x schema; quiz format unchanged.
- **Cost/lock-in:** None (stdlib csv/markdown parsing; no external service).

#### UI-38 · Review pacing visualization — **P2, S — proposed**
- **What:** In review, a compact per-question pacing strip using the already-recorded `time_seconds`: earned-vs-time dots or bars (fast+wrong vs slow+right highlighted), server-rendered like the UI-04 score bars, with a one-line takeaway (e.g., "q3–q5 took 3× the median time").
- **UX problem:** Timing data is collected per question but never surfaced; pacing insight ("rushed the middle section") is a cheap, high-value study signal that complements score breakdowns.
- **Schema impact:** None — uses existing `time_seconds` on report question rows.
- **Cost/lock-in:** None (CSS/SVG only; no chart library).

### P3 — later / conditional

#### UI-39 · Favorites / pinned quizzes — **P3, S — proposed**
- **What:** A pin toggle on home quiz cards that floats pinned quizzes to the top (with a "Pinned" chip); preference stored as a tiny local runtime file beside `results/` (or cookie), consistent with the local-first rule that preferences are runtime data, not quiz format.
- **UX problem:** Regulars revisit a core set of quizzes; pinning removes repeated scrolling through the full library and gives the home screen a persistent "my quizzes" layer.
- **Schema impact:** None — runtime preference file/cookie; quiz format untouched.
- **Cost/lock-in:** None (plain JSON on disk per ADR-001).

#### UI-40 · Large-library performance — **P3, M — proposed**
- **What:** Scale hardening for big collections and long histories: lazy-load question images (`loading="lazy"`), paginate the history screen (page + size controls, htmx), and cap the home render with "show more" beyond ~25 quizzes. All presentation/performance work; no engine or schema changes.
- **UX problem:** Unbounded lists and full-size image loads degrade home/history on large libraries or years of attempt records; lazy loading and pagination keep the local-first app snappy without new infrastructure.
- **Schema impact:** None — read-side presentation only.
- **Cost/lock-in:** None (native lazy-loading + htmx pagination patterns already vendored).

#### UI-41 · High-contrast theme variant — **P3, S — proposed**
- **What:** Extend the UI-10 preference row with a "contrast" theme value (higher-contrast text/border tokens, thicker focus rings) alongside light/dark/auto — an additive cookie value with server-rendered CSS variants, verified against WCAG 2.1 AA contrast ratios in both color schemes.
- **UX problem:** Light/dark/auto cover mood but not visibility needs; low-vision users benefit from an explicit high-contrast option beyond the AA baseline, completing the comfort-setting trio (theme, size, motion → theme variants).
- **Schema impact:** None — additive value in the existing prefs cookie (runtime preference), not quiz format.
- **Cost/lock-in:** None (CSS custom-property variants only).
