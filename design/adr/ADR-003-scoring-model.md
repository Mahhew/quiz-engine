# ADR-003: Strategy-pattern scoring, normalized 0..1, partial credit

**Status:** Accepted (proposed) · **Date:** 2026-12-31

## Context
Eight question types with different answer shapes need consistent score aggregation (per question, per category, per section, weighted) and a report structure QA can verify arithmetically.

## Decision
Each question type maps a response to a **normalized correctness in [0, 1]** via a per-type strategy (see blueprint §3). Earned score per question = `points × weight × normalized`. Aggregates (total, by_category, by_section, pass/fail vs `pass_threshold`) are derived from question fields — no separate aggregation config. Partial credit where noted: multi_select (`partial` mode), fill_in_the_blank (per blank), matching (per pair), ordering (position or kendall_tau).

## Alternatives
- **All-or-nothing everywhere**: simpler, but wastes the partial-credit expectations of a "comprehensive" testing tool.
- **Ad-hoc scoring inside the CLI/reporting code**: faster short-term, but makes the scoring contract invisible and hard to test.
- **Configurable scoring formulas per quiz**: maximum flexibility, over-engineered for v1.

## Tradeoffs
- (+) One predictable formula; reports are arithmetically verifiable by hand (QA criterion §9.3).
- (+) New question types plug in as a strategy without touching aggregation.
- (−) Per-type rules must be documented precisely — the §3 catalog is the binding contract.
- (−) Normalized-then-weighted can surprise authors expecting raw points first; defaults (points=1, weight=1) keep the common case trivial.