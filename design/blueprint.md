# Quiz Engine — Design Blueprint

| | |
|---|---|
| **Status** | Approved by PM 2026-12-31 (v1 scope cut + `jsonschema` dependency signed off). No further sign-off needed unless scope changes. |
| **Owner** | Architect |
| **Version** | 1.0 (design) |
| **Date** | 2026-12-31 |
| **Audience** | Engineer (builds from this), QA (derives acceptance criteria from §9), DevOps (repo/CI per user requirement 4) |

## 1. Purpose & goals

Quiz Engine is comprehensive quiz/testing software in Python. Goals:

1. Written in Python; local-first, no external services.
2. Quizzes authored as JSON files, with images referenced from questions.
3. Full testing-software feature set: 8 question types, weighted scoring, score breakdowns, timing, randomization, attempt history, export, review mode.
4. Version-controlled on GitHub (repo setup is DevOps/Engineer scope; this design is storage-agnostic and git-friendly).

## 2. Architecture overview

**Library + CLI, local-first.** A reusable Python library (`quiz_engine`) holds all logic; a thin CLI wraps it. No database, no network, no external services — quizzes are plain JSON files on disk, results are local files.

```
quiz.json ──► Loader ──► Validator (JSON Schema + image existence)
                 │
                 ▼
          Quiz model (in-memory, typed)
                 │   run: present questions (timing, randomization), collect responses
                 ▼
          Scoring strategies (one per question type)
                 │
                 ▼
          Report (totals + breakdown) ──► results/ (attempt JSON, append-only)
                 │                          └──► export: JSON / CSV
                 ▼
          Review mode (answers + explanations)
```

**Layers** (package `quiz_engine/`):

| Layer | Responsibility |
|---|---|
| `models/` | Typed dataclasses: `Quiz`, `Question` (per-type), `Response`, `QuestionResult`, `Report`. Pure data, no I/O. |
| `loading/` | Parse JSON, validate against schema, resolve/verify image paths, apply defaults. |
| `scoring/` | One strategy per question type → normalized correctness 0..1; aggregation into totals. |
| `reporting/` | Build report objects; render JSON/CSV exports. |
| `cli/` | Thin commands over the library (argparse, stdlib). |

The library is UI-agnostic: a web/GUI frontend can be added later without touching core (see ADR-004).

## 3. Question-type catalog (v1: 8 types)

| Type | JSON payload (beyond common fields) | Scoring behavior | Partial credit |
|---|---|---|---|
| `single_select` | `options: [str]`, `answer: str` (one option label) | Exact match, all-or-nothing | No |
| `multi_select` | `options: [str]`, `answer: [str]`, optional `scoring.mode: all_or_nothing\|partial` | `all_or_nothing`: exact set match. `partial`: (correct picks − wrong picks) / |answer|, floored at 0 | Yes (optional) |
| `true_false` | `answer: bool` | Exact match | No |
| `fill_in_the_blank` | `prompt` contains `{{blank}}` tokens; `answer: [str \| [variant,…]]` — one entry per blank, in order | Per-blank: normalization (casefold, trim, collapse whitespace, strip trailing punctuation) then exact match against any variant. Score = blanks correct / blanks | Yes (per blank) |
| `short_answer` | `answer: str \| [str]` (accepted), optional `match: {mode: exact\|contains, case_sensitive}` (defaults: `exact`, case-insensitive) | Any accepted answer matches | No |
| `matching` | `pairs: [{left, right}]` (≥2), optional `distractors: [str]` (extra right-side choices) | Score = correctly matched pairs / total pairs | Yes (per pair) |
| `ordering` | `items: [str]` (≥2, **given in correct order**); optional `scoring.mode: position\|kendall_tau` (default `position`) | `position`: items in correct position / total. `kendall_tau`: normalized Kendall tau | Yes |
| `numeric` | `answer: number`, optional `tolerance: {type: absolute\|relative, value}` (defaults: absolute, 0) | Within tolerance → full points; else 0 | No |

**Common fields on every question:** `id` (unique), `type`, `prompt`, `points` (default 1), `weight` (default 1), `category`, `section` (optional grouping), `tags`, `difficulty` (easy/medium/hard), `image` (`{src, alt?}`), `hint`, `explanation` (shown in review mode).

