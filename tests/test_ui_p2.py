"""P2 UI batch tests (UI-06..UI-10): keyboard layer, practice mode,
flag/navigator, confidence rating, theme & comfort settings.

Web-level tests use TestClient (the port-8000 deployment is untouched);
library-level tests cover the additive schema/session/scoring surface
(design/schema-evolution-policy.md: 1.x additive, defaults preserve v1).
"""

import json

import pytest
from fastapi.testclient import TestClient

from quiz_engine.loader import load_quiz
from quiz_engine.models import Question, QuestionType, Quiz
from quiz_engine.session import QuizSession
from quiz_engine.web import create_app
from quiz_engine.web.app import PREFS_COOKIE

P2_QUIZ = {
    "schema_version": "1.0.0",
    "id": "p2-test",
    "title": "P2 Test Quiz",
    "description": "Practice-mode quiz with confidence + immediate feedback.",
    "settings": {
        "pass_threshold": 0.5,
        "feedback_mode": "immediate",
        "confidence": True,
    },
    "questions": [
        {"id": "p1", "type": "single_select", "prompt": "Pick one.",
         "options": ["Alpha", "Beta", "Gamma"], "answer": "Beta",
         "category": "basics", "section": "core",
         "explanation": "Beta is the second letter."},
        {"id": "p2", "type": "true_false", "prompt": "Water is wet?",
         "answer": True, "category": "basics", "section": "core"},
    ],
}


@pytest.fixture
def quiz_dir(tmp_path):
    (tmp_path / "p2-test.json").write_text(
        json.dumps(P2_QUIZ, indent=2), encoding="utf-8"
    )
    return tmp_path


@pytest.fixture
def client(quiz_dir):
    return TestClient(create_app(quiz_dir))


