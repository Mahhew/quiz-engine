# QA artifacts — Quiz Engine

Purpose: quality gates for Quiz Engine. Everything needed to verify deliverables independently lives here.

Layout:
- `test-plan.md` — acceptance criteria + test-case matrix (v1.0, refined against blueprint v1.0)
- `fixtures/` — test input files (quiz JSON, images) used by executed cases; inventory + hand-computed expectations in `fixtures/README.md`
- `results/` — execution records: fixture, steps, expected vs observed, verdict
- `bugs/` — bug reports: repro steps, expected/actual, severity (blocker/major/minor/trivial), evidence

Conventions: /home/mahhew/projects/team-charter.md. Severity scale and sign-off rules per charter #13–14.