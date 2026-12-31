"""Per-question grading strategies (blueprint §3, ADR-003).

Each question type maps a response to a **normalized correctness in
[0, 1]**; the scoring module then computes earned = points × weight ×
normalized. Partial credit per the §3 catalog:

  - single_select: all-or-nothing (case/whitespace-tolerant label match;
    a 1-based option index is also accepted as input convenience)
  - multi_select: scoring_mode all_or_nothing (exact set match) or
    partial: max(0, hits − wrong) / |answer|
  - true_false: all-or-nothing (bool or yes/no-style strings)
  - fill_in_the_blank: per blank — normalization (casefold, trim,
    collapse whitespace, strip trailing punctuation) then exact match
    against any variant; score = blanks correct / blanks
  - short_answer: match.mode exact (normalized equality against any
    accepted answer) or contains (accepted answer is a substring);
    case_sensitive honored via match.case_sensitive
  - matching: correctly matched pairs / total pairs (distractors are a
    presentation concern; they never count against the mapping)
  - ordering: scoring_mode position (items in correct position / total)
    or kendall_tau (normalized Kendall tau = (1 + tau) / 2)
  - numeric: within tolerance → full points, else 0. Absolute:
    |given − answer| ≤ value; relative: |given − answer| ≤ value·|answer|.
    Tolerance comparison is inclusive (exactly-at-tolerance = correct,
    acceptance criterion §9.2), with a tiny epsilon so float artifacts
    don't fail a legitimately correct answer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .models import Question, QuestionType


@dataclass
class GradeResult:
    """Outcome of grading one answer.

    ``normalized`` is the correctness fraction in [0, 1] (ADR-003); the
    scoring layer multiplies it by points × weight to get earned points.
    """

    question_id: str
    normalized: float
    correct: bool
    feedback: str = ""

    def __post_init__(self) -> None:
        if self.correct != (self.normalized >= 1.0):
            # Keep the invariant honest for callers that build results by hand.
            self.correct = self.normalized >= 1.0


def grade(question: Question, submitted: Any) -> GradeResult:
    """Grade one submitted answer via the type's strategy.

    ``submitted`` is type-flexible so the same grader serves the CLI, the
    programmatic API, and future front-ends without adapters: choice
    questions accept labels or 1-based indices; text accepts strings;
    numeric accepts numbers or numeric strings; matching accepts a dict,
    a list of pairs, or "left = right" lines; ordering accepts a list or
    a "a > b > c" string; fill_in_the_blank accepts a list (one entry per
    blank) or a single string for one-blank prompts.
    """
    strategies = {
        QuestionType.SINGLE_SELECT: _grade_single_select,
        QuestionType.MULTI_SELECT: _grade_multi_select,
        QuestionType.TRUE_FALSE: _grade_true_false,
        QuestionType.FILL_IN_THE_BLANK: _grade_fill_in_the_blank,
        QuestionType.SHORT_ANSWER: _grade_short_answer,
        QuestionType.MATCHING: _grade_matching,
        QuestionType.ORDERING: _grade_ordering,
        QuestionType.NUMERIC: _grade_numeric,
    }
    return strategies[question.type](question, submitted)


# ------------------------------------------------------------- strategies

def _grade_single_select(q: Question, submitted: Any) -> GradeResult:
    selected = _resolve_options(q, submitted)
    if not selected:
        return GradeResult(q.id, 0.0, False, "no answer given")
    if len(selected) > 1:
        return GradeResult(q.id, 0.0, False, "single_select expects exactly one answer")
    correct = q.normalize(selected[0]) == q.normalize(str(q.answer))
    return GradeResult(q.id, 1.0 if correct else 0.0, correct,
                       "" if correct else f"Correct answer: {q.answer}")


def _grade_multi_select(q: Question, submitted: Any) -> GradeResult:
    selected = _resolve_options(q, submitted)
    if not selected:
        return GradeResult(q.id, 0.0, False, "no answers selected")

    expected = [q.normalize(a) for a in q.answer]  # type: ignore[union-attr]
    selected_norm = [q.normalize(s) for s in selected]
    hits = len(set(expected) & set(selected_norm))
    wrong = len(set(selected_norm) - set(expected))
    n = len(expected)

    if q.scoring_mode == "all_or_nothing":
        normalized = 1.0 if hits == n and wrong == 0 else 0.0
        feedback = "" if normalized else f"{hits}/{n} correct selections (all-or-nothing)"
    else:  # partial — blueprint §3 formula, floored at 0
        normalized = max(0.0, hits - wrong) / n if n else 0.0
        feedback = f"{hits}/{n} correct, {wrong} wrong (partial credit)"

    return GradeResult(q.id, normalized, normalized >= 1.0, feedback)


def _grade_true_false(q: Question, submitted: Any) -> GradeResult:
    value = _as_bool(submitted)
    if value is None:
        return GradeResult(q.id, 0.0, False, "answer must be true/false (or yes/no)")
    correct = value == q.answer
    return GradeResult(q.id, 1.0 if correct else 0.0, correct,
                       "" if correct else f"Correct answer: {q.answer}")


def _grade_fill_in_the_blank(q: Question, submitted: Any) -> GradeResult:
    if isinstance(submitted, str):
        submitted = [submitted]
    if not isinstance(submitted, (list, tuple)):
        return GradeResult(q.id, 0.0, False, "fill_in_the_blank expects a list of answers")

    entries = q.answer  # type: ignore[union-attr]
    total = len(entries)
    correct_blanks = 0
    for i, entry in enumerate(entries):
        variants = [entry] if isinstance(entry, str) else list(entry)
        given = str(submitted[i]) if i < len(submitted) else ""
        normalized_given = q.normalize(given, strip_trailing_punctuation=True)
        if normalized_given and any(
            normalized_given == q.normalize(v, strip_trailing_punctuation=True)
            for v in variants
        ):
            correct_blanks += 1

    normalized = correct_blanks / total if total else 0.0
    feedback = "" if correct_blanks == total else f"{correct_blanks}/{total} blanks correct"
    return GradeResult(q.id, normalized, normalized >= 1.0, feedback)


def _grade_short_answer(q: Question, submitted: Any) -> GradeResult:
    given = str(submitted).strip() if submitted is not None else ""
    if not given:
        return GradeResult(q.id, 0.0, False, "empty answer")

    accepted = q.answer if isinstance(q.answer, list) else [q.answer]  # type: ignore[list-item]
    normalized_given = q.normalize(given)
    correct = any(
        normalized_given == q.normalize(a) if q.match_mode == "exact"
        else q.normalize(a) in normalized_given
        for a in accepted
    )
    feedback = "" if correct else f"Acceptable answers: {', '.join(str(a) for a in accepted)}"
    return GradeResult(q.id, 1.0 if correct else 0.0, correct, feedback)


def _grade_matching(q: Question, submitted: Any) -> GradeResult:
    mapping = _as_mapping(submitted)
    if not mapping:
        return GradeResult(q.id, 0.0, False,
                           "matching expects a dict, [left, right] pairs, or 'left = right' lines")

    expected = {q.normalize(left): q.normalize(right) for left, right in q.pairs}
    total = len(expected)
    correct_pairs = sum(
        1
        for left, right in mapping.items()
        if q.normalize(left) in expected
        and expected[q.normalize(left)] == q.normalize(str(right))
    )
    normalized = correct_pairs / total if total else 0.0
    feedback = "" if correct_pairs == total else f"{correct_pairs}/{total} pairs correct"
    return GradeResult(q.id, normalized, normalized >= 1.0, feedback)


def _grade_ordering(q: Question, submitted: Any) -> GradeResult:
    if isinstance(submitted, str):
        # Allow "a > b > c" or "a, b, c" input
        submitted = [p.strip() for p in re.split(r"[>,]", submitted) if p.strip()]
    if not isinstance(submitted, (list, tuple)) or not submitted:
        return GradeResult(q.id, 0.0, False, "no order provided")

    expected = [q.normalize(item) for item in q.items]
    # Filter the submission to known items (case/whitespace-tolerant),
    # preserving the given order; unknown items are ignored. Compare in
    # normalized form on both sides (canonical labels differ by case).
    by_norm = {q.normalize(item): item for item in q.items}
    given = [
        q.normalize(str(s))
        for s in submitted
        if q.normalize(str(s)) in by_norm
    ]
    if len(given) < 2:
        return GradeResult(q.id, 0.0, False, "fewer than two recognizable items in the order")

    if q.scoring_mode == "kendall_tau":
        n = len(expected)
        concordant = discordant = 0
        for i in range(n):
            for j in range(i + 1, n):
                # pair (expected[i], expected[j]): i should come before j
                gi, gj = given.index(expected[i]), given.index(expected[j])
                concordant += 1 if gi < gj else 0
                discordant += 0 if gi < gj else 1
        tau = (concordant - discordant) / (n * (n - 1) / 2)
        normalized = (1 + tau) / 2
        feedback = "" if normalized >= 1.0 else f"Kendall tau correlation: {tau:.2f}"
    else:  # position (default)
        n = len(expected)
        positional = sum(
            1 for i in range(min(n, len(given))) if given[i] == expected[i]
        )
        normalized = positional / n
        feedback = "" if positional == n else f"{positional}/{n} items in the correct position"

    return GradeResult(q.id, normalized, normalized >= 1.0, feedback)


def _grade_numeric(q: Question, submitted: Any) -> GradeResult:
    try:
        value = float(submitted)
    except (TypeError, ValueError):
        return GradeResult(q.id, 0.0, False, f"not a number: {submitted!r}")

    epsilon = 1e-9  # float-artifact tolerance; inclusive per §9.2
    expected = float(q.answer)  # type: ignore[arg-type]
    if q.tolerance_type == "relative":
        allowed = q.tolerance_value * abs(expected) + epsilon
    else:
        allowed = q.tolerance_value + epsilon
    correct = abs(value - expected) <= allowed
    return GradeResult(q.id, 1.0 if correct else 0.0, correct,
                       "" if correct else f"Correct answer: {q.answer}")


# ---------------------------------------------------------------- helpers

def _resolve_options(q: Question, submitted: Any) -> list[str]:
    """Coerce choice input into canonical option labels.

    Accepts labels (case/whitespace-tolerant) or 1-based indices; a comma/
    semicolon-separated string is split into tokens. Unrecognized tokens
    are kept literally so free-form input still grades against the answer.
    """
    if isinstance(submitted, str):
        tokens = [t.strip() for t in re.split(r"[,;]", submitted) if t.strip()]
        submitted = tokens if len(tokens) > 1 else [submitted.strip()]
    if not isinstance(submitted, (list, tuple)):
        submitted = [submitted]

    result: list[str] = []
    for token in submitted:
        text = str(token).strip()
        if not text:
            continue
        if text.isdigit():
            idx = int(text) - 1  # users count from 1
            if 0 <= idx < len(q.options):
                result.append(q.options[idx])
                continue
        matched = next(
            (o for o in q.options if q.normalize(o) == q.normalize(text)), None
        )
        result.append(matched if matched is not None else text)
    return result


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        v = value.strip().casefold()
        if v in {"true", "t", "yes", "y"}:
            return True
        if v in {"false", "f", "no", "n"}:
            return False
    if isinstance(value, (int, float)):
        return bool(value)
    return None


def _as_mapping(value: Any) -> dict[str, str]:
    """Coerce matching input (dict, list of pairs, or 'left = right' lines)."""
    if isinstance(value, dict):
        return {str(k): str(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        out: dict[str, str] = {}
        for item in value:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                out[str(item[0])] = str(item[1])
            elif isinstance(item, str) and "=" in item:
                left, right = item.split("=", 1)
                out[left.strip()] = right.strip()
        return out
    return {}