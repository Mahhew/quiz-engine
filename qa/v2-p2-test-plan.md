# Quiz Engine v2 — P2 UI Batch: QA Test Plan

**Version:** 1.0 (draft)
**Date:** 2027-01-02
**Author:** QA
**Scope:** P2 UI batch (UI-06…UI-10) + additive schema / session-state defaults
**Sources:** `design/ui-backlog.md` (P2 candidates), `design/impl-brief-web-frontend.md`, `design/v2-plan.md` (§4 schema compatibility)
**Status:** DRAFT — cases are designed to be executable once the Engineer's `feat/ui-p2` branch lands. Not executed yet.

---

## 1. Scope

P2 candidates from `design/ui-backlog.md`:

| ID | Candidate | Group |
|----|-----------|-------|
| UI-06 | Keyboard shortcut layer (number keys, Enter, arrows, `?` help; vendored vanilla JS) | KB |
| UI-07 | Practice mode — immediate vs end-of-quiz feedback (default preserves v1) | PM |
| UI-08 | Flag-for-review + question-navigator state | FL |
| UI-09 | Optional confidence rating | CR |
| UI-10 | Theme / comfort settings (theme, text size, motion) | TH |

Plus the cross-cutting requirement: **additive schema + session-state defaults** — v1
behavior preserved when the new keys are absent; no breaking changes to schema 1.x (AD).

**Out of scope:** P3 items (UI-11, UI-12); v1/P1 behavior (covered by `qa/test-plan.md`
and the Lane-1 web-tier verification).

---

## 2. Test groups & cases

### Group KB — UI-06 keyboard shortcuts / non-mouse operability

| Case | Description | Method |
|------|-------------|--------|
| KB-01 | Number keys 1–9 select/toggle the nth option (single_select / multi_select / true_false) | browser keypress + DOM |
| KB-02 | Enter submits / advances the current answer | browser keypress |
| KB-03 | Arrow keys reorder ordering items (keyboard equivalent of move up/down) | browser keypress + DOM |
| KB-04 | `?` reveals a shortcuts help overlay/panel | browser + TestClient (help markup) |
| KB-05 | Shortcuts do NOT fire while typing in text inputs (fill_in_the_blank / short_answer / numeric) | browser keypress in a text field |
| KB-06 | Keyboard layer is vendored vanilla JS (no CDN); `keyboard.js` is loaded | TestClient (asset + script tag) |
| KB-07 | Full keyboard-only pass: every action reachable, logical tab order, focus moves to the new question on each htmx swap | browser keyboard-only + TestClient (`data-focus-target`) |

### Group PM — UI-07 practice mode

| Case | Description | Method |
|------|-------------|--------|
| PM-01 | Default mode preserves v1: feedback at end (review), none mid-quiz | TestClient (runner has no per-question feedback by default) |
| PM-02 | Immediate-feedback mode: per-answer feedback (correct/incorrect + explanation) shown before advancing | TestClient (`feedback_panel` renders) |
| PM-03 | End-of-quiz-feedback mode: feedback only in the final review | TestClient |
| PM-04 | Mode choice is additive session-state; survives resume; defaults when absent | TestClient (session-state round-trip) |
| PM-05 | `feedback_panel` partial renders only in immediate mode | TestClient |

### Group FL — UI-08 flag-for-review + navigator

| Case | Description | Method |
|------|-------------|--------|
| FL-01 | Flagging a question persists state (`POST /sessions/{id}/flag`) | TestClient |
| FL-02 | Navigator shows flagged state (`question_navigator` partial) | TestClient |
| FL-03 | Navigate to a question via the navigator (`POST /sessions/{id}/goto`) | TestClient |
| FL-04 | Flag state survives resume (session-state) | TestClient (round-trip) |
| FL-05 | Navigator + flag controls are keyboard-operable | TestClient (buttons/labels) + browser |

### Group CR — UI-09 confidence rating

| Case | Description | Method |
|------|-------------|--------|
| CR-01 | Confidence rating is optional (skippable; default preserved) | TestClient |
| CR-02 | Confidence recorded per answer (session-state) | TestClient (session-state) |
| CR-03 | Confidence surfaced in review (`Confidence: <level>`) | TestClient (review render) |
| CR-04 | Additive: quizzes without confidence keys still work (v1 preserved) | TestClient + library |

### Group TH — UI-10 theme / comfort settings

