# ADR-001: Local-first, file-based storage

**Status:** Accepted (proposed) · **Date:** 2026-12-31

## Context
Quiz Engine is a personal/study testing tool. Requirements call for Python, JSON-imported quizzes, and GitHub version control — no infrastructure exists or was requested.

## Decision
Quizzes are plain JSON files on disk; question images live beside them (relative paths). Attempt history is append-only JSON records under a `results/` directory next to each quiz file. No database, no network service in v1.

## Alternatives
- **SQLite** for quizzes/history: adds a schema-migration concern and an opaque binary format for little gain at this scale.
- **Cloud/LMS backend**: enables multi-user and analytics but brings hosting cost, auth, and vendor lock-in — unjustified for v1.
- **YAML** for quiz files: friendlier to hand-edit, but JSON Schema tooling and JSON's ubiquity win; YAML can be an import adapter later.

## Tradeoffs
- (+) Zero infrastructure, fully portable, git-diffable, offline.
- (+) Fits the GitHub requirement naturally (files are the repo content).
- (−) No multi-user concurrency or cross-device sync in v1; scale ceiling ~hundreds of quizzes per machine — acceptable for the stated use case.