# Implementation Brief — Phase 2: Web Frontend (`quiz serve`)

| | |
|---|---|
| **From** | Architect → Engineer |
| **Status** | Ready to build — stack gate signed off by PM (FastAPI + htmx) |
| **Date** | 2026-12-31 |
| **Sources** | `design/web-frontend.md` (approved design), `design/v2-plan.md` §2 Phase 2, `design/blueprint.md` |
| **Hard constraints** | Local-first (single process, no cloud, plain JSON on disk); WCAG 2.1 AA accessibility exit criteria; v1 behavior + schema 1.x unchanged |

## Goal

`quiz serve` launches a local FastAPI + htmx web app over the existing `quiz_engine` library: 4 screens, one runner component per question type, server-side session persistence (refresh/restart resumes exactly), accessible by construction. The web tier renders and handles forms only — **no scoring, timing, or session logic is reimplemented in the web layer** (parity rule).

## Build sequence

### Step 1 — Serving foundation (`quiz serve`)
- New `serve` subcommand in `cli.py`: `quiz serve [quiz-dir-or-file] [--host --port]`; defaults localhost (port TBD in Open slots).
- New `quiz_engine/web/` package: `app.py` (FastAPI), `templates/` (Jinja2), `static/` with **htmx vendored locally** (`htmx.min.js` + CSS — no CDN runtime dependency).
- `requirements.txt`: add `fastapi`, `uvicorn`, `jinja2` (PM-approved; all OSS).
- Local-first: single process, binds localhost by default, zero external/cloud calls.
- **Accept:** `quiz serve` starts from a directory containing quiz JSON; `GET /` renders the quiz list; all v1 CLI commands still work.

### Step 2 — Session lifecycle wiring (server-side state)
- Routes → library mapping:

| Route | Method | Library call |
|---|---|---|
| `/sessions` | POST | `QuizSession(quiz, …)` → `.start()` → `.save()` → redirect to runner |
| `/sessions/{id}` | GET | `QuizSession.load(quiz, id)` → runner fragment |
| `/sessions/{id}/answer` | POST | `session.submit(answer)` → `.save()` → next-question fragment (htmx swap) or review if finished |
| `/sessions/{id}/finish` | POST | `session.finish()` → `.save()` → `persist_attempt(report, quiz)` → review fragment |
| `/sessions/{id}/review` | GET | `session.get_report()` / `load_attempt` |
| `/sessions/{id}/export` | GET | `export.py` (json/csv) |

- Session state lives server-side via the Phase 1 API; **`save()` after every submit/finish** so refresh or restart resumes exactly (same id, order, RNG position, progress, timing budget — `restore()` guarantees this).
- Home screen shows **Resume** when an open session exists under `sessions/`.
- **Accept:** start → answer → refresh → identical question/order/timing budget; finish persists the attempt; export works from a web session.

### Step 3 — Screens + 8 runner components
- **4 screens:** Home/quiz list (Start/Resume) · Runner (one question at a time, progress + timing) · Review (given vs expected + explanation/hint) · History (`list_attempts`).
- **One component per question type** (semantic HTML; presentation order from `session.display_options()` / `display_rights()` so CLI and web stay consistent):

| Type | Component |
|---|---|
| `single_select` | Radio group in `<fieldset>`/`<legend>` (legend = prompt) |
| `multi_select` | Checkboxes in `<fieldset>`/`<legend>` + partial-credit note |
| `true_false` | Two radios (True/False) |
| `fill_in_the_blank` | One labeled text input per `{{blank}}` (Blank 1..N) |
| `short_answer` | Text input |
| `matching` | Per-pair `<select>` of right-side choices (keyboard-friendly; no drag required) |
| `ordering` | List with **move up/down buttons** (keyboard-accessible; drag optional, never drag-only) |
| `numeric` | `<input type="number">` |

- **Accept:** all 8 types render and submit; timing displays per quiz settings; review shows explanation + hint.

### Step 4 — Accessibility exit criteria (WCAG 2.1 AA)
- Semantic landmarks (`header`/`nav`/`main`), skip-to-content link, one `<h1>` per screen.
- Every question: `<fieldset>` + `<legend>` (prompt); every input explicitly labeled.
- **Keyboard-only fully operable**, logical tab order; **focus moves to the new question heading on every htmx swap**.
- Question region is `aria-live="polite"` (screen readers announce each new question).
- Render `image.alt`; missing-image policy degrades to a text note, never a broken-image-only signal.
- **No color-only signaling:** review uses icon **and** word (✓ Correct / ✗ Incorrect).
- Timing: visible countdown with sufficient contrast; expiry communicated in text, not animation alone.
- **Accept:** keyboard-only pass + screen-reader spot-check; QA derives test cases from this list.

### Step 5 — Parity + regression guardrails
- Web layer owns only HTML rendering, htmx swap targets, and form handling; scoring (`graders.py`/`scoring.py`), timing + randomization (`session.py`), loading (`loader.py`), export (`export.py`) stay in the library.
- **No quiz-schema changes** — session state is runtime data; quiz format remains 1.x.
- **Accept:** v1 test suite green; new tests for routes + session wiring; README/docs updated to reflect the shipped surface (charter documentation rule).

## Open slots — DevOps infra input (fold in as it lands)

Workspace checked: no DevOps infra artifacts yet. These slots are deliberately open; their input is infra mechanics only and does **not** change the library/session design:
1. **Serving model + port/config surface** — default assumption: `--host`/`--port` flags, localhost:8000. Adjust if DevOps proposes env/config-file conventions.
2. **Packaging** — single-artifact run mechanics for `quiz serve` (one process, no cloud).
3. **Dir layout** — confirm `sessions/` + `results/` beside the quiz file on disk.

If DevOps input conflicts with the local-first constraint (single process, no cloud dependency), escalate to PM before building against it.

## Flags for PM

- **None new.** Dependencies (`fastapi`, `uvicorn`, `jinja2`, vendored htmx) and scope already signed off.
- **Conditional flag only:** if DevOps packaging requires a daemon/service model beyond a single local process, that becomes a scope item to surface before implementation.

## Definition of done (Phase 2)

`quiz serve` starts the app · 4 screens live · all 8 question-type components working · session persistence across refresh/restart · JSON/CSV export from web · WCAG 2.1 AA exit criteria met (keyboard-only + screen-reader spot-check) · v1 regression suite green · docs current.