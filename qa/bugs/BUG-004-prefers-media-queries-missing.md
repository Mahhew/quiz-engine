# BUG-004 — Theme & comfort ignores OS-level prefers-color-scheme / prefers-reduced-motion (UI-10)

**Project:** Quiz Engine — v2 P2 UI batch (UI-10 theme & comfort)
**Severity:** minor
**Status:** OPEN — filed against `qa/p2-verification` (base `feat/ui-p2` @ 3521de8) during P2 QA verification
**Component:** `src/quiz_engine/web/static/styles.css` / `templates/base.html`
**Found by:** QA independent verification, 2027-01-02
**GitHub:** [#13 — UI-10: Theme & comfort ignore OS prefers-color-scheme / prefers-reduced-motion defaults](https://github.com/Mahhew/quiz-engine/issues/13) (labels: `minor`, `accessibility`, `bug`)

## Summary

`design/p2-ui-notes.md` (UI-10 · Interaction + Accessibility) requires: *"Dark-mode
toggle (**auto-detect `prefers-color-scheme` as default**, manual override persisted via
cookie)"* and *"**Respect `prefers-color-scheme` and `prefers-reduced-motion` by default**
(progressive enhancement)"*. The P2 build ships manual controls (theme / text size /
motion selects, cookie-backed) that work correctly, but the CSS contains **no
`@media (prefers-color-scheme)` or `@media (prefers-reduced-motion)` rules at all**, and
the server-side default is unconditionally `light | md | normal`. A user whose OS is set
to dark mode (or reduced motion) gets light/normal rendering until they manually find
and set the prefs controls — the opposite of progressive enhancement.

## Repro steps

1. Set the OS/browser to prefer dark color scheme (and/or reduce motion).
2. Load any Quiz Engine page with no `quiz_prefs` cookie (fresh profile).
3. Observe rendering; inspect the served stylesheet.

```bash
curl -s http://127.0.0.1:8010/static/styles.css | grep -c "prefers-"
# → 0 (verified 2027-01-02: no prefers-* media queries in served CSS)
curl -s http://127.0.0.1:8010/ | grep -o 'data-theme="[^"]*"'
# → data-theme="light" regardless of OS preference
```

## Expected

- With no cookie: `prefers-color-scheme: dark` → dark variant;
  `prefers-reduced-motion: reduce` → reduced motion (per p2-ui-notes UI-10).
- Manual cookie choice still overrides the OS default (already implemented).

## Actual

- `styles.css` has `html[data-theme="dark"]` / `html[data-textsize="…"]` /
  `html[data-motion="reduce"]` attribute variants only — all driven by the cookie.
- `_parse_prefs()` (app.py) defaults missing/invalid cookies to `light|md|normal` with
  no OS-preference input (the server cannot see OS prefs; this must be done client-side
  in CSS or via a tiny no-JS fallback).
- 0 matches for `prefers-` in the served stylesheet.

## Suggested fix

- Add CSS progressive-enhancement defaults, e.g.:
  `@media (prefers-color-scheme: dark) { html:not([data-theme-forced]) { …dark tokens… } }`
  and `@media (prefers-reduced-motion: reduce) { …motion reductions… }`,
  where the cookie-driven `data-*` attributes take precedence when present
  (attribute selectors already win specificity-wise if ordered after, or gate the
  media block on `html[data-theme="light"][data-theme-source="default"]`).
- Simplest robust variant: keep server defaults but emit `data-theme-source="default"`
  when no cookie is present, and let `@media (prefers-*)` rules override only in that
  case. No schema change; controls stay as built.

## Impact

- Comfort/inclusive-design gap for users relying on OS-level settings; manual controls
  fully work. Minor severity: limited user impact, additive CSS fix, no behavior
  regression for cookie-holding users.