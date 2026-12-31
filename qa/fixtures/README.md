# QA fixtures — Quiz Engine

Test inputs for the QA test matrix (`../test-plan.md`). Each fixture is paired with its expected outcome below so verification is reproducible from docs alone.

## How to use

- **CLI:** `quiz validate <fixture>` (exit 0 = pass, non-zero = fail); `quiz run`, `quiz history`, `quiz export`, `quiz review` per blueprint §8.
- **Library:** `load_quiz("<fixture>")` → `score_attempt(quiz, responses)` where response files map `{question_id: answer}` (blueprint §8).

## Scoring fixtures + hand computations

### edge_zero_weight.json — zero-weight + mixed weights

| id | type | points | weight | possible (points × weight) |
|----|------|--------|--------|----------------------------|
| qw1 | single_select | 1 | 0 | **0** |
| qw2 | single_select | 2 | 1 | 2 |
| qw3 | multi_select (partial) | 1 | 2 | 2 |
| qw4 | numeric (exact) | 1 | 1.5 | 1.5 |

**Total possible: 5.5**

| Response set | Expected result |
|--------------|-----------------|
| `zero_weight_all_correct_responses.json` | qw1 "A" ✓, qw2 "X" ✓, qw3 ["m1","m2"] exact set → 1.0, qw4 42 ✓ ⇒ earned **5.5 / 5.5 = 100.0%**; by_category: core 2.0/2.0, mixed 3.5/3.5; qw1 appears with earned 0 / possible 0 |
| `zero_weight_all_incorrect_responses.json` | qw1 "C" ✗, qw2 "Y" ✗, qw3 ["m4"] (0 right, 1 wrong → (0−1)/2 floored at 0 → 0), qw4 0 ✗ ⇒ earned **0 / 5.5 = 0.0%** |

### edge_all_correct.json — perfect-score scenario

Questions ac1–ac4, all default points/weight except ac3 (points 2): possible = 1 + 1 + 2 + 1 = **5**.

`all_correct_responses.json` → ac3 ["alpha", "BETA"] must pass fitb normalization (casefold matches variants "Alpha" / "beta"|"Beta") ⇒ earned **5 / 5 = 100.0%**, `passed: true` at pass_threshold 0.7.

### edge_all_incorrect.json — zero-score scenario

Questions ai1–ai4, possible = 1 + 1 + 2 + 1 = **5**.

`all_incorrect_responses.json` → all wrong (ai1 false vs true; ai2 "A" vs "C"; ai3 ["Z","W"] vs ["X","Y"]; ai4 8 vs 7 exact) ⇒ earned **0 / 5 = 0.0%**, `passed: false` at threshold 0.7.

## Malformed fixtures (`malformed/`) — each must FAIL validation with a clear error

| File | Injected defect | Expected rejection reason |
|------|-----------------|---------------------------|
| syntax_error.json | Truncated mid-array (unclosed) | JSON parse error |
| missing_field.json | No `title` | Missing required field |
| wrong_type.json | `weight: "2"` (string) | Type error |
| unknown_type.json | `type: "drag_drop"` | Unknown question type |
| duplicate_ids.json | Two questions id "q1" | Duplicate question id |
| blank_count_mismatch.json | 2 `{{blank}}` tokens, 1 answer entry | Blank-count mismatch |
| answer_not_in_options.json | single_select answer "Pluto" ∉ options | Answer not in options |
| answer_not_subset.json | multi_select answer includes non-option "kilogram" | Answer not ⊆ options |
| bad_semver.json | `schema_version: "version-1"` | Semver pattern violation |
| unknown_major.json | `schema_version: "2.0.0"` | Unknown major version |
| unknown_property.json | Extra top-level `difficulty_scale` | additionalProperties: false |
| empty_questions.json | `questions: []` | minItems 1 |
| missing_seconds.json | `timing.mode: per_question`, no `seconds` | Loader cross-field rule (§4) |
| pass_threshold_out_of_range.json | `pass_threshold: 1.5` | Schema max 1 |

## Image fixtures (`image_cases/`)

Assets: `valid.png`, `valid.gif`, `valid.svg`, `valid.webp` (real minimal files), `corrupt.png` (garbage bytes, valid extension).

| File | Policy | Expected |
|------|--------|----------|
| quiz_images_warn.json | warn | Validation **passes**; warning naming img6 + `assets/no_such_file.png`; other questions functional |
| quiz_images_strict.json | strict | Validation **fails** on missing image (img2 → assets/no_such_file.png) |

Also verifies: src resolves relative to the quiz file's directory, not CWD (run validate from a foreign directory); corrupt-but-present file passes existence check without crash.

## Additional fixtures (added during verification prep)

| File | Purpose | Expected |
|------|---------|----------|
| `minimal_valid.json` | Required-fields-only quiz | Validates; defaults applied (points 1, weight 1); by_category `Uncategorized`, by_section `Unsectioned` |
| `timing_per_question.json` | per_question countdown, 30s, 3 questions | Validates; CLI run completes; library clock-injection: expiry ⇒ auto-0 "time expired" |
| `timing_per_quiz.json` | per_quiz countdown, 4s, 6 questions | Validates; slow-feed CLI run ⇒ expiry auto-submits remaining as unanswered (0 pts) |
| `qt_boundaries.json` + `qt_boundaries_responses.json` | One §3 boundary case per rule (9 questions, possible 17) | Responses ⇒ earned 9.8333/17 (57.8%): qb1 1/3, qb2 0/1, qb3 2/2, qb4 1/1, qb5 2/3, qb6 2/4, qb7 0.8333/1, qb8 1/1, qb9 0/1 |

qt_boundaries hand math: qb1 partial (1 hit, 0 wrong, |answer| 3) ⇒ 3×1/3 = 1.0; qb2 all_or_nothing half-right ⇒ 0; qb3 fitb " SUN. "/"STAR" normalized ⇒ 2×1.0 = 2.0; qb4 contains ⇒ 1.0; qb5 2-of-3 pairs (Ag is a distractor pick) ⇒ 3×2/3 = 2.0; qb6 position 2-of-4 ⇒ 4×0.5 = 2.0; qb7 kendall_tau 1 inversion of 4 items ⇒ τ = (C−D)/(n(n−1)/2) = 4/6 = 2/3, normalized (1+τ)/2 = 5/6 ⇒ 0.8333; qb8 100.5 exactly at tolerance 0.5 ⇒ inclusive ⇒ 1.0; qb9 221 vs 200±10% (±20) ⇒ 0.

## Additional negative cases (add during execution if needed)

Invalid `difficulty` enum value; `points: 0` or negative; negative `weight`; question id violating `^[A-Za-z0-9][A-Za-z0-9_-]*$`; `timing.seconds ≤ 0`; `pass_threshold < 0`; matching `distractors` duplicating a pair's right label.