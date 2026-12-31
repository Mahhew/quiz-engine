# Quiz Engine

Comprehensive quiz/testing software in Python. Quizzes are authored as JSON
files (with image references), run interactively or programmatically, graded
with weighted scoring and score breakdowns, and persisted as append-only
attempt records. Built from the Architect's design blueprint
(`design/blueprint.md`, v1.0) and its JSON Schema contract
(`design/schema/quiz.schema.json`, draft 2020-12).

**Status:** v0.1.0 — implementation complete against blueprint v1; tested
locally and in CI (ruff + pytest, Python 3.14).

## Features

- **8 question types** (blueprint §3): `single_select`, `multi_select`,
  `true_false`, `fill_in_the_blank`, `short_answer`, `matching`, `ordering`,
  `numeric`
- **Weighted scoring**: `earned = points × weight × normalized_correctness`,
  with partial credit where the type supports it (multi-select partial
  mode, per-blank fill-in-the-blank, per-pair matching, position or
  Kendall-tau ordering)
- **Score breakdowns**: total, `by_category`, `by_section`, per question;
  pass/fail against `settings.pass_threshold` (omitted ⇒ no verdict)
- **Import & validation**: JSON Schema (draft 2020-12) + cross-field rules
  + image-existence checks per the `on_missing_image` policy; versioned via
  `schema_version` (1.x supported, unknown majors rejected)
- **Session runner**: question/option shuffling (seeded, reproducible),
  timing modes `none` / `per_question` / `per_quiz`
- **Attempt history**: append-only JSON records under `results/` beside
  each quiz file (ADR-001); `quiz history` lists past attempts
- **Export & review**: full JSON report, flat CSV table, and a review mode
  showing given vs expected + explanations + hints

## Quick start

```bash
cd quiz-engine
pip install -r requirements.txt          # runtime: jsonschema
pip install -e ".[dev]"                  # optional dev install

quiz validate examples/sample_quiz.json
quiz run examples/sample_quiz.json --seed 42     # interactive; persists attempt
quiz history examples/sample_quiz.json           # past attempts
quiz export <attempt-id> --quiz examples/sample_quiz.json --format csv --out r.csv
quiz review <attempt-id> --quiz examples/sample_quiz.json
```

Without installing: `PYTHONPATH=src python3 -m quiz_engine.cli ...` (the
pytest config sets `pythonpath = ["src"]` automatically).

## Programmatic API (library-first, ADR-004)

```python
from quiz_engine import load_quiz, score_attempt

quiz = load_quiz("examples/sample_quiz.json")   # validates schema + images
report = score_attempt(quiz, {
    "q1": "Mars",
    "q2": ["metre", "second", "kilogram"],
    "q3": True,
    ...
})
report.total          # {"earned": ..., "possible": ..., "percent": ..., "passed": ...}
report.by_category    # per-category aggregates
report.by_section     # per-section aggregates
report.questions      # per-question QuestionResult rows
```

For interactive use, `QuizSession` wraps the same machinery:

```python
from quiz_engine import QuizSession

session = QuizSession(quiz, seed=42, shuffle_questions=True)
session.start()
while (q := session.current_question) is not None:
    session.submit(answer)          # grade + advance; enforces timing settings
report = session.get_report()
```

## Quiz file format

Top level (no wrapper object):

```json
{
  "schema_version": "1.0.0",
  "id": "my-quiz",
  "title": "My Quiz",
  "description": "optional",
  "author": "optional",
  "settings": {
    "shuffle_questions": false,
    "shuffle_options": false,
    "random_seed": null,
    "pass_threshold": 0.6,
    "timing": { "mode": "per_quiz", "seconds": 600 },
    "on_missing_image": "warn"
  },
  "questions": [ ... ]
}
```

The authoritative contract is `design/schema/quiz.schema.json` (the
Architect's file; a synced copy ships inside the package —
`tests/test_schema_sync.py` guards drift). Common question fields: `id`,
`type`, `prompt`, `points` (default 1), `weight` (default 1, may be 0),
`category`, `section`, `tags`, `difficulty`, `image` (`{src, alt}`),
`hint`, `explanation`. Per-type payloads and defaults: see the schema and
`examples/sample_quiz.json` (one question of each type).

Image `src` paths resolve **relative to the quiz file's directory** —
quizzes stay portable when moved (blueprint §5).

## Scoring rules (blueprint §6, ADR-003)

- Per question: `earned = points × weight × normalized`,
  `normalized ∈ [0, 1]` per type (strategy pattern in `graders.py`).
- Aggregates are derived from question fields — no separate config:
  `total`, `by_category`, `by_section`; `passed` compares total percent
  against `pass_threshold` (omitted ⇒ `passed: null`, no verdict).
- Partial credit: multi-select (`scoring.mode: partial`),
  fill-in-the-blank (per blank), matching (per pair), ordering
  (`position` or `kendall_tau`).
- Text matching normalizes case/whitespace; fill-in-the-blank additionally
  strips trailing punctuation. Numeric tolerance is inclusive
  (exactly-at-tolerance = correct).

## Project layout

```
quiz-engine/
├── pyproject.toml / requirements.txt   # packaging; runtime dep: jsonschema
├── design/                 # Architect-owned: blueprint.md, schema/, adr/
├── docs/operations.md      # DevOps-owned ops notes
├── qa/                     # QA-owned test plan + baseline
├── examples/sample_quiz.json + images/
├── src/quiz_engine/
│   ├── models.py           # Quiz, Question, QuestionType (models layer)
│   ├── loader.py           # JSON import, schema + cross-field validation
│   ├── graders.py          # per-type grading strategies (scoring layer)
│   ├── scoring.py          # QuestionResult, Report, aggregation
│   ├── session.py          # runner: order, timing, randomization
│   ├── export.py           # reporting layer: export + attempt persistence
│   ├── cli.py              # thin CLI: validate/run/history/export/review
│   └── schema/             # packaged copy of the JSON Schema contract
└── tests/                  # pytest suite (unit tests per layer)
```

## Development

```bash
pip install -r requirements-dev.txt -r requirements.txt
ruff check .        # lint (CI gate)
pytest             # tests (CI gate)
```

Tests use an injectable clock (`FakeClock`) for deterministic timing
assertions and seeded RNGs for shuffle reproducibility.

## Recorded design decisions (Engineer interpretations)

Where the blueprint left room, these decisions were made and are recorded
here (blueprint §8: "names indicative; Engineer finalizes"):

1. **Single `Question` dataclass** with optional type-specific fields
   rather than a subclass per type (loader/serializer simplicity;
   graders dispatch on `type`).
2. **Packaged schema copy**: the library ships its own copy of
   `quiz.schema.json` so it is self-contained (ADR-004); a sync test
   prevents drift from the Architect's contract file.
3. **`total.passed: null`** when `pass_threshold` is omitted (no verdict),
   per §6.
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
- v1 is image-only media (no audio/video — §7 OUT list); i18n deferred.
- CLI output is plain terminal text (prettier output is a later
  enhancement, ADR-004).
- No multi-user concurrency or cross-device sync (ADR-001 tradeoff).