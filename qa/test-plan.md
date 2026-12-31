# Quiz Engine — QA Test Plan

**Project:** Quiz Engine — comprehensive testing software in Python
**Status:** v1.0 — refined against `design/blueprint.md` v1.0 + contract files `design/schema/quiz.schema.json` (draft 2020-12) and `design/schema/quiz.example.json`
**Author:** Quality Assurance
**Date:** 2026-12-31
**Severity scale:** blocker / major / minor / trivial (charter #13)
**Execution status:** HOLD — awaiting PM confirmation of the pushed implementation commit (charter #11)

## 1. Scope & approach

Functional verification of Quiz Engine per the approved blueprint: 8 question types, weighted scoring with category/section/total breakdowns, timing, seeded randomization, attempt history, JSON/CSV export, review mode; library + CLI interface; local-first JSON file storage.

Approach: acceptance criteria (§3) mapped to blueprint sections; test matrix (§4); fixtures prepared in `qa/fixtures/` (§5); evidence conventions (§6–§7); execution plan (§8) deferred until the PM confirms the push.

## 2. Resolved design decisions (draft-v0.1 ambiguities → blueprint)

| # | Draft-v0.1 ambiguity | Resolution (blueprint ref) |
|---|----------------------|----------------------------|
| 1 | Question-type list | **8 types** (§3): single_select, multi_select, true_false, fill_in_the_blank, short_answer, matching, ordering, numeric — with per-type scoring/partial-credit rules |
| 2 | Interface | **Library + CLI** (§2, §8): `quiz_engine` package importable standalone; thin `quiz` CLI (argparse): validate / run / history / export / review |
| 3 | Timing semantics | `settings.timing.mode`: none / per_question (expiry auto-advances, unanswered ⇒ 0) / per_quiz (expiry auto-submits remaining as unanswered); `seconds` required when mode ≠ none (§6) |
| 4 | Randomization | `shuffle_questions`, `shuffle_options`, optional `random_seed` (int ≥ 0): same seed ⇒ identical order; ordering items always presented shuffled (§6) |
| 5 | Image policy | `image.src` relative to the **quiz file's directory** (not CWD); formats PNG/JPEG/GIF(static)/WebP/SVG; `on_missing_image`: warn (default) / strict (§5) |
| 6 | Scoring details | `earned = points × weight × normalized_correctness ∈ [0,1]`; `possible = points × weight`; total = Σearned/Σpossible; aggregates derived from question fields; `passed` when percent ≥ `pass_threshold` (omitted ⇒ no verdict) (§6) |
| 7 | Sections vs categories | Both exist: `by_category` and `by_section` derived at scoring time; questions without a section aggregate under `""`/Unsectioned (§6) |
| 8 | Export schema | JSON export = full report (§6 structure); CSV = flat one row per question: `question_id, type, category, section, difficulty, given, earned, possible` (§6) |
| 9 | GitHub requirement | DevOps/Engineer scope (§11.3); QA verifies against the pushed commit per PM assignment — not QA-blocking |

## 3. Acceptance criteria (mapped to blueprint)

- **AC-1 Question types (§3, §9.2):** each of the 8 types loads, presents, and scores per its §3 rule, including blueprint boundary cases: multi-select partial credit (half-right), matching with distractors, ordering position vs kendall_tau, numeric exactly-at-tolerance = correct, fitb normalization (case/whitespace/punctuation).
- **AC-2 Import validation (§4, §9.1):** schema conformance + loader cross-field rules (unique ids, answer ∈ options / ⊆ options, blank-count match, image policy); versioned schema — unknown majors rejected with clear error; deterministic import.
- **AC-3 Images (§5):** relative-to-quiz-dir resolution; supported formats accepted; warn ⇒ warning + functional question; strict ⇒ validation failure on missing image.
- **AC-4 Scoring (§6, §9.3):** earned/possible math exact per hand computation; category/section/total aggregates match hand calc; zero-weight question contributes 0 but appears in report; all-correct ⇒ 100%, all-incorrect ⇒ 0%.
- **AC-5 Session features (§6):** timing modes with defined expiry behavior; seeded randomization reproducible; unseeded order may vary but stays valid.
- **AC-6 History / export / review / library (§6–§9):** attempts persist append-only under `results/`; `quiz history` lists them; JSON export = full report; CSV export = flat per-question rows; review shows expected + explanation + hint; library usable without CLI.

## 4. Test case matrix (66 cases)

Prefixes: VAL validation · QT question types · IMG images · SCR scoring · SES session · HIS history · EXP export · REV review · LIB library · CLI commands.

### VAL — import & validation (blueprint §4, §8, §9.1)

| ID | Test case | Expected | Blueprint ref |
|----|-----------|----------|---------------|
| VAL-01 | Valid example quiz (`design/schema/quiz.example.json`) | `quiz validate` exit 0 | §9.1 |
| VAL-02 | Minimal valid quiz (required fields only) | Passes; defaults applied | schema required |
| VAL-03 | Malformed JSON syntax | Clear error, non-zero exit, no partial import | §8 CLI |
| VAL-04 | Missing required field (title) | Error names missing field | §9.1 |
| VAL-05 | Wrong field type (weight: "2") | Rejected; type error named | schema |
| VAL-06 | Unknown question type ("drag_drop") | Rejected; valid 8 types named | §9.1 |
| VAL-07 | Duplicate question ids | Rejected at load; ids named | §4 |
| VAL-08 | single_select.answer not in options | Rejected | §9.1 |
| VAL-09 | multi_select.answer not ⊆ options | Rejected | §4 |
| VAL-10 | fitb blank count ≠ answer count | Rejected | §9.1 |
| VAL-11 | schema_version "2.0.0" (unknown major) | Clear version error | §4 |
| VAL-12 | Invalid semver ("version-1") | Rejected by pattern | schema |
| VAL-13 | Unknown top-level property | Rejected (additionalProperties: false) | schema |
| VAL-14 | Empty questions array | Rejected (minItems 1) | schema |
| VAL-15 | timing mode ≠ none without seconds | Loader cross-field error | §4, §6 |
| VAL-16 | pass_threshold 1.5 | Rejected (max 1) | schema |
| VAL-17 | Deterministic import | Same file ⇒ identical quiz state | §2 |

### QT — question types (§3)

| ID | Test case | Expected | Blueprint ref |
|----|-----------|----------|---------------|
| QT-01 | single_select correct + incorrect | All-or-nothing exact match | §3 |
| QT-02 | multi_select all_or_nothing: half-right | 0 (exact set match required) | §3 |
| QT-03 | multi_select partial: 2 right, 1 wrong, of 3 | (2−1)/3 ≈ 0.333 per formula | §3, §9.2 |
| QT-04 | true_false both outcomes | Exact boolean match | §3 |
| QT-05 | fitb per-blank + normalization | casefold/trim/collapse-whitespace/strip-trailing-punctuation; variants accepted; score = blanks correct / blanks | §3, §9.2 |
| QT-06 | short_answer modes | Default exact+case-insensitive; contains mode; case_sensitive option | §3 |
| QT-07 | matching with distractors | Score = correct pairs / total pairs; distractors don't affect score | §3, §9.2 |
| QT-08 | ordering position mode | Correct positions / total items | §3 |
| QT-09 | ordering kendall_tau mode | Normalized Kendall tau (standard formula) | §3, §9.2 |
| QT-10 | numeric tolerance boundary | Exactly at tolerance = correct (≤); beyond = 0 | §3, §9.2 |
| QT-11 | Unanswered question (any type) | 0 points, no crash, appears in report | §6 |
| QT-12 | Ordering presentation | Items always shuffled even with shuffle_options=false | §6 |

### IMG — images (§5)

| ID | Test case | Expected | Blueprint ref |
|----|-----------|----------|---------------|
| IMG-01 | Relative src resolves vs quiz dir, not CWD | Passes from foreign CWD | §5 |
| IMG-02 | Supported formats (png/gif/svg/webp) | Accepted by validator | §5 |
| IMG-03 | warn policy + missing image | Warning naming question id + path; question stays functional | §5, §9.4 |
| IMG-04 | strict policy + missing image | Validation fails | §5, §9.4 |
| IMG-05 | Corrupt image bytes, valid extension | Existence check passes; no crash | §5 |

### SCR — scoring (§6, §9.3)

| ID | Test case | Expected | Blueprint ref |
|----|-----------|----------|---------------|
| SCR-01 | earned = points × weight × normalized | Hand-computed fixtures match exactly | §6, §9.3 |
| SCR-02 | total = Σearned / Σpossible | Matches hand computation | §6 |
| SCR-03 | Mixed weights (edge_zero_weight fixture) | Matches hand computation | §9.3 |
| SCR-04 | Zero-weight question | possible 0; still appears in report | §9.3 |
| SCR-05 | by_category breakdown | Exact; sums to total | §6 |
| SCR-06 | by_section breakdown; no-section ⇒ ""/Unsectioned | Exact | §6 |
| SCR-07 | passed verdict | percent ≥ pass_threshold; omitted ⇒ no verdict | §6 |
| SCR-08 | All-correct / all-incorrect fixtures | 100% / 0%; passed true / false at threshold 0.7 | §9.3 |
| SCR-09 | Defaults: points 1, weight 1 | Applied when omitted | schema defaults |
| SCR-10 | points > 0 exclusive, weight ≥ 0 | Schema enforces; weight 0 allowed | schema |

### SES — session features (§6)

| ID | Test case | Expected | Blueprint ref |
|----|-----------|----------|---------------|
| SES-01 | per_question timing | Countdown; expiry auto-advances, unanswered ⇒ 0 | §6 |
| SES-02 | per_quiz timing | Whole-quiz countdown; expiry auto-submits remaining as unanswered | §6 |
| SES-03 | Timing mode none | No countdown | §6 |
| SES-04 | shuffle_questions, seeded | Same seed ⇒ identical order across runs | §6, §9.6 |
| SES-05 | No seed | Order may vary; output still valid | §9.6 |
| SES-06 | shuffle_options | Presentation shuffled; grading unaffected | §6 |

### HIS / EXP / REV / LIB / CLI

| ID | Test case | Expected | Blueprint ref |
|----|-----------|----------|---------------|
| HIS-01 | Attempt persisted under results/ | Append-only JSON beside quiz file | §7, §9.7 |
| HIS-02 | Attempt record structure | Matches §6 report JSON structure | §9.7 |
| HIS-03 | quiz history | Lists id, timestamp, score | §8 |
| HIS-04 | Multiple attempts | Append-only accumulation | §7 |
| EXP-01 | JSON export | Full report; parses cleanly | §9.8 |
| EXP-02 | CSV export | One row/question; columns question_id,type,category,section,difficulty,given,earned,possible | §6, §9.8 |
| EXP-03 | Export vs displayed | Values match report exactly (same rounding) | §9.8 |
| EXP-04 | export --out / stdout | Both modes work | §8 |
| REV-01 | Review mode | Expected answers + explanations for every question | §9.9 |
| REV-02 | Hint availability | Hint shown in review | §7 |
| LIB-01 | Library standalone | import quiz_engine; load_quiz/score_attempt without CLI | §8, §9.10 |
| LIB-02 | Report object | total / by_category / by_section / questions | §8 |
| LIB-03 | No I/O side effects | None outside explicit persistence | §8 |
| CLI-01 | quiz validate exit codes | 0 pass / non-zero fail; errors with question ids | §8 |
| CLI-02 | quiz run | Interactive session applies settings | §8 |
| CLI-03 | All five commands | validate/run/history/export/review present & functional | §8 |

## 5. Fixtures (`qa/fixtures/`)

Prepared edge-case fixtures with hand-computed expectations (full inventory + math in `qa/fixtures/README.md`):

- **Scoring quizzes:** `edge_zero_weight.json` (zero-weight + mixed weights), `edge_all_correct.json` (perfect-score, pass verdict), `edge_all_incorrect.json` (zero-score), each with response sets for `score_attempt`.
- **Malformed variants:** `malformed/` — 14 files covering syntax error, missing field, wrong type, unknown type, duplicate ids, blank-count mismatch, answer-not-in-options / not-subset, bad semver, unknown major, unknown property, empty questions, missing timing seconds, pass_threshold out of range.
- **Image cases:** `image_cases/` — warn vs strict policies, valid assets in png/gif/svg/webp, corrupt-but-present file, missing file reference.

All well-formed fixtures pre-validated against `design/schema/quiz.schema.json` (draft 2020-12) at creation time.

## 6. Evidence & reproducibility conventions

Every executed case recorded in `qa/results/` with: fixture used, copy-pasteable steps/commands, expected vs observed, verdict (pass/fail + severity if fail). Bug reports in `qa/bugs/`: ID, title, severity, test-case ref, environment (commit), repro steps, expected, actual, evidence. Verification reproducible from these docs alone (charter: docs mandatory).

## 7. Regression baseline

After each verified delivery, the executed suite becomes the regression baseline; re-run on every subsequent change. Baseline artifacts: this plan, `fixtures/`, `results/`, `bugs/`.

## 8. Execution plan (after PM confirms push)

1. Verify the pushed commit exists (git remote/log) — record commit hash as test environment.
2. Run Engineer's unit suite (49 tests) — record evidence.
3. Independent verification: `quiz validate` against all fixtures (incl. `design/schema/quiz.example.json`); library scoring checks via `load_quiz` + `score_attempt` with fixture response sets; CLI run/history/export/review; timing/randomization via short-duration runs.
4. Hand-computation checks per `qa/fixtures/README.md`.
5. Record everything in `qa/results/`; bug reports to `qa/bugs/` with severity per charter #13.

## 9. Open items — status after verification (2026-12-31)

All four draft open items resolved during verification; none block sign-off:

1. **Rounding precision** — resolved: implementation rounds percent to 1 decimal and earned to 4 decimals (scoring.py), applied consistently in display and export. Suggest Architect pins this in the blueprint.
2. **CSV "given" representation** — resolved: complex answers (lists/dicts) render as JSON strings (export.py `_csv_value`); plain strings pass through; deterministic and parseable.
3. **Unsupported image extensions** — resolved: v1 validator checks existence only (blueprint §5); any extension accepted when the file exists.
4. **Kendall tau formula** — resolved: implementation uses τ = (C−D)/(n(n−1)/2) with normalized = (1+τ)/2 — the standard normalization; verified via qt_boundaries qb7 (1 inversion among 4 items ⇒ τ = 2/3 ⇒ normalized 5/6 ⇒ earned 0.8333).

## 10. Sign-off criteria

QA recommends sign-off when: all matrix cases pass, or all failures are minor/trivial with documented workarounds, and no unresolved blocker/major defects exist. PM makes the final "done" call (charter #14).