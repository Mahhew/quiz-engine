# Quiz Engine

Comprehensive quiz/testing software in Python. Quizzes are authored as JSON
files (with image references), run interactively, programmatically, or in
the browser, graded
with weighted scoring and score breakdowns, persisted as append-only attempt
records, and exported as JSON/CSV or reviewed question-by-question.

Built from the Architect's design blueprint ([`design/blueprint.md`](design/blueprint.md),
v1.0) and its JSON Schema contract
([`design/schema/quiz.schema.json`](design/schema/quiz.schema.json),
draft 2020-12). Local-first: no database, no network, no external services
([ADR-001](design/adr/ADR-001-local-first-file-storage.md)).

**Status:** v1 implementation (blueprint v1) + v2 Phase 1–2 (resumable
sessions, web frontend) + UI batches P1–P3. CI (ruff + pytest, Python 3.14)
green on `main`.

## Contents

- [Quickstart](#quickstart)
- [CLI reference](#cli-reference)
- [Question types](#question-types)
- [Scoring](#scoring)
- [Session features](#session-features)
- [Export formats](#export-formats)
- [Review mode](#review-mode)
- [Web frontend](#web-frontend)
- [Image handling](#image-handling)
- [Quiz file format reference](#quiz-file-format-reference)
- [Programmatic API](#programmatic-api)
- [Project layout](#project-layout)
- [Design decisions](#design-decisions)
- [Known limitations](#known-limitations)
- [Development & testing](#development--testing)

## Quickstart

```bash
cd quiz-engine
pip install -r requirements.txt        # runtime dependency: jsonschema
pip install -e ".[dev]"                # optional dev install (pytest, ruff)

# Check a quiz file against the schema + cross-field + image rules
quiz validate examples/sample_quiz.json
# OK: examples/sample_quiz.json — 8 questions, 14 total points

# Run it interactively (seeded for reproducibility)
quiz run examples/sample_quiz.json --seed 42

# Or serve the web frontend (http://127.0.0.1:8000)
quiz serve examples/sample_quiz.json

# Without installing the package:
PYTHONPATH=src python3 -m quiz_engine.cli validate examples/sample_quiz.json
```

## CLI reference

Console script: `quiz` (six commands; thin argparse/stdlib layer per
[ADR-004](design/adr/ADR-004-library-plus-cli.md)).

| Command | Behavior |
|---|---|
| `quiz validate <quiz.json>` | Schema + cross-field + image checks; exit 0/non-zero with human-readable errors naming question ids |
| `quiz run <quiz.json>` | Interactive terminal session; applies settings (timing, shuffle, seed); persists the attempt to `results/` |
| `quiz history <quiz.json>` | Lists past attempts (id, timestamp, score, verdict) |
| `quiz export <attempt-id> --quiz <file> [--format json\|csv] [--out <path>]` | Writes an export to stdout or `--out` |
| `quiz review <attempt-id> --quiz <file>` | Per-question given vs expected + explanation + hint |
| `quiz serve [quiz_dir]` | Web frontend (FastAPI + htmx, local-first single process); `--host`/`--port`/`--quiz-dir` optional — see [Web frontend](#web-frontend) |

### `quiz run` flags

| Flag | Effect |
|---|---|
| `--seed N*** | Reproducible randomization (overrides `settings.random_seed`) |
| `--shuffle` / `--no-shuffle` | Force question shuffling on/off |
| `--shuffle-options` / `--no-shuffle-options` | Force option shuffling on/off |

A run ends with a summary like this (real output from
`examples/sample_quiz.json`):

```text
=== Result: sample-science-quiz ===
Score: 10/14 (71.4%) — PASS

By category:
  astronomy             1/1      (100.0%)
  physics               3/5      (60.0%)
  chemistry             3/5      (60.0%)
  biology               3/3      (100.0%)
By section:
  Basics                4/5      (80.0%)
  Core                  4/6      (66.7%)
  Advanced              2/3      (66.7%)

Attempt 2026-12-31T07-18-54_860d saved to examples/results/2026-12-31T07-18-54_860d.json
```

### `quiz history`

```text
ATTEMPT                  STARTED                       SCORE
2026-12-31T07-17-48_56dd 2026-12-31T07:17:48-06:00  100.0% PASS
2026-12-31T07-18-54_860d 2026-12-31T07:18:54-06:00   71.4% PASS
```

## Question types

Eight types ([blueprint §3](design/blueprint.md)). Common fields on every
question: `id`, `type`, `prompt`, `points` (default 1), `weight` (default 1,
may be 0), `category`, `section`, `tags`, `difficulty`, `image`, `hint`,
`explanation`. A complete file covering all eight: [`examples/sample_quiz.json`](examples/sample_quiz.json).

### `single_select` — one correct option

```json
{
  "id": "q1", "type": "single_select",
  "prompt": "Which planet is known as the Red Planet?",
  "options": ["Venus", "Mars", "Jupiter"],
  "answer": "Mars",
  "points": 1, "category": "astronomy", "section": "Basics", "difficulty": "easy"
}
```

**Grading:** exact match (case/whitespace-tolerant) against one option
label; a 1-based option index is also accepted as input. All-or-nothing.

### `multi_select` — several correct options, optional partial credit

```json
{
  "id": "q2", "type": "multi_select",
  "prompt": "Select ALL base SI units.",
  "options": ["metre", "second", "newton", "kilogram"],
  "answer": ["metre", "second", "kilogram"],
  "scoring": { "mode": "partial" },
  "points": 2, "weight": 1.5
}
```

**Grading:**
- `scoring.mode: "all_or_nothing"` (default): exact set match required.
- `scoring.mode: "partial"`:
  `normalized = max(0, correct picks − wrong picks) / |answer|` — half-right
  scores half, and wrong picks penalize.

### `true_false`

```json
{ "id": "q3", "type": "true_false",
  "prompt": "Sound travels faster in water than in air.",
  "answer": true }
```

**Grading:** exact bool match; accepts `true/false`, `yes/no`, `t/f`, `y/n`.
All-or-nothing.

### `fill_in_the_blank` — per-blank answers

```json
{
  "id": "q4", "type": "fill_in_the_blank",
  "prompt": "H₂O is the chemical formula for {{blank}}, also known as {{blank}}.",
  "answer": [["Water", "water"], "dihydrogen monoxide"],
  "points": 2
}
```

**Grading:** the prompt must contain one or more `{{blank}}` tokens;
`answer` has **one entry per blank, in order** (each entry a string or a
list of accepted variants — count is validated at load). Per blank:
normalization (casefold, trim, collapse whitespace, strip trailing
punctuation) then exact match against any variant.
`normalized = blanks correct / blanks` (per-blank partial credit).

### `short_answer` — free text with match configuration

```json
{
  "id": "q5", "type": "short_answer",
  "prompt": "What gas do plants absorb from the atmosphere for photosynthesis?",
  "answer": ["carbon dioxide", "CO2"],
  "match": { "mode": "contains", "case_sensitive": false },
  "points": 1, "hint": "It is the substrate that enters through the stomata."
}
```

**Grading:** any accepted answer matches.
- `match.mode: "exact"` (default): normalized equality against any accepted
  answer.
- `match.mode: "contains"`: an accepted answer is a substring of the
  normalized submission (forgiving of extra words).
- `match.case_sensitive` (default false): honor casing when matching.
All-or-nothing per question.

### `matching` — pair items, optional distractors

```json
{
  "id": "q6", "type": "matching",
  "prompt": "Match each element to its chemical symbol.",
  "pairs": [
    { "left": "Sodium", "right": "Na" },
    { "left": "Iron", "right": "Fe" },
    { "left": "Gold", "right": "Au" }
  ],
  "distractors": ["Ag", "Gd"],
  "points": 3
}
```

**Grading:** `normalized = correctly matched pairs / total pairs` (per-pair
partial credit). `distractors` are extra right-side presentation choices —
they never count against the mapping.

### `ordering` — sequence items

```json
{
  "id": "q7", "type": "ordering",
  "prompt": "Order these biological structures from smallest to largest.",
  "items": ["cell", "tissue", "organ", "organ system"],
  "scoring": { "mode": "position" },
  "points": 2
}
```

**Grading:** `items` are stored **in the correct order** (validated
contract); the runner presents them shuffled. Two scoring modes:
- `"position"` (default): fraction of items in the correct position.
- `"kendall_tau"`: normalized Kendall tau correlation,
  `(1 + tau) / 2` — rewards relative order even when positions shift.

### `numeric` — number with tolerance

```json
{
  "id": "q8", "type": "numeric",
  "prompt": "What is the boiling point of water at sea level, in degrees Celsius?",
  "answer": 100,
  "tolerance": { "type": "absolute", "value": 0.5 },
  "points": 1
}
```

**Grading:** within tolerance → full points, else 0.
- `tolerance.type: "absolute"`: `|given − answer| ≤ value`
- `tolerance.type: "relative"`: `|given − answer| ≤ value × |answer|`
- Omitted tolerance ⇒ absolute 0 (exact match, with a tiny float epsilon).
Comparison is inclusive: **exactly at the tolerance counts as correct**.

## Scoring

**Per question:** `earned = points × weight × normalized`, where
`normalized ∈ [0, 1]` comes from the type's grading strategy
([ADR-003](design/adr/ADR-003-scoring-model.md)). `possible = points ×
weight` (a `weight: 0` question contributes 0 but still appears in the
report).

**Worked example** (hand-checkable):

| Question | points | weight | Answer | normalized | earned / possible |
|---|---|---|---|---|---|
| `single_select`, correct | 2 | 1 | correct option | 1.0 | 2.0 / 2.0 |
| `multi_select` partial, answer `[A,B,C]`, picked `[A,B]` | 1 | 1 | half-right | 2/3 | 0.6667 / 1.0 |
| `numeric`, answer 100 ±0.5, given 100.4 | 1 | 2 | within tolerance | 1.0 | 2.0 / 2.0 |

Total: `earned 4.6667 / possible 5.0` → `percent 93.3`.

**Aggregates** (all derived from question fields — no separate config):

- **Per question**: each report `questions` row carries `earned`,
  `possible`, `given`, `expected`, `correct`, `feedback`, `time_seconds`,
  plus `category`/`section`/`difficulty` for grouping, and `confidence`
  when the quiz opts in to ratings (P2, UI-09 — absent otherwise, so v1
  exports keep their shape).
- **`by_category`**: earned/possible/percent grouped by `category`
  (questions without one aggregate under `"Uncategorized"`).
- **`by_section`**: same, grouped by `section`
  (questions without one aggregate under `"Unsectioned"`).
- **`passed`**: total percent ≥ `settings.pass_threshold`. When the
  threshold is omitted, `passed` is `null` — no pass/fail verdict.

Real aggregates from the run above:

```json
"by_category": {
  "astronomy": { "earned": 1.0, "possible": 1.0, "percent": 100.0 },
  "physics":   { "earned": 3.0, "possible": 5.0, "percent": 60.0 }
},
"by_section": {
  "Basics":    { "earned": 4.0, "possible": 5.0, "percent": 80.0 },
  "Core":      { "earned": 4.0, "possible": 6.0, "percent": 66.7 }
}
```

## Session features

### Timing modes (`settings.timing`)

| Mode | Behavior |
|---|---|
| `"none"` (default) | No time enforcement |
| `"per_question"` | Countdown per question; expiry ⇒ the question auto-scores 0 and the session advances |
| `"per_quiz"` | Whole-quiz countdown; expiry ⇒ remaining questions auto-submit as unanswered |

`seconds` is required when mode ≠ `none` (validated at load):

```json
"timing": { "mode": "per_quiz", "seconds": 600 }
```

In a terminal context, expiry is detected when the runner acts (at the next
submission) — deterministic and testable with an injected clock.

### Randomization

- `settings.shuffle_questions`: reorders questions.
- `settings.shuffle_options`: shuffles choice presentation (single/multi
  options, matching right side + distractors). Ordering items are **always**
  presented shuffled, since the stored order is the answer.
- `settings.random_seed` (or `--seed` on the CLI): same seed ⇒ identical
  question and option order across runs (reproducible).

### Attempt history

Every finished run persists an append-only JSON record under `results/`
beside the quiz file ([ADR-001](design/adr/ADR-001-local-first-file-storage.md)):

```text
examples/sample_quiz.json      # the quiz
examples/results/
├── 2026-12-31T07-17-48_56dd.json   # attempt records — never overwritten
└── 2026-12-31T07-18-54_860d.json
```

`quiz history <quiz.json>` lists them (id, started_at, percent, verdict).

### Resumable sessions (v2)

In-progress sessions can be captured and resumed — a session survives a
process restart instead of living only in memory:

```python
from quiz_engine import load_quiz, QuizSession

quiz = load_quiz("examples/sample_quiz.json")
session = QuizSession(quiz, seed=42)
session.start()
session.submit("A")                 # ... answer some questions
path = session.save()               # atomic write under sessions/ beside the quiz

# ... later, in a fresh process:
resumed = QuizSession.load(quiz, session.session_id)   # zero state loss
report = resumed.finish()
```

- **Capture/restore:** `session.state()` returns the full session as a
  JSON-serializable dict — id, question order, seed, answers so far, RNG
  position, and the remaining timing budget. `QuizSession.restore(quiz,
  state)` rebuilds it exactly; countdowns continue from where they paused
  (they do not reset).
- **Storage:** one JSON file per session under `sessions/` beside the quiz
  (atomic temp-file + rename writes; `sessions/` is gitignored). Completed
  sessions roll into `results/` as attempt history, unchanged.
- **Compatibility:** additive only — schema 1.x and the v1 API are
  untouched (see the [schema-evolution policy](design/schema-evolution-policy.md)).

## Export formats

### JSON — full report

The persisted attempt record (also what `export --format json` writes):

```json
{
  "attempt_id": "2026-12-31T07-18-54_860d",
  "quiz_id": "sample-science-quiz",
  "started_at": "2026-12-31T07:18:54-06:00",
  "finished_at": "2026-12-31T07:18:54-06:00",
  "seed": 42,
  "total": { "earned": 10.0, "possible": 14.0, "percent": 71.4, "passed": true },
  "by_category": { "...": "earned/possible/percent per category" },
  "by_section":  { "...": "earned/possible/percent per section" },
  "questions": [
    {
      "id": "q1", "type": "single_select",
      "category": "astronomy", "section": "Basics", "difficulty": "easy",
      "given": "Mars", "expected": "Mars",
      "earned": 1.0, "possible": 1.0, "time_seconds": 0.0,
      "correct": true, "feedback": ""
    }
  ]
}
```

### CSV — flat per-question table

One row per question with the [blueprint §6](design/blueprint.md) columns;
summaries live in the JSON report only (keeps the CSV spreadsheet-friendly):

```text
question_id,type,category,section,difficulty,given,earned,possible
q1,single_select,astronomy,Basics,easy,Mars,1.0,1.0
q2,multi_select,physics,Basics,medium,"1, 2",2.0,3.0
q3,true_false,physics,Basics,easy,yes,1.0,1.0
```

```bash
quiz export 2026-12-31T07-18-54_860d --quiz examples/sample_quiz.json \
    --format csv --out results.csv
```

## Review mode

`quiz review <attempt-id> --quiz <file>` shows, per question: the prompt,
what was **given**, what was **expected**, the **explanation** (why), and
the **hint** — real output excerpt:

```text
=== Review: sample-science-quiz — attempt 2026-12-31T07-18-54_860d ===
Score: 10.0 / 14.0 (71.4%)

✓ [q1] What planet is known as the Red Planet?
    given:    Mars
    expected: Mars
    why:      Iron oxide (rust) on its surface gives Mars its reddish appearance.

✗ [q2] Select ALL base SI units.
    given:    1, 2
    expected: metre, second, kilogram
    why:      The seven base units include the metre, second, and kilogram; the newton is derived (kg·m/s²).
```

## Web frontend

`quiz serve` runs a local-first web frontend (v2 Phase 2): one FastAPI +
uvicorn process, server-rendered HTML with htmx for progressive
enhancement — **no CDN, no network dependency** (htmx is vendored in
`src/quiz_engine/web/static/`). The web tier *renders only*: every
scoring, timing, and session decision delegates to the same library the
CLI uses (parity rule), and session state persists via the
[save()/load() API](#resumable-sessions-v2) after every step — refresh
or restart the server and the run resumes exactly where it left off.

```bash
quiz serve                              # scans examples/ (default)
quiz serve examples/sample_quiz.json    # single quiz file
quiz serve --host 0.0.0.0 --port 9000   # custom bind
```

**Screens:** home (quiz list with metadata cards — question count,
categories, estimated time, pass mark, and last/best score derived from
the quiz JSON and `results/` attempt records — plus Start/Resume),
runner (one question at a time, one component per question type),
review (score, per-category/per-section breakdowns, given-vs-expected
with explanations, and a **Print study sheet** control whose print CSS
renders a clean handout: question, your answer, correct answer,
explanation), and history (past attempts across all quizzes).

**Routes:** `GET /` (quiz list) · `POST /sessions` (start) ·
`GET /sessions/{id}` (runner) · `POST /sessions/{id}/answer` ·
`POST /sessions/{id}/finish` · `POST /sessions/{id}/flag` ·
`POST /sessions/{id}/goto` · `POST /sessions/{id}/advance` ·
`GET /sessions/{id}/review` ·
`GET /sessions/{id}/export?format=json|csv` · `GET /history` ·
`POST /prefs` (theme/comfort) · `GET /healthz` (smoke).

**Configuration** (precedence: CLI flags > env vars > defaults, per
[`docs/infra-stack-gate.md`](docs/infra-stack-gate.md)):

| Setting | Flag | Env var | Default |
|---|---|---|---|
| Bind host | `--host` | `QUIZ_HOST` | `127.0.0.1` |
| Port | `--port` | `QUIZ_PORT` | `8000` |
| Quiz dir/file | positional or `--quiz-dir` | `QUIZ_QUIZ_DIR` | `examples/` |

Sessions and attempts persist beside the quiz file (`sessions/`,
`results/` — both gitignored), consistent with the local-first storage
decision (ADR-001).

**Accessibility (WCAG 2.1 AA targets):** landmarks + skip link; every
question is a `fieldset`/`legend` with explicit labels; fully keyboard
operable (ordering uses move up/down buttons, never drag-only); focus
moves to the new question on every htmx swap; the question region is
`aria-live="polite"`; images carry alt text with a text fallback when
missing; verdicts use icon + word, never color alone; timing expiry is
text-based; the runner page carries a page-level `h1` (quiz title), the
active feedback mode is surfaced in the orientation header, and the
shortcut help is Esc-dismissible with `aria-keyshortcuts` on the trigger
and shortcut elements.

**P1 UI batch** ([`design/ui-backlog.md`](design/ui-backlog.md)
UI-01–05): sticky orientation header (quiz title + "Question n of N" +
progress bar, updated on every htmx question swap via out-of-band
elements); "Show hint" disclosure on the runner question (native
`<details>`, uses the existing `hint` field — no schema change);
"Continue where you left off" resume banner on home with progress % from
runtime session state; earned-vs-possible CSS bars per category/section
on review (server-rendered, no chart library); htmx review filters
(verdict / category / difficulty) with server-side filtering — no page
reload.

**P2 UI batch** ([`design/ui-backlog.md`](design/ui-backlog.md)
UI-06–10): keyboard shortcut layer (vendored `keyboard.js` — number keys
select options, Enter submits/advances, arrows reorder; visible `?` help, Esc-dismissible and exposing
`aria-keyshortcuts`; complements, never replaces, native keyboard
access); practice mode via additive `settings.feedback_mode` (`end`
default preserves v1; `immediate` re-displays the question with your
answer vs expected, grade + explanation, before continuing; the active
mode is surfaced in the orientation header);
flag-for-review + question navigator (answered/unanswered/flagged chips,
jump before submit — additive session-state keys only, quiz format
untouched); optional confidence rating via `settings.confidence` (default
off; low/med/high per question, surfaced in review); theme & comfort
settings (dark mode, text size, reduced motion — cookie-backed client
preference; theme & motion default to OS-driven "auto" via
prefers-color-scheme / prefers-reduced-motion, an explicit choice still
wins; server-rendered CSS variants, system fonts + inline SVG only).

**P3 UI batch** ([`design/ui-backlog.md`](design/ui-backlog.md)
UI-11–12): quiz-picker metadata cards on home (question count,
categories, estimated time from the timing settings, pass mark, and
last/best score derived from `results/` attempt records — presentation
only, no schema impact); print-friendly study sheet on review (`@media
print` CSS renders question, your answer, correct answer, and
explanation as a clean handout — grayscale-safe verdict cues, chrome
hidden, complements JSON/CSV export).

## Image handling

Reference an image from any question (blueprint §5):

```json
"image": { "src": "assets/diagram.png", "alt": "Diagram of photosynthesis" }
```

- **Resolution rule:** `src` is relative to the **quiz JSON file's
  directory** — not the process CWD — so quizzes stay portable when moved.
- **Supported formats:** PNG, JPEG, static GIF, WebP, SVG (v1 accepts all
  in the data model and validator; rendering is a presentation-layer
  concern). Images are verified at load/validate time, never fetched or
  transformed in v1.
- **Missing-image policy** (`settings.on_missing_image`):
  - `"warn"` (default): a warning names the question id and path; the
    question remains fully functional.
  - `"strict"`: validation fails on any missing referenced image.

## Quiz file format reference

Authoritative contract: [`design/schema/quiz.schema.json`](design/schema/quiz.schema.json)
(JSON Schema draft 2020-12) + validated example
[`design/schema/quiz.example.json`](design/schema/quiz.example.json). The
package ships a synced copy (`src/quiz_engine/schema/`);
`tests/test_schema_sync.py` guards drift.

**Top level:**

| Field | Required | Notes |
|---|---|---|
| `schema_version` | yes | Semver of the quiz format, e.g. `"1.0.0"`. This schema covers `1.x`; breaking changes bump the major and ship a new schema file. Loaders reject unknown majors with a clear error. |
| `id` | yes | Stable unique quiz identifier |
| `title` | yes | Display title |
| `description`, `author` | no | Free text |
| `settings` | no | Run settings (all keys have defaults when omitted) |
| `questions` | yes | Non-empty array (min 1) |

**`settings` object:**

| Key | Default | Notes |
|---|---|---|
| `shuffle_questions` | `false` | Reorder questions per run |
| `shuffle_options` | `false` | Shuffle choice presentation |
| `random_seed` | `null` | Integer seed ⇒ reproducible order |
| `pass_threshold` | omitted | Fraction (0–1) required to pass; omitted ⇒ no verdict |
| `timing` | `{"mode": "none"}` | `{mode, seconds}`; `seconds` required when mode ≠ none |
| `on_missing_image` | `"warn"` | `warn` \| `strict` |
| `feedback_mode` | `"end"` | `end` \| `immediate` — practice-mode feedback timing (P2, UI-07) |
| `confidence` | `false` | opt-in low/med/high rating per question (P2, UI-09) |

**Common question fields:** `id` (unique, `^[A-Za-z0-9][A-Za-z0-9_-]*$`),
`type`, `prompt`, `points` (> 0, default 1), `weight` (≥ 0, default 1),
`category`, `section`, `tags`, `difficulty` (`easy|medium|hard`), `image`,
`hint`, `explanation`. Type-specific payloads: see
[Question types](#question-types).

Validation layers (`quiz validate`): JSON Schema conformance → cross-field
rules (unique ids, `single_select.answer ∈ options`,
`multi_select.answer ⊆ options`, blank-count == answer-entry-count,
`timing.seconds` present when mode ≠ none) → image existence per policy.
All problems are reported in one pass, naming question ids.

## Programmatic API

Library-first ([ADR-004](design/adr/ADR-004-library-plus-cli.md)): importable
without the CLI, no I/O side effects outside explicit persistence.

```python
from quiz_engine import load_quiz, score_attempt

quiz = load_quiz("examples/sample_quiz.json")   # validates schema + images
report = score_attempt(quiz, {
    "q1": "Mars",
    "q2": ["metre", "second", "kilogram"],
    "q3": True,
    # ... one entry per question; missing ids count as unanswered
})
report.total          # {"earned": ..., "possible": ..., "percent": ..., "passed": ...}
report.by_category    # per-category aggregates
report.by_section     # per-section aggregates
report.questions      # per-question QuestionResult rows
```

For interactive runs, `QuizSession` wraps the same machinery (seeded
shuffling, timing enforcement, attempt building):

```python
from quiz_engine import QuizSession

session = QuizSession(quiz, seed=42, shuffle_questions=True)
session.start()
while (q := session.current_question) is not None:
    session.submit(answer)          # grade + advance; enforces timing settings
report = session.get_report()
```

Other useful exports: `grade()` / `GradeResult` (single-question grading),
`build_report()` (aggregate custom results), `persist_attempt()` /
`list_attempts()` / `load_attempt()` (attempt history), `export_json()` /
`export_csv()` (file exports), and the v2 session-persistence helpers
`sessions_dir()` plus `QuizSession.state()` / `restore()` / `save()` /
`load()` (resumable sessions — see *Session features* above). P2 session
additions: `flag_question()` / `goto()` / `answered_question_ids()`
(flag-for-review + navigator) and `submit(..., confidence=...)`
(optional rating — all additive; defaults preserve v1).

## Project layout

```
quiz-engine/
├── pyproject.toml / requirements.txt   # packaging; runtime deps: jsonschema + web stack
├── design/                 # Architect-owned: blueprint.md, schema/, adr/, roadmap-v2.md
├── docs/operations.md      # DevOps-owned ops notes
├── qa/                     # QA-owned: test-plan.md, fixtures/ (response + malformed-quiz cases)
├── examples/
│   ├── sample_quiz.json    # covers all 8 question types
│   └── images/
├── src/quiz_engine/
│   ├── models.py           # Quiz, Question, ImageRef, QuestionType (models layer)
│   ├── loader.py           # JSON import; schema + cross-field + image validation
│   ├── graders.py          # per-type grading strategies (scoring layer)
│   ├── scoring.py          # QuestionResult, Report, aggregation, score_attempt
│   ├── session.py          # runner: order, timing, randomization, persistence
│   ├── export.py           # reporting layer: export + attempt persistence
│   ├── cli.py              # thin CLI: validate/run/history/export/review/serve
│   ├── web/                # v2 web frontend: app.py, templates/, static/ (htmx vendored)
│   └── schema/             # packaged copy of the JSON Schema contract
└── tests/                  # pytest suite (unit tests per layer + schema-sync guard)
```

## Design decisions

Where [blueprint §8](design/blueprint.md) left room ("names indicative;
Engineer finalizes"), these decisions were made and are recorded here:

1. **Single `Question` dataclass** with optional type-specific fields
   rather than a subclass per type (loader/serializer simplicity; graders
   dispatch on `type`).
2. **Packaged schema copy**: the library ships its own copy of
   `quiz.schema.json` so it is self-contained (ADR-004); a sync test
   prevents drift from the Architect's contract file.
3. **`total.passed: null`** when `pass_threshold` is omitted (no verdict),
   per blueprint §6.
4. **Grouping labels**: questions without category/section aggregate under
   `"Uncategorized"` / `"Unsectioned"` (§6 leaves the label open).
5. **Timing enforcement point**: in a terminal context, expiry is checked
   when the runner acts (at `submit()`); expired per-question submissions
   score 0, per-quiz expiry auto-finishes. Keeps the library deterministic
   and testable with an injected clock.
6. **Input flexibility**: graders accept option labels or 1-based indices,
   lists or delimited strings — one grader serves CLI, API, and future
   front-ends without adapters.

## Known limitations (v1)

- CSV export is per-question rows only (summaries live in the JSON report,
  per §6).
- v1 is image-only media — no audio/video question media (§7 OUT list);
  i18n deferred.
- Fill-in-the-blank grades each blank independently against the whole
  submitted entry for that blank (no cross-blank context).
- CLI output is plain terminal text (prettier output is a later
  enhancement, ADR-004).
- No multi-user concurrency or cross-device sync (ADR-001 tradeoff).
- The web frontend is single-user and local-only (no auth/multi-user);
  GUI/authoring tools, adaptive difficulty, and LMS integration remain
  out of scope (see `design/roadmap-v2.md`).

## Development & testing

```bash
pip install -r requirements-dev.txt -r requirements.txt
ruff check .        # lint (CI gate)
pytest             # 110 tests (CI gate)
```

The test suite covers every layer, including the blueprint §9 boundary
cases: multi-select partial credit (half-right), matching with
distractors, ordering `position` vs `kendall_tau`, numeric tolerance
exactly-at-boundary, fill-in-the-blank normalization, zero-weight
questions, timing expiry modes, seeded reproducibility, and a schema-sync
guard between the packaged copy and the design contract. Tests use an
injectable clock (`FakeClock`) for deterministic timing assertions and
seeded RNGs for shuffle reproducibility. Web-tier tests
(`tests/test_web.py`, `tests/test_ui_p2.py`, `tests/test_ui_p3.py`)
exercise the app factory over FastAPI's TestClient: route wiring,
session persistence across a simulated restart, all eight
question-type components, and the P1–P3 UI batch behaviors (progress
header, hint disclosure, resume banner, score bars, review filters,
keyboard layer, immediate feedback, navigator + flags, confidence
rating, theme preferences, metadata cards, print study sheet).

## Supporting documentation

- **Design:** [`design/blueprint.md`](design/blueprint.md) (architecture,
  question catalog, scoring model, CLI surface, acceptance criteria),
  [`design/schema/`](design/schema/) (contract + example),
  [`design/adr/`](design/adr/) (4 ADRs: local-first storage, versioned
  schema, scoring model, library+CLI), [`design/roadmap-v2.md`](design/roadmap-v2.md)
- **QA:** [`qa/test-plan.md`](qa/test-plan.md), [`qa/fixtures/`](qa/fixtures/)
  (response fixtures + malformed-quiz rejection cases)
- **Ops:** [`docs/operations.md`](docs/operations.md)