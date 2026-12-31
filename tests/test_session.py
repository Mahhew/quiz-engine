"""Session tests: randomization, timing modes, attempt persistence (§9.5-9.7)."""

import pytest

from quiz_engine.loader import load_quiz
from quiz_engine.session import QuizSession

MINIMAL_QUIZ = {
    "schema_version": "1.0.0",
    "id": "session-test",
    "title": "Session Test",
    "settings": {"pass_threshold": 0.5},
    "questions": [
        {"id": "q1", "type": "single_select", "prompt": "Pick.",
         "options": ["A", "B"], "answer": "A"},
        {"id": "q2", "type": "true_false", "prompt": "T?", "answer": True},
        {"id": "q3", "type": "numeric", "prompt": "N?", "answer": 5},
    ],
}


class FakeClock:
    """Controllable clock for deterministic timing tests."""

    def __init__(self, start=0.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def _run_all(session, answers):
    session.start()
    while (q := session.current_question) is not None:
        session.submit(answers[q.id])
    return session.get_report()


# ------------------------------------------------------------ randomization

def test_seed_makes_question_order_reproducible(write_quiz):
    quiz = load_quiz(write_quiz(MINIMAL_QUIZ))
    order_a = [q.id for q in QuizSession(quiz, seed=7, shuffle_questions=True).question_order]
    order_b = [q.id for q in QuizSession(quiz, seed=7, shuffle_questions=True).question_order]
    assert order_a == order_b  # same seed ⇒ same order (§9.6)
    assert sorted(order_a) == ["q1", "q2", "q3"]


def test_shuffle_options_presentation(write_quiz):
    quiz = load_quiz(write_quiz(MINIMAL_QUIZ))
    quiz.questions[0].options = ["A", "B", "C", "D"]
    session = QuizSession(quiz, seed=1, shuffle_options=True)
    presented = session.display_options(quiz.questions[0])
    assert sorted(presented) == ["A", "B", "C", "D"]  # same set, shuffled view


def test_ordering_items_always_shuffled_for_presentation(sample_quiz):
    q7 = sample_quiz.question("q7")
    session = QuizSession(sample_quiz, seed=3)
    presented = session.display_options(q7)
    assert sorted(presented) == sorted(q7.items)


# ------------------------------------------------------------------ timing

def test_per_question_expiry_scores_zero(write_quiz):
    """§9.5: per-question expiry auto-scores the question 0."""
    data = dict(MINIMAL_QUIZ)
    data["settings"] = {"timing": {"mode": "per_question", "seconds": 10}}
    quiz = load_quiz(write_quiz(data))
    clock = FakeClock()
    session = QuizSession(quiz, clock=clock)
    session.start()
    clock.advance(15)  # over the 10s countdown
    result = session.submit("A")
    assert result.normalized == 0.0
    assert result.feedback == "time expired"
    # the session keeps going after an expired question
    assert session.current_question is not None


def test_per_quiz_expiry_auto_finishes(write_quiz):
    """§9.5: per-quiz expiry auto-submits remaining as unanswered."""
    data = dict(MINIMAL_QUIZ)
    data["settings"] = {"timing": {"mode": "per_quiz", "seconds": 10}}
    quiz = load_quiz(write_quiz(data))
    clock = FakeClock()
    session = QuizSession(quiz, clock=clock)
    session.start()
    session.submit("A")          # q1 at t=0
    clock.advance(11)            # past the 10s whole-quiz limit
    session.submit(True)         # q2 at t=11 triggers auto-finish
    assert session.is_finished
    report = session.get_report()
    assert len(report.questions) == 3
    assert report.questions[0].id == "q1" and report.questions[0].correct
    # q2 answered at the deadline, q3 auto-scored unanswered
    assert report.questions[2].given is None
    assert report.questions[2].earned == 0.0


def test_no_timing_mode_never_enforces(write_quiz):
    quiz = load_quiz(write_quiz(MINIMAL_QUIZ))  # timing mode defaults to none
    clock = FakeClock()
    session = QuizSession(quiz, clock=clock)
    session.start()
    clock.advance(10_000)  # no limit: any elapsed time is fine
    result = session.submit("A")
    assert result.correct


# ------------------------------------------------------------------ runs

def test_full_run_produces_report(write_quiz):
    quiz = load_quiz(write_quiz(MINIMAL_QUIZ))
    session = QuizSession(quiz, seed=42)
    report = _run_all(session, {"q1": "A", "q2": True, "q3": 5})
    assert report.total["earned"] == 3.0
    assert report.total["possible"] == 3.0
    assert report.total["percent"] == 100.0
    assert report.total["passed"] is True
    assert report.seed == 42


def test_finish_early_scores_remaining_zero(write_quiz):
    quiz = load_quiz(write_quiz(MINIMAL_QUIZ))
    session = QuizSession(quiz)
    session.start()
    session.submit("A")  # q1 only
    report = session.finish()
    assert len(report.questions) == 3
    assert report.questions[0].correct
    assert all(r.earned == 0.0 for r in report.questions[1:])


def test_submit_before_start_raises(write_quiz):
    quiz = load_quiz(write_quiz(MINIMAL_QUIZ))
    session = QuizSession(quiz)
    with pytest.raises(RuntimeError, match="start"):
        session.submit("anything")


# ------------------------------------------------------- attempt persistence

def test_attempt_persistence_and_history(write_quiz):
    """§9.7: attempts persist under results/ as valid JSON; history lists them."""
    from quiz_engine.export import list_attempts, load_attempt, persist_attempt

    quiz = load_quiz(write_quiz(MINIMAL_QUIZ, name="history-quiz.json"))
    session = QuizSession(quiz, seed=1)
    report = _run_all(session, {"q1": "A", "q2": True, "q3": 5})

    path = persist_attempt(report, quiz)
    assert path.parent.name == "results"
    record = load_attempt(path)
    assert record["attempt_id"] == report.attempt_id
    assert record["quiz_id"] == "session-test"

    attempts = list_attempts(quiz)
    assert len(attempts) == 1
    assert attempts[0]["attempt_id"] == report.attempt_id
    assert attempts[0]["percent"] == 100.0

    # append-only: a second attempt is added, not overwritten
    report2 = _run_all(QuizSession(quiz, seed=1), {"q1": "B", "q2": True, "q3": 5})
    path2 = persist_attempt(report2, quiz)
    assert path2 != path
    assert len(list_attempts(quiz)) == 2