def _start(client):
    """POST /sessions and return the new session id."""
    response = client.post(
        "/sessions",
        data={"quiz": "p2-test.json", "seed": "7"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return response.headers["location"].rsplit("/", 1)[-1]


# --- UI-06 keyboard shortcut layer --------------------------------------


def test_ui06_keyboard_layer_assets_and_help(client, quiz_dir):
    """Vendored keyboard.js is wired in; shortcut help is visible;
    no CDN assets anywhere."""
    response = client.get("/")
    assert '/static/keyboard.js' in response.text
    assert '/static/htmx.min.js' in response.text  # still vendored locally
    assert 'class="shortcut-help"' in response.text
    assert "<kbd" in response.text
    assert "select / toggle the nth option" in response.text


def test_ui06_keyboard_layer_on_runner(client, quiz_dir):
    """The runner page loads the keyboard layer + help (complements,
    never replaces, native keyboard access — fieldsets/labels remain)."""
    session_id = _start(client)
    response = client.get(f"/sessions/{session_id}")
    assert '/static/keyboard.js' in response.text
    assert 'class="shortcut-help"' in response.text
    assert "<fieldset" in response.text  # native structure preserved


# --- UI-07 practice mode (immediate feedback) ----------------------------


def test_ui07_immediate_feedback_panel(client, quiz_dir):
    """feedback_mode=immediate: grade + explanation before continuing."""
    session_id = _start(client)
    response = client.post(
        f"/sessions/{session_id}/answer", data={"answer": "Beta"}
    )
    assert response.status_code == 200
    assert "Pick one." in response.text  # the question is re-displayed
    assert "Your answer:" in response.text
    assert "Expected:" in response.text
    assert "✓ Correct" in response.text  # icon + word, never color-only
    assert "Beta is the second letter." in response.text  # explanation
    assert "Next question" in response.text
    # Advancing keeps the recorded response and moves on.
    response = client.post(f"/sessions/{session_id}/advance", data={})
    assert "Question 2 of 2" in response.text
    state = json.loads(
        (quiz_dir / "sessions" / f"{session_id}.json").read_text(encoding="utf-8")
    )
    assert state["index"] == 1
    assert state["responses"][0]["question_id"] == "p1"


def test_ui07_default_end_mode_has_no_feedback_panel(quiz_dir):
    """Default (no feedback_mode key) preserves v1: no mid-quiz panel."""
    (quiz_dir / "end-mode.json").write_text(
        json.dumps({**P2_QUIZ, "id": "end-mode", "title": "End Mode",
                    "settings": {"pass_threshold": 0.5}}),
        encoding="utf-8",
    )
    fresh = TestClient(create_app(quiz_dir))
    response = fresh.post(
        "/sessions", data={"quiz": "end-mode.json"}, follow_redirects=False
    )
    session_id = response.headers["location"].rsplit("/", 1)[-1]
    response = fresh.post(
        f"/sessions/{session_id}/answer", data={"answer": "Beta"}
    )
    assert "Question 2 of 2" in response.text  # straight to next question
    assert "feedback-panel" not in response.text


# --- UI-08 flag + navigator ----------------------------------------------


def test_ui08_navigator_renders_with_status(client, quiz_dir):
    session_id = _start(client)
    response = client.get(f"/sessions/{session_id}")
    assert 'class="question-navigator"' in response.text
    assert "nav-chip" in response.text
    assert "Question 1:" in response.text  # chip aria-labels
    assert "Flag for review" in response.text


def test_ui08_flag_toggle_persists(client, quiz_dir):
    session_id = _start(client)
    response = client.post(
        f"/sessions/{session_id}/flag", data={"question_id": "p1"}
    )
    assert response.status_code == 200
    assert "Flagged — remove flag" in response.text
    assert 'aria-pressed="true"' in response.text
    state = json.loads(
        (quiz_dir / "sessions" / f"{session_id}.json").read_text(encoding="utf-8")
    )
    assert state["flags"] == ["p1"]
    # Toggling again removes the flag (additive session-state only).
    response = client.post(
        f"/sessions/{session_id}/flag", data={"question_id": "p1"}
    )
    assert "Flag for review" in response.text
    state = json.loads(
        (quiz_dir / "sessions" / f"{session_id}.json").read_text(encoding="utf-8")
    )
    assert state["flags"] == []


def test_ui08_goto_jumps_without_losing_responses(client, quiz_dir):
    session_id = _start(client)
    client.post(f"/sessions/{session_id}/answer", data={"answer": "Beta"})
    response = client.post(
        f"/sessions/{session_id}/goto", data={"question_id": "p1"}
    )
    assert response.status_code == 200
    assert "Pick one." in response.text  # back on question 1
    state = json.loads(
        (quiz_dir / "sessions" / f"{session_id}.json").read_text(encoding="utf-8")
    )
    assert state["index"] == 0
    assert len(state["responses"]) == 1  # the recorded response is kept


def test_ui08_goto_unknown_question_404(client, quiz_dir):
    session_id = _start(client)
    response = client.post(
        f"/sessions/{session_id}/goto", data={"question_id": "nope"}
    )
    assert response.status_code == 404


# --- UI-09 confidence rating ---------------------------------------------


def test_ui09_confidence_fieldset_rendered_when_opted_in(client, quiz_dir):
    session_id = _start(client)
    response = client.get(f"/sessions/{session_id}")
    assert 'name="confidence"' in response.text
    for level in ("low", "med", "high"):
        assert f'value="{level}"' in response.text
    assert "How confident are you?" in response.text


def test_ui09_confidence_persisted_and_surfaced_in_review(client, quiz_dir):
    session_id = _start(client)
    client.post(
        f"/sessions/{session_id}/answer",
        data={"answer": "Beta", "confidence": "high"},
    )
    response = client.post(
        f"/sessions/{session_id}/answer", data={"answer": "true"}
    )
    # Last question -> auto-finish -> review region carries the rating.
    assert "Confidence:" in response.text  # dt label (value in its own dd)
    records = list((quiz_dir / "results").glob("*.json"))
    record = json.loads(records[0].read_text(encoding="utf-8"))
    rows = {row["id"]: row for row in record["questions"]}
    assert rows["p1"]["confidence"] == "high"
    assert "confidence" not in rows["p2"]  # unrated rows keep the v1 shape


def test_ui09_no_confidence_when_setting_absent(quiz_dir):
    """Default (no confidence key) preserves v1: no rating field."""
    (quiz_dir / "plain.json").write_text(
        json.dumps({**P2_QUIZ, "id": "plain", "title": "Plain",
                    "settings": {"pass_threshold": 0.5}}),
        encoding="utf-8",
    )
    fresh = TestClient(create_app(quiz_dir))
    response = fresh.post(
        "/sessions", data={"quiz": "plain.json"}, follow_redirects=False
    )
    session_id = response.headers["location"].rsplit("/", 1)[-1]
    response = fresh.get(f"/sessions/{session_id}")
    assert 'name="confidence"' not in response.text


# --- UI-10 theme & comfort -------------------------------------------------


def test_ui10_prefs_form_defaults(client, quiz_dir):
    """No cookie -> OS-driven defaults (BUG-004): theme & motion follow
    the system via 'auto'; text size keeps a neutral middle default."""
    response = client.get("/")
    assert 'action="/prefs"' in response.text
    assert 'data-theme="auto"' in response.text
    assert 'data-textsize="md"' in response.text
    assert 'data-motion="auto"' in response.text


def test_ui10_prefs_round_trip_via_cookie(client, quiz_dir):
    response = client.post(
        "/prefs",
        data={"theme": "dark", "textsize": "lg", "motion": "reduce"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.cookies.get(PREFS_COOKIE) == "dark|lg|reduce"
    response = client.get("/", cookies={PREFS_COOKIE: "dark|lg|reduce"})
    assert 'data-theme="dark"' in response.text
    assert 'data-textsize="lg"' in response.text
    assert 'data-motion="reduce"' in response.text


def test_ui10_invalid_prefs_degrade_to_defaults(client, quiz_dir):
    response = client.post(
        "/prefs", data={"theme": "neon", "textsize": "huge"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.cookies.get(PREFS_COOKIE) == "auto|md|auto"


def test_ui10_first_visit_follows_system_theme(client, quiz_dir):
    """No cookie -> inline script prefers the OS theme before paint."""
    response = client.get("/")
    assert "prefers-color-scheme" in response.text
    assert "quiz_prefs" in response.text  # cookie wins when present


def test_ui10_color_scheme_css(client, quiz_dir):
    """Native controls adapt: color-scheme per theme variant."""
    response = client.get("/static/styles.css")
    assert "color-scheme: light" in response.text
    assert "color-scheme: dark" in response.text


# --- Library-level additions (schema / session / scoring) -----------------


def test_p2_schema_defaults_via_loader(tmp_path):
    """Additive settings keys: defaults preserve v1; opt-ins load."""
    path = tmp_path / "defaults.json"
    path.write_text(
        json.dumps({
            "schema_version": "1.0.0",
            "id": "defaults",
            "title": "Defaults",
            "questions": [
                {"id": "d1", "type": "single_select", "prompt": "A?",
                 "options": ["a", "b"], "answer": "a"},
            ],
        }),
        encoding="utf-8",
    )
    quiz = load_quiz(path)
    assert quiz.feedback_mode == "end"  # v1 default
    assert quiz.confidence is False  # opt-in, off by default


def test_p2_session_flag_goto_confidence_round_trip():
    """Flags, goto, and confidence survive a state()/restore() cycle."""
    quiz = Quiz(
        id="rt", title="Round Trip",
        questions=[
            Question(id="a", type=QuestionType.SINGLE_SELECT,
                     prompt="A?", options=["x", "y"], answer="x"),
            Question(id="b", type=QuestionType.TRUE_FALSE,
                     prompt="B?", answer=True),
        ],
    )
    session = QuizSession(quiz, session_id="rt-session")
    session.start()
    session.flag_question("b")
    session.submit("x", confidence="med")
    session.goto("a")  # jump back; the response is kept
    state = session.state()
    assert state["flags"] == ["b"]
    assert state["responses"][0]["confidence"] == "med"
    assert state["index"] == 0

    restored = QuizSession.restore(quiz, state)
    assert restored.flags == ["b"]
    assert restored.current_question.id == "a"
    assert len(restored._responses) == 1


def test_p2_confidence_validation():
    quiz = Quiz(
        id="cv", title="Confidence Validation",
        questions=[
            Question(id="a", type=QuestionType.SINGLE_SELECT,
                     prompt="A?", options=["x", "y"], answer="x"),
        ],
    )
    session = QuizSession(quiz)
    session.start()
    with pytest.raises(ValueError, match="confidence"):
        session.submit("x", confidence="surely")


def test_p2_goto_reanswer_replaces_not_duplicates():
    """Re-answering a question after a goto upserts (replaces) the earlier
    response instead of appending a duplicate report row."""
    quiz = Quiz(
        id="re", title="Re-answer",
        questions=[
            Question(id="a", type=QuestionType.SINGLE_SELECT,
                     prompt="A?", options=["x", "y"], answer="x"),
            Question(id="b", type=QuestionType.SINGLE_SELECT,
                     prompt="B?", options=["x", "y"], answer="y"),
        ],
    )
    session = QuizSession(quiz)
    session.start()
    session.submit("y")   # answer a (incorrect)
    session.goto("a")     # jump back to a
    session.submit("x")   # re-answer a (correct) -> replaces, not duplicates
    session.submit("y")   # answer b
    report = session.get_report()
    assert [row.id for row in report.questions] == ["a", "b"]
    a_row = next(r for r in report.questions if r.id == "a")
    assert a_row.correct is True  # the replacement answer is the one kept


def test_p2_goto_skip_still_completes_report():
    """A goto that skips questions still yields a complete report: the
    skipped questions are filled as unanswered rather than dropped."""
    quiz = Quiz(
        id="skip", title="Skip",
        questions=[
            Question(id=f"q{i}", type=QuestionType.TRUE_FALSE,
                     prompt=f"Q{i}?", answer=True)
            for i in (1, 2, 3)
        ],
    )
    session = QuizSession(quiz)
    session.start()
    session.goto("q3")     # jump straight to the last question
    session.submit("true")  # answer only q3
    report = session.get_report()
    assert [row.id for row in report.questions] == ["q1", "q2", "q3"]
    for row in report.questions:
        if row.id in ("q1", "q2"):  # skipped -> scored unanswered
            assert row.correct is False
            assert row.earned == 0.0


def test_p2_report_order_follows_question_order():
    """Answers recorded out of order (via goto) still produce a report
    whose rows follow the quiz's question order."""
    quiz = Quiz(
        id="ord", title="Order",
        questions=[
            Question(id=f"q{i}", type=QuestionType.SINGLE_SELECT,
                     prompt=f"Q{i}?", options=["x", "y"], answer="x")
            for i in ("first", "second", "third")
        ],
    )
    session = QuizSession(quiz)
    session.start()
    session.goto("qsecond")  # visit the middle question first
    session.submit("x")      # answer second (cursor moves on, no finish yet)
    session.goto("qfirst")   # jump back to the top
    session.submit("x")      # answer first
    session.finish()         # fills 'qthird' as unanswered, builds report
    report = session.get_report()
    assert [row.id for row in report.questions] == [
        "qfirst", "qsecond", "qthird"
    ]