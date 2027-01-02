"""Scoring layer (blueprint §6, ADR-003): QuestionResult, Report, aggregation.

Per question:  earned = points × weight × normalized_correctness
Aggregates:   total, by_category, by_section — all derived from question
fields, no separate aggregation config. ``passed`` compares total percent
against ``settings.pass_threshold``; when the threshold is omitted there
is no pass/fail verdict (``passed`` is None).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .graders import grade
from .models import Question, Quiz

# Grouping labels for questions without a category/section (blueprint §6
# leaves the exact label open; recorded decision: human-readable labels).
UNCATEGORIZED = "Uncategorized"
UNSECTIONED = "Unsectioned"


@dataclass
class QuestionResult:
    """One question's outcome in a report (§6 questions row + useful extras).

    ``confidence`` (UI-09, optional) is the test-taker's self-rating
    captured with the answer; None preserves the v1 report shape.
    """

    id: str
    type: str
    category: str
    section: str
    difficulty: str
    given: Any
    expected: str
    earned: float
    possible: float
    time_seconds: float | None
    correct: bool
    feedback: str = ""
    confidence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = {
            "id": self.id,
            "type": self.type,
            "category": self.category,
            "section": self.section,
            "difficulty": self.difficulty,
            "given": self.given,
            "expected": self.expected,
            "earned": self.earned,
            "possible": self.possible,
            "time_seconds": self.time_seconds,
            "correct": self.correct,
            "feedback": self.feedback,
        }
        if self.confidence is not None:
            # additive 1.x: the key appears only when a rating was
            # captured, so v1 report/export shapes stay byte-identical.
            data["confidence"] = self.confidence
        return data


@dataclass
class Report:
    """Persisted attempt record (§6 report structure)."""

    attempt_id: str
    quiz_id: str
    started_at: str
    finished_at: str
    seed: int | None
    total: dict[str, Any]  # earned, possible, percent, passed
    by_category: dict[str, dict[str, Any]]
    by_section: dict[str, dict[str, Any]]
    questions: list[QuestionResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt_id": self.attempt_id,
            "quiz_id": self.quiz_id,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "seed": self.seed,
            "total": self.total,
            "by_category": self.by_category,
            "by_section": self.by_section,
            "questions": [q.to_dict() for q in self.questions],
        }


def new_attempt_id() -> str:
    """Attempt id: timestamp + short random suffix (§6 example format)."""
    return datetime.now().strftime("%Y-%m-%dT%H-%M-%S") + "_" + uuid.uuid4().hex[:4]


def make_question_result(
    question: Question,
    given: Any,
    *,
    normalized: float,
    time_seconds: float | None = None,
    feedback: str = "",
    confidence: str | None = None,
) -> QuestionResult:
    """Build a QuestionResult from an already-normalized correctness."""
    return QuestionResult(
        id=question.id,
        type=question.type.value,
        category=question.category or UNCATEGORIZED,
        section=question.section or UNSECTIONED,
        difficulty=question.difficulty,
        given=given,
        expected=question.expected_display(),
        earned=round(question.possible_points * normalized, 4),
        possible=question.possible_points,
        time_seconds=time_seconds,
        correct=normalized >= 1.0,
        feedback=feedback,
        confidence=confidence,
    )


def grade_response(
    question: Question,
    given: Any,
    time_seconds: float | None = None,
    confidence: str | None = None,
) -> QuestionResult:
    """Grade one response and build its QuestionResult (library helper)."""
    result = grade(question, given)
    return make_question_result(
        question,
        given,
        normalized=result.normalized,
        time_seconds=time_seconds,
        feedback=result.feedback,
        confidence=confidence,
    )


def build_report(
    quiz: Quiz,
    results: list[QuestionResult],
    *,
    attempt_id: str | None = None,
    seed: int | None = None,
    started_at: str | None = None,
    finished_at: str | None = None,
) -> Report:
    """Aggregate QuestionResults into a Report (§6 structure)."""
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    earned_total = sum(r.earned for r in results)
    possible_total = sum(r.possible for r in results)
    percent = round(100 * earned_total / possible_total, 1) if possible_total else 0.0

    if quiz.pass_threshold is not None:
        passed: bool | None = (earned_total / possible_total) >= quiz.pass_threshold if possible_total else False
    else:
        passed = None  # no pass/fail verdict when the threshold is omitted (§6)

    by_category: dict[str, dict[str, Any]] = {}
    by_section: dict[str, dict[str, Any]] = {}
    for r in results:
        for key, bucket in ((r.category, by_category), (r.section, by_section)):
            entry = bucket.setdefault(key, {"earned": 0.0, "possible": 0.0})
            entry["earned"] = round(entry["earned"] + r.earned, 4)
            entry["possible"] += r.possible
    for bucket in (by_category, by_section):
        for entry in bucket.values():
            entry["percent"] = (
                round(100 * entry["earned"] / entry["possible"], 1)
                if entry["possible"]
                else 0.0
            )

    return Report(
        attempt_id=attempt_id or new_attempt_id(),
        quiz_id=quiz.id,
        started_at=started_at or now,
        finished_at=finished_at or now,
        seed=seed,
        total={
            "earned": round(earned_total, 4),
            "possible": possible_total,
            "percent": percent,
            "passed": passed,
        },
        by_category=by_category,
        by_section=by_section,
        questions=results,
    )


def score_attempt(
    quiz: Quiz,
    responses: dict[str, Any],
    *,
    attempt_id: str | None = None,
    seed: int | None = None,
    times: dict[str, float] | None = None,
) -> Report:
    """Score a mapping of {question_id: answer} (blueprint §8 library API).

    Questions missing from ``responses`` count as unanswered (0 earned,
    ``given`` None). ``times`` optionally supplies per-question seconds.
    """
    times = times or {}
    results = []
    for q in quiz.questions:
        if q.id in responses:
            results.append(
                grade_response(q, responses[q.id], time_seconds=times.get(q.id))
            )
        else:
            results.append(
                make_question_result(
                    q, None, normalized=0.0, feedback="not answered"
                )
            )
    return build_report(
        quiz, results, attempt_id=attempt_id, seed=seed
    )