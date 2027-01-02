Quiz Engine v0.3.0

Ship-window release on top of the v0.2.0 `quiz serve` web tier: a richer
interaction, personalization, and comfort layer, plus authoring-side
polish. Additive throughout (1.x schema rules) — defaults preserve prior
behavior; no new runtime dependencies.

Interaction & personalization
- Keyboard shortcut layer: number keys select/toggle options, Enter
  submits/advances, arrows reorder ordering items; visible `?` shortcut
  help that complements (never replaces) native keyboard access
- Practice mode: opt-in `settings.feedback_mode = immediate` reveals the
  per-question grade and explanation after each answer, then advances
  (default `end` preserves the prior batch-at-a-time behavior)
- Flag-for-review + question navigator: flag any question and jump via
  navigator chips (answered / flagged / current) with icon+word labels —
  never color-only signaling
- Optional confidence rating: per-question low/med/high (opt-in
  `settings.confidence`), persisted in session state and surfaced in
  review; unrated rows keep the v1 export shape
- Theme & comfort: dark mode, text size, reduced motion — cookie-backed
  and server-rendered; system fonts + inline SVG only (no web fonts/CDN)

Authoring & study aids
- Quiz-picker metadata cards: at-a-glance quiz facts (question count,
  total points, categories, pass threshold) on the start screen
- Print-friendly study sheet: the review screen prints as a clean
  handout — question, your answer, correct answer, explanation — with
  chrome hidden and grayscale-safe verdict cues

Design & quality
- Living UI backlog grown to 32 prioritized candidates across three
  design batches, each scoped for additive 1.x fit (design/ui-backlog.md)
- QA web-tier verification: 22 of 23 checks pass; one minor accessibility
  finding (runner page-level heading) tracked for the next cycle
- Accessibility: WCAG 2.1 AA maintained — keyboard-only operable,
  aria-live question swaps, no color-only signaling

Full changelog: https://github.com/Mahhew/quiz-engine/compare/v0.2.0...v0.3.0