Exact JSON representation per type: see `schema/quiz.example.json` (one question of each type).

## 4. Quiz file format & schema

- **Contract files:** `design/schema/quiz.schema.json` (JSON Schema draft 2020-12) + `design/schema/quiz.example.json` (validated example). These are the source of truth; the blueprint's prose is secondary.
- **Versioning:** every quiz file carries `schema_version` (semver). This schema covers `1.x`; breaking format changes bump the major and get a new schema file. Loaders reject unknown majors with a clear error.
- **Validation:** `quiz validate <file>` checks: schema conformance, unique question `id`s, `single_select.answer` ∈ `options`, `multi_select.answer` ⊆ `options`, image paths exist (per `on_missing_image` policy), `fill_in_the_blank` blank count == answer entry count. Schema-checkable rules live in the schema; cross-field rules are loader-checked and reported with question ids.

## 5. Image handling

- **Reference:** `image.src` is a path **relative to the quiz JSON file's directory** (not the process CWD — quizzes stay portable when moved). Example: `"src": "assets/diagram.png"`.
- **Supported formats:** PNG, JPEG, GIF (static), WebP, SVG. SVG rendering depends on the presentation layer; accepted by the data model and validator in v1.
- **Missing-image behavior** (`settings.on_missing_image`):
  - `warn` (default): log a warning naming the question id and path; the question remains fully functional (text/prompt still gradeable).
  - `strict`: validation fails on any missing referenced image.
- Images are verified at load/validate time, not fetched or transformed in v1.

## 6. Scoring model

**Per question:** `earned = points × weight × normalized_correctness` where `normalized_correctness ∈ [0, 1]` per §3 rules.

**Aggregation** (all derived from question fields, no separate config):
- `total`: Σ earned / Σ possible (`possible = points × weight` per question).
- `by_category`: grouped by `category`; `by_section`: grouped by `section` (questions without a section aggregate under `""`/Unsectioned).
- `passed`: `total percent ≥ settings.pass_threshold` (omitted ⇒ no pass/fail verdict).

**Report structure** (persisted attempt record; JSON):

```json
{
  "attempt_id": "2026-12-31T10-15-00_z4x1",
  "quiz_id": "demo-science-mixed",
  "started_at": "…", "finished_at": "…",
  "seed": 42,
  "total": {"earned": 6.5, "possible": 8.0, "percent": 81.3, "passed": true},
  "by_category": {"astronomy": {"earned": 1.0, "possible": 1.0}},
  "by_section": {"Basics": {"earned": 3.0, "possible": 3.5}},
  "questions": [
    {"id": "q1", "type": "single_select", "given": "Mars", "expected": "Mars",
     "earned": 1.0, "possible": 1.0, "time_seconds": 12.4}
  ]
}
```

**CSV export:** one row per question — `question_id, type, category, section, difficulty, given, earned, possible`. Summaries live in the JSON report only (CSV stays flat and spreadsheet-friendly).

**Timing:** `settings.timing.mode`:
- `per_question`: countdown per question; expiry auto-advances (unanswered ⇒ 0).
- `per_quiz`: whole-quiz countdown; expiry auto-submits remaining questions as unanswered.
- `seconds` required when mode ≠ `none`.

**Randomization:** `shuffle_questions` reorders questions; `shuffle_options` shuffles choice presentation (single/multi options, matching right side + distractors, and ordering items — ordering items are always presented shuffled, since the stored order is the answer). `random_seed` (optional int) makes runs reproducible: same seed ⇒ same order.

## 7. v1 feature scope

**IN:**
- All 8 question types (§3) with the partial-credit rules above.
- JSON quiz import + schema validation (`quiz validate`).
- Interactive terminal runs with timing + randomization (seeded, reproducible).
- Attempt history: append-only attempt records under `results/` beside each quiz file; `quiz history` lists past attempts.
- Results export: JSON (full report) and CSV (flat per-question).
- Review mode: post-submission view of correct answers + `explanation` + `hint`.

