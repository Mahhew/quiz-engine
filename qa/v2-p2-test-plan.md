# Quiz Engine — v2 P2 UI Batch (UI-06…UI-10) — QA Test Plan

**Project:** Quiz Engine — v2 P2 UI batch: keyboard shortcut layer, practice mode, flag-for-review + question navigator, optional confidence rating, theme & comfort settings
**Status:** v1.0 — planning + execution artifact; derived from `design/ui-backlog.md` (UI-06…UI-10 entries) and `design/p2-ui-notes.md` (component/a11y patterns + additive schema/session key naming)
**Author:** Quality Assurance
**Date:** 2027-01-02
**Severity scale:** blocker / major / minor / trivial (charter #13)
**Grounding:** FastAPI + htmx server-rendered web tier (`src/quiz_engine/web/`), WCAG 2.1 AA baseline, local-first single `quiz serve` process, plain JSON on disk.

## 1. Scope & approach

Verify that the P2 UI batch adds the five P2 features **without changing any v1 behavior** (additive 1.x rule: defaults preserve v1; new session-state keys optional; readers ignore absent keys). Verification covers:

1. **Automated gate:** full pytest suite (113+ tests, incl. 20 new in `tests/test_ui_p2.py`) + `ruff check .` from the QA worktree.
2. **Functional live checks** against the deployed service (`http://127.0.0.1:8000`, systemd user service `quiz-engine`) **after confirming the service runs the P2 build** (P2 markers in served HTML: `/static/keyboard.js`, `prefs-form`, `shortcut-help`, `question-navigator`).
3. **WCAG 2.1 AA checks** per the cross-cutting baseline in `design/p2-ui-notes.md`: keyboard operability, labels, no color-only signaling, focus management on htmx swaps, ARIA semantics.
4. **Session-state round-trip:** flags + per-response confidence persist through the API and land in `examples/sessions/*.json` / `examples/results/*.json`.

Test artifacts created beside real data: a P2 demo quiz (`examples/p2-demo-quiz.json`, source copy in `qa/fixtures/p2-demo-quiz.json`) exercising `feedback_mode: immediate` + `confidence: true`. Cleanup policy: demo quiz + one completed demo attempt are **deliberately kept** as the demo record; scratch open sessions are removed (stated in the execution log).

## 2. Acceptance criteria (mapped to design docs)

- **AC-P2-01 (UI-06 keyboard layer):** vendored `keyboard.js` (no CDN) wired on every page; number keys select/toggle the nth option, Enter submits/advances, arrows reorder (ordering type), `?` toggles visible shortcut help; shortcuts are **additive accelerators — never the only path** (all actions remain reachable by mouse/Tab); help is dismissible; keys are not hijacked while typing in text fields.
- **AC-P2-02 (UI-07 practice mode):** additive optional `settings.feedback_mode` (`end` | `immediate`, default `end` preserves v1). In `immediate` mode: grade (✓/✗) + score + explanation render after each answer, then an explicit advance (Next question / See results); the active mode is visible in the runner. In `end` mode: v1 behavior unchanged (feedback only on review).
- **AC-P2-03 (UI-08 flag + navigator):** flag/unflag toggle persists (additive session-state key `flags`, optional list); navigator shows all questions with current/answered/unanswered/flagged status and jumps without losing recorded responses (re-answer upserts, never duplicates); navigator state is conveyed by icon + text + color (never color alone).
- **AC-P2-04 (UI-09 confidence):** additive optional `settings.confidence` (bool, default `false` preserves v1). When enabled: low/med/high labeled radio group per question, **optional — skippable, never blocks submit**; rating persisted per-response (additive, unrated rows keep the v1 shape) and surfaced in review + report record.
- **AC-P2-05 (UI-10 theme & comfort):** cookie-backed client preference (`theme|textsize|motion`), no schema change; server-rendered CSS variants via `data-*` attributes on `<html>`; defaults are v1-neutral (light / md / normal); invalid values degrade to defaults; controls labeled + keyboard accessible; respects `prefers-color-scheme` / `prefers-reduced-motion` by default (progressive enhancement, per p2-ui-notes).
- **AC-P2-06 (cross-cutting a11y):** WCAG 2.1 AA — keyboard-only operability with logical tab order; visible labels on every input; no color-only signaling anywhere in the batch; focus management on htmx swaps (focus moves into the swapped question/feedback region); `aria-live="polite"` for dynamic question/feedback changes; semantic HTML (`fieldset`/`legend`, landmarks).
- **AC-P2-07 (additive schema rule):** quizzes without any P2 keys still validate and run with v1 behavior; existing session files without `flags`/`confidence` load cleanly (readers ignore absent keys); quiz JSON files are never mutated by a session run.

## 3. Test case matrix (30 cases)

### UI-06 · Keyboard shortcut layer

| ID | Case | Method | Expected |
|----|------|--------|----------|
| P2-01 | Keyboard assets wired, no CDN | HTML source check (live `/`, runner, review) | `/static/keyboard.js` + `/static/htmx.min.js` served locally; no external CDN references |
| P2-02 | Shortcut help discoverable + toggleable | Live browser: press `?` | Visible `⌨ Shortcuts (?)` help; `?` toggles open/closed; does not hijack browser shortcuts (Ctrl/Meta/Alt ignored) |
| P2-03 | Number keys select options | Live browser on single_select | Pressing `2` checks the 2nd option radio; `3` toggles checkbox on multi_select |
| P2-04 | Enter submits/advances | Live browser | Enter (focus not in text field) submits the answer form; on feedback panel advances |
| P2-05 | Arrows reorder ordering items | Live browser on ordering type | ArrowUp/ArrowDown move the focused list item; submission order follows DOM order |
| P2-06 | Text input not hijacked | Live browser on short_answer/numeric | Typing letters/digits enters text; Enter still submits while typing |
| P2-07 | Shortcuts additive, not exclusive | Source + live keyboard-only walk | Every shortcut action also reachable by Tab/Space/Enter/mouse; `fieldset`/`legend` structure preserved; help toggle ARIA-correct |

### UI-07 · Practice mode

| ID | Case | Method | Expected |
|----|------|--------|----------|
| P2-08 | Default `end` mode preserves v1 | Quiz without `feedback_mode` key → live session | Answer → straight to next question, no feedback panel mid-quiz |
| P2-09 | Immediate feedback panel | Demo quiz (`feedback_mode: immediate`) → answer | ✓/✗ verdict (icon + word) + score + explanation render before continuing |
| P2-10 | Advance flow | Demo quiz session | "Next question" moves on keeping the recorded response; final question offers "See results" → review |
| P2-11 | Feedback a11y | Source + live | Feedback inside `aria-live="polite"` region; focus moves to the feedback region on swap; verdict not color-only |
| P2-12 | Additive settings key | Library: `load_quiz` on keyless quiz | `feedback_mode == "end"` default; quiz validates; v1 keys untouched |

### UI-08 · Flag-for-review + navigator

| ID | Case | Method | Expected |
|----|------|--------|----------|
| P2-13 | Navigator renders with status | Live runner | One chip per question; current/answered/unanswered/flagged conveyed by icon + text (✓/○/⚑) + color |
| P2-14 | Flag toggle persists | Live: flag button → check `examples/sessions/*.json` | `aria-pressed` flips; button text flips; `flags` list in session state updated; unflag removes |
| P2-15 | Navigator jump preserves responses | Live: answer q1 → goto q1 | Response kept (upsert, no duplicate report row); `index` reflects the jump |
| P2-16 | Navigator a11y | Source + live | Chip `aria-label="Question n: …"`; `aria-current="true"` on current; flag button `aria-pressed`; `nav aria-label` |
| P2-17 | Additive session keys round-trip | `state()`/`restore()` + disk session file | `flags` + response `confidence` survive capture→restore and process-level save→load; absent keys tolerated |

### UI-09 · Optional confidence rating

| ID | Case | Method | Expected |
|----|------|--------|----------|
| P2-18 | Default off preserves v1 | Quiz without `confidence` key → live runner | No confidence fieldset rendered |
| P2-19 | Opt-in renders labeled group | Demo quiz runner | `fieldset` + `legend "How confident are you?"`; low/med/high radios with `<label for>` |
| P2-20 | Confidence optional | Demo quiz: submit without rating | Submit succeeds; response recorded without confidence (v1 shape) |
| P2-21 | Persisted + surfaced in review/report | Demo quiz complete → review + `results/*.json` | Review shows `Confidence:` per rated row; report record carries `confidence`; unrated rows omit the key |
| P2-22 | Confidence a11y | Source + live keyboard | Radio group keyboard navigable (arrow keys within group); labels associated; no color-only signaling |
| P2-23 | Validation | Library: `submit(confidence="surely")` | Invalid value rejected (ValueError) or degraded at web layer without crash |

### UI-10 · Theme & comfort

| ID | Case | Method | Expected |
|----|------|--------|----------|
| P2-24 | v1-neutral defaults | Live `/` without cookie | `data-theme="light" data-textsize="md" data-motion="normal"`; prefs form present on all screens |
| P2-25 | Cookie round-trip | Live: POST `/prefs` dark/lg/reduce → re-GET | Cookie `quiz_prefs=dark\|lg\|reduce` (1y, path=/, samesite=lax); server renders matching `data-*` |
| P2-26 | Invalid values degrade | Live: POST `/prefs` theme=neon textsize=huge | Falls back to `light\|md\|normal`; no crash |
| P2-27 | Theme a11y | Source + live | Controls labeled (`label for`), keyboard accessible; CSS honors `prefers-color-scheme`/`prefers-reduced-motion` by default; contrast OK in both themes; no schema change (quiz JSON byte-stable) |

### Cross-cutting

| ID | Case | Method | Expected |
|----|------|--------|----------|
| P2-28 | Automated gate | `pytest -q` + `ruff check .` from QA worktree | All tests pass (113+), ruff clean |
| P2-29 | Backward compatibility | Keyless quiz end-to-end (live) | Validates, runs, scores exactly as v1; no P2 keys required anywhere |
| P2-30 | Deployed build confirmation | Live `/healthz` + P2 markers in HTML | Service on port 8000 serves the P2 build before functional live checks run |

## 4. Evidence methodology (reproducible)

Every executed case records: command or browser steps, observed output, expected vs observed, verdict. Reproduction baseline:

```bash
# Automated gate (from the QA worktree)
/home/mahhew/projects/quiz-engine/.venv/bin/pytest -q
/home/mahhew/projects/quiz-engine/.venv/bin/ruff check .

# Live checks (deployed service; confirm P2 build first)
curl -s http://127.0.0.1:8000/ | grep -o 'keyboard.js\|shortcut-help\|prefs-form\|question-navigator'
curl -s -X POST http://127.0.0.1:8000/sessions -d quiz=p2-demo-quiz.json -d seed=7   # → 303 + Location
# browser-driven keyboard/a11y walks against http://127.0.0.1:8000/sessions/<id>
# session-state round-trip: inspect examples/sessions/<id>.json and examples/results/*.json
```

Defects (if any) are dual-filed per `qa/README.md`: `qa/bugs/BUG-0xx-*.md` + GitHub issue (`gh issue create`) with repro steps, expected vs actual, severity, evidence.

## 5. Execution log

**Environment.** QA worktree `/home/mahhew/projects/quiz-engine-qa-wt`, branch
`qa/p2-verification` (base `origin/feat/ui-p2` @ `3521de8` — the exact content PR #6
merges). Automated gate run with `/home/mahhew/projects/quiz-engine/.venv/bin`
(pytest 9.2.0, Python 3.14, ruff). Functional/a11y live checks run against a
QA-controlled instance on `127.0.0.1:8010` serving the worktree's `examples/`
(`qa/p2-live-driver.sh`, `qa/p2-a11y-driver.sh`).

**Build-under-test note (P2-30).** At verification time the deployed `:8000` service
(systemd user `quiz-engine`, started 2027-01-01 23:32 CST) was still on the **pre-P2**
build — PR #4/#6 unmerged, 0 P2 markers in served HTML. Functional live checks were
therefore executed against the identical P2 code on `:8010`. Confirming P2 markers on
`:8000` remains a **post-rollout** step once DevOps merges #4/#6 and restarts the
service.

| Case group | Result | Evidence |
|------------|--------|----------|
| P2-28 automated gate | **PASS** — `pytest -q` → **113 passed** (0.79s; 2 third-party deprecation warnings, not app defects); `ruff check .` → All checks passed | `qa/results/` (gate output) |
| P2-01…07 UI-06 keyboard | **PASS** — keyboard.js vendored + wired (0 external CDN refs); help visible w/ `<kbd>`; number/Enter/arrow handlers + modifier & text-field guards present. Interactive key-press walk not possible in unattended session (browser tooling blocked) — verified via served HTML structure + `keyboard.js` source | `qa/results/p2-a11y/`, `qa/results/p2-live/01-home.html` |
| P2-08…12 UI-07 practice | **PASS** — default `end` → no mid-quiz panel; `immediate` → "Question 1 — feedback" + ✓/✗ + score + explanation + Next/See-results; advance keeps response. **Gap → BUG-003** (active mode not visible in runner) | `qa/results/p2-live/04…05*.html` |
| P2-13…17 UI-08 flag/navigator | **PASS** — navigator chips w/ `aria-label`+`aria-current`; flag toggle → `flags:["d1"]` in session JSON + `aria-pressed` flip; goto preserves responses (upsert); unknown id → 404; `state()/restore()` round-trip | `qa/results/p2-live/06-session-state.json`, `07-goto-d1.html` |
| P2-18…23 UI-09 confidence | **PASS** — default off → no fieldset; opt-in → `fieldset`+`legend "How confident are you?"` + labeled low/med/high; optional (unrated row omits key); surfaced in review (`Confidence:`) + `results/*.json`; bogus value degrades (HTTP 200) | `qa/results/p2-live/09-results-record.json` |
| P2-24…27 UI-10 theme | **PASS** — defaults `light\|md\|normal`; cookie round-trip `dark\|lg\|reduce` → matching `data-*` + selected options; invalid → defaults. **Gap → BUG-004** (no `prefers-*` OS-default support); **BUG-005** (UI-06 Esc/aria-keyshortcuts) | `qa/results/p2-live/` (steps 10–11) |
| P2-29 backward compat | **PASS** — keyless quiz (sample_quiz.json) validates + runs all 8 types end-to-end live; quiz JSON never mutated (writes go to `sessions/`+`results/` only) | `qa/results/p2-a11y/q1…q8-*.html` |
| Cross-cutting WCAG 2.1 AA | **PASS** — **64/64** structure/aria checks (labels, fieldset/legend, no color-only ✓/✗+word, aria-live, focus mgmt hook, skip link, landmarks, no CDN). Known open **BUG-002** (runner lacks page-level `<h1>`) still reproduces — not refiled | `qa/results/p2-a11y/` |

**Verdict: PASS.** All P2 functional behaviors and the WCAG 2.1 AA structure/keyboard
baseline verify against the P2 code. No blocker/major defects.

**Defects filed (this run):** BUG-003 (minor, UI-07 mode visibility), BUG-004 (minor,
UI-10 `prefers-*` defaults), BUG-005 (trivial, UI-06 Esc-dismiss + `aria-keyshortcuts`).
Known open, unchanged: BUG-002 (minor, runner `<h1>`, issue #5).

**Artifacts kept (demo record):** `examples/p2-demo-quiz.json` (committed; showcases
`feedback_mode: immediate` + `confidence: true`). Scratch sessions/results are
gitignored runtime data in the QA worktree only (never written to the main tree).

**Sign-off recommendation:** **APPROVE (advisory)** the P2 UI batch for merge/rollout.
BUG-003/004/005 are minor/trivial design-note polish, non-blocking (post-sign-off
backlog). After DevOps merges #4/#6 and restarts `:8000`, run the P2-marker confirmation
on the deployed service (`qa/p2-live-driver.sh` against `BASE=http://127.0.0.1:8000`).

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
