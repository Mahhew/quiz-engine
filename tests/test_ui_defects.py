"""Defect-fix batch (BUG-002..BUG-005): runner a11y/UX polish.

Web-level tests use TestClient (the port-8000 deployment is untouched).
Each test maps to a QA-filed issue:
  BUG-002 (#5)  runner lacks a page-level h1
  BUG-003 (#12) active feedback mode not visible in the runner
  BUG-004 (#13) no prefers-color-scheme / prefers-reduced-motion defaults
  BUG-005 (#14) shortcut help not Esc-dismissible, missing aria-keyshortcuts
"""

import json

import pytest
from fastapi.testclient import TestClient

from quiz_engine.web import create_app

DEFECT_QUIZ = {
    "schema_version": "1.0.0",
    "id": "defect-test",
    "title": "Defect Test Quiz",
    "description": "Fixes for BUG-002..BUG-005.",
    "settings": {
        "pass_threshold": 0.5,
        "feedback_mode": "immediate",
    },
    "questions": [
        {"id": "d1", "type": "single_select", "prompt": "Pick one.",
         "options": ["Alpha", "Beta"], "answer": "Beta"},
        {"id": "d2", "type": "true_false", "prompt": "Water is wet?",
         "answer": True},
    ],
}


@pytest.fixture
def quiz_dir(tmp_path):
    (tmp_path / "defect-test.json").write_text(
        json.dumps(DEFECT_QUIZ, indent=2), encoding="utf-8"
    )
    return tmp_path


@pytest.fixture
def client(quiz_dir):
    return TestClient(create_app(quiz_dir))


def _start(client):
    response = client.post(
        "/sessions",
        data={"quiz": "defect-test.json", "seed": "3"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return response.headers["location"].rsplit("/", 1)[-1]


# --- BUG-002: page-level h1 in the runner --------------------------------


def test_bug002_runner_has_page_level_h1(client, quiz_dir):
    """The runner orients screen-reader users with a single page-level
    h1 (the quiz title); the question stays a fieldset/legend."""
    session_id = _start(client)
    response = client.get(f"/sessions/{session_id}")
    assert "<h1" in response.text
    assert '<h1 class="runner-title"' in response.text  # the h1 is the title
    assert response.text.count("<h1") == 1  # one page-level heading
    assert "<fieldset" in response.text  # question structure preserved


# --- BUG-003: feedback mode visible in the orientation header -------------


def test_bug003_feedback_mode_indicator_immediate(client, quiz_dir):
    """feedback_mode=immediate -> practice-mode indicator in the header."""
    session_id = _start(client)
    response = client.get(f"/sessions/{session_id}")
    assert 'class="feedback-mode"' in response.text
    assert "Practice mode" in response.text
    assert "feedback after each answer" in response.text


def test_bug003_feedback_mode_indicator_end(quiz_dir):
    """Default feedback_mode (end) -> end-of-quiz indicator wording."""
    (quiz_dir / "end-mode.json").write_text(
        json.dumps({**DEFECT_QUIZ, "id": "end-mode", "title": "End Mode",
                    "settings": {"pass_threshold": 0.5}}),
        encoding="utf-8",
    )
    fresh = TestClient(create_app(quiz_dir))
    response = fresh.post(
        "/sessions", data={"quiz": "end-mode.json"}, follow_redirects=False
    )
    session_id = response.headers["location"].rsplit("/", 1)[-1]
    response = fresh.get(f"/sessions/{session_id}")
    assert 'class="feedback-mode"' in response.text
    assert "Feedback at the end of the quiz" in response.text
    assert "Practice mode" not in response.text


# --- BUG-004: OS media-query defaults -------------------------------------


def test_bug004_os_defaults_when_no_preference(client, quiz_dir):
    """No cookie -> theme & motion default to OS-driven 'auto'."""
    response = client.get("/")
    assert 'data-theme="auto"' in response.text
    assert 'data-motion="auto"' in response.text
    assert 'value="auto"' in response.text  # Auto option offered in the form


def test_bug004_explicit_preference_overrides_os(client, quiz_dir):
    """An explicit choice (via the prefs form) still wins over the OS
    default: submitting the form stores the cookie and the next render
    uses it instead of the 'auto' OS-driven defaults."""
    client.post(
        "/prefs",
        data={"theme": "dark", "textsize": "lg", "motion": "reduce"},
        follow_redirects=False,
    )
    response = client.get("/")
    assert 'data-theme="dark"' in response.text
    assert 'data-textsize="lg"' in response.text
    assert 'data-motion="reduce"' in response.text


def test_bug004_css_media_queries_present(client, quiz_dir):
    """styles.css carries the OS prefers-color-scheme / prefers-reduced-motion
    fallbacks for the 'auto' defaults."""
    css = client.get("/static/styles.css").text
    assert "prefers-color-scheme: dark" in css
    assert 'html[data-theme="auto"]' in css
    assert "prefers-reduced-motion: reduce" in css
    assert 'html[data-motion="auto"]' in css


# --- BUG-005: Esc-dismissible help + aria-keyshortcuts --------------------


def test_bug005_shortcut_help_aria_keyshortcuts(client, quiz_dir):
    """The help trigger and each shortcut element expose aria-keyshortcuts."""
    response = client.get("/")
    assert 'aria-keyshortcuts="?"' in response.text  # the trigger (summary)
    assert response.text.count("aria-keyshortcuts") >= 5  # trigger + kbds


def test_bug005_escape_dismisses_help_in_keyboard_layer(client, quiz_dir):
    """keyboard.js handles Escape to close the help overlay."""
    js = client.get("/static/keyboard.js").text
    assert "Escape" in js
    assert ".shortcut-help" in js


# --- Polish round: partial-credit verdict coloring -------------------------


def test_partial_credit_verdict_in_feedback(client, quiz_dir):
    """A partially-correct multi_select answer (partial scoring mode) earns
    the '◐ Partial credit' verdict; the color is a reinforcing cue only,
    never the sole signal (polish-round right/wrong coloring)."""
    (quiz_dir / "partial.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "id": "partial-credit",
                "title": "Partial Credit",
                "description": "Verifies the partial-credit verdict coloring.",
                "settings": {"pass_threshold": 0.5, "feedback_mode": "immediate"},
                "questions": [
                    {
                        "id": "p1",
                        "type": "multi_select",
                        "prompt": "Pick two.",
                        "options": ["Alpha", "Beta", "Gamma", "Delta"],
                        "answer": ["Alpha", "Gamma"],
                        "scoring": {"mode": "partial"},
                    },
                    {
                        "id": "p2",
                        "type": "true_false",
                        "prompt": "Confirm.",
                        "answer": True,
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    fresh = TestClient(create_app(quiz_dir))
    session_id = fresh.post(
        "/sessions", data={"quiz": "partial.json"}, follow_redirects=False
    ).headers["location"].rsplit("/", 1)[-1]
    # Select 1 of the 2 correct answers -> normalized = 1/2 = 0.5 (partial).
    response = fresh.post(
        f"/sessions/{session_id}/answer", data={"answer": "Alpha"}
    )
    assert response.status_code == 200
    assert "◐ Partial credit" in response.text
    assert 'class="verdict-partial"' in response.text