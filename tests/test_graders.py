"""Grader tests: per-type strategies + the §9.2 boundary cases."""

from quiz_engine.graders import grade
from quiz_engine.models import Question, QuestionType


def _q(qtype, **kwargs):
    defaults = {"id": "q1", "type": qtype, "prompt": "Test?"}
    defaults.update(kwargs)
    return Question(**defaults)


# ---------------------------------------------------------- single_select

def test_single_select_correct():
    q = _q(QuestionType.SINGLE_SELECT, options=["A", "B"], answer="A")
    r = grade(q, "A")
    assert r.normalized == 1.0 and r.correct


def test_single_select_case_and_space_tolerant():
    q = _q(QuestionType.SINGLE_SELECT, options=["A", "B"], answer="A")
    assert grade(q, "  a ").correct


def test_single_select_wrong():
    q = _q(QuestionType.SINGLE_SELECT, options=["A", "B"], answer="A")
    r = grade(q, "B")
    assert r.normalized == 0.0 and not r.correct
    assert "Correct answer: A" in r.feedback


def test_single_select_index_input():
    q = _q(QuestionType.SINGLE_SELECT, options=["A", "B"], answer="B")
    assert grade(q, "2").correct  # 1-based index accepted


def test_single_select_rejects_multiple():
    q = _q(QuestionType.SINGLE_SELECT, options=["A", "B"], answer="A")
    r = grade(q, ["A", "B"])
    assert r.normalized == 0.0 and "exactly one" in r.feedback


# ----------------------------------------------------------- multi_select

def test_multi_select_all_or_nothing_half_right_is_zero():
    q = _q(QuestionType.MULTI_SELECT,
           options=["A", "B", "C"], answer=["A", "B"],
           scoring_mode="all_or_nothing")
    r = grade(q, ["A"])
    assert r.normalized == 0.0  # exact set match required


def test_multi_select_partial_half_right():
    """§9.2 boundary: partial mode, half-right."""
    q = _q(QuestionType.MULTI_SELECT,
           options=["A", "B", "C"], answer=["A", "B", "C"],
           scoring_mode="partial", points=3.0)
    r = grade(q, ["A", "B"])
    assert abs(r.normalized - 2 / 3) < 1e-9


def test_multi_select_partial_penalizes_wrong_picks():
    q = _q(QuestionType.MULTI_SELECT,
           options=["A", "B"], answer=["A"], scoring_mode="partial")
    # 1 hit, 1 wrong -> max(0, 1-1)/1 = 0
    r = grade(q, ["A", "B"])
    assert r.normalized == 0.0


def test_multi_select_partial_floored_at_zero():
    q = _q(QuestionType.MULTI_SELECT,
           options=["A", "B", "C"], answer=["A"], scoring_mode="partial")
    r = grade(q, ["B", "C"])  # 0 hits, 2 wrong
    assert r.normalized == 0.0


# ------------------------------------------------------------ true_false

def test_true_false_yes_no_syntax():
    q = _q(QuestionType.TRUE_FALSE, answer=True)
    assert grade(q, "yes").correct
    assert grade(q, "NO").normalized == 0.0


def test_true_false_invalid_input():
    q = _q(QuestionType.TRUE_FALSE, answer=False)
    r = grade(q, "maybe")
    assert r.normalized == 0.0 and "true/false" in r.feedback


# ----------------------------------------------------- fill_in_the_blank

def test_fill_in_the_blank_per_blank_partial():
    q = _q(QuestionType.FILL_IN_THE_BLANK,
           prompt="A {{blank}} and a {{blank}}.",
           answer=[["x", "ex"], "y"])
    r = grade(q, ["ex", "wrong"])
    assert abs(r.normalized - 0.5) < 1e-9  # 1 of 2 blanks correct


def test_fill_in_the_blank_normalization():
    """§9.2 boundary: case/whitespace/punctuation normalization."""
    q = _q(QuestionType.FILL_IN_THE_BLANK,
           prompt="Water is {{blank}}.", answer=["Water"])
    assert grade(q, "  WATER. ").correct  # casefold + trim + trailing punctuation
    assert grade(q, "water").correct


def test_fill_in_the_blank_variant_lists():
    q = _q(QuestionType.FILL_IN_THE_BLANK,
           prompt="H₂O is {{blank}}.",
           answer=[["Water", "water", "dihydrogen monoxide"]])
    assert grade(q, ["Dihydrogen Monoxide"]).correct


# ---------------------------------------------------------- short_answer

def test_short_answer_exact_default():
    q = _q(QuestionType.SHORT_ANSWER, answer=["photosynthesis"])
    assert grade(q, "Photosynthesis").correct  # case-insensitive by default
    assert not grade(q, "photo synthesis").correct


