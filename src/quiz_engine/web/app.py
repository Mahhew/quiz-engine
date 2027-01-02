"""FastAPI application factory for `quiz serve` (v2 Phase 2).

Local-first, single process: the web tier renders HTML and handles forms
only — every scoring/timing/session decision delegates to the
``quiz_engine`` library (parity rule). Session state lives server-side via
the Phase 1 API; ``save()`` runs after every step so a refresh or restart
resumes exactly (``QuizSession.load()``).
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ..export import (
    export_csv,
    export_json,
    list_attempts,
    load_attempt,
    persist_attempt,
    results_dir,
    sessions_dir,
)
from ..loader import QuizLoadError, load_quiz
from ..models import Question, Quiz
from ..session import QuizSession

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_QUIZ_DIR = "examples"

logger = logging.getLogger(__name__)


def create_app(quiz_dir: str | Path = DEFAULT_QUIZ_DIR) -> FastAPI:
    """Build the Quiz Engine web app over a quiz directory (or single file)."""
    app = FastAPI(title="Quiz Engine")
    root = Path(quiz_dir)
    app.state.quiz_root = root
    # In-memory session registry; every miss falls back to disk, so a
    # server restart resumes sessions via the Phase 1 save()/load() API.
    app.state.sessions: dict[str, QuizSession] = {}
    # Memoized choice presentation per (session_id, question_id) so a
    # refresh never re-shuffles options (parity with a single CLI pass).
    app.state.presentation: dict[tuple[str, str], dict[str, list[str]]] = {}

    web_dir = Path(__file__).parent
    app.mount("/static", StaticFiles(directory=web_dir / "static"), name="static")
    templates = Jinja2Templates(directory=web_dir / "templates")
    app.state.templates = templates

    # ------------------------------------------------------------ discovery

    def quiz_paths() -> list[Path]:
        if root.is_file():
            return [root]
        return sorted(root.glob("*.json"))

    def discover() -> list[dict[str, Any]]:
        """Home-screen entries: one per quiz JSON, with resume state."""
        entries = []
        for path in quiz_paths():
            try:
                quiz = load_quiz(path)
            except QuizLoadError as exc:  # an invalid file degrades, never crashes
                entries.append({
                    "name": path.stem,
                    "path": path.name,
                    "error": str(exc),
                })
                continue
            entries.append({
                "quiz": quiz,
                "path": path.name,
                "resume": latest_open_session(quiz),
                "stats": quiz_card_stats(quiz),
            })
        return entries

    def latest_open_session(quiz: Quiz) -> dict[str, Any] | None:
        """Most recently touched unfinished session beside the quiz, if any.

        Returns id + progress (answered/total/percent) from the runtime
        session state for the home-screen resume banner (UI-03).
        """
        directory = sessions_dir(quiz)
        if not directory.is_dir():
            return None
        best: tuple[float, dict[str, Any]] | None = None
        for path in directory.glob("*.json"):
            try:
                state = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue  # malformed session files are skipped, not fatal
            if state.get("finished"):
                continue
            stamp = path.stat().st_mtime
            order = state.get("question_order") or []
            answered = state.get("index", 0)
            total = len(order) or len(quiz.questions)
            info = {
                "id": state.get("session_id", path.stem),
                "answered": answered,
                "total": total,
                "pct": round(100 * answered / total) if total else 0,
            }
            if best is None or stamp > best[0]:
                best = (stamp, info)
        return best[1] if best else None

    def resolve_session(session_id: str) -> QuizSession | None:
        """Live session, or a disk-resumed one (restart-safe)."""
        session = app.state.sessions.get(session_id)
        if session is not None:
            return session
        for path in quiz_paths():
            try:
                quiz = load_quiz(path)
            except QuizLoadError:
                logger.debug("skipping unloadable quiz file: %s", path)
                continue
            if (sessions_dir(quiz) / f"{session_id}.json").is_file():
                session = QuizSession.load(quiz, session_id)
                app.state.sessions[session_id] = session
                return session
        return None

    # ------------------------------------------------------- presentation

    def presentation(session: QuizSession, question: Question) -> dict[str, list[str]]:
        """Choice/right-side presentation via the session's display
        helpers, memoized per question (CLI/web parity, stable refresh)."""
        key = (session.session_id, question.id)
        if key not in app.state.presentation:
            data: dict[str, list[str]] = {}
            t = question.type.value
            if t in ("single_select", "multi_select", "ordering"):
                data["options"] = session.display_options(question)
            if t == "matching":
                data["rights"] = session.display_rights(question)
            app.state.presentation[key] = data
        return app.state.presentation[key]

    def timing_text(session: QuizSession) -> str | None:
        """Text countdown for the runner (display only; enforcement stays
        in session.py). None when the quiz has no timing limit."""
        quiz = session.quiz
        if quiz.timing_mode == "none" or not quiz.timing_seconds:
            return None
        if quiz.timing_mode == "per_quiz":
            remaining = session.time_remaining()
            if remaining is None:
                return None
            return f"Time remaining: {max(0.0, remaining):.0f}s"
        # per_question: remaining budget from the captured timing state.
        elapsed = session.state()["timing"].get("question_elapsed")
        if elapsed is None:
            return f"Time limit: {quiz.timing_seconds:g}s per question"
        remaining = quiz.timing_seconds - elapsed
        return f"Time for this question: {max(0.0, remaining):.0f}s"

    def runner_context(
        request: Request, session: QuizSession
    ) -> dict[str, Any]:
        """Context for the runner screen / question-region fragment."""
        quiz = session.quiz
        question = session.current_question
        ctx: dict[str, Any] = {
            "quiz": quiz,
            "session": session,
            "question": question,
            "position": session._index + 1 if question else len(quiz.questions),
            "total": len(quiz.questions),
            "timing_text": timing_text(session) if question else None,
            "presentation": presentation(session, question) if question else {},
            "blank_count": (
                question.prompt.count("{{blank}}") or 1 if question else 1
            ),
            "image_ok": bool(
                question and question.image
                and quiz.image_dir
                and (quiz.image_dir / question.image.src).is_file()
            ),
            "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
        }
        return ctx

    # ------------------------------------------------------------- routes

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> Response:
        return templates.TemplateResponse(request, "home.html", {
            "quizzes": discover(),
            "quiz_dir": str(root),
            "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
        })

    @app.post("/sessions")
    def create_session(
        request: Request,
        quiz: str = Form(...),
        seed: str = Form(""),
    ) -> Response:
        quiz_path = Path(quiz)
        if not quiz_path.is_absolute():
            quiz_path = root / quiz_path
        try:
            loaded = load_quiz(quiz_path)
        except QuizLoadError as exc:
            return HTMLResponse(f"Cannot load quiz {quiz!r}: {exc}", status_code=400)
        try:
            seed_value = int(seed) if seed.strip() else None
        except ValueError:
            seed_value = None  # a non-numeric seed degrades to quiz default
        session = QuizSession(loaded, seed=seed_value)
        session.start()
        session.save()
        app.state.sessions[session.session_id] = session
        return RedirectResponse(f"/sessions/{session.session_id}", status_code=303)

    @app.get("/sessions/{session_id}", response_class=HTMLResponse)
    def runner(request: Request, session_id: str) -> Response:
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        if session.current_question is None and not session.is_finished:
            # Edge: a restored-but-unstarted session begins on view.
            session.start()
            session.save()
        if session.is_finished:
            return RedirectResponse(
                f"/sessions/{session_id}/review", status_code=303
            )
        return templates.TemplateResponse(
            request, "runner.html", runner_context(request, session)
        )

    @app.post("/sessions/{session_id}/answer")
    async def answer(request: Request, session_id: str) -> Response:
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        form = await request.form()
        question = session.current_question
        if question is None:
            return HTMLResponse(
                "Session is finished — no current question to answer.",
                status_code=409,
            )
        given = _parse_answer(question, form)
        confidence = form.get("confidence")
        if confidence not in ("low", "med", "high"):
            confidence = None  # absent/empty/unknown degrades to "no rating"
        result = session.submit(given, confidence=confidence)
        session.save()  # every step persists: refresh/restart resumes exactly
        if (session.quiz.feedback_mode == "immediate"
                and not session.is_finished):
            # UI-07 practice mode: grade + explanation before continuing.
            return templates.TemplateResponse(
                request, "partials/feedback_panel.html", {
                    **runner_context(request, session),
                    "question": question,  # the question just answered
                    "given": given,        # submitted answer (re-display)
                    "grade": result,
                    "position": session._index,  # reviewed-question number
                }
            )
        if session.is_finished:
            report = session.get_report()
            persist_attempt(report, session.quiz)
            record = report.to_dict()
            qmap = {q.id: q for q in session.quiz.questions}
            categories, difficulties = _filter_options(session.quiz)
            return templates.TemplateResponse(
                request, "partials/review_region.html", {
                    "quiz": session.quiz,
                    "session": session,
                    "record": record,
                    "question_map": qmap,
                    "filtered_rows": _filter_rows(
                        record["questions"], qmap, "all", "all", "all"
                    ),
                    "categories": categories,
                    "difficulties": difficulties,
                    "filter_url": f"/sessions/{session.session_id}/review",
                    "position": len(session.quiz.questions),
                    "total": len(session.quiz.questions),
                    "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
                }
            )
        return templates.TemplateResponse(
            request, "partials/question_region.html",
            runner_context(request, session),
        )

    @app.post("/sessions/{session_id}/finish")
    def finish(request: Request, session_id: str) -> Response:
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        report = session.finish()
        session.save()
        persist_attempt(report, session.quiz)
        record = report.to_dict()
        qmap = {q.id: q for q in session.quiz.questions}
        categories, difficulties = _filter_options(session.quiz)
        return templates.TemplateResponse(
            request, "partials/review_region.html", {
                "quiz": session.quiz,
                "session": session,
                "record": record,
                "question_map": qmap,
                "filtered_rows": _filter_rows(
                    record["questions"], qmap, "all", "all", "all"
                ),
                "categories": categories,
                "difficulties": difficulties,
                "filter_url": f"/sessions/{session.session_id}/review",
                "position": len(session.quiz.questions),
                "total": len(session.quiz.questions),
                "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
            }
        )

    @app.get("/sessions/{session_id}/review", response_class=HTMLResponse)
    def review(
        request: Request,
        session_id: str,
        verdict: str = "all",
        category: str = "all",
        difficulty: str = "all",
    ) -> Response:
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        if not session.is_finished:
            return RedirectResponse(
                f"/sessions/{session_id}", status_code=303
            )
        quiz = session.quiz
        qmap = {q.id: q for q in quiz.questions}
        record = session.get_report().to_dict()
        categories, difficulties = _filter_options(quiz)
        return templates.TemplateResponse(request, "review.html", {
            "quiz": quiz,
            "session": session,
            "record": record,
            "question_map": qmap,
            "filtered_rows": _filter_rows(
                record["questions"], qmap, verdict, category, difficulty
            ),
            "categories": categories,
            "difficulties": difficulties,
            "filter_url": f"/sessions/{session_id}/review",
            "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
        })

    @app.get("/sessions/{session_id}/export")
    def export(request: Request, session_id: str, format: str = "json") -> Response:
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        if not session.is_finished:
            return HTMLResponse(
                "Finish the session before exporting (answer all questions "
                "or use 'Finish now').",
                status_code=409,
            )
        report = session.get_report()
        with tempfile.TemporaryDirectory() as tmp:
            if format == "csv":
                path = export_csv(report, Path(tmp) / f"{report.attempt_id}.csv")
                media = "text/csv"
            else:
                path = export_json(report, Path(tmp) / f"{report.attempt_id}.json")
                media = "application/json"
            data = path.read_bytes()
        filename = f"{report.quiz_id}-{report.attempt_id}.{format}"
        return Response(
            content=data,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.get("/images")
    def images(quiz: str, src: str) -> Response:
        quiz_path = Path(quiz)
        if not quiz_path.is_absolute():
            quiz_path = root / quiz_path
        img = (quiz_path.parent / src).resolve()
        base = quiz_path.parent.resolve()
        if not img.is_file() or not img.is_relative_to(base):
            return HTMLResponse("Image not found", status_code=404)
        return FileResponse(img)

    @app.get("/history", response_class=HTMLResponse)
    def history(request: Request) -> Response:
        rows = []
        for entry in discover():
            if "error" in entry:
                continue
            quiz = entry["quiz"]
            for attempt in list_attempts(quiz):
                rows.append({
                    "quiz_title": quiz.title,
                    "quiz_path": entry["path"],
                    **attempt,
                })
        return templates.TemplateResponse(request, "history.html", {
            "rows": sorted(rows, key=lambda r: r["started_at"], reverse=True),
            "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
        })

    @app.get("/history/review", response_class=HTMLResponse)
    def history_review(
        request: Request,
        quiz: str,
        attempt: str,
        verdict: str = "all",
        category: str = "all",
        difficulty: str = "all",
    ) -> Response:
        quiz_path = Path(quiz)
        if not quiz_path.is_absolute():
            quiz_path = root / quiz_path
        try:
            loaded = load_quiz(quiz_path)
        except QuizLoadError as exc:
            return HTMLResponse(f"Cannot load quiz {quiz!r}: {exc}", status_code=400)
        attempt_path = results_dir(loaded) / f"{attempt}.json"
        if not attempt_path.is_file():
            return HTMLResponse(
                f"Attempt {attempt!r} not found for {quiz!r}", status_code=404
            )
        record = load_attempt(attempt_path)
        qmap = {q.id: q for q in loaded.questions}
        categories, difficulties = _filter_options(loaded)
        return templates.TemplateResponse(request, "review.html", {
            "quiz": loaded,
            "session": None,
            "record": record,
            "question_map": qmap,
            "filtered_rows": _filter_rows(
                record["questions"], qmap, verdict, category, difficulty
            ),
            "categories": categories,
            "difficulties": difficulties,
            "filter_url": f"/history/review?quiz={quiz}&attempt={attempt}",
            "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
        })

    @app.post("/sessions/{session_id}/flag")
    async def flag(request: Request, session_id: str) -> Response:
        """UI-08: toggle flag-for-review on a question."""
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        form = await request.form()
        question_id = form.get("question_id") or (
            session.current_question.id if session.current_question else None
        )
        if question_id is None:
            return HTMLResponse(
                "Session is finished — nothing to flag.", status_code=409
            )
        try:
            session.flag_question(question_id)
        except KeyError:
            return HTMLResponse(
                f"Unknown question {question_id!r}", status_code=404
            )
        session.save()
        return templates.TemplateResponse(
            request, "partials/question_region.html",
            runner_context(request, session),
        )

    @app.post("/sessions/{session_id}/goto")
    async def goto(request: Request, session_id: str) -> Response:
        """UI-08: jump the navigator to a question (responses are kept)."""
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        form = await request.form()
        question_id = form.get("question_id") or ""
        try:
            session.goto(question_id)
        except KeyError:
            return HTMLResponse(
                f"Unknown question {question_id!r}", status_code=404
            )
        session.save()
        return templates.TemplateResponse(
            request, "partials/question_region.html",
            runner_context(request, session),
        )

    @app.post("/sessions/{session_id}/advance")
    async def advance(request: Request, session_id: str) -> Response:
        """UI-07: 'Next question' / 'See results' after immediate feedback."""
        session = resolve_session(session_id)
        if session is None:
            return HTMLResponse("Session not found", status_code=404)
        if session.current_question is None and not session.is_finished:
            session.start()  # edge: restored-but-unstarted session
            session.save()
        if session.is_finished:
            report = session.get_report()
            persist_attempt(report, session.quiz)
            record = report.to_dict()
            qmap = {q.id: q for q in session.quiz.questions}
            categories, difficulties = _filter_options(session.quiz)
            return templates.TemplateResponse(
                request, "partials/review_region.html", {
                    "quiz": session.quiz,
                    "session": session,
                    "record": record,
                    "question_map": qmap,
                    "filtered_rows": _filter_rows(
                        record["questions"], qmap, "all", "all", "all"
                    ),
                    "categories": categories,
                    "difficulties": difficulties,
                    "filter_url": f"/sessions/{session.session_id}/review",
                    "position": len(session.quiz.questions),
                    "total": len(session.quiz.questions),
                    "prefs": _parse_prefs(request.cookies.get(PREFS_COOKIE, "")),
                }
            )
        return templates.TemplateResponse(
            request, "partials/question_region.html",
            runner_context(request, session),
        )

    @app.post("/prefs")
    async def set_prefs(request: Request) -> Response:
        """UI-10: merge submitted comfort preferences into the prefs
        cookie and return to the referring page — server-rendered CSS
        variants read the cookie on the next render."""
        form = await request.form()
        current = _parse_prefs(request.cookies.get(PREFS_COOKIE, ""))
        # given values win when valid; otherwise the current choice sticks
        chosen = {
            "theme": form.get("theme") if form.get("theme") in PREFS_THEMES
            else current["theme"],
            "textsize": form.get("textsize") if form.get("textsize") in PREFS_TEXTSIZES
            else current["textsize"],
            "motion": form.get("motion") if form.get("motion") in PREFS_MOTIONS
            else current["motion"],
        }
        value = f"{chosen['theme']}|{chosen['textsize']}|{chosen['motion']}"
        target = request.headers.get("referer") or "/"
        response = RedirectResponse(target, status_code=303)
        response.set_cookie(
            PREFS_COOKIE, value, max_age=31536000, path="/", samesite="lax",
        )
        return response

    return app


# ------------------------------------------------------------- form parsing

def _parse_answer(question: Question, form: Any) -> Any:
    """Convert submitted form fields into the grader's expected ``given``
    shape per type (graders.py is type-flexible; the web layer only maps
    form fields — no grading logic here)."""
    t = question.type.value
    if t in ("single_select", "short_answer"):
        return form.get("answer", "")
    if t == "multi_select":
        return form.getlist("answer")
    if t == "true_false":
        return form.get("answer") == "true"
    if t == "fill_in_the_blank":
        return form.getlist("blank")
    if t == "matching":
        # One <select> per left item, named by the left label.
        return {
            left: form.get(left, "")
            for left, _ in question.pairs
        }
    if t == "ordering":
        # Hidden position inputs, in DOM order (move up/down reorders them).
        return form.getlist("order")
    if t == "numeric":
        raw = form.get("answer", "")
        try:
            return float(raw)
        except ValueError:
            return raw  # grader reports "not a number" for non-numeric input
    return form.get("answer", "")


def _filter_rows(
    rows: list[dict[str, Any]],
    question_map: dict[str, Question],
    verdict: str,
    category: str,
    difficulty: str,
) -> list[dict[str, Any]]:
    """UI-05 review filters: verdict (all/correct/incorrect/missed),
    category, difficulty. Presentation-only — report rows pass through
    untouched; 'missed' = no answer given, 'incorrect' = answered but
    not marked correct by the library."""
    kept = []
    for row in rows:
        q = question_map.get(row.get("id"))
        given = row.get("given")
        missed = given is None or given == "" or given == [] or given == {}
        if verdict == "correct" and not row.get("correct"):
            continue
        if verdict == "incorrect" and (row.get("correct") or missed):
            continue
        if verdict == "missed" and not missed:
            continue
        if category != "all" and (q is None or q.category != category):
            continue
        if difficulty != "all" and (q is None or q.difficulty != difficulty):
            continue
        kept.append(row)
    return kept


def _filter_options(quiz: Quiz) -> tuple[list[str], list[str]]:
    """Filter dropdown options derived from the quiz's own metadata."""
    categories = sorted({q.category for q in quiz.questions if q.category})
    difficulties = [
        d for d in ("easy", "medium", "hard")
        if any(q.difficulty == d for q in quiz.questions)
    ]
    return categories, difficulties