| Case | Description | Method |
|------|-------------|--------|
| TH-01 | Theme (light/dark) — `POST /prefs` sets cookie; `data-theme` attribute | TestClient |
| TH-02 | Text size (sm/md/lg) — `data-textsize` | TestClient |
| TH-03 | Motion (normal/reduce) — `data-motion` (prefers-reduced-motion) | TestClient |
| TH-04 | Prefs persist via cookie (round-trip) | TestClient |
| TH-05 | Invalid prefs degrade to defaults (graceful) | TestClient |
| TH-06 | Prefs additive (v1 defaults when absent) | TestClient |

### Group AD — additive schema / session-state defaults

| Case | Description | Method |
|------|-------------|--------|
| AD-01 | v1 quiz (no P2 keys) loads + runs unchanged (schema 1.x) | TestClient + library |
| AD-02 | Session-state without P2 fields (mode/flags/confidence) restores defaults gracefully | TestClient (restore) |
| AD-03 | Additive schema keys optional; absent = v1 defaults | library (schema validation) |
| AD-04 | No breaking changes to schema 1.x (additive only, backward compatible) | library (schema diff) |

---

## 3. Evidence-based verification approach

- **Routes / rendering / session-state (most cases):** FastAPI `TestClient` against an
  isolated temp quiz dir. Assert HTTP status, rendered-HTML structure, and session-state
  JSON (byte-identical canonical-state round-trip for persistence cases).
- **Keyboard / JS behavior (KB-01…KB-05, KB-07):** `TestClient` does not execute JS, so
  verify in two tiers — (a) TestClient for asset/markup presence (vendored `keyboard.js`,
  help panel, `data-key`/`data-focus-target` attributes); (b) browser automation
  (Playwright) or a manual keyboard-only pass for actual keypress behavior. The browser
  tier is a stated dependency (see §6).
- **Additive defaults (AD):** byte-identical canonical-state round-trip + deep-compare
  Reports (restored vs fresh full run), mirroring the v2 Phase-1 approach; validate a v1
  quiz against schema 1.x (no new required keys).
- **Theme/comfort (TH):** `POST /prefs` → assert `Set-Cookie` + `data-*` attributes on a
  subsequent `GET`; invalid values → defaults.

---

## 4. Acceptance criteria (P2 batch exit)

- **AC-1:** all 8 question-type components remain keyboard-operable; number-key/Enter/arrow
  shortcuts work; `?` help is discoverable.
- **AC-2:** practice mode default preserves v1 behavior; immediate and end-of-quiz feedback
  both render correctly.
- **AC-3:** flag + navigator state persists across resume; navigation works.
- **AC-4:** confidence rating is optional, recorded, and surfaced in review; absent = no
  behavior change.
- **AC-5:** theme/comfort prefs apply via cookie, persist, and degrade gracefully.
- **AC-6:** additive schema/session-state — v1 quizzes + v1 behavior unchanged when new keys
  are absent; no breaking changes to schema 1.x.
- **AC-7:** v1 regression suite stays green; P2 tests are added to the suite.

---

## 5. Fixtures

- **Reuse:** `qa/fixtures/` (all_correct_responses, timing_per_question/quiz,
  single_question, image_cases, malformed/*).
- **New P2 fixtures (add once the branch lands):**
  - `quiz_practice_mode.json` — exercises immediate + end-of-quiz feedback.
  - `quiz_confidence.json` — confidence rating enabled.
  - v1 quiz with no P2 keys (AD group) — reuse `edge_all_correct.json`.
- Exact fixture shape depends on the Engineer's additive schema keys; adapt assertions once
  the schema lands.

---

## 6. Open items / assumptions

1. **P2 branch not yet landed:** `feat/ui-p2` currently carries in-flux uncommitted changes;
   route names, session-state fields, and schema keys will settle when the Engineer commits.
   This plan is written to be adapted, not executed blind.
2. **Keyboard/JS tier:** full keyboard behavior needs browser automation (Playwright) or a
   documented manual keyboard-only pass — not available via `TestClient`. Recommend adding
   Playwright (or a manual pass) for the KB group.
3. **Additive schema keys:** exact P2 schema/session-state field names (practice mode, flags,
   confidence) are the Engineer's; AD-group assertions finalize against the landed schema.
4. **Practice-mode default:** assumed to preserve v1 (end-of-quiz feedback). If the Engineer
   chose a different default, PM-01 adapts.
5. **Prefs persistence mechanism:** assumed cookie-backed (per the in-flux `base.html` prefs
   form). If prefs move to session-state or localStorage, the TH cases adapt.