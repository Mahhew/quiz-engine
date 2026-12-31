# Quiz Engine — Web Frontend Design (v2 Phase 2)

| | |
|---|---|
| **Status** | Draft for PM review — planning only; no code, no v1 blueprint/schema changes |
| **Owner** | Architect |
| **Date** | 2026-12-31 |
| **Baseline** | v0.1.0 released; Phase 1 delivered (session state capture/restore + resumable `sessions/` persistence, QA 24/24). Grounded in `session.py`, `loader.py`, `scoring.py`, `export.py`, `cli.py` |
| **Sources** | `design/v2-plan.md` §2 Phase 2 + E5, `design/blueprint.md` ADR-004 (frontend-agnostic), `design/roadmap-v2.md` §2.1–2.2 |

## 1. Stack-gate decision (E5): **FastAPI + htmx** (server-rendered, minimal JS)

**Recommendation:** build the web tier as a **FastAPI + htmx** server-rendered app, launched by a new `quiz serve` CLI command. This is the direction; the static-SPA alternative is rejected for v2 (rationale below), though the recommendation is explicitly *additive-friendly* — an SPA can be layered on later without rework if interaction richness demands it.

### 1.1 Tradeoffs vs the static SPA

| Axis | **FastAPI + htmx (recommended)** | Static SPA (single HTML/JS app) |
|---|---|---|
| **Complexity** | Medium. One Python runtime (same language as the library); htmx does interactivity via HTML-over-the-wire; Jinja2 templates. No separate frontend build toolchain. | The app is simple to *serve*, but a no-backend SPA must **reimplement quiz loading/scoring/session in JS** — or grow a JSON API, at which point it converges to the recommended option plus a JS layer. |
| **Accessibility** | Strong. Server-rendered HTML is naturally semantic and keyboard-friendly; htmx partial swaps need `aria-live` + focus management (handled in §3), but the baseline is sound. | Depends entirely on the JS framework; rich interactions (drag-ordering, pair-matching) are easy to get wrong for keyboard/screen-reader users. More room to miss WCAG. |
| **Local-first (no cloud)** | Fits. `quiz serve` runs one local process reading plain JSON from disk; works fully offline. | A static app can be opened from files, but session state then needs `localStorage` or a backend; `file://` fetch of local JSON hits CORS. Weaker fit for resumable sessions. |
| **Deployment simplicity** | Single process (`quiz serve`), same runtime as the library; DevOps packages one artifact. No frontend build step. | Very simple to host (static files) — but only if you accept losing in-process library reuse (see next row). |
| **Library / session-API reuse** | **Excellent — the deciding factor.** The web tier imports `quiz_engine` directly and calls the Phase 1 session API in-process (`QuizSession`, `state()/restore()/save()/load()`, `display_options()/display_rights()`). No serialization boundary to build or maintain; the parity rule (scoring/timing stays in the library) is satisfied trivially. | Weak unless an API layer is added — and then you've built most of the recommended option anyway, plus a JS client to keep in sync. |

### 1.2 Rationale

The v1 library was deliberately built frontend-agnostic (ADR-004), and Phase 1 added exactly the hooks a web tier needs (`state()/restore()` for capture, `save()/load()` for resumable persistence under `sessions/`). FastAPI+htmx **reuses that API in-process** rather than re-deriving it across a JSON boundary, keeps a single Python runtime (one test surface, one package for DevOps), and gives a naturally accessible server-rendered baseline. The static SPA's advantages (richer client interaction, offline file-open) don't outweigh the reuse + accessibility + simplicity story for a local-first, single-user v2.

### 1.3 When this decision would flip

If v2 later needs heavy client-side interactivity (e.g., free-form drag boards, real-time collaborative editing) or a true offline-file-only mode, evolve toward **SPA + JSON API**. Note this converges to the recommended stack *plus a JS layer* — so FastAPI+htmx is the right foundation either way, and the gate is not a dead end.

### 1.4 Cost / vendor-lock-in note (flagged per convention)

All proposed components are open source with no cost and no lock-in: **FastAPI** (MIT), **htmx** (MIT), **Jinja2** (BSD), **uvicorn** (MIT/BSD). To honor local-first, **vendor htmx + its CSS locally** (no CDN runtime dependency). This adds modest new runtime deps to `requirements.txt` (currently just `jsonschema`) — flagged as a scope note, not a cost concern.

## 2. Frontend architecture

### 2.1 Pages / screens

1. **Home / quiz list** — browse available quizzes (scanned from disk); each row shows title, question count, and **Start** or **Resume** (Resume appears when an open session exists in `sessions/`).
2. **Quiz runner** — one question at a time, driven by the session; progress + timing display; per-type input (see §2.2).
3. **Review / results** — score breakdown (total, by category, by section) + per-question given-vs-expected with explanation/hint.
4. **(Optional) History** — list past attempts per quiz (reuses `list_attempts`).

