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
  - v2 (plan §2 Phase 1): sessions are capturable/restorable
    (``state()``/``restore()``) and persistable across process restarts
    (``save()``/``load()`` under ``sessions/`` beside the quiz) —
    additive only; schema 1.x and the v1 API are unchanged.
"""

from __future__ import annotations

import json
import os
import random
import tempfile
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .graders import GradeResult, grade
from .models import Question, Quiz
from .scoring import build_report, make_question_result

# Session state format version (v2 plan E3: additive 1.x evolution —
# new optional keys are fine; removing/renaming keys bumps the major).
SESSION_STATE_VERSION = 1


class SessionStateError(ValueError):
    """Raised when a captured session state cannot be restored (bad
    version, quiz mismatch, or unknown question references)."""


def _json_safe(value: Any) -> Any:
    """Coerce an answer to something ``json.dumps`` accepts (state files
    are JSON; exotic Python objects degrade to their string form)."""
    try:
        json.dumps(value)
    except (TypeError, ValueError):
        return str(value)
    return value


def _new_session_id() -> str:
    """Session id: timestamp + short random suffix (mirrors attempt ids)."""
    return "sess-" + datetime.now().strftime("%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:4]


@dataclass
class Response:
    """One captured answer with its grade, timing, and optional
    confidence rating (UI-09; additive — None preserves v1 behavior)."""

    question: Question
    given: Any
    grade: GradeResult
    time_seconds: float
    confidence: str | None = None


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
        session_id: str | None = None,
    ):
        self.quiz = quiz
        self.clock = clock
        self.session_id = session_id or _new_session_id()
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
        self._flags: list[str] = []  # UI-08 flag-for-review (additive state)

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

    def submit(self, answer: Any, *, confidence: str | None = None) -> GradeResult:
        """Submit an answer for the current question and advance.

        Returns the GradeResult. ``confidence`` (UI-09, optional) is a
        self-rating ("low"/"med"/"high") captured with the answer; None
        preserves the v1 call signature. Timing enforcement (§6): under
        per_question, a submission after the countdown scores 0 and
        auto-advances; under per_quiz, exceeding the whole-quiz countdown
        auto-finishes and remaining questions count as unanswered.
        """
        q = self.current_question
        if q is None:
            raise RuntimeError(
                "no current question (call start() first, or the session is finished)"
            )
        if confidence is not None and confidence not in ("low", "med", "high"):
            raise ValueError(
                f"confidence must be one of low/med/high, got {confidence!r}"
            )

        elapsed = self.clock() - (self._question_start or 0.0)
        seconds = self.quiz.timing_seconds

        if self.quiz.timing_mode == "per_question" and seconds and elapsed > seconds:
            result = GradeResult(q.id, 0.0, False, "time expired")
            given = None
        else:
            result = grade(q, answer)
            given = answer
        response = Response(q, given, result, round(elapsed, 3), confidence)
        # Upsert by question id: re-answering after a navigator goto
        # replaces the earlier response instead of duplicating it.
        slot = next(
            (i for i, r in enumerate(self._responses) if r.question.id == q.id),
            None,
        )
        if slot is None:
            self._responses.append(response)
        else:
            self._responses[slot] = response
        self._index += 1

        if (self.quiz.timing_mode == "per_quiz" and seconds
                and self._elapsed_since_start() > seconds):
            self._auto_finish("time expired")
            return result
        if self._index >= len(self.question_order):
            self._auto_finish("not answered")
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

    # ------------------------------------------- v2 P2: flags & navigation

    @property
    def flags(self) -> list[str]:
        """Question ids flagged for review (UI-08; additive state key)."""
        return list(self._flags)

    def flag_question(self, question_id: str, *, flagged: bool | None = None) -> bool:
        """Flag (or unflag) a question for review; ``flagged=None`` toggles.

        Returns the new flagged state. Unknown ids raise KeyError via
        ``quiz.question`` — flags reference real questions only.
        """
        q = self.quiz.question(question_id)  # KeyError on unknown id
        if flagged is None:
            flagged = q.id not in self._flags
        if flagged and q.id not in self._flags:
            self._flags.append(q.id)
        elif not flagged and q.id in self._flags:
            self._flags.remove(q.id)
        return flagged

    def goto(self, question_id: str) -> None:
        """Jump to a question without submitting (UI-08 navigator).

        Recorded responses are kept; the per-question timing budget
        restarts for the question landed on, so countdowns stay fair
        when test-takers move around before submitting.
        """
        q = self.quiz.question(question_id)  # KeyError on unknown id
        target = self.question_order.index(q)
        if target != self._index:
            self._index = target
            self._question_start = self.clock()

    def answered_question_ids(self) -> list[str]:
        """Ids of questions with a recorded response (UI-08 navigator)."""
        return [r.question.id for r in self._responses]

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

    # -------------------------------------------------- v2: capture/restore

    def state(self) -> dict[str, Any]:
        """Capture the full session state as a JSON-serializable dict.

        Pure capture (no I/O): persist it with :meth:`save`, or hand it to
        :meth:`restore` later. Round-tripping ``state()`` → ``restore()``
        reproduces the session exactly — same id, order, RNG position,
        progress, answers, and remaining timing budget.

        State keys (additive 1.x evolution, v2 plan E3): state_version,
        session_id, quiz_id, seed, shuffle_questions, shuffle_options,
        question_order (ids), index, responses, rng_state, timing
        (mode/seconds/elapsed budgets), started_at, finished.
        """
        rng = self._rng.getstate()
        started = self._session_start is not None
        return {
            "state_version": SESSION_STATE_VERSION,
            "session_id": self.session_id,
            "quiz_id": self.quiz.id,
            "seed": self.seed,
            "shuffle_questions": self.shuffle_questions,
            "shuffle_options": self.shuffle_options,
            "question_order": [q.id for q in self.question_order],
            "index": self._index,
            "responses": [
                {
                    "question_id": r.question.id,
                    "given": _json_safe(r.given),
                    "normalized": r.grade.normalized,
                    "feedback": r.grade.feedback,
                    "time_seconds": r.time_seconds,
                    "confidence": r.confidence,
                }
                for r in self._responses
            ],
            "rng_state": [rng[0], list(rng[1]), rng[2]],
            "timing": {
                "mode": self.quiz.timing_mode,
                "seconds": self.quiz.timing_seconds,
                "question_elapsed": (
                    round(self.clock() - self._question_start, 3)
                    if self._question_start is not None else None
                ),
                "session_elapsed": (
                    round(self._elapsed_since_start(), 3) if started else None
                ),
            },
            "started_at": self.started_at_wall,
            "finished": self._finished,
            "flags": list(self._flags),
        }

    @classmethod
    def restore(
        cls,
        quiz: Quiz,
        state: dict[str, Any],
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> QuizSession:
        """Rebuild a session from a :meth:`state` capture (pure, no I/O).

        Validates the capture against the quiz (state_version major,
        quiz_id, question references) and reproduces progress, order, RNG
        position, and timing budget — countdowns continue from where they
        paused under whatever clock the caller injects. Raises
        SessionStateError on any mismatch: a restored session is exactly
        the captured one.
        """
        version = state.get("state_version")
        if version != SESSION_STATE_VERSION:
            raise SessionStateError(
                f"unsupported session state version {version!r} "
                f"(expected {SESSION_STATE_VERSION})"
            )
        if state.get("quiz_id") != quiz.id:
            raise SessionStateError(
                f"state belongs to quiz {state.get('quiz_id')!r}, not {quiz.id!r}"
            )
        order_ids = state.get("question_order") or []
        if not order_ids:
            raise SessionStateError("state has no question_order")
        known = {q.id for q in quiz.questions}
        for qid in order_ids:
            if qid not in known:
                raise SessionStateError(
                    f"state references unknown question {qid!r}"
                )
        for row in state.get("responses", []):
            if row.get("question_id") not in known:
                raise SessionStateError(
                    f"state response references unknown question "
                    f"{row['question_id']!r}"
                )
        for qid in state.get("flags", []):
            if qid not in known:
                raise SessionStateError(
                    f"state references unknown question {qid!r} in flags"
                )
        index = int(state.get("index", 0))
        if index > len(order_ids):
            raise SessionStateError(
                f"state index {index} exceeds question count {len(order_ids)}"
            )

        session = cls(
            quiz,
            seed=state.get("seed"),
            shuffle_questions=state.get("shuffle_questions", False),
            shuffle_options=state.get("shuffle_options", False),
            clock=clock,
            session_id=state.get("session_id"),
        )
        # Replace the constructor's fresh order/RNG with the captured ones.
        session.question_order = [quiz.question(qid) for qid in order_ids]
        rng = state.get("rng_state")
        if rng is not None:
            session._rng.setstate((rng[0], tuple(rng[1]), rng[2]))
        session._index = index
        session._flags = list(state.get("flags", []))
        for row in state.get("responses", []):
            q = quiz.question(row["question_id"])
            normalized = float(row.get("normalized", 0.0))
            session._responses.append(
                Response(
                    q,
                    row.get("given"),
                    GradeResult(
                        q.id,
                        normalized,
                        normalized >= 1.0,
                        row.get("feedback", ""),
                    ),
                    float(row.get("time_seconds", 0.0)),
                    row.get("confidence"),
                )
            )

        # Rebuild the clock baselines so countdowns continue from where
        # they paused; an unstarted capture stays unstarted.
        if state.get("started_at") is not None:
            timing = state.get("timing") or {}
            session.started_at_wall = state["started_at"]
            session._session_start = clock() - float(
                timing.get("session_elapsed") or 0.0
            )
            q_elapsed = timing.get("question_elapsed")
            session._question_start = (
                clock() - float(q_elapsed) if q_elapsed is not None else None
            )
        if state.get("finished"):
            session._finished = True
            session.report = session._build_report()
        return session

    # --------------------------------------------------------- v2: storage

    def save(self) -> Path:
        """Atomically persist the session state under ``sessions/``
        beside the quiz (v2 plan E4).

        Re-saving the same session overwrites its own file — session
        state is mutable; append-only applies to completed attempts in
        ``results/``. Writes via a temp file + ``os.replace`` so a
        reader never sees a half-written state.
        """
        from .export import sessions_dir

        directory = sessions_dir(self.quiz)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.session_id}.json"
        payload = json.dumps(self.state(), indent=2, ensure_ascii=False)
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".sess-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload + "\n")
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return path

    @classmethod
    def load(
        cls,
        quiz: Quiz,
        session_id: str,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> QuizSession:
        """Load a saved session by id — the restart side of :meth:`save`.

        Raises FileNotFoundError when no such session exists beside the
        quiz; otherwise delegates to :meth:`restore`.
        """
        from .export import sessions_dir

        path = sessions_dir(quiz) / f"{session_id}.json"
        if not path.is_file():
            raise FileNotFoundError(
                f"no saved session {session_id!r} for quiz {quiz.id!r} "
                f"(looked in {path})"
            )
        return cls.restore(
            quiz, json.loads(path.read_text(encoding="utf-8")), clock=clock
        )

    # ------------------------------------------------------------ internal

    def _auto_finish(self, reason: str) -> None:
        """Score every question without a recorded response and finish.

        The fill is keyed on the answered set rather than the cursor, so
        ``goto`` navigation that skips around still yields a complete
        report (skipped questions score 0 with ``reason`` as feedback).
        """
        answered = set(self.answered_question_ids())
        for q in self.question_order:
            if q.id not in answered:
                self._responses.append(
                    Response(q, None, GradeResult(q.id, 0.0, False, reason), 0.0)
                )
        self._index = len(self.question_order)
        self._finish()

    def _finish(self) -> None:
        self._finished = True
        self.report = self._build_report()

    def _build_report(self) -> Any:
        """Assemble the Report from captured responses (shared by
        _finish and restore-when-finished). Rows are ordered by the
        session's question order so ``goto`` jumps don't scramble the
        report relative to a straight-through run."""
        order = {q.id: i for i, q in enumerate(self.question_order)}
        results = [
            make_question_result(
                r.question,
                r.given,
                normalized=r.grade.normalized,
                time_seconds=r.time_seconds,
                feedback=r.grade.feedback,
                confidence=r.confidence,
            )
            for r in sorted(self._responses, key=lambda r: order[r.question.id])
        ]
        return build_report(
            self.quiz,
            results,
            seed=self.seed,
            started_at=self.started_at_wall,
        )