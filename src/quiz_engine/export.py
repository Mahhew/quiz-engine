"""Reporting layer (blueprint §6/§7): export + attempt persistence.

JSON export is the full report (summary + breakdowns + per-question
detail). CSV export is a flat per-question table (one row per question,
§6 columns) — summaries live in the JSON report only, keeping the CSV
spreadsheet-friendly.

Attempt history (ADR-001): append-only JSON records under a ``results/``
directory beside each quiz file. Attempts are never overwritten.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .models import Quiz
from .scoring import Report

CSV_COLUMNS = [
    "question_id",
    "type",
    "category",
    "section",
    "difficulty",
    "given",
    "earned",
    "possible",
]


# ------------------------------------------------------------------ export

def export_json(report: Report, path: str | Path) -> Path:
    """Write the full report (summary + breakdowns + per-question) to JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def export_csv(report: Report, path: str | Path) -> Path:
    """Write a flat per-question results table to CSV (§6 columns)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(report_to_csv_rows(report))
    return path


def report_to_csv_rows(report: Report) -> list[dict[str, Any]]:
    """Convert report question rows into CSV row dicts."""
    return [
        {
            "question_id": q.id,
            "type": q.type,
            "category": q.category,
            "section": q.section,
            "difficulty": q.difficulty,
            "given": _csv_value(q.given),
            "earned": q.earned,
            "possible": q.possible,
        }
        for q in report.questions
    ]


def _csv_value(value: Any) -> str:
    """Render an arbitrary submitted answer as a CSV-safe string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


# ------------------------------------------------------- attempt persistence

def results_dir(quiz: Quiz) -> Path:
    """The results/ directory beside the quiz file (ADR-001)."""
    base = quiz.source_path.parent if quiz.source_path else Path.cwd()
    return base / "results"


def sessions_dir(quiz: Quiz) -> Path:
    """The sessions/ directory beside the quiz file (v2 plan E4).

    Holds one JSON state file per in-progress session (written by
    QuizSession.save()); completed attempts roll into results/ as before.
    Mirrors results_dir's directory resolution.
    """
    base = quiz.source_path.parent if quiz.source_path else Path.cwd()
    return base / "sessions"


def persist_attempt(report: Report, quiz: Quiz) -> Path:
    """Append-only: write the report record under results/ beside the quiz.

    Raises FileExistsError rather than overwriting — attempt ids embed a
    timestamp plus a random suffix, so collisions are practically
    impossible and history stays append-only.
    """
    directory = results_dir(quiz)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{report.attempt_id}.json"
    if path.exists():
        raise FileExistsError(f"attempt record already exists: {path}")
    path.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def load_attempt(path: str | Path) -> dict[str, Any]:
    """Read a persisted attempt record."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def list_attempts(quiz: Quiz) -> list[dict[str, Any]]:
    """List past attempts (id, started_at, percent, passed), oldest first."""
    directory = results_dir(quiz)
    if not directory.is_dir():
        return []
    attempts = []
    for path in sorted(directory.glob("*.json")):
        try:
            record = load_attempt(path)
        except (json.JSONDecodeError, OSError):
            continue  # skip malformed records rather than failing history
        attempts.append(
            {
                "attempt_id": record.get("attempt_id", path.stem),
                "started_at": record.get("started_at", ""),
                "percent": record.get("total", {}).get("percent"),
                "passed": record.get("total", {}).get("passed"),
            }
        )
    return attempts