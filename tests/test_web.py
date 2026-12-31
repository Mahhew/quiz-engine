"""Web frontend tests (v2 Phase 2): app boot, routes, session wiring.

Infra-gate smoke (GET /, /healthz, start a session) plus the full
lifecycle: start → answer → refresh-resume → finish → persist → export.
The web tier renders only; these assert the route→library wiring and the
on-disk side effects (sessions/, results/).
"""

import json

import pytest
from fastapi.testclient import TestClient

from quiz_engine.web import create_app

WEB_QUIZ = {
    "schema_version": "1.0.0",
    "id": "web-test",
    "title": "Web Test Quiz",
    "description": "One question of each shape, for the web tier.",
    "settings": {
        "pass_threshold": 0.5,
        "timing": {"mode": "per_question", "seconds": 300},
    },
    "questions": [
        {"id": "w1", "type": "single_select", "prompt": "Pick one.",
         "options": ["Alpha", "Beta", "Gamma"], "answer": "Beta",
         "category": "basics", "section": "core"},
        {"id": "w2", "type": "true_false", "prompt": "Water is wet?", "answer": True,
         "category": "basics", "section": "core"},
        {"id": "w3", "type": "multi_select", "prompt": "Pick two.",
         "options": ["X", "Y", "Z"], "answer": ["X", "Y"],
         "scoring": {"mode": "partial"}, "category": "advanced", "section": "core"},
        {"id": "w4", "type": "fill_in_the_blank",
         "prompt": "The {{blank}} and the {{blank}}.", "answer": ["sun", "moon"],
         "category": "advanced", "section": "bonus"},
        {"id": "w5", "type": "short_answer", "prompt": "Capital of France?",
         "answer": "Paris", "category": "general", "section": "bonus"},
        {"id": "w6", "type": "matching", "prompt": "Match capitals.",
         "pairs": [{"left": "France", "right": "Paris"},
                   {"left": "Japan", "right": "Tokyo"}],
         "distractors": ["Lima"], "category": "general", "section": "bonus"},
        {"id": "w7", "type": "ordering", "prompt": "Order the primes.",
         "items": ["2", "3", "5"], "category": "general", "section": "bonus"},
        {"id": "w8", "type": "numeric", "prompt": "7 * 6?", "answer": 42,
         "tolerance": {"type": "absolute", "value": 0},
         "category": "general", "section": "bonus"},
    ],
}


@pytest.fixture
def quiz_dir(tmp_path):
    (tmp_path / "web-test.json").write_text(
        json.dumps(WEB_QUIZ, indent=2), encoding="utf-8"
    )
    return tmp_path


@pytest.fixture
def client(quiz_dir):
    return TestClient(create_app(quiz_dir))


def _start(client):
    """POST /sessions and return the new session id."""
    response = client.post(
        "/sessions",
        data={"quiz": "web-test.json", "seed": "42"},
        follow_redirects=False,  # assert the redirect contract, not the target
    )
    assert response.status_code == 303
    return response.headers["location"].rsplit("/", 1)[-1]


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_home_lists_quiz_with_start_and_resume(client, quiz_dir):
    response = client.get("/")
    assert response.status_code == 200
    assert "Web Test Quiz" in response.text
    assert 'action="/sessions"' in response.text
    # First visit: no open session yet, so no Resume link.
    assert "Resume" not in response.text
    session_id = _start(client)
    response = client.get("/")
    assert "Resume" in response.text
    assert session_id in response.text


def test_start_saves_session_and_renders_runner(client, quiz_dir):
    session_id = _start(client)
    response = client.get(f"/sessions/{session_id}")
    assert response.status_code == 200
    assert "Question 1 of 8" in response.text
    assert "Pick one." in response.text  # legend = prompt
    assert "<fieldset" in response.text
    assert 'aria-live="polite"' in response.text
    # Phase 1 persistence: the session is on disk beside the quiz.
    path = quiz_dir / "sessions" / f"{session_id}.json"
    assert path.is_file()
    state = json.loads(path.read_text(encoding="utf-8"))
    assert state["quiz_id"] == "web-test"
    assert state["index"] == 0


def test_answer_advances_and_saves(client, quiz_dir):
    session_id = _start(client)
    response = client.post(
        f"/sessions/{session_id}/answer",
        data={"answer": "Beta"},  # w1 single_select, correct
    )
    assert response.status_code == 200
    assert "Question 2 of 8" in response.text  # htmx fragment, next question
    assert "Water is wet?" in response.text
    state = json.loads(
        (quiz_dir / "sessions" / f"{session_id}.json").read_text(encoding="utf-8")
    )
    assert state["index"] == 1
    assert state["responses"][0]["question_id"] == "w1"


def test_finish_persists_attempt(client, quiz_dir):
    session_id = _start(client)
    response = client.post(f"/sessions/{session_id}/finish", data={})
    assert response.status_code == 200
    assert "Results" in response.text
    assert "Score:" in response.text
    # Attempt record rolled into results/ beside the quiz (append-only).
    records = list((quiz_dir / "results").glob("*.json"))
    assert len(records) == 1
    record = json.loads(records[0].read_text(encoding="utf-8"))
    assert record["quiz_id"] == "web-test"


def test_restart_resumes_from_disk(quiz_dir):
    """A server restart resumes exactly via the Phase 1 save()/load() API."""
    first = TestClient(create_app(quiz_dir))
    session_id = _start(first)
    first.post(f"/sessions/{session_id}/answer", data={"answer": "Beta"})
    # Fresh app (simulated restart): no in-memory state.
    second = TestClient(create_app(quiz_dir))
    response = second.get(f"/sessions/{session_id}")
    assert response.status_code == 200
    assert "Question 2 of 8" in response.text  # resumed at w2, not q1


def test_export_json_and_csv(client, quiz_dir):
    session_id = _start(client)
    client.post(f"/sessions/{session_id}/finish", data={})
    response = client.get(
        f"/sessions/{session_id}/export", params={"format": "json"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    payload = json.loads(response.content)
    assert payload["quiz_id"] == "web-test"
    response = client.get(
        f"/sessions/{session_id}/export", params={"format": "csv"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "question_id" in response.text  # CSV header row


def test_all_eight_type_components_render(client, quiz_dir):
    """Step 3: each question type renders its component and submits."""
    session_id = _start(client)
    answers = [
        {"answer": "Alpha"},                            # w1 single_select
        {"answer": "true"},                             # w2 true_false
        {"answer": ["X", "Z"]},                         # w3 multi_select
        {"blank": ["sun", "earth"]},                    # w4 fill_in_the_blank
        {"answer": "Paris"},                            # w5 short_answer
        {"France": "Paris", "Japan": "Tokyo"},          # w6 matching
        {"order": ["2", "3", "5"]},                     # w7 ordering
        {"answer": "42"},                               # w8 numeric
    ]
    response = None
    for index, data in enumerate(answers, start=1):
        response = client.post(f"/sessions/{session_id}/answer", data=data)
        assert response.status_code == 200, f"question {index} failed"
        if index < len(answers):
            assert f"Question {index + 1} of 8" in response.text
    # The last answer finished the session: results region + attempt persisted.
    assert "Results" in response.text
    assert len(list((quiz_dir / "results").glob("*.json"))) == 1