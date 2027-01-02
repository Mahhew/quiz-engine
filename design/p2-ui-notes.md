# P2 UI Batch — Design Notes (UI-06 … UI-10)

| | |
|---|---|
| **Purpose** | Design reference + review anchor for the Engineer's P2 build (UI-06 keyboard shortcuts, UI-07 practice mode, UI-08 flag/navigator, UI-09 confidence rating, UI-10 themes). |
| **Owner** | Architect |
| **Status** | Ready for build |
| **Grounding** | Actual web structure: `src/quiz_engine/web/` — `app.py`, `templates/` (`base`, `home`, `runner`, `review`, `history`, `partials/`, `questions/` per type), `static/` (`htmx.min.js`, `quiz.js`, `styles.css`). |
| **Schema rules** | Additive 1.x per `design/schema-evolution-policy.md`; session-state keys evolve the same way. |

Each item below gives: component/screen structure (mapped to real templates), interaction patterns, accessibility patterns, and suggested additive key names. Cross-cutting a11y baseline and naming conventions at the end.

---

## UI-06 · Keyboard shortcut layer

- **Structure:** Extend `static/quiz.js` (existing vendored JS) + add a shortcut-help overlay. Add a `?` trigger and a focus-trapped overlay (server-rendered partial or `<dialog>`). Wire shortcuts into the existing per-type templates (`templates/questions/*.html`): number keys → option radios/checkboxes, Enter → submit (form), arrows → reorder (ordering template).
- **Interaction:** Shortcuts are **additive accelerators, never the only path** — every action stays reachable by mouse/Tab. Subtle "Press ? for shortcuts" affordance in `partials/runner_header.html`. Overlay dismissible with Esc. Only capture keys while focus is in the runner (don't hijack browser shortcuts).
- **Accessibility:**
  - Discoverability: visible `?` button + `aria-keyshortcuts` hints; overlay is `role="dialog"` + `aria-labelledby`, focus-trapped, Esc-closable.
  - Announce submit/advance through the existing `aria-live` region.
- **Schema keys:** None (runtime/JS only).

## UI-07 · Practice mode (instant feedback)

- **Structure:** New additive setting `settings.feedback_mode`. When `immediate`, render a feedback partial after each `submit` — extend `partials/question_region.html` with a feedback block or add `partials/feedback_region.html`. Exam mode (`end`) unchanged.
- **Interaction:** Two modes, chosen at session start (or per-quiz default from settings); make the active mode visible in the runner header.
  - `immediate` (practice): show ✓/✗ + score + `explanation` inline after each answer; acknowledge (Enter/click) then advance. Keep lightweight — don't spoil later questions of the same type.
  - `end` (exam): current behavior — feedback only on the review screen.
- **Accessibility:** Feedback announced via `aria-live="polite"`; ✓/✗ uses icon + word (no color alone); focus moves to the feedback block on render.
- **Schema keys (additive 1.x):**
  - `settings.feedback_mode`: `"end" | "immediate"`, default `"end"` (preserves v1) — optional settings key (policy rule 3).

## UI-08 · Flag-for-review + question navigator

- **Structure:** Add a flag toggle + navigator to the runner. Navigator = list/grid of question numbers with status. New partial `partials/navigator.html`; flag control in `partials/runner_header.html` or the question region.
- **Interaction:**
  - Flag/unflag current question (button + `f` shortcut, coordinated with UI-06).
  - Navigator shows all questions with status; clicking jumps to that question (answers preserved).
  - States: **current / answered / flagged / unanswered**.
- **Accessibility:**
  - Navigator states conveyed by shape/icon + text + color (no color alone); each item a button/link with `aria-label` ("Question 3, flagged, answered").
  - Current item `aria-current="step"`; flag toggle uses `aria-pressed` and announces via `aria-live`.
- **Schema keys (additive session state, policy rule 4):**
  - `flagged`: array of question ids (optional; readers ignore when absent).
  - Navigator position is derivable from `index` + `question_order`; optionally `navigator_open`: bool for UI persistence. No new required keys.

## UI-09 · Optional confidence rating

- **Structure:** Additive setting `settings.confidence` (opt-in). When enabled, show a low/med/high selector on the runner after/alongside the answer input — shared `partials/confidence.html` or per-type extension. Surface confidence in review + report.
- **Interaction:**
  - Default off (preserves v1). When on, three labeled choices (radio group / segmented control).
  - Confidence is **optional per question** — skippable, never blocks submit.
  - Review shows confidence beside given/expected; feeds future calibration analysis.
- **Accessibility:** Radio group with `fieldset`/`legend` ("How confident are you?"); keyboard navigable; no color alone.
- **Schema keys (additive):**
  - `settings.confidence`: bool, default `false` (policy rule 3, optional settings).
  - Response-level `confidence`: `"low" | "medium" | "high"` (optional, in session-state response + report; additive new optional field).

## UI-10 · Theme & comfort settings

- **Structure:** Client-side preference (cookie) + server-rendered CSS variants. Extend `static/styles.css` with theme tokens (CSS custom properties) for light/dark + text size + reduced motion. Controls in `templates/base.html` (available on all screens).
- **Interaction:**
  - Dark-mode toggle (auto-detect `prefers-color-scheme` as default, manual override persisted via cookie).
  - Text size (S/M/L or rem scaling) + reduced-motion toggle.
  - Preferences persist across sessions (cookie); server reads cookie → sets theme class/attribute on render.
- **Accessibility:**
  - Respect `prefers-color-scheme` and `prefers-reduced-motion` by default (progressive enhancement).
  - Sufficient contrast in both themes (WCAG AA); theme switching never relies on color alone to convey meaning.
  - Controls labeled, keyboard accessible, `aria-pressed` on toggles.
- **Schema keys:** None — runtime preference (cookie), not quiz format.

---

## Cross-cutting: additive key naming conventions

Follow `schema-evolution-policy.md`:
- New **optional settings** keys live under `settings` (e.g., `feedback_mode`, `confidence`); defaults preserve v1 behavior.
- New **session-state** keys are additive optional (e.g., `flagged`); readers ignore unknown keys; `state_version` evolves additively.
- New **optional question/response fields** (e.g., response `confidence`) are additive; existing quizzes stay valid.
- Avoid the 2.0 triggers: don't rename/remove existing fields, don't make optional fields required, don't change an `answer` shape's semantics.

## Accessibility baseline reminders (all P2 items)

- Keyboard-only operable; logical tab order; focus management on dynamic updates (htmx swaps).
- `aria-live="polite"` region for question/feedback changes.
- Semantic HTML (`fieldset`/`legend`, labels, landmarks).
- No color-only signaling (icon + word).
- Alt text for images; text fallback for missing media.