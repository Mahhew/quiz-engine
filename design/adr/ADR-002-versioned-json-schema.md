# ADR-002: Versioned JSON Schema (draft 2020-12) as the format contract

**Status:** Accepted (proposed) · **Date:** 2026-12-31

## Context
Quiz files are hand-authored JSON. The system needs a machine-checkable contract so the Engineer can validate imports and QA can test rejection cases, and the format must evolve without breaking old quizzes.

## Decision
The quiz format is defined by `design/schema/quiz.schema.json` (JSON Schema draft 2020-12), accompanied by a validated example (`quiz.example.json`). Every quiz file carries `schema_version` (semver); this schema covers `1.x`. Breaking changes bump the major and ship a new schema file. Loaders reject unknown majors with a clear error.

## Alternatives
- **Prose-only spec**: fastest to write, but not checkable — validation rules would live only in code.
- **Code-first models (e.g., Pydantic) as the sole contract**: precise, but the contract is invisible to non-Python tooling and harder to version externally.
- **YAML + schema**: same benefits, but JSON's schema ecosystem and the stated "JSON files" requirement favor JSON.

## Tradeoffs
- (+) Language-agnostic contract; mature tooling (`jsonschema`); explicit versioning story.
- (+) Schema-checkable rules are declarative; cross-field rules are documented loader checks.
- (−) JSON Schema is more verbose than code-first models.
- (−) One required runtime dependency (`jsonschema`) — pure-Python, MIT, no lock-in; flagged to PM per convention (no cost impact).