### 2.2 Components (one runner fragment per question type)

All built on semantic HTML + the session's presentation helpers so CLI and web stay behaviorally consistent:

| Type | Component | Notes |
|---|---|---|
| `single_select` | Radio group in a `<fieldset>`/`<legend>` (legend = prompt) | Options from `session.display_options(q)` |
| `multi_select` | Checkboxes in a `<fieldset>`/`<legend>` | Same option source; partial-credit note shown |
| `true_false` | Two radios (True/False) | |
| `fill_in_the_blank` | One labeled text input per `{{blank}}` (Blank 1..N) | Count from prompt |
| `short_answer` | Text input | |
| `matching` | Per-pair `<select>` of right-side choices | Choices from `session.display_rights(q)`; keyboard-friendly (no drag required) |
| `ordering` | List with **move up/down buttons** (keyboard-accessible) | Optional drag on top, never drag-only |
| `numeric` | `<input type="number">` | |

### 2.3 How the frontend consumes quiz JSON + session API

The web tier is a **thin htmx/HTML layer over the library** — no scoring or session logic is reimplemented. Routes map directly onto existing modules:

| Route | Method | Library call | Returns |
|---|---|---|---|
| `/` | GET | `load_quiz` over a scanned quiz dir | Home: quiz list (Start/Resume) |
| `/sessions` | POST | `QuizSession(quiz, seed=…, …)` → `.start()` → `.save()` | Redirect to `/sessions/{id}` |
| `/sessions/{id}` | GET | `QuizSession.load(quiz, id)` (or `restore`) | Runner fragment (current question) |
| `/sessions/{id}/answer` | POST | `session.submit(answer)` → `.save()` | Next-question fragment (htmx swap) **or** review fragment if finished |
| `/sessions/{id}/finish` | POST | `session.finish()` → `.save()` → `persist_attempt(report, quiz)` | Review fragment |
| `/sessions/{id}/review` | GET | `session.get_report()` / `load_attempt` | Review screen |
| `/sessions/{id}/export` | GET | `export.py` (json/csv) | Exported file |

**State model:** session state lives **server-side** via the Phase 1 API; the browser is essentially stateless. Each `submit`/`finish` calls `session.save()` (atomic write under `sessions/`), so a refresh or restart resumes exactly where the session left off — same id, order, RNG position, progress, and remaining timing budget (`restore()` guarantees this). Timing enforcement stays in `session.py` (injected clock); the web tier only *displays* the countdown.

### 2.4 Library reuse boundary (parity rule)

- **Stays in the library:** question models, loading/validation, grading (`graders.py`), scoring/aggregation (`scoring.py`), session lifecycle + randomization + timing (`session.py`), export (`export.py`).
- **Web tier owns only:** HTML rendering, htmx swap targets, and form handling. It must not duplicate scoring or session logic — this keeps CLI and web consistent by construction.

## 3. Accessibility (WCAG 2.1 AA targets)

Accessibility is an exit criterion for Phase 2, not an afterthought (v2 plan §1):

- **Semantic structure:** landmarks (`header`/`nav`/`main`), a skip-to-content link, one `<h1>` per screen.
- **Question grouping:** every question is a `<fieldset>` with `<legend>` = prompt; every input has an explicit `<label>`.
- **Keyboard-only:** fully operable without a mouse. Ordering uses move up/down buttons (not drag-only); matching uses `<select>` (not drag-only). Logical tab order.
- **htmx partial-swap a11y:** the question region is an `aria-live="polite"` region so screen readers announce each new question; **focus management** moves focus to the new question heading on every swap (otherwise keyboard users lose their place).
- **Media:** render `image.alt`; missing-image policy (`on_missing_image=warn`) degrades to a text note, never a broken-image-only signal.
- **No color-only signaling:** review correct/incorrect uses an icon **and** a word (✓ Correct / ✗ Incorrect), not color alone.
- **Timing:** visible countdown with sufficient contrast; expiry is communicated in text, not animation alone.
- **QA hooks:** keyboard-only pass + screen-reader spot-check are part of the Phase 2 exit criteria.

## 4. Scope & flags for PM

- **In (v2 frontend):** quiz list, runner (all 8 types), review, export, resumable sessions, accessibility baseline above.
- **Out (deferred, no cost/lock-in):** user accounts/auth (belongs to the later LMS/accounts roadmap item), multi-user concurrency, theming/i18n of the UI chrome.
- **Flagged:** new runtime deps (`fastapi`, `uvicorn`, `jinja2`; htmx vendored) — all OSS, no cost, no lock-in; modest addition to `requirements.txt`. No vendor decisions required at this gate.
- **DevOps coordination:** infra side (serving model, port/config, packaging of `quiz serve`) is being evaluated by DevOps in parallel; this design commits to a **single local process, no cloud dependency**.