# --- UI-11 quiz-picker metadata cards ---------------------------------
# Card metadata is derived, never stored: counts/categories/estimated
# time come from the quiz JSON, last/best score from the attempt records
# beside it (results/). Presentation-only — no schema impact.


def estimated_time_text(quiz: Quiz) -> str | None:
    """Human-readable estimated time from a quiz's timing settings.

    per_question budgets scale with the question count; a quiz without
    timing declares no estimate (None) rather than guessing.
    """
    if quiz.timing_mode == "none" or not quiz.timing_seconds:
        return None
    seconds = (
        quiz.timing_seconds * len(quiz.questions)
        if quiz.timing_mode == "per_question"
        else quiz.timing_seconds
    )
    if seconds >= 60:
        minutes = f"{seconds / 60:.1f}".rstrip("0").rstrip(".")
        return f"~{minutes} min"
    return f"~{seconds:.0f}s"


def quiz_card_stats(quiz: Quiz) -> dict[str, Any]:
    """Derive home-screen card metadata for one quiz (UI-11).

    Question count, distinct categories, estimated time, pass mark, and
    last/best score from persisted attempt records. Attempt ids embed a
    timestamp, so ``list_attempts`` order is chronological; malformed or
    missing attempts degrade to None — the card still renders.
    """
    scored = [a for a in list_attempts(quiz) if a.get("percent") is not None]
    return {
        "question_count": len(quiz.questions),
        "categories": sorted(
            {q.category for q in quiz.questions if q.category}
        ),
        "estimated_time": estimated_time_text(quiz),
        "pass_threshold": quiz.pass_threshold,
        "attempts": len(scored),
        "last": scored[-1] if scored else None,
        "best": max(scored, key=lambda a: a["percent"]) if scored else None,
    }


