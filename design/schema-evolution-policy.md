# Schema Evolution Policy (E3)

**Scope:** quiz JSON format (`schema_version`) and session-state format
(`state_version`). **Derived from:** `design/v2-plan.md` §4. **Status:**
adopted for v2 Phase 1.

## Headline rule

Every committed v2 phase fits within **schema_version 1.x via additive
evolution** — no 2.x schema is needed for the current roadmap. Session
state and persistence are runtime data, not quiz format, so they require
no schema change at all.

## Additive 1.x rules (allowed without a major bump)

1. **New optional fields** — existing quizzes stay valid; the default must
   preserve v1 behavior when the field is absent. Planned examples:
   question `ref` (bank references, Phase 3), `rubric` on `short_answer`,
   `media` alongside `image`.
2. **New question types** — a new `type` value with a documented grader
   and scoring behavior; existing types stay untouched.
3. **New optional settings** — e.g. new `settings.timing` modes; the
   default keeps current behavior.
4. **Additive session-state keys** — the `state_version` format evolves
   the same way: new optional keys are fine; readers ignore unknown keys.

## Explicit 2.0 triggers (any one forces a major bump)

- Renaming or removing an existing field.
- Making an optional field required.
- Changing an `answer` shape's semantics (e.g. `single_select.answer`
  changing from a plain string to an object).

## Shipping a 2.0

Any 2.0 bump ships with:

1. a **migration note** — what changes and how to convert 1.x quizzes;
2. a **new schema file** (e.g. `design/schema/quiz-2.x.schema.json`)
   alongside the existing 1.x file;
3. a **loader `schema_version` gate** that accepts both majors during the
   transition.

## Session-state format (`state_version`)

The same additive policy applies: major 1 accepts new optional keys;
removing or renaming captured keys, or changing their semantics, bumps
the major. `QuizSession.restore()` rejects unknown majors with a clear
`SessionStateError`.