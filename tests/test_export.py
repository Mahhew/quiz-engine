"""Export tests: §6 report structure, CSV columns, attempt records."""

import csv
import json

from quiz_engine.export import (
    CSV_COLUMNS,
    export_csv,
    export_json,
    report_to_csv_rows,
)
from quiz_engine.session import QuizSession


def _report(quiz_factory):
    quiz = quiz_factory()
    session = QuizSession(quiz, seed=42)
    session.start()
    answers = {
        "q1": "Mars",
        "q2": ["metre", "second", "kilogram"],
        "q3": True,
        "q4": ["Water", "dihydrogen monoxide"],
        "q5": "carbon dioxide",
        "q6": {"Sodium": "Na", "Iron": "Fe", "Gold": "Au"},
        "q7": ["cell", "tissue", "organ", "organ system"],
        "q8": 100.2,
    }
    while (q := session.current_question) is not None:
        session.submit(answers[q.id])
    return session.get_report()


def test_json_report_structure(sample_quiz, tmp_path):
    """§9.8: JSON export matches the §6 report structure and parses cleanly."""
    report = _report(lambda: sample_quiz)
    out = export_json(report, tmp_path / "attempt.json")
    payload = json.loads(out.read_text(encoding="utf-8"))

    # §6 top-level keys
    assert set(payload) >= {
        "attempt_id", "quiz_id", "started_at", "finished_at", "seed",
        "total", "by_category", "by_section", "questions",
    }
    # §6 total shape
    assert set(payload["total"]) == {"earned", "possible", "percent", "passed"}
    assert payload["total"]["percent"] == 100.0
    # §6 questions row shape (superset of the example keys)
    row = payload["questions"][0]
    assert set(row) >= {"id", "type", "given", "expected",
                        "earned", "possible", "time_seconds"}
    assert len(payload["questions"]) == 8


def test_csv_columns_and_rows(sample_quiz, tmp_path):
    """§9.8: CSV = one row per question with the §6 columns."""
    report = _report(lambda: sample_quiz)
    out = export_csv(report, tmp_path / "attempt.csv")
    with out.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 8
    assert list(rows[0].keys()) == CSV_COLUMNS
    assert CSV_COLUMNS == [
        "question_id", "type", "category", "section", "difficulty",
        "given", "earned", "possible",
    ]
    assert rows[0]["question_id"] == "q1"
    assert rows[0]["type"] == "single_select"
    assert rows[0]["category"] == "astronomy"
    assert rows[0]["section"] == "Basics"


def test_list_answers_serialize_in_csv(sample_quiz, tmp_path):
    report = _report(lambda: sample_quiz)
    rows = report_to_csv_rows(report)
    q2 = next(r for r in rows if r["question_id"] == "q2")
    # complex answers round-trip as machine-readable JSON inside the CSV cell
    assert json.loads(q2["given"]) == ["metre", "second", "kilogram"]


def test_csv_parse_cleanly(sample_quiz, tmp_path):
    """§9.8: CSV parses cleanly (no stray quoting issues)."""
    report = _report(lambda: sample_quiz)
    out = export_csv(report, tmp_path / "r.csv")
    text = out.read_text(encoding="utf-8")
    assert "\r" not in text.replace("\r\n", "")  # consistent line endings
    with out.open(newline="", encoding="utf-8") as fh:
        parsed = list(csv.reader(fh))
    assert all(len(row) == len(CSV_COLUMNS) for row in parsed)