"""Command-line interface (blueprint §8): validate, run, history, export, review.

Thin argparse/stdlib layer over the library — no logic lives here beyond
presentation and input handling (ADR-004).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from .export import (
    CSV_COLUMNS,
    list_attempts,
    load_attempt,
    persist_attempt,
    results_dir,
)
from .loader import QuizLoadError, load_quiz
from .models import Question, QuestionType
from .session import QuizSession


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quiz",
        description="Import, run, score and review JSON quizzes.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Schema + cross-field + image checks.")
    p_val.add_argument("path", help="Path to the quiz JSON file.")

    p_run = sub.add_parser("run", help="Interactive terminal session; persists the attempt.")
    p_run.add_argument("path", help="Path to the quiz JSON file.")
    p_run.add_argument("--seed", type=int, default=None,
                       help="Random seed (reproducible order; overrides settings.random_seed).")
    p_run.add_argument("--shuffle", action="store_true",
                       help="Force question shuffling on.")
    p_run.add_argument("--no-shuffle", action="store_true",
                       help="Force question shuffling off.")
    p_run.add_argument("--shuffle-options", action="store_true",
                       help="Force option shuffling on.")
    p_run.add_argument("--no-shuffle-options", action="store_true",
                       help="Force option shuffling off.")

    p_hist = sub.add_parser("history", help="List past attempts for a quiz.")
    p_hist.add_argument("path", help="Path to the quiz JSON file.")

    p_exp = sub.add_parser("export", help="Export a persisted attempt.")
    p_exp.add_argument("attempt_id", help="Attempt id (from 'run' or 'history').")
    p_exp.add_argument("--format", choices=["json", "csv"], default="json")
    p_exp.add_argument("--quiz", required=True,
                       help="Quiz file locating the attempt's results/ directory.")
    p_exp.add_argument("--out", default=None,
                       help="Output path (default: stdout).")

    p_rev = sub.add_parser("review", help="Per-question given vs expected + explanations.")
    p_rev.add_argument("attempt_id")
    p_rev.add_argument("--quiz", required=True, help="Quiz file for the attempt.")

    p_serve = sub.add_parser("serve", help="Serve the web frontend (FastAPI + htmx, local-first).")
    p_serve.add_argument("quiz_dir", nargs="?", default=None,
                         help="Quiz directory or quiz JSON file (default: examples/).")
    p_serve.add_argument("--host", default=None,
                         help="Bind address (default 127.0.0.1; env QUIZ_HOST).")
    p_serve.add_argument("--port", type=int, default=None,
                         help="Port (default 8000; env QUIZ_PORT).")
    p_serve.add_argument("--quiz-dir", dest="quiz_dir_opt", default=None,
                         help="Quiz directory (alternative to the positional argument).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return {
            "validate": _cmd_validate,
            "run": _cmd_run,
            "history": _cmd_history,
            "export": _cmd_export,
            "review": _cmd_review,
            "serve": _cmd_serve,
        }[args.command](args)
    except QuizLoadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\ninterrupted", file=sys.stderr)
        return 130


# ---------------------------------------------------------------- commands

def _cmd_validate(args: argparse.Namespace) -> int:
    quiz = load_quiz(args.path)
    print(f"OK: {args.path} — {len(quiz.questions)} questions, "
          f"{quiz.total_points:g} total points")
    for warning in quiz.load_warnings:
        print(f"warning: {warning}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    quiz = load_quiz(args.path)
    for warning in quiz.load_warnings:
        print(f"warning: {warning}")

    session = QuizSession(
        quiz,
        seed=args.seed,
        shuffle_questions=True if args.shuffle else False if args.no_shuffle else None,
        shuffle_options=(True if args.shuffle_options
                         else False if args.no_shuffle_options else None),
    )

    print(f"\n=== {quiz.title} ===")
    if quiz.description:
        print(quiz.description)
    meta = [f"{len(quiz.questions)} questions"]
    if quiz.pass_threshold is not None:
        meta.append(f"pass mark {quiz.pass_threshold:.0%}")
    if quiz.timing_mode != "none" and quiz.timing_seconds:
        meta.append(f"timing: {quiz.timing_mode} {quiz.timing_seconds:g}s")
    print(" | ".join(meta) + "\n")

    session.start()
    while (q := session.current_question) is not None:
        _print_question(q, session)
        answer = _read_answer(q)
        session.submit(answer)

    report = session.get_report()
    _print_summary(report)
    attempt_path = persist_attempt(report, quiz)
    print(f"\nAttempt {report.attempt_id} saved to {attempt_path}")
    return 0


def _cmd_history(args: argparse.Namespace) -> int:
    quiz = load_quiz(args.path)
    attempts = list_attempts(quiz)
    if not attempts:
        print(f"No attempts yet for {args.path} (run 'quiz run' first).")
        return 0
    print(f"{'ATTEMPT':<24} {'STARTED':<26} {'SCORE':>8}")
    for a in attempts:
        score = f"{a['percent']}%" if a["percent"] is not None else "—"
        verdict = "" if a["passed"] is None else (" PASS" if a["passed"] else " FAIL")
        print(f"{a['attempt_id']:<24} {a['started_at']:<26} {score:>6}{verdict}")
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    attempt_path = results_dir(load_quiz(args.quiz)) / f"{args.attempt_id}.json"
    if not attempt_path.is_file():
        raise QuizLoadError(f"attempt not found: {attempt_path}")
    record = load_attempt(attempt_path)

    if args.format == "json":
        text = json.dumps(record, indent=2, ensure_ascii=False)
    else:
        import csv
        import io

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(_record_to_csv_rows(record))
        text = buf.getvalue()

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"Exported {out}")
    else:
        print(text)
    return 0


def _cmd_review(args: argparse.Namespace) -> int:
    quiz = load_quiz(args.quiz)
    attempt_path = results_dir(quiz) / f"{args.attempt_id}.json"
    if not attempt_path.is_file():
        raise QuizLoadError(f"attempt not found: {attempt_path}")
    record = load_attempt(attempt_path)
    questions = {q.id: q for q in quiz.questions}

    print(f"=== Review: {record.get('quiz_id')} — attempt {record.get('attempt_id')} ===")
    total = record.get("total", {})
    print(f"Score: {total.get('earned')} / {total.get('possible')} "
          f"({total.get('percent')}%)\n")
    for row in record.get("questions", []):
        q = questions.get(row["id"])
        mark = "✓" if row.get("correct") else "✗"
        print(f"{mark} [{row['id']}] {q.prompt if q else ''}")
        print(f"    given:    {_csv_value(row.get('given'))}")
        print(f"    expected: {row.get('expected')}")
        if q and q.explanation:
            print(f"    why:      {q.explanation}")
        if q and q.hint:
            print(f"    hint:     {q.hint}")
        print()
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    """Serve the web frontend: one local uvicorn process, local-first."""
    import os

    from .web import create_app
    from .web.app import DEFAULT_HOST, DEFAULT_PORT, DEFAULT_QUIZ_DIR

    # Config precedence (infra gate): CLI flags > env vars > defaults.
    host = args.host or os.environ.get("QUIZ_HOST", DEFAULT_HOST)
    port = (args.port if args.port is not None
            else int(os.environ.get("QUIZ_PORT", DEFAULT_PORT)))
    quiz_dir = (args.quiz_dir or args.quiz_dir_opt
                or os.environ.get("QUIZ_QUIZ_DIR", DEFAULT_QUIZ_DIR))

    import uvicorn

    app = create_app(quiz_dir)
    print(f"Quiz Engine web frontend: http://{host}:{port} "
          f"(quizzes from {quiz_dir}; Ctrl+C to stop)")
    uvicorn.run(app, host=host, port=port)
    return 0


# ------------------------------------------------------------ presentation

def _print_question(q: Question, session: QuizSession) -> None:
    print(f"\n[{q.id}] ({q.type}, {q.possible_points:g} pts)")
    print(q.prompt)
    if q.image:
        img = (session.quiz.image_dir / q.image.src) if session.quiz.image_dir else q.image_path
        print(f"  [image: {img}" + (f" — {q.image.alt}" if q.image.alt else "") + "]")
    t = q.type
    if t in (QuestionType.SINGLE_SELECT, QuestionType.MULTI_SELECT):
        for i, opt in enumerate(session.display_options(q), 1):
            print(f"  {i}. {opt}")
    elif t is QuestionType.MATCHING:
        print("  Match each left item to a right item:")
        for left, _ in q.pairs:
            print(f"    - {left}")
        rights = session.display_rights(q)
        print(f"  Right-side options: {', '.join(rights)}")
    elif t is QuestionType.ORDERING:
        print("  Place these items in order:")
        for item in session.display_options(q):
            print(f"    - {item}")
    elif t is QuestionType.FILL_IN_THE_BLANK:
        print(f"  ({q.prompt.count('{{blank}}') or 1} blank(s) — answer each in order)")


def _read_answer(q: Question) -> Any:
    """Read one answer from stdin, type-appropriately."""
    t = q.type
    if t in (QuestionType.SINGLE_SELECT, QuestionType.MULTI_SELECT):
        hint = "number or text" if t is QuestionType.SINGLE_SELECT \
            else "numbers/text, comma-separated"
        while True:
            raw = input(f"Answer ({hint}): ").strip()
            if raw:
                return raw
    if t is QuestionType.TRUE_FALSE:
        while True:
            raw = input("Answer (true/false): ").strip()
            if raw:
                return raw
    if t is QuestionType.FILL_IN_THE_BLANK:
        n = q.prompt.count("{{blank}}") or 1
        return [input(f"Blank {i + 1}: ").strip() for i in range(n)]
    if t is QuestionType.SHORT_ANSWER:
        return input("Answer: ").strip()
    if t is QuestionType.MATCHING:
        print("Enter pairs as 'left = right'; empty line to finish.")
        pairs: dict[str, str] = {}
        while True:
            raw = input("  pair: ").strip()
            if not raw:
                break
            if "=" in raw:
                left, right = raw.split("=", 1)
                pairs[left.strip()] = right.strip()
        return pairs
    if t is QuestionType.ORDERING:
        items = q.items
        print("Enter the order (item names or numbers, comma-separated):")
        while True:
            raw = input("Order: ").strip()
            if raw:
                tokens = [tok.strip() for tok in re.split(r"[,;]", raw) if tok.strip()]
                order: list[str] = []
                for tok in tokens:
                    if tok.isdigit() and 1 <= int(tok) <= len(items):
                        order.append(items[int(tok) - 1])
                    else:
                        order.append(tok)
                return order
    if t is QuestionType.NUMERIC:
        while True:
            raw = input("Answer (number): ").strip()
            try:
                return float(raw)
            except ValueError:
                print("  please enter a number")
    return input("Answer: ").strip()


def _print_summary(report: Any) -> None:
    total = report.total
    print(f"\n=== Result: {report.quiz_id} ===")
    verdict = "" if total["passed"] is None else (
        " — PASS" if total["passed"] else " — FAIL")
    print(f"Score: {total['earned']:g}/{total['possible']:g} "
          f"({total['percent']}%){verdict}")
    if report.by_category:
        print("\nBy category:")
        for name, bucket in report.by_category.items():
            print(f"  {name:<16} {bucket['earned']:>6g}/{bucket['possible']:<6g} "
                  f"({bucket['percent']}%)")
    if report.by_section:
        print("By section:")
        for name, bucket in report.by_section.items():
            print(f"  {name:<16} {bucket['earned']:>6g}/{bucket['possible']:<6g} "
                  f"({bucket['percent']}%)")


def _record_to_csv_rows(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert a persisted attempt record to CSV rows (for 'export')."""
    from .export import _csv_value  # reuse the same value rendering

    return [
        {
            "question_id": q["id"],
            "type": q["type"],
            "category": q.get("category", ""),
            "section": q.get("section", ""),
            "difficulty": q.get("difficulty", ""),
            "given": _csv_value(q.get("given")),
            "earned": q["earned"],
            "possible": q["possible"],
        }
        for q in record.get("questions", [])
    ]


def _csv_value(value: Any) -> str:
    from .export import _csv_value as render

    return render(value)