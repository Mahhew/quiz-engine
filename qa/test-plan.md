# Quiz Engine — QA Test Plan

**Project:** Quiz Engine — comprehensive testing software in Python
**Status:** Draft v0.1 — derived from user requirements; final criteria to be refined against the Architect's blueprint (quiz-engine/design/) when it lands
**Author:** Quality Assurance
**Date:** 2026-12-31
**Severity scale:** blocker / major / minor / trivial (team charter #13)

## 1. Scope & approach

Functional verification of Quiz Engine against user requirements:

- Import quizzes from JSON + image files.
- Full testing-software features: question types, score breakdowns, session features.
- Version control via GitHub (process requirement — QA verifies repo hygiene only where it affects deliverables; infra is DevOps/Architect scope).

Approach: derive acceptance criteria (§2), execute the test matrix (§3) with recorded evidence (§4), accumulate a regression baseline in `qa/` (§5). Sign-off is advisory to the PM but required before any "done" report.

## 2. Acceptance criteria (draft)

Where requirements are ambiguous, the Architect's blueprint is the source of truth; open questions are listed in §6.

### AC-1 Question types
- Engine supports the question types the blueprint defines (candidates: single-choice, multi-select, true/false, fill-in-the-blank, image-based). For **each** type:
  - Correct answer → marked correct.
  - Incorrect answer → marked incorrect.
  - Partial credit (where the type supports it, e.g. multi-select, fill-in-the-blank) → awarded per the blueprint rubric.
  - Empty/unanswered input → defined behavior (expected: 0 points, documented).
- Each type accepts its declared fields and rejects invalid ones per the import schema.

### AC-2 JSON import validation
- Valid quiz JSON (per blueprint schema) imports; question count and content round-trip intact.
- Malformed JSON (syntax error) → clear error message, no partial import.
- Missing required field → error identifies the field and quiz element.
- Wrong type (e.g. weight as string) → rejected with a useful message.
- Unknown question type value → rejected with a message naming valid types (or blueprint-defined fallback).
- Empty questions array / empty file → defined behavior (reject or documented default).
- Import is deterministic: same input file → identical quiz state.

### AC-3 Image handling
- Images referenced by relative path resolve relative to the quiz file (or the documented base path).
- Supported formats (blueprint-defined, candidates: PNG/JPEG) load; unsupported format → defined behavior (warn+placeholder or reject, documented).
- Missing image file → no crash; defined behavior (import error with clear message, or placeholder per blueprint).
- Corrupt image (valid extension, invalid bytes) → no crash; defined behavior.
- Path traversal (`../` escaping quiz root) → defined, safe behavior.

### AC-4 Scoring
- Per-question weights honored: total = Σ(weight × correctness-ratio).
- Mixed-weight quizzes verified against hand-computed fixtures.
- Breakdowns available and exact: per-question, per-category, per-section (if sections exist), and totals — each breakdown equals the sum of its parts.
- Edge cases:
  - Zero-weight question → per blueprint (expected: counted as attempted, contributes 0 to score).
  - All-correct → 100% / full marks; totals match.
  - All-incorrect → 0%; deductions match.
  - Single-question quiz; uniform-weight quiz.
  - Negative / non-numeric weight → rejected at import or defined behavior.
- Rounding/precision rule defined (e.g. 2 decimals) and applied identically in display and export.

### AC-5 Session features
- Timing: per-question or per-quiz timer per blueprint; timeout triggers defined action (auto-submit expected) and marks correctly.
- Randomization: scope defined (question order, option order); randomized output still valid per schema; reproducible when seeded (seed hook required for testing).
- Results export: JSON and CSV exports accurate — exported values match displayed scores **exactly** (same rounding); all questions/categories present; totals match.
- Export round-trip: if re-import of results is supported, reproduces identical state.

## 3. Test case matrix

Prefixes: QT question types · JI JSON import · IMG images · SCR scoring · SES session. Priority drives failure severity. Full detail (fixtures, commands, observed results) recorded per §4 at execution time; this matrix is the planning baseline.

| ID | Case | Expected | Priority |
|----|------|----------|----------|
| QT-01 | Single-choice: correct option selected | Marked correct, full weight | high |
| QT-02 | Single-choice: wrong option selected | Marked incorrect, 0 for question | high |
| QT-03 | Multi-select: partially correct (subset selected) | Partial credit per rubric | high |
| QT-04 | Multi-select: all correct / none selected | Full / zero credit | high |
| QT-05 | True/false: both outcomes | Correct / incorrect marking | high |
| QT-06 | Fill-in-the-blank: exact match | Marked correct | high |
| QT-07 | Fill-in-the-blank: case/whitespace variants | Per blueprint tolerance rules | medium |
| QT-08 | Unanswered question (any type) | Defined behavior, no crash, 0 pts | high |
| QT-09 | Image-based question renders and grades | Renders; grades per type rules | medium (if in blueprint) |
| JI-01 | Valid minimal quiz JSON | Imports; content round-trips | high |
| JI-02 | Valid full quiz (all types, weights, categories) | Imports intact | high |
| JI-03 | Malformed JSON (syntax error) | Clear error, no partial import | high |
| JI-04 | Missing required field | Error names field/element | high |
| JI-05 | Wrong type (weight as string) | Rejected with useful message | high |
| JI-06 | Unknown question type value | Rejected, valid types named | high |
| JI-07 | Empty questions array / empty file | Defined behavior | medium |
| JI-08 | Duplicate question IDs / option text | Rejected or deduped per schema | medium |
| JI-09 | Large quiz (100 questions) | Imports correctly, sane runtime | low |
| IMG-01 | Relative-path image reference | Resolves relative to quiz file | high |
| IMG-02 | Supported format (PNG) | Loads/displays | high |
| IMG-03 | Unsupported format | Defined behavior, documented | medium |
| IMG-04 | Missing image file | No crash; defined behavior | high |
| IMG-05 | Corrupt image bytes | No crash; defined behavior | high |
| SCR-01 | Equal weights, all correct | 100% / full marks | high |
| SCR-02 | All incorrect | 0%; deductions match | high |
| SCR-03 | Mixed weights, hand-computed fixture | Score matches computation exactly | high |
| SCR-04 | Zero-weight question | Per blueprint; no score impact | medium |
| SCR-05 | Per-question breakdown | Exact per question | high |
| SCR-06 | Per-category breakdown | Exact; sums to total | high |
| SCR-07 | Per-section breakdown (if sections exist) | Exact; sums to total | medium |
| SCR-08 | Totals vs breakdown sums; rounding consistency | Equal everywhere (display=export) | high |
| SCR-09 | Single-question quiz | Correct total, no div-by-zero | medium |
| SES-01 | Timer countdown (per blueprint scope) | Fires at limit | medium |
| SES-02 | Timeout action | Auto-submit (or per blueprint), marked correctly | high |
| SES-03 | Question-order randomization, seeded | Valid output; reproducible with same seed | medium |
| SES-04 | Option-order randomization (if applicable) | Valid output; answers still grade correctly | medium |
| SES-05 | JSON export | Matches displayed scores exactly | high |
| SES-06 | CSV export | Matches displayed scores exactly; totals match | high |
| SES-07 | Export completeness | All questions/categories/sections present | high |

## 4. Evidence & reproducibility conventions

Every executed case is recorded in `qa/results/` with:

1. **Fixture**: exact input file(s), stored under `qa/fixtures/`.
2. **Steps**: copy-pasteable command(s) or UI steps.
3. **Expected vs observed** result.
4. **Verdict**: pass/fail (+ severity if fail).

Bug reports live in `qa/bugs/` and contain: ID, title, severity, test-case ref, environment, repro steps, expected, actual, evidence (output/files/screenshots). Verification must be reproducible by someone else from these docs alone.

## 5. Regression baseline

`qa/` accumulates: `test-plan.md` (this file), `fixtures/`, `results/`, `bugs/`. After each verified delivery, the executed suite becomes the regression baseline and is re-run on every subsequent change.

## 6. Ambiguities flagged (to PM / Architect)

1. **Question-type list undefined** — blueprint must enumerate supported types and the partial-credit rubric (blocks QT-03…QT-09 finalization).
2. **Interface** — CLI, interactive UI, or library API? Determines how every test is invoked; plan assumes a scriptable interface.
3. **Timing semantics** — per-question vs per-quiz; timeout behavior (auto-submit vs pause).
4. **Randomization** — seeded vs unseeded; scope (questions vs options). Reproducibility requires a seed hook.
5. **Image policy** — required vs optional per question; missing/corrupt behavior (reject vs warn+placeholder); supported format list.
6. **Scoring details** — weight scope (per-question vs per-category vs both); rounding rule; whether zero-weight questions count as attempts.
7. **Sections** — do quizzes have a section level above category? (Affects SCR-07.)
8. **Export schema** — JSON/CSV field names/structure must be defined to verify "export matches displayed".
9. **GitHub requirement vs charter** — user requirements say GitHub; charter #7 requires a proposal + PM approval for remote repos. Flagging for completeness (DevOps/Architect scope, not QA-blocking).

## 7. Sign-off criteria

QA recommends sign-off when: all matrix cases pass, or all failures are minor/trivial with documented workarounds, and no unresolved blocker/major defects exist. PM makes the final "done" call (charter #14).