**OUT (v2 candidates — flagged for PM awareness, no cost/lock-in impact):**
- Web/GUI frontend (library is frontend-agnostic, so this is additive).
- Audio/video question media (v1 is image-only).
- i18n / multi-language quizzes.
- Adaptive difficulty, spaced repetition.
- LMS integration (SCORM/xAPI), user accounts, multi-user concurrency.
- Authoring GUI (v1 authoring is hand-written JSON).

## 8. CLI & library surface (constraints for Engineer)

**CLI** (console script `quiz`, argparse/stdlib — see ADR-004):

| Command | Behavior |
|---|---|
| `quiz validate <quiz.json>` | Schema + cross-field + image checks; exit 0/non-zero, human-readable errors with question ids. |
| `quiz run <quiz.json>` | Interactive terminal session; applies settings (timing, shuffle, seed); persists attempt to `results/`. |
| `quiz history <quiz.json>` | List past attempts (id, timestamp, score). |
| `quiz export <attempt-id> --format json\|csv [--quiz <file>]` | Write export to stdout or `--out <path>`. |
| `quiz review <attempt-id> --quiz <quiz.json>` | Show per-question given vs. expected + explanation. |

**Library API sketch** (names indicative; Engineer finalizes):

```python
from quiz_engine import load_quiz, score_attempt

quiz = load_quiz("quizzes/demo.json")        # validates schema + images, applies defaults
report = score_attempt(quiz, responses)       # responses: {question_id: answer}
# report.total / report.by_category / report.by_section / report.questions
```

Requirements: importable without CLI; no I/O side effects outside explicit persistence; Python ≥ 3.11; only required third-party runtime dependency is `jsonschema` (see ADR-002/004).

## 9. Design-implied acceptance criteria (for QA)

1. `quiz validate` accepts `schema/quiz.example.json`; rejects: missing required field, duplicate question `id`, unknown `type`, `single_select.answer` not in `options`, blank-count mismatch in `fill_in_the_blank`, missing image under `strict`.
2. Each of the 8 types loads, presents, and scores per §3 — including boundary cases: multi-select partial credit (half-right), matching with distractors, ordering `position` vs `kendall_tau`, numeric tolerance edge (exactly at tolerance = correct), fill-in-the-blank normalization (case/whitespace/punctuation).
3. Scoring math: `earned = points × weight × normalized`; category/section/total aggregates match hand calculation; `weight: 0` question contributes 0 but still appears in report.
4. Images: `image.src` resolves relative to the quiz file's directory; missing image ⇒ warning (default) or validation failure (`strict`).
5. Timing: per-question expiry auto-advances; per-quiz expiry auto-submits; `seconds` enforced when mode ≠ none.
6. Randomization: same `random_seed` ⇒ identical question/option order across runs; no seed ⇒ order may vary.
7. Attempts persist under `results/` as valid JSON matching §6 report structure; `quiz history` lists them.
8. Exports: JSON = full report; CSV = one row per question with the §6 columns; both parse cleanly.
9. Review mode shows expected answers and explanations for every question.
10. Library usable standalone (import + `load_quiz`/`score_attempt`) without invoking the CLI.

## 10. ADR index

| ADR | Decision |
|---|---|
| [ADR-001](adr/ADR-001-local-first-file-storage.md) | Local-first, file-based storage (no DB/services) |
| [ADR-002](adr/ADR-002-versioned-json-schema.md) | Versioned JSON Schema (draft 2020-12) as the format contract |
| [ADR-003](adr/ADR-003-scoring-model.md) | Strategy-pattern scoring, normalized 0..1, partial credit |
| [ADR-004](adr/ADR-004-library-plus-cli.md) | Library + CLI architecture, stdlib-first dependencies |

## 11. Open items needing PM sign-off

1. **v1 scope cut (§7 OUT list)** — scope decision: out-items deferred to v2.
2. **Single runtime dependency `jsonschema`** — minor (pure-Python, MIT, no lock-in); flagged per convention, no cost impact.
3. **GitHub repo** — user requirement 4; repo init/CI is DevOps+Engineer scope per charter #7. Design assumes local-first files under git; no design change needed.