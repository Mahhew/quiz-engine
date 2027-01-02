# Operations — quiz-engine (v1, local-first)

## Pipeline
- **CI**: GitHub Actions — `.github/workflows/ci.yml`. Runs `ruff check .` then
  `pytest` on every push and pull request. Python 3.14; dev deps pinned in
  `requirements-dev.txt` (pytest, ruff).
- **Local equivalent**: the commands in `CONTRIBUTING.md` → "Running tests
  locally" are identical to CI; a green local run predicts a green CI run.
- **Version control**: GitHub, repo `quiz-engine`; `main` is the stable branch.

## Environments & deployment (v1)
- Lean start per charter: a single dev environment — this workspace.
  No cloud infrastructure in v1.
- "Deploy" in v1 = code on `main` passing CI. There are no servers to manage yet.
- Staging/prod separation is added later on proposal + PM sign-off (charter §9).

## Local deployment (v2 — web frontend)
- **Service**: `quiz-engine.service` — systemd *user* unit
  (`~/.config/systemd/user/quiz-engine.service`), enabled at login,
  `Restart=on-failure`. Runs `.venv/bin/quiz serve --host 127.0.0.1 --port 8000`
  from `/home/mahhew/projects/quiz-engine` (quiz dir: `examples/`).
- **Operate**:
  - status: `systemctl --user status quiz-engine`
  - restart (e.g. after `git pull` + reinstall): `systemctl --user restart quiz-engine`
  - logs: `journalctl --user -u quiz-engine -f`
  - stop/disable autostart: `systemctl --user disable --now quiz-engine`
- **Upgrade path**: on `main`, `git pull && .venv/bin/pip install -r requirements.txt -e .`
  → run `pytest -q` + `ruff check .` (must stay green) → restart the service →
  `curl http://127.0.0.1:8000/healthz` must return `{"status":"ok"}`.
- **Rollback**: `git revert` the offending commit on `main`, reinstall, restart
  service (same rollback rules as v1 above).
- **Health signal**: `GET /healthz` on the bound host:port (defaults
  `127.0.0.1:8000`; overrides `QUIZ_HOST`/`QUIZ_PORT`/`QUIZ_QUIZ_DIR`).
- First production-equivalent (local) deployment: 2027-01-01, `main` @
  `32f0827` (PR #2 — web frontend + P1 UI batch), QA smoke verified
  (healthz, full 8-question-type session lifecycle, review/export/history).

## Rollback
- Code rollback: `git revert <commit>` on a topic branch → PR → merge.
  This keeps history and is safe on shared branches; avoid `git reset` on `main`.
- If a bad change lands on `main`: revert immediately, then re-land the
  feature properly through a PR.

## Secrets & config
- No secrets in the repo; `.gitignore` excludes local env files.
- Configuration is via environment variables; every variable introduced must be
  documented in this file (name, purpose, example value — never the real value).
- CI secrets (when needed): GitHub repo secrets via `gh secret set` —
  never committed values.

## Incident response (v1)
1. **Failing CI on `main`**: identify the offending commit (`gh run list`,
   `git log`), then revert or fix-forward the same day.
2. **Broken local environment**: recreate with
   `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`.
3. Anything with cost, vendor lock-in, or scope impact: escalate to PM before
   acting (charter §2).

## Monitoring
- v1 health signal = CI run history on GitHub Actions (`gh run list`).
- When a deployed surface exists, extend this section with logging/alerting.