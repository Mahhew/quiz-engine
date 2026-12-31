"""Scoring-layer tests: aggregation math (§9.3), reports, library API."""

from quiz_engine.models import Question, QuestionType, Quiz
from quiz_engine.scoring import (
    UNCATEGORIZED,
    UNSECTIONED,
    build_report,
    grade_response,
    make_question_result,
    score_attempt,
)


def test_grade_response_earned_math():
    """§9.3 hand calculation: earned = points × weight × normalized."""
    q = Question(
        id="q1", type=QuestionType.MULTI_SELECT, prompt="Pick.",
        options=["A", "B", "C"], answer=["A", "B", "C"],
        scoring_mode="partial", points=2.0, weight=1.5,
        category="math", section="Algebra",
    )
    r = grade_response(q, ["A", "B"])  # 2/3 partial credit
    assert r.possible == 3.0
    assert abs(r.earned - 2.0) < 1e-9  # 3.0 × (2/3)
    assert r.category == "math" and r.section == "Algebra"


def test_default_grouping_labels():
    q = Question(id="q1", type=QuestionType.TRUE_FALSE, prompt="x?", answer=True)
    r = make_question_result(q, True, normalized=1.0)
    assert r.category == UNCATEGORIZED
    assert r.section == UNSECTIONED


def test_score_attempt_full_marks(sample_quiz):
    responses = {
        "q1": "Mars",
        "q2": ["metre", "second", "kilogram"],
        "q3": True,
        "q4": ["Water", "dihydrogen monoxide"],
        "q5": "carbon dioxide",
        "q6": {"Sodium": "Na", "Iron": "Fe", "Gold": "Au"},
        "q7": ["cell", "tissue", "organ", "organ system"],
        "q8": 100.2,
    }
    report = score_attempt(sample_quiz, responses)
    # Hand calculation (§9.3): possible = 1 + 3 + 1 + 2 + 1 + 3 + 2 + 1 = 14
    assert report.total["possible"] == 14.0
    assert report.total["earned"] == 14.0
    assert report.total["percent"] == 100.0
    assert report.total["passed"] is True
    assert len(report.questions) == 8


def test_score_attempt_unanswered_counts_zero(sample_quiz):
    report = score_attempt(sample_quiz, {"q1": "Mars"})  # only one answered
    assert report.total["earned"] == 1.0
    assert report.total["possible"] == 14.0
    q3_row = next(r for r in report.questions if r.id == "q3")
    assert q3_row.given is None and q3_row.earned == 0.0
    assert q3_row.feedback == "not answered"


def test_aggregates_by_category_and_section(sample_quiz):
    responses = {
        "q1": "Mars",       # astronomy/Basics: 1/1
        "q2": ["metre"],    # physics/Basics: 3 × 1/3 = 1.0 of 3.0
        "q3": False,        # wrong: physics/Basics 0 of 1
        "q4": ["Water", "dihydrogen monoxide"],  # chemistry/Core 2/2
        "q5": "CO2",        # biology/Core 1/1
        "q6": {"Sodium": "Na", "Iron": "Fe", "Gold": "Au"},  # chemistry/Core 3/3
        "q7": ["cell", "tissue", "organ", "organ system"],  # biology/Advanced 2/2
        "q8": 100.0,        # physics/Advanced 1/1
    }
    report = score_attempt(sample_quiz, responses)

    assert report.by_category["astronomy"] == {
        "earned": 1.0, "possible": 1.0, "percent": 100.0,
    }
    # physics: q2 partial (1.0) + q3 wrong (0) + q8 full (1) = 2.0 of 5.0
    assert report.by_category["physics"]["earned"] == 2.0
    assert report.by_category["physics"]["possible"] == 5.0
    # chemistry: q4 (2) + q6 (3) = 5.0 of 5.0
    assert report.by_category["chemistry"]["earned"] == 5.0
    # biology: q5 (1) + q7 (2) = 3.0 of 3.0
    assert report.by_category["biology"]["earned"] == 3.0

    assert report.by_section["Basics"]["possible"] == 5.0  # q1+q2+q3
    assert report.by_section["Core"]["earned"] == 6.0      # q4+q5+q6
    assert report.by_section["Advanced"]["possible"] == 3.0  # q7+q8


def test_no_threshold_means_no_verdict():
    quiz = Quiz(
        id="q", title="Q",
        questions=[Question(id="q1", type=QuestionType.TRUE_FALSE,
                            prompt="x?", answer=True)],
        pass_threshold=None,  # omitted ⇒ no pass/fail verdict (§6)
    )
    report = score_attempt(quiz, {"q1": True})
    assert report.total["passed"] is None


def test_threshold_verdict():
    quiz = Quiz(
        id="q", title="Q",
        questions=[
            Question(id="q1", type=QuestionType.TRUE_FALSE, prompt="x?", answer=True),
            Question(id="q2", type=QuestionType.TRUE_FALSE, prompt="y?", answer=True),
        ],
        pass_threshold=0.5,
    )
    report = score_attempt(quiz, {"q1": True, "q2": False})  # 50%
    assert report.total["passed"] is True  # ≥ threshold passes


def test_zero_weight_question_in_report():
    """§9.3: weight-0 question contributes 0 but appears in the report."""
    quiz = Quiz(
        id="q", title="Q",
        questions=[
            Question(id="q1", type=QuestionType.TRUE_FALSE, prompt="x?",
                     answer=True, points=2.0, weight=0),
            Question(id="q2", type=QuestionType.TRUE_FALSE, prompt="y?",
                     answer=True, points=1.0, weight=1),
        ],
    )
    report = score_attempt(quiz, {"q1": True, "q2": True})
    # q1 possible = 2.0 × 0 = 0; q2 possible = 1.0 × 1 = 1.0
    assert report.total["possible"] == 1.0
    q1_row = next(r for r in report.questions if r.id == "q1")
    assert q1_row.possible == 0.0 and q1_row.earned == 0.0
    assert len(report.questions) == 2  # still appears in the report


def test_build_report_custom_ids():
    quiz = Quiz(id="q", title="Q",
                questions=[Question(id="q1", type=QuestionType.TRUE_FALSE,
                                    prompt="x?", answer=True)])
    report = build_report(
        quiz,
        [make_question_result(quiz.questions[0], True, normalized=1.0)],
        attempt_id="custom-attempt",
        seed=42,
    )
    assert report.attempt_id == "custom-attempt"
    assert report.seed == 42
    assert report.quiz_id == "q"