def test_short_answer_contains_mode():
    q = _q(QuestionType.SHORT_ANSWER,
           answer=["carbon dioxide"], match_mode="contains")
    assert grade(q, "plants absorb carbon dioxide from the air").correct


def test_short_answer_case_sensitive():
    q = _q(QuestionType.SHORT_ANSWER, answer=["Python"],
           match_mode="exact", case_sensitive=True)
    assert grade(q, "Python").correct
    assert not grade(q, "python").correct


def test_short_answer_empty():
    q = _q(QuestionType.SHORT_ANSWER, answer=["x"])
    r = grade(q, "   ")
    assert r.normalized == 0.0 and "empty" in r.feedback


# -------------------------------------------------------------- matching

def test_matching_all_correct_with_distractors():
    """§9.2 boundary: distractors present but mapping is complete."""
    q = _q(QuestionType.MATCHING,
           pairs=[("Sodium", "Na"), ("Iron", "Fe")],
           distractors=["Ag", "Gd"], points=2.0)
    r = grade(q, {"Sodium": "Na", "Iron": "Fe"})
    assert r.normalized == 1.0


def test_matching_partial_per_pair():
    q = _q(QuestionType.MATCHING,
           pairs=[("A", "1"), ("B", "2"), ("C", "3")], points=3.0)
    r = grade(q, {"A": "1", "B": "2", "C": "9"})
    assert abs(r.normalized - 2 / 3) < 1e-9


def test_matching_accepts_pair_list_and_strings():
    q = _q(QuestionType.MATCHING, pairs=[("A", "1"), ("B", "2")])
    assert grade(q, [["A", "1"], ["B", "2"]]).correct
    assert grade(q, ["A = 1", "B = 2"]).correct


# -------------------------------------------------------------- ordering

def test_ordering_position_exact():
    q = _q(QuestionType.ORDERING, items=["A", "B", "C"],
           scoring_mode="position")
    assert grade(q, ["A", "B", "C"]).correct


def test_ordering_position_partial():
    """§9.2 boundary: position mode, half in place."""
    q = _q(QuestionType.ORDERING, items=["A", "B", "C", "D"],
           scoring_mode="position", points=4.0)
    r = grade(q, ["A", "B", "D", "C"])
    assert abs(r.normalized - 0.5) < 1e-9  # 2 of 4 positions correct


def test_ordering_kendall_tau():
    """§9.2 boundary: kendall_tau mode.

    Expected [A,B,C,D], given [A,C,B,D]: 5 concordant, 1 discordant
    pair -> tau = 4/6 -> normalized (1+tau)/2 = 5/6.
    """
    q = _q(QuestionType.ORDERING, items=["A", "B", "C", "D"],
           scoring_mode="kendall_tau")
    r = grade(q, ["A", "C", "B", "D"])
    assert abs(r.normalized - 5 / 6) < 1e-9


def test_ordering_string_input():
    q = _q(QuestionType.ORDERING, items=["A", "B", "C"])
    assert grade(q, "A > B > C").correct


# --------------------------------------------------------------- numeric

def test_numeric_exact():
    q = _q(QuestionType.NUMERIC, answer=42.0)
    assert grade(q, "42").correct
    assert not grade(q, "43").correct


def test_numeric_absolute_tolerance_inclusive():
    """§9.2 boundary: exactly at tolerance = correct."""
    q = _q(QuestionType.NUMERIC, answer=100.0,
           tolerance_type="absolute", tolerance_value=0.5)
    assert grade(q, 100.5).correct   # exactly at the boundary
    assert grade(q, 99.6).correct
    assert not grade(q, 101.0).correct


def test_numeric_relative_tolerance():
    q = _q(QuestionType.NUMERIC, answer=200.0,
           tolerance_type="relative", tolerance_value=0.1)
    assert grade(q, 220).correct     # |220-200| = 20 = 0.1 * 200
    assert not grade(q, 230).correct


def test_numeric_non_numeric_input():
    q = _q(QuestionType.NUMERIC, answer=1.0)
    r = grade(q, "abc")
    assert r.normalized == 0.0 and "not a number" in r.feedback


# ------------------------------------------------------------- max points

def test_points_times_weight():
    """§9.3: earned = points × weight × normalized."""
    q = _q(QuestionType.TRUE_FALSE, answer=True, points=2.0, weight=1.5)
    assert q.possible_points == 3.0
    assert grade(q, True).normalized == 1.0


def test_zero_weight_question():
    """§9.3: weight 0 contributes 0 but the question is still valid."""
    q = _q(QuestionType.TRUE_FALSE, answer=True, points=2.0, weight=0)
    assert q.possible_points == 0.0