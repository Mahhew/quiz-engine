# BUG-002 — Runner screen has no page-level `<h1>` heading (WCAG 2.1 AA)

**Project:** Quiz Engine — web frontend (impl-brief Step 4: accessibility exit criteria)
**Severity:** minor
**Status:** OPEN — filed against the `feat/ui-p2` working tree during QA Lane-1 (Day-2) verification
**Component:** `src/quiz_engine/web/templates/partials/runner_header.html` (runner screen)
**Found by:** QA independent verification, 2027-01-02
**GitHub:** [#5 — Runner screen has no page-level `<h1>` heading (WCAG 2.1 AA)](https://github.com/Mahhew/quiz-engine/issues/5) (label: `minor`)

## Summary

`design/impl-brief-web-frontend.md` Step 4 requires "one `<h1>` per screen." The home,
review, and history screens each render exactly one `<h1>`, but the **runner** screen —
the primary interaction screen — renders **zero** `<h1>` elements. The quiz title is
emitted as `<p class="runner-title">` and the question prompt as `<fieldset><legend>`,
so the runner lacks a page-level heading for screen-reader and keyboard heading
navigation.

## Repro steps

1. Start a quiz session and open the runner screen (`GET /sessions/{id}`).
2. Inspect the rendered HTML (or navigate headings with a screen reader).
3. Count `<h1>` elements on the runner screen.

```
GET /sessions/{id}        # runner screen
# count "<h1>" occurrences in the response HTML  ->  0
```

## Expected

- The runner screen has exactly **one `<h1>`** (brief Step 4: "one `<h1>` per screen"),
  e.g. the quiz title promoted to a heading — consistent with home/review/history.

## Actual

- The runner screen has **zero `<h1>`** elements. The quiz title is
  `<p class="runner-title">…</p>` inside `<header id="runner-header">`, and the question
  prompt is a `<legend>` inside `<fieldset>`. There is no page-level `<h1>` (and no
  `<h1>`–`<h6>` heading for the question itself).

## Root cause

`runner_header.html` uses `<p class="runner-title">` for the quiz title instead of a
heading element. The `<fieldset><legend>` question grouping is correct, but the screen
has no primary heading.

## Suggested fix

Promote the runner quiz title to an `<h1>` (e.g. `<h1 class="runner-title">`), keeping
`<fieldset><legend>` for the question prompt. One-line template change in
`runner_header.html`; no scoring/timing/session logic touched (parity rule preserved).

## Impact

- Violates the brief's explicit WCAG 2.1 AA exit criterion "one `<h1>` per screen" on
  the most-used screen.
- Limited accessibility impact: the runner remains fully operable (landmarks, skip-link,
  fieldset/legend, labeled inputs, `aria-live` all present), but screen-reader users lose
  primary-heading navigation on the runner.
- Not a functional blocker; fix is a trivial template change.

## Evidence

- QA Lane-1 driver (23 checks): WEB-04 WCAG structural checks — 9/10 pass; the single
  failing sub-check is `one-h1` (runner has 0 `<h1>`). Evidence:
  `qa/results/web-tier/verification.{json,md}`.
- Probe output: runner (timing quiz) `h1 count: 0`; runner_header snippet
  `<header id="runner-header" …><p class="runner-title">…</p>`.
- Brief: `design/impl-brief-web-frontend.md` Step 4 — "Semantic landmarks
  (`header`/`nav`/`main`), skip-to-content link, **one `<h1>` per screen**."
- Environment: Python 3.14.9, `.venv`, `feat/ui-p2` working tree.