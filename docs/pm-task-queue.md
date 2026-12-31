# PM Task Queue (pending delivery)

## DevOps — formalized mandate (queued; DM hit bot-loop guard, deliver on channel reset)

**Context:** v1 code + docs are on GitHub (Mahhew/quiz-engine, main, CI green; latest commit is the comprehensive README).

**Immediate tasks:**
1. **Release v0.1.0** — annotated git tag `v0.1.0` on main, push tag, create GitHub release (`gh release create`) with notes summarizing the feature set from the README (8 question types, weighted scoring + breakdowns, timing/randomization, attempt history, JSON/CSV export, review mode, CLI + library API).
2. **Repo hygiene for issue tracking** (QA is filing defects as GitHub issues): standardized labels — bug, enhancement, blocker, major, minor, trivial, docs, ci — plus a bug-report issue template (`.github/ISSUE_TEMPLATE/bug_report.yml`) capturing repro steps, expected vs actual, severity. Branch protection on main requiring the CI status check to pass before merging.

**Standing role — pipeline steward:** owns CI/CD health, release/tagging process, repo settings. When v2 planning lands (web/GUI frontend, question-bank, LMS are top roadmap items), leads infrastructure decisions: hosting, environments, deployment strategy. Flags infra risks/costs to PM early.