# --- UI-10 theme & comfort: cookie-backed client preference ----------
# One cookie holds all three comfort choices as "theme|textsize|motion";
# the server parses it per request and renders matching CSS variants, so
# preferences survive restarts without any account system (local-first).
PREFS_COOKIE = "***"
PREFS_THEMES = ("auto", "light", "dark")
PREFS_TEXTSIZES = ("sm", "md", "lg")
PREFS_MOTIONS = ("auto", "normal", "reduce")


def _parse_prefs(cookie_value: str) -> dict[str, str]:
    """Parse the prefs cookie ("theme|textsize|motion") into a validated
    dict; unknown/missing parts fall back to defaults (UI-10). Theme and
    motion default to "auto" so a first-time visitor follows the OS
    color-scheme / reduced-motion preference (matching CSS media queries);
    text size defaults to medium."""
    parts = cookie_value.split("|") if cookie_value else []
    parts = (parts + ["", "", ""])[:3]
    theme, textsize, motion = parts
    # BUG-004: theme & motion default to "auto" so the OS color-scheme /
    # reduced-motion media queries drive the look until an explicit
    # choice is stored; text size keeps a neutral middle default.
    return {
        "theme": theme if theme in PREFS_THEMES else "auto",
        "textsize": textsize if textsize in PREFS_TEXTSIZES else "md",
        "motion": motion if motion in PREFS_MOTIONS else "auto",
    }