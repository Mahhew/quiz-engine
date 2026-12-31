"""Session runner (blueprint §6): ordering, randomization, timing, responses.

Recorded decisions:
  - A session is stateful and single-pass: start() → submit() per question
    → automatic finish on the last answer. finish() allows an early stop
    (unanswered questions then score 0).
  - Timing modes (§6): ``none`` (no enforcement), ``per_question``
    (countdown per question; expiry ⇒ the question auto-scores 0),
    ``per_quiz`` (whole-quiz countdown; expiry ⇒ remaining questions
    auto-submit as unanswered). In a terminal context, expiry is detected
    at the next submit() — enforcement is checked when the runner acts,
    which keeps the library deterministic and testable with an injected
    clock.
  - Randomization: ``shuffle_questions`` reorders questions;
    ``shuffle_options`` shuffles choice presentation (ordering items are
    always presented shuffled, since the stored order is the answer).
    ``random_seed`` (or an explicit seed) makes runs reproducible: same
    seed ⇒ same order.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .graders import GradeResult, grade
from .models import Question, Quiz
from .scoring import build_report, make_question_result


@dataclass
class Response:
    """One captured answer with its grade and per-question timing."""

    question: Question
    given: Any
    grade: GradeResult
    time_seconds: float


class QuizSession:
    """Runs a quiz interactively or programmatically.

    Usage:
        session = QuizSession(quiz, seed=42)
        session.start()
        while (q := session.current_question) is not None:
            session.submit(answer)
        report = session.get_report()
    """

    def __init__(
        self,
        quiz: Quiz,
        *,
        seed: int | None = None,
        shuffle_questions: bool | None = None,
        shuffle_options: bool | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.quiz = quiz
        self.clock = clock
        self.seed = seed if seed is not None else quiz.random_seed

        sq = quiz.shuffle_questions if shuffle_questions is None else shuffle_questions
        so = quiz.shuffle_options if shuffle_options is None else shuffle_options
        self.shuffle_questions = sq
        self.shuffle_options = so

        # One seeded RNG drives both question and option shuffling, so a
        # seed reproduces the entire run (blueprint §6).
        self._rng = random.Random(self.seed)

        self.question_order: list[Question] = list(quiz.questions)
        if sq:
            self._rng.shuffle(self.question_order)

        self._index = 0
        self._responses: list[Response] = []
        self._session_start: float | None = None
        self._question_start: float | None = None
        self.started_at_wall: str | None = None
        self._finished = False
        self.report: Any = None

    # ------------------------------------------------------------- state

    @property
    def is_finished(self) -> bool:
        return self._finished

    @property
    def current_question(self) -> Question | None:
        """The question being presented, or None before start()/when done."""
        if self._finished or self._session_start is None \
                or self._index >= len(self.question_order):
            return None
        return self.question_order[self._index]

    def time_remaining(self) -> float | None:
        """Seconds left under a per_quiz limit (None when unlimited)."""
        if self.quiz.timing_mode != "per_quiz" or not self.quiz.timing_seconds:
            return None
        if self._session_start is None:
            return None
        return self.quiz.timing_seconds - self._elapsed_since_start()

    def _elapsed_since_start(self) -> float:
        if self._session_start is None:
            return 0.0
        return self.clock() - self._session_start

    # ----------------------------------------------------------- actions

    def start(self) -> None:
        """Begin the session and present the first question."""
        if self._finished:
            raise RuntimeError("session already finished")
        if self._session_start is None:
            self._session_start = self.clock()
            self.started_at_wall = (
                datetime.now().astimezone().isoformat(timespec="seconds")
            )
            self._question_start = self.clock()

    def submit(self, answer: Any) -> GradeResult:
        """Submit an answer for the current question and advance.

        Returns the GradeResult. Timing enforcement (§6): under
        per_question, a submission after the countdown scores 0 and
        auto-advances; under per_quiz, exceeding the whole-quiz countdown
        auto-finishes and remaining questions count as unanswered.
        """
        q = self.current_question
        if q is None:
            raise RuntimeError(
                "no current question (call start() first, or the session is finished)"
            )

        elapsed = self.clock() - (self._question_start or 0.0)
        seconds = self.quiz.timing_seconds

        if self.quiz.timing_mode == "per_question" and seconds and elapsed > seconds:
            result = GradeResult(q.id, 0.0, False, "time expired")
            self._responses.append(Response(q, None, result, round(elapsed, 3)))
        else:
            result = grade(q, answer)
            self._responses.append(
                Response(q, answer, result, round(elapsed, 3))
            )
        self._index += 1

        if (self.quiz.timing_mode == "per_quiz" and seconds
                and self._elapsed_since_start() > seconds):
            self._auto_finish("time expired")
            return result
        if self._index >= len(self.question_order):
            self._finish()
        else:
            self._question_start = self.clock()
        return result

    def finish(self) -> Any:
        """End the session early; unanswered questions score 0."""
        if not self._finished:
            if self._session_start is None:
                self.start()
            self._auto_finish("finished early")
        return self.get_report()

    def get_report(self) -> Any:
        """Return the Report (raises if the session hasn't finished)."""
        if not self._finished or self.report is None:
            raise RuntimeError(
                "session not finished; answer all questions or call finish()"
            )
        return self.report

    def display_options(self, question: Question) -> list[str]:
        """Presentation order for a question's options (shuffle_options).

        Choice types: shuffled when shuffle_options is on. Ordering items
        are ALWAYS presented shuffled (the stored order is the answer,
        blueprint §6). Matching right sides are handled by the CLI.
        """
        if question.type.value in ("single_select", "multi_select"):
            opts = list(question.options)
            if self.shuffle_options:
                self._rng.shuffle(opts)
            return opts
        if question.type.value == "ordering":
            items = list(question.items)
            self._rng.shuffle(items)  # always, per §6
            return items
        return list(question.options or question.items)

    def display_rights(self, question: Question) -> list[str]:
        """Right-side choices for matching (pairs + distractors, shuffled
        when shuffle_options is on)."""
        rights = [right for _, right in question.pairs] + list(question.distractors)
        if self.shuffle_options:
            self._rng.shuffle(rights)
        return rights

    # ------------------------------------------------------------ internal

    def _auto_finish(self, reason: str) -> None:
        """Score all remaining questions as unanswered and finish."""
        while self._index < len(self.question_order):
            q = self.question_order[self._index]
            self._responses.append(
                Response(q, None, GradeResult(q.id, 0.0, False, reason), 0.0)
            )
            self._index += 1
        self._finish()

    def _finish(self) -> None:
        self._finished = True
        results = [
            make_question_result(
                r.question,
                r.given,
                normalized=r.grade.normalized,
                time_seconds=r.time_seconds,
                feedback=r.grade.feedback,
            )
            for r in self._responses
        ]
        self.report = build_report(
            self.quiz,
            results,
            seed=self.seed,
            started_at=self.started_at_wall,
        )