"""P3 UI batch tests (UI-11, UI-12): quiz-picker metadata cards and the
print-friendly study sheet.

Both entries are presentation-only (no schema impact): UI-11 derives card
metadata from the quiz JSON plus results/ attempt records, UI-12 adds print
CSS + a print control to the review screen. Web-level tests use TestClient
(the port-8000 deployment is untouched); derivation helpers are tested
directly so the data contract is pinned independently of rendering.
"""

import json

from fastapi.testclient import TestClient

from quiz_engine.loader import load_quiz
from quiz_engine.web import create_app
from quiz_engine.web.app import estimated_time_text, quiz_card_stats

P3_QUIZ = {
    "schema_version": "1.0.0",
    "id": "p3-test",
    "title": "P3 Test Quiz",
    "description": "Metadata cards + print study sheet test quiz.",
    "settings": {
        "pass_threshold": 0.7,
        "timing": {"mode": "per_question", "seconds": 90},
    },
    "questions": [
        {"id": "m1", "type": "single_select", "prompt": "Pick one.",
         "options": ["Alpha", "Beta", "Gamma"], "answer": "Beta",
         "category": "basics", "section": "core",
         "explanation": "Beta is the second letter."},
        {"id": "m2", "type": "true_false", "prompt": "Water is wet?",
         "answer": True, "category": "science", "section": "core"},
        {"id": "m3", "type": "short_answer", "prompt": "Capital of France?",
         "answer": "Paris", "category": "geography", "section": "core"},
    ],
}


def _quiz_dir(tmp_path, quiz=None):
    (tmp_path / "p3-test.json").write_text(
        json.dumps(quiz or P3_QUIZ, indent=2), encoding="utf-8"
    )
    return tmp_path


def _start(client, quiz="p3-test.json"):
    """POST /sessions and return the new session id."""
    response = client.post(
        "/sessions", data={"quiz": quiz}, follow_redirects=False
    )
    assert response.status_code == 303
    return response.headers["location"].rsplit("/", 1)[-1]


def _finish(client, session_id):
    """Answer every question, landing on the finished review region."""
    answers = {"m1": "Beta", "m2": "true", "m3": "Paris"}
    for answer in answers.values():
        response = client.post(
            f"/sessions/{session_id}/answer", data={"answer": answer}
        )
        assert response.status_code == 200
    return response


# --- UI-11 quiz-picker metadata cards: derivation -----------------------


def test_ui11_card_stats_derived_from_quiz_and_attempts(tmp_path):
    """Card metadata is derived, never stored: counts, categories,
    estimated time, pass mark, and last/best from results/ records."""
    quiz_dir = _quiz_dir(tmp_path)
    quiz = load_quiz(quiz_dir / "p3-test.json")
    # No attempts yet -> score fields degrade to None, card still renders.
    stats = quiz_card_stats(quiz)
    assert stats["question_count"] == 3
    assert stats["categories"] == ["basics", "geography", "science"]
    assert stats["pass_threshold"] == 0.7
    assert stats["estimated_time"] == "~4.5 min"  # 3 questions x 90s
    assert stats["attempts"] == 0
    assert stats["last"] is None and stats["best"] is None

    # Two persisted attempts: last is chronological-most-recent, best is
    # the maximum percent (not necessarily the last).
    (quiz_dir / "results").mkdir()
    for name, percent, passed in (
        ("2026-01-01T00-00-00_aaaa.json", 90.0, True),
        ("2026-01-02T00-00-00_bbbb.json", 60.0, False),
    ):
        (quiz_dir / "results" / name).write_text(
            json.dumps({
                "attempt_id": name.split(".")[0],
                "started_at": name.split("_")[0],
                "total": {"percent": percent, "passed": passed},
            }),
            encoding="utf-8",
        )
    stats = quiz_card_stats(quiz)
    assert stats["attempts"] == 2
    assert stats["last"]["percent"] == 60.0
    assert stats["last"]["passed"] is False
    assert stats["best"]["percent"] == 90.0


def test_ui11_estimated_time_text_per_mode():
    """Estimated time scales with timing mode; untimed quizzes declare
    no estimate rather than guessing."""
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def write(name, settings):
            path = root / name
            path.write_text(
                json.dumps({
                    "schema_version": "1.0.0", "id": name, "title": name,
                    "settings": settings,
                    "questions": [
                        {"id": "q1", "type": "true_false",
                         "prompt": "T?", "answer": True},
                        {"id": "q2", "type": "true_false",
                         "prompt": "T2?", "answer": False},
                    ],
                }),
                encoding="utf-8",
            )
            return load_quiz(path)

        assert estimated_time_text(
            write("untimed.json", {})
        ) is None
        assert estimated_time_text(
            write("per-quiz.json", {"timing": {"mode": "per_quiz",
                                               "seconds": 600}})
        ) == "~10 min"
        # per_question: 2 questions x 45s = 90s -> "~1.5 min"
        assert estimated_time_text(
            write("per-q.json", {"timing": {"mode": "per_question",
                                            "seconds": 45}})
        ) == "~1.5 min"


