"""Core data models: Question, Quiz, and supporting types.

Implements the Architect's blueprint (design/blueprint.md §2-§4) and the
JSON Schema contract (design/schema/quiz.schema.json, draft 2020-12).

Recorded decision: a single Question dataclass carries optional
type-specific fields rather than one subclass per type. The blueprint's
layer sketch is indicative (names finalized by Engineer per ADR-004); one
dataclass keeps the loader and serializer simple while graders dispatch on
``type``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class QuestionType(str, Enum):
    """The eight v1 question types (blueprint §3)."""

    SINGLE_SELECT = "single_select"
    MULTI_SELECT = "multi_select"
    TRUE_FALSE = "true_false"
    FILL_IN_THE_BLANK = "fill_in_the_blank"
    SHORT_ANSWER = "short_answer"
    MATCHING = "matching"
    ORDERING = "ordering"
    NUMERIC = "numeric"

    def __str__(self) -> str:
        return self.value


def normalize_text(
    text: str,
    case_sensitive: bool = False,
    strip_trailing_punctuation: bool = False,
) -> str:
    """Normalize a text answer for comparison (blueprint §3).

    Applies: trim, collapse internal whitespace, casefold (unless the
    question is case-sensitive). ``strip_trailing_punctuation`` is the
    fill_in_the_blank rule (answers like "Water." should match "Water").
    """
    t = " ".join(text.split())
    if not case_sensitive:
        t = t.casefold()
    if strip_trailing_punctuation:
        t = t.rstrip(".,;:!?")
    return t


@dataclass
class ImageRef:
    """A question's image reference (blueprint §5).

    ``src`` is relative to the quiz JSON file's directory — quizzes stay
    portable when moved.
    """

    src: str
    alt: str = ""


@dataclass
class Question:
    """A single quiz question.

    Common fields (blueprint §3): id, type, prompt, points (default 1),
    weight (default 1, may be 0), category, section, tags, difficulty,
    image, hint, explanation.

    Type-specific payload (only fields relevant to ``type`` are used):
      - single_select:     ``options``, ``answer`` (one option label)
      - multi_select:      ``options``, ``answer`` (list), ``scoring_mode``
                           (all_or_nothing|partial, default all_or_nothing)
      - true_false:        ``answer`` (bool)
      - fill_in_the_blank: ``answer`` (one entry per {{blank}} in prompt;
                           each entry a str or list of variants)
      - short_answer:      ``answer`` (str | list), ``match_mode``
                           (exact|contains), ``case_sensitive``
      - matching:          ``pairs`` ([left, right] tuples), ``distractors``
      - ordering:          ``items`` (given in the CORRECT order),
                           ``scoring_mode`` (position|kendall_tau, default position)
      - numeric:           ``answer`` (number), ``tolerance_type``
                           (absolute|relative), ``tolerance_value``
    """

    id: str
    type: QuestionType
    prompt: str
    points: float = 1.0
    weight: float = 1.0
    category: str = ""
    section: str = ""
    tags: list[str] = field(default_factory=list)
    difficulty: str = ""
    image: ImageRef | None = None
    hint: str = ""
    explanation: str = ""
    # --- type-specific payloads ---
    options: list[str] = field(default_factory=list)
    answer: Any = None
    distractors: list[str] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    pairs: list[tuple[str, str]] = field(default_factory=list)
    scoring_mode: str = ""  # multi_select / ordering
    match_mode: str = "exact"  # short_answer
    case_sensitive: bool = False  # short_answer (match.case_sensitive)
    tolerance_type: str = "absolute"  # numeric
    tolerance_value: float = 0.0  # numeric

    @property
    def possible_points(self) -> float:
        """Maximum earned score: points × weight (blueprint §6).

        A weight of 0 is valid: the question contributes 0 but still
        appears in the report (acceptance criterion §9.3).
        """
        return self.points * self.weight

    @property
    def image_path(self) -> Path | None:
        return Path(self.image.src) if self.image else None

    def normalize(self, text: str, strip_trailing_punctuation: bool = False) -> str:
        """Normalize a submitted text answer using this question's rules."""
        return normalize_text(
            text,
            case_sensitive=self.case_sensitive,
            strip_trailing_punctuation=strip_trailing_punctuation,
        )

    def expected_display(self) -> str:
        """Human-readable expected answer, for review mode (blueprint §7)."""
        t = self.type
        if t is QuestionType.SINGLE_SELECT:
            return str(self.answer)
        if t is QuestionType.MULTI_SELECT:
            return ", ".join(self.answer)  # type: ignore[arg-type]
        if t is QuestionType.TRUE_FALSE:
            return "true" if self.answer else "false"
        if t is QuestionType.FILL_IN_THE_BLANK:
            parts = []
            for entry in self.answer:  # type: ignore[union-attr]
                variants = [entry] if isinstance(entry, str) else list(entry)
                parts.append(" / ".join(variants))
            return " | ".join(parts)
        if t is QuestionType.SHORT_ANSWER:
            accepted = self.answer if isinstance(self.answer, list) else [self.answer]
            return ", ".join(accepted)  # type: ignore[arg-type]
        if t is QuestionType.MATCHING:
            return "; ".join(f"{left} → {right}" for left, right in self.pairs)
        if t is QuestionType.ORDERING:
            return " → ".join(self.items)
        return str(self.answer)


@dataclass
class Quiz:
    """A loaded quiz: metadata + questions + run settings (blueprint §4/§6).

    Settings are flattened from the file's ``settings`` object at load time;
    ``load_warnings`` carries non-fatal validation findings (e.g. missing
    images under the ``warn`` policy).
    """

    id: str
    title: str
    questions: list[Question]
    schema_version: str = "1.0.0"
    description: str = ""
    author: str = ""
    # settings (blueprint §4)
    shuffle_questions: bool = False
    shuffle_options: bool = False
    random_seed: int | None = None
    pass_threshold: float | None = None  # None ⇒ no pass/fail verdict
    timing_mode: str = "none"  # none | per_question | per_quiz
    timing_seconds: float | None = None
    on_missing_image: str = "warn"  # warn | strict
    feedback_mode: str = "end"  # end | immediate (settings.feedback_mode, UI-07)
    confidence: bool = False  # opt-in confidence rating (settings.confidence, UI-09)
    source_path: Path | None = None  # quiz file location (image resolution)
    load_warnings: list[str] = field(default_factory=list)

    @property
    def image_dir(self) -> Path | None:
        """Directory that ``image.src`` paths resolve against."""
        return self.source_path.parent if self.source_path else None

    def question(self, question_id: str) -> Question:
        for q in self.questions:
            if q.id == question_id:
                return q
        raise KeyError(f"Unknown question id: {question_id!r}")

    @property
    def total_points(self) -> float:
        """Σ possible points across questions (points × weight)."""
        return sum(q.possible_points for q in self.questions)