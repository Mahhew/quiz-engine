# BUG-003 — Practice/exam feedback mode is not visible anywhere in the runner (UI-07)

**Project:** Quiz Engine — v2 P2 UI batch (UI-07 practice mode)
**Severity:** minor
**Status:** OPEN — filed against `qa/p2-verification` (base `feat/ui-p2` @ 3521de8) during P2 QA verification
**Component:** `src/quiz_engine/web/templates/partials/runner_header.html` / `partials/question_region.html` (runner screen)
**Found by:** QA independent verification, 2027-01-02
**GitHub:** [#12 — UI-07: Practice/exam feedback mode not visible in the runner](https://github.com/Mahhew/quiz-engine/issues/12) (labels: `minor`, `accessibility`, `bug`)

## Summary

`design/p2-ui-notes.md` (UI-07 · Interaction) requires: *"Two modes, chosen at session
start (or per-quiz default from settings); **make the active mode visible in the runner
header**."* The P2 build implements both modes correctly (`settings.feedback_mode`:
`end` | `immediate`, default `end`), but the runner renders **no indicator of which
mode is active**. A test-taker in practice mode (`immediate`) cannot tell — from the UI —
that per-question feedback is on, nor can an exam-mode taker confirm the session is
assessment-clean. The mode is only inferable indirectly (feedback panel appears or not
after the first answer).

## Repro steps

1. Serve a quiz with `"settings": {"feedback_mode": "immediate"}` (e.g. `examples/p2-demo-quiz.json`).
2. `POST /sessions` → open the runner (`GET /sessions/{id}`).
3. Inspect the runner HTML for any mode/practice/exam indicator.

```bash
curl -s http://127.0.0.1:8010/sessions/<id> | grep -io 'practice\|exam\|feedback mode\|immediate'
# → no matches (verified 2027-01-02: 0 hits in runner HTML)
```

## Expected

- The runner header (or question region) states the active feedback mode, e.g.
  "Practice mode — instant feedback" vs "Exam mode — feedback at the end", per
  p2-ui-notes UI-07. Text (not color/icon alone) so it is accessible.

## Actual

- `partials/runner_header.html` renders only: quiz title (`<p class="runner-title">`),
  "Question n of N" + optional timing, and the progress bar. No mode indicator anywhere
  in the runner or swapped fragments. Grep of the served runner HTML for
  practice/exam/immediate/feedback-mode terms returns 0 matches.

## Suggested fix

- Add a mode badge to `partials/runner_header.html` driven by the already-available
  `quiz.feedback_mode` (present in every runner context): e.g.
  `<p class="mode-note">{{ 'Practice mode — feedback after each answer' if quiz.feedback_mode == 'immediate' else 'Exam mode — feedback at the end' }}</p>`.
- No schema change (reads existing `settings.feedback_mode`); keep it text-based for
  WCAG (no color-only signaling).

## Impact

- Functional behavior is correct in both modes; this is an orientation/information gap
  (the UX problem UI-07 solves is "learners know what to expect"). Minor severity:
  limited user impact, no data loss, straightforward fix.