# Quiz Engine — Infra Recommendation: Stack Gate E5 (Web Frontend)

| | |
|---|---|
| **Status** | Recommendation for PM sign-off — input to Architect's `design/web-frontend.md` |
| **Owner** | DevOps |
| **Date** | 2026-12-31 |
| **Scope** | Infra / hosting / deployment angle on E5 (FastAPI+htmx vs static SPA) under the local-first constraint |

## 1. Recommendation

**FastAPI + htmx — endorsed from the infra standpoint.** This agrees with the
Architect's direction in `design/web-frontend.md` §1; this doc records the
infra/deployment rationale and the operational commitments that come with it.

### Why it wins on infra axes

| Axis | FastAPI + htmx | Static SPA |
|---|---|---|
| **Deployment surface** | One process (`quiz serve`, uvicorn) + JSON files on disk. No frontend build step, no Node toolchain, no artifact pipeline to maintain. | Static files are easy to serve, but Phase 1's server-side resumable sessions force a JSON API backend anyway — two components instead of one. |
| **Ops burden** | Zero database infra: quizzes, sessions, results are all plain JSON on disk. Backup/migration = copy the project dir. One runtime (Python) to monitor and version-pin. | Same file storage, plus a JS toolchain (bundler, lockfile, build cache) in CI and dev setup. |
| **Restart / recovery** | Server is stateless; all state lives in `sessions/` files → crash/refresh-safe; rollback = `git revert` + restart. | Browser-side state (with no backend) is lost on refresh; or the API gets built anyway. |
| **Scaling path** | Additive: same app behind a reverse proxy when hosting is ever needed; JSON API endpoints can be added later without rework. | Strongest raw hosting story, but overkill for a local-first, single-user v1. |
| **CI impact** | Existing pytest+ruff workflow extends by one app-boot smoke test; no new cache/build steps. | Adds npm install/build steps + caching to the pipeline. |

## 2. Serving model & config (commitments)

- **Command**: `quiz serve` (new CLI subcommand) → single uvicorn process.
- **Default bind**: `127.0.0.1:8000` — localhost-only by default (local-first
  security posture; no unexpected network exposure). Configurable:

  | Setting | Default | Env override |
  |---|---|---|
  | host | `127.0.0.1` | `QUIZ_HOST` |
  | port | `8000` | `QUIZ_PORT` |
  | quiz scan dir | project `examples/` | `QUIZ_QUIZ_DIR` |

- **Config precedence** (agreed with Architect, 2026-12-31): CLI flags
  (`--host`/`--port`/`--quiz-dir`) > env vars > defaults. Flags layer on top of
  the env overrides rather than replacing them.

- **Health**: `GET /healthz` for smoke checks (CI now; future monitoring).
- **Storage**: no new infra — quizzes as `*.json` on disk, sessions under
  `sessions/`, results under `results/` (Phase 1 layout). Backup = copy the dir.

## 3. Packaging & pipeline impact

- One pip artifact: existing `pyproject.toml` package + web deps added to
  `requirements.txt` (`fastapi`, `uvicorn[standard]`, `jinja2`); htmx **vendored**
  as a static file — no CDN runtime dependency, offline-safe.
- CI: add an app-boot smoke test (FastAPI `TestClient`: `GET /`, `/healthz`,
  start a session) to the existing pytest run — no workflow restructure needed.
- Deps validated installable/importable on Python 3.14 (the CI target) before
  this recommendation was filed.

## 4. Scaling path (local → hosted, later)

v1 stays local-first. If a hosted frontend is ever wanted (not now; no cost
committed): the same app runs behind a reverse proxy (caddy/nginx) on any small
host; file-based state is volume-mountable; an optional JSON API layer can be
added incrementally. No rework of the v2 frontend. Per charter §2/§8, a costed
proposal is required before any hosting spend.

## 5. Cost / vendor-lock-in flags (charter §2)

- **v1 infra cost: $0** — no cloud, no services, no accounts; fully offline operation.
- **Lock-in: none** — all proposed deps are OSS (FastAPI MIT, uvicorn MIT/BSD,
  Jinja2 BSD, htmx MIT vendored). No proprietary platform decisions at this gate.
- **Future (flagged, not committed)**: hosting, if ever needed, arrives as a
  costed proposal (small VPS/PaaS range, ~$5–10/mo) — PM approval required then.

## 6. Ops follow-ups (when `quiz serve` lands)

- Extend `docs/operations.md`: serving runbook (start/stop, port config), rollback
  (`git revert` + restart), health checks.
- QA access point for Phase 2 verification: `http://127.0.0.1:8000` after
  `quiz serve` (charter §11 — access info included in every verification assignment).