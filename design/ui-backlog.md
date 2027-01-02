# UI Backlog — Quiz Engine (living document)

| | |
|---|---|
| **Purpose** | Continuous UI ideation stream (standing mandate): candidate UI elements, ideas, and planned features for the quiz experience. Living doc — new ideas are appended and re-prioritized as the product evolves. |
| **Owner** | Architect |
| **Status** | Active — batch 1 (UI-01…UI-12) + batch 2 (UI-13…UI-20) drafted |
| **Grounding** | Current stack: FastAPI + htmx, server-rendered, WCAG 2.1 AA, local-first (single `quiz serve` process, plain JSON on disk). Screens: home / runner / review / history. 8 question types. |
| **Schema rules** | Every idea's schema impact is checked against `design/schema-evolution-policy.md` (additive 1.x rules; session-state keys evolve the same way). |

**Entry fields:** what it is · UX problem it solves · scope (S/M/L) · schema impact · cost/vendor-lock-in flag · priority · status.

**Priority legend:** P1 = build next (high value, low cost) · P2 = valuable, moderate effort · P3 = later / conditional.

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

New ideas are appended with the next UI-nn ID, checked against `schema-evolution-policy.md` (additive 1.x), scoped S/M/L, and re-prioritized in place. Drafts are committed on the working branch; PM sweeps to main at merge time. No PM approval needed to draft; batches are reported as short summaries.