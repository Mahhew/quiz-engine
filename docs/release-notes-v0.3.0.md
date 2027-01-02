<!-- DRAFT for the v0.3.0 cut — finalize at release time: if other PRs
     (e.g., design/docs batches) merge during the ship window, add a
     one-line bullet for them. Cut with:
     gh release create v0.3.0 --title "Quiz Engine v0.3.0" \
       --notes-file docs/release-notes-v0.3.0.md -->

Quiz Engine v0.3.0

P2 UI batch — richer interaction, personalization, and comfort on top of
the v0.2.0 `quiz serve` web tier. Additive throughout (1.x schema rules):
defaults preserve v1 behavior; no new runtime dependencies.

Features:
- Keyboard shortcut layer: number keys select/toggle options, Enter
  submits/advances, arrows reorder ordering items; visible `?` shortcut
  help — complements (never replaces) native keyboard access
- Practice mode: opt-in `settings.feedback_mode = immediate` shows the
  per-question grade + explanation after each answer, then advance
  (default `end` preserves v1 batch behavior)
- Flag-for-review + question navigator: flag any question and jump via
  navigator chips (answered / flagged / current) with icon+word labels —
  never color-only signaling
- Optional confidence rating: per-question low/med/high (opt-in
  `settings.confidence`), persisted in session state and surfaced in
  review; unrated rows keep the v1 export shape
- Theme & comfort settings: dark mode, text size, reduced motion —
  cookie-backed and server-rendered; system fonts + inline SVG only
- Accessibility: WCAG 2.1 AA maintained across the batch (keyboard-only
  operable, aria-live question swaps, no color-only signaling)