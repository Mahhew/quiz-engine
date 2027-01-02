# BUG-005 — Shortcut help: no Esc-to-dismiss and no aria-keyshortcuts hints (UI-06)

**Project:** Quiz Engine — v2 P2 UI batch (UI-06 keyboard shortcut layer)
**Severity:** trivial
**Status:** OPEN — filed against `qa/p2-verification` (base `feat/ui-p2` @ 3521de8) during P2 QA verification
**Component:** `src/quiz_engine/web/static/keyboard.js` / `templates/base.html` (shortcut help)
**Found by:** QA independent verification, 2027-01-02
**GitHub:** [#14 — UI-06: Shortcut help not Esc-dismissible; missing aria-keyshortcuts hints](https://github.com/Mahhew/quiz-engine/issues/14) (labels: `trivial`, `accessibility`, `bug`)

## Summary

`design/p2-ui-notes.md` (UI-06) specifies the shortcut-help overlay as *"Overlay
dismissible with Esc"* (Interaction) and discoverability via *"visible `?` button +
**aria-keyshortcuts** hints"* (Accessibility). The P2 build implements the help as a
native `<details>/<summary>` disclosure toggled by `?` (and by click) — a valid
"server-rendered partial" per the design note — but:

1. **Esc does not dismiss the help.** `keyboard.js` handles `?`, Enter, arrows, and
   number keys only; there is no Esc handler, and native `<details>` does not close on
   Esc. (Verified: `grep -c Esc` on the served `keyboard.js` → 0.)
2. **No `aria-keyshortcuts` attributes** anywhere in templates or JS, so assistive
   tech gets no machine-readable shortcut hints. (Verified: `grep -rn aria-keyshortcuts
   src/quiz_engine/web/` → 0 matches.)

The core layer is sound: help is visible and toggleable, shortcuts are additive
(number keys / Enter / arrows all also reachable natively), and text fields are not
hijacked. These two items are polish gaps against the design note, with working
workarounds (`?` toggles; click/summary activates).

## Repro steps

1. Open any page; press `?` to open the shortcut help.
2. Press `Esc` → help stays open (expected per design note: dismissible with Esc).
3. Inspect the help markup / runner controls for `aria-keyshortcuts` → absent.

```bash
curl -s http://127.0.0.1:8010/static/keyboard.js | grep -c "Esc"        # → 0
grep -rn "aria-keyshortcuts" src/quiz_engine/web/                       # → no matches
```

## Expected

- Esc closes the open shortcut help (and, generally, Esc is a safe dismiss for any
  transient runner UI).
- Shortcut-bearing controls carry `aria-keyshortcuts` hints (e.g. the answer form or
  `?` trigger), per WCAG 2.1 AA assistive-technology expectations and p2-ui-notes.

## Actual

- Help toggles only via `?` key or clicking the `<summary>`; Esc has no effect.
- No `aria-keyshortcuts` attributes in any template or JS file.

## Suggested fix

- In `keyboard.js`, add: on `Escape`, if `.shortcut-help` is open, set `help.open = false`
  (and return focus to the `?` summary). ~4 lines.
- Add `aria-keyshortcuts` to the help summary/trigger and, optionally, to the submit
  button (`aria-keyshortcuts="Enter"`) and option radios (`aria-keyshortcuts="1"`…—
  at minimum the `?` trigger: `aria-keyshortcuts="?"`).

## Impact

- Cosmetic/polish: negligible user impact (workarounds exist and the help is fully
  usable); aligns the layer with the design note's a11y pattern. Trivial severity.