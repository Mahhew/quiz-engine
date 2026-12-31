# ADR-004: Library + CLI architecture, stdlib-first dependencies

**Status:** Accepted (proposed) · **Date:** 2026-12-31

## Context
The product must be reusable (importable as a library) and usable directly (a command people can run). v1 should stay lean and implementable by one Engineer.

## Decision
A Python library (`quiz_engine`, ≥ 3.11) owns all logic in layers: models → loading → scoring → reporting. A thin CLI (stdlib `argparse`, console script `quiz`) wraps it. The only required third-party runtime dependency is `jsonschema`; everything else is stdlib. Testing framework: pytest (Engineer's discretion on linters).

## Alternatives
- **Web app first**: better UX ceiling, but adds frontend stack, server, and hosting decisions with no v1 requirement.
- **Framework-heavy CLI (click/typer/rich)**: nicer output, more dependencies and surface area than v1 needs; can be adopted additively later since the CLI is a thin layer.
- **Zero-dependency hand-rolled validation**: avoids `jsonschema`, but reimplements well-solved validation logic — more code to write and test for no benefit.

## Tradeoffs
- (+) Core is testable without a UI; a web/GUI frontend can be added later without touching core.
- (+) Minimal dependency footprint ⇒ low cost, low lock-in, easy DevOps story.
- (−) v1 CLI output is plain terminal text; prettier output is a later enhancement, not a design constraint.