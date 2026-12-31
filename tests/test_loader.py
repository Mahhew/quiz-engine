"""Loader tests: schema validation, cross-field rules, defaults, images."""

from pathlib import Path

import pytest

from quiz_engine.loader import QuizLoadError, load_quiz
from quiz_engine.models import QuestionType

DESIGN_EXAMPLE = (
    Path(__file__).resolve().parents[1] / "design" / "schema" / "quiz.example.json"
)

MINIMAL = {
    "schema_version": "1.0.0",
    "id": "mini-quiz",
    "title": "Mini",
    "questions": [
        {"id": "q1", "type": "true_false", "prompt": "Is the sky blue?", "answer": True},
    ],
}


def test_load_minimal_with_defaults(write_quiz):
    quiz = load_quiz(write_quiz(MINIMAL))
    assert quiz.id == "mini-quiz"
    assert quiz.questions[0].type is QuestionType.TRUE_FALSE
    # Schema defaults applied at load (points=1, weight=1, blueprint §3)
    q = quiz.questions[0]
    assert q.points == 1.0 and q.weight == 1.0 and q.possible_points == 1.0
    assert quiz.pass_threshold is None  # omitted ⇒ no pass/fail verdict
    assert quiz.timing_mode == "none"
    assert quiz.on_missing_image == "warn"


def test_design_example_passes(write_quiz):
    """Acceptance criterion §9.1: the design example must validate."""
    if not DESIGN_EXAMPLE.exists():
        pytest.skip("design example not present")
    quiz = load_quiz(DESIGN_EXAMPLE)
    assert len(quiz.questions) == 8
    assert {t.value for t in QuestionType} == {
        q.type.value for q in quiz.questions
    }
    # warn policy: the example's missing image is a warning, not an error
    assert any("image not found" in w for w in quiz.load_warnings)


def test_missing_required_field(write_quiz):
    data = dict(MINIMAL)
    del data["title"]
    with pytest.raises(QuizLoadError, match="title"):
        load_quiz(write_quiz(data))


def test_unknown_schema_major_rejected(write_quiz):
    data = dict(MINIMAL, schema_version="2.0.0")
    with pytest.raises(QuizLoadError, match="unsupported major"):
        load_quiz(write_quiz(data))


def test_missing_schema_version_rejected(write_quiz):
    data = dict(MINIMAL)
    del data["schema_version"]
    with pytest.raises(QuizLoadError):
        load_quiz(write_quiz(data))


def test_duplicate_question_ids(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "dup", "title": "Dup",
        "questions": [
            {"id": "q1", "type": "true_false", "prompt": "a?", "answer": True},
            {"id": "q1", "type": "true_false", "prompt": "b?", "answer": False},
        ],
    }
    with pytest.raises(QuizLoadError, match="duplicate"):
        load_quiz(write_quiz(data))


def test_unknown_type_rejected(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "t", "title": "T",
        "questions": [{"id": "q1", "type": "haiku", "prompt": "Write one."}],
    }
    with pytest.raises(QuizLoadError):
        load_quiz(write_quiz(data))


def test_single_select_answer_must_be_option(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "c", "title": "C",
        "questions": [{
            "id": "q1", "type": "single_select", "prompt": "Pick.",
            "options": ["A", "B"], "answer": "C",
        }],
    }
    with pytest.raises(QuizLoadError, match="not in options"):
        load_quiz(write_quiz(data))


def test_multi_select_answers_must_be_options(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "c", "title": "C",
        "questions": [{
            "id": "q1", "type": "multi_select", "prompt": "Pick.",
            "options": ["A", "B"], "answer": ["A", "Z"],
        }],
    }
    with pytest.raises(QuizLoadError, match="not in options"):
        load_quiz(write_quiz(data))


def test_blank_count_mismatch(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "f", "title": "F",
        "questions": [{
            "id": "q1", "type": "fill_in_the_blank",
            "prompt": "A {{blank}} and a {{blank}} and a {{blank}}.",
            "answer": ["x", "y"],  # 3 blanks, 2 entries
        }],
    }
    with pytest.raises(QuizLoadError, match="blank"):
        load_quiz(write_quiz(data))


def test_missing_image_strict_fails(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "i", "title": "I",
        "settings": {"on_missing_image": "strict"},
        "questions": [{
            "id": "q1", "type": "true_false", "prompt": "See image.",
            "answer": True, "image": {"src": "images/nope.png"},
        }],
    }
    with pytest.raises(QuizLoadError, match="image not found"):
        load_quiz(write_quiz(data))


def test_missing_image_warn_is_non_fatal(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "i", "title": "I",
        "settings": {"on_missing_image": "warn"},
        "questions": [{
            "id": "q1", "type": "true_false", "prompt": "See image.",
            "answer": True, "image": {"src": "images/nope.png"},
        }],
    }
    quiz = load_quiz(write_quiz(data))  # must not raise
    assert any("image not found" in w for w in quiz.load_warnings)


def test_existing_image_ok(write_quiz):
    path = write_quiz({
        "schema_version": "1.0.0", "id": "i", "title": "I",
        "questions": [{
            "id": "q1", "type": "true_false", "prompt": "See image.",
            "answer": True, "image": {"src": "assets/diagram.png", "alt": "A diagram"},
        }],
    })
    (path.parent / "assets").mkdir()
    (path.parent / "assets" / "diagram.png").write_bytes(b"\x89PNG fake")
    quiz = load_quiz(path)
    assert quiz.questions[0].image is not None
    assert quiz.questions[0].image.src == "assets/diagram.png"


def test_timing_seconds_required_when_mode_set(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "t", "title": "T",
        "settings": {"timing": {"mode": "per_quiz"}},  # seconds missing
        "questions": [
            {"id": "q1", "type": "true_false", "prompt": "x?", "answer": True},
        ],
    }
    with pytest.raises(QuizLoadError, match="seconds"):
        load_quiz(write_quiz(data))


def test_bad_json_rejected(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(QuizLoadError, match="invalid JSON"):
        load_quiz(path)


def test_all_errors_reported_at_once(write_quiz):
    data = {
        "schema_version": "1.0.0", "id": "", "title": "",
        "questions": [{"id": "", "type": "mystery", "prompt": ""}],
    }
    with pytest.raises(QuizLoadError) as exc_info:
        load_quiz(write_quiz(data))
    msg = str(exc_info.value)
    # multiple independent problems surface together, not one at a time
    assert msg.count("\n- ") >= 3