def test_ui11_home_renders_metadata_cards(tmp_path):
    """Home cards show labeled derived facts — text, never color-only."""
    quiz_dir = _quiz_dir(tmp_path)
    client = TestClient(create_app(quiz_dir))
    response = client.get("/")
    assert response.status_code == 200
    body = response.text
    assert 'class="quiz-meta"' in body
    for label in ("Questions", "Categories", "Estimated time", "Pass mark"):
        assert f"<dt>{label}</dt>" in body
    assert "<dd>3</dd>" in body  # question count
    assert "basics, geography, science" in body
    assert "~4.5 min" in body
    assert "70%" in body  # pass threshold rendered as a percent
    # No attempts yet -> honest "none yet" state, not blank space.
    assert "None yet" in body


def test_ui11_home_card_shows_scores_after_attempts(tmp_path):
    """After finishing a session, the card surfaces last/best scores."""
    quiz_dir = _quiz_dir(tmp_path)
    client = TestClient(create_app(quiz_dir))
    session_id = _start(client)
    _finish(client, session_id)
    body = client.get("/").text
    assert "<dt>Last score</dt>" in body
    assert "<dt>Best score</dt>" in body
    # All three answered correctly -> 100% both last and best, passed.
    assert "100.0%" in body
    assert "(pass)" in body


def test_ui11_broken_quiz_still_renders_error_card(tmp_path):
    """An unloadable file degrades to an error card, never crashes home."""
    quiz_dir = _quiz_dir(tmp_path)
    (quiz_dir / "broken.json").write_text("{not json", encoding="utf-8")
    client = TestClient(create_app(quiz_dir))
    response = client.get("/")
    assert response.status_code == 200
    assert "Cannot load this quiz" in response.text


# --- UI-12 print-friendly study sheet ------------------------------------


def test_ui12_print_control_on_review(tmp_path):
    """Review screen carries a keyboard-accessible print control."""
    quiz_dir = _quiz_dir(tmp_path)
    client = TestClient(create_app(quiz_dir))
    session_id = _start(client)
    _finish(client, session_id)
    response = client.get(f"/sessions/{session_id}/review")
    assert response.status_code == 200
    assert "data-print" in response.text
    assert "Print study sheet" in response.text


def test_ui12_print_styles_present_and_color_independent(tmp_path):
    """The vendored stylesheet carries @media print rules that do not
    rely on color alone (verdict cues use borders + existing icon/word)."""
    quiz_dir = _quiz_dir(tmp_path)
    client = TestClient(create_app(quiz_dir))
    response = client.get("/static/styles.css")
    assert response.status_code == 200
    css = response.text
    assert "@media print" in css
    # Chrome hidden on paper; content kept.
    assert ".filter-bar" in css and "display: none" in css
    # Grayscale-safe verdict cues (solid vs dashed edge, not color).
    assert "border-left: 4px solid" in css
    assert "border-left: 4px dashed" in css
    # Page-break hygiene for a clean handout.
    assert "break-inside: avoid" in css


def test_ui12_print_handler_wired_in_vendored_js(tmp_path):
    """Print button is wired through the vendored JS (no CDN)."""
    quiz_dir = _quiz_dir(tmp_path)
    client = TestClient(create_app(quiz_dir))
    response = client.get("/static/quiz.js")
    assert response.status_code == 200
    assert "[data-print]" in response.text
    assert "window.print()" in response.text


def test_ui12_study_sheet_content_on_review(tmp_path):
    """The printed sheet keeps question, your answer, correct answer,
    and explanation (review_body markup consumed by print CSS)."""
    quiz_dir = _quiz_dir(tmp_path)
    client = TestClient(create_app(quiz_dir))
    session_id = _start(client)
    _finish(client, session_id)
    response = client.get(f"/sessions/{session_id}/review")
    body = response.text
    assert "Pick one." in body  # question prompt
    assert "Your answer:" in body
    assert "Expected:" in body
    assert "Beta is the second letter." in body  # explanation
    # Verdicts pair icon with word — print-safe, never color-only.
    assert "✓ Correct" in body or "✗ Incorrect" in body