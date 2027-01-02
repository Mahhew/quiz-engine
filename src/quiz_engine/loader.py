"""Import quizzes from JSON: schema validation, cross-field checks, defaults.

Validation pipeline (blueprint §4):
  1. Parse JSON; require a top-level object.
  2. ``schema_version`` must be semver with a supported major (1.x);
     unknown majors are rejected with a clear error (ADR-002).
  3. Validate against the packaged JSON Schema (draft 2020-12) — a copy of
     design/schema/quiz.schema.json shipped inside the package so the
     library is self-contained. tests/test_schema_sync.py guards drift.
  4. Cross-field rules that JSON Schema cannot express, reported with
     question ids: unique ids, single_select.answer ∈ options,
     multi_select.answer ⊆ options, fill_in_the_blank blank-count ==
     answer-entry-count, timing.seconds present when mode ≠ none, and
     image paths existing per the on_missing_image policy.

All problems are collected so authors get the full fix list in one pass.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import ImageRef, Question, QuestionType, Quiz

SUPPORTED_SCHEMA_MAJOR = 1

_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
_BLANK_TOKEN_RE = re.compile(r"\{\{blank\}\}")

_SCHEMA_PATH = Path(__file__).resolve().parent / "schema" / "quiz-1.x.schema.json"
_schema_cache: dict[str, Any] | None = None


class QuizLoadError(Exception):
    """Raised when a quiz file cannot be imported (bad JSON, schema or cross-field errors)."""


def _load_schema() -> dict[str, Any]:
    """Load the packaged JSON Schema (cached)."""
    global _schema_cache
    if _schema_cache is None:
        _schema_cache = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    return _schema_cache


def load_quiz(path: str | Path) -> Quiz:
    """Load and validate a quiz from a JSON file.

    Raises QuizLoadError listing every validation problem if the file is
    invalid. Image references resolve relative to the quiz file's own
    directory (blueprint §5) and are checked per the on_missing_image policy.
    """
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise QuizLoadError(f"{path}: invalid JSON: {exc}") from exc
    except OSError as exc:
        raise QuizLoadError(f"{path}: cannot read file: {exc}") from exc

    if not isinstance(raw, dict):
        raise QuizLoadError(f"{path}: top level must be a JSON object")

    errors: list[str] = []

    # schema_version gate (ADR-002): semver required; unknown majors rejected.
    sv = raw.get("schema_version")
    if isinstance(sv, str) and _SEMVER_RE.match(sv):
        major = int(sv.split(".")[0])
        if major != SUPPORTED_SCHEMA_MAJOR:
            errors.append(
                f"schema_version {sv!r}: unsupported major version "
                f"(supported: {SUPPORTED_SCHEMA_MAJOR}.x)"
            )
    else:
        errors.append(
            "schema_version is required and must be semver, e.g. '1.0.0' "
            "(also enforced by the JSON Schema)"
        )

    errors.extend(_schema_errors(raw))
    errors.extend(_cross_field_errors(raw))
    errors.extend(_image_errors(raw, path))

    if errors:
        raise QuizLoadError(f"{path}:\n- " + "\n- ".join(errors))

    return _build_quiz(raw, source_path=path)


# ------------------------------------------------------------------ schema

def _schema_errors(data: dict[str, Any]) -> list[str]:
    """JSON Schema validation (draft 2020-12) via jsonschema."""
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:  # pragma: no cover - dependency declared in pyproject
        raise QuizLoadError(
            "the 'jsonschema' package is required (pip install jsonschema)"
        ) from exc

    validator = Draft202012Validator(_load_schema())
    errors: list[str] = []
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        loc = "$" + "".join(
            f"[{p}]" if isinstance(p, int) else f".{p}" for p in err.absolute_path
        )
        errors.append(f"{loc}: {err.message}")
    return errors


# ------------------------------------------------------------- cross-field

def _cross_field_errors(data: dict[str, Any]) -> list[str]:
    """Rules JSON Schema cannot express (blueprint §4), with question ids."""
    errors: list[str] = []
    questions = data.get("questions")
    if not isinstance(questions, list):
        return errors  # schema validation already reported this

    seen_ids: set[str] = set()
    for i, q in enumerate(questions):
        if not isinstance(q, dict):
            continue  # schema validation reports non-object questions
        qid = q.get("id", f"questions[{i}]")
        label = f"question {qid!r}"

        if qid in seen_ids:
            errors.append(f"{label}: duplicate question id")
        seen_ids.add(qid)

        qtype = q.get("type")
        options = q.get("options") or []
        answer = q.get("answer")

        if qtype == "single_select" and isinstance(answer, str):
            if answer not in options:
                errors.append(f"{label}: single_select answer {answer!r} not in options")
        elif qtype == "multi_select" and isinstance(answer, list):
            bad = [a for a in answer if a not in options]
            if bad:
                errors.append(f"{label}: multi_select answers not in options: {bad}")
        elif qtype == "fill_in_the_blank" and isinstance(q.get("prompt"), str):
            blanks = len(_BLANK_TOKEN_RE.findall(q["prompt"]))
            if isinstance(answer, list) and blanks and blanks != len(answer):
                errors.append(
                    f"{label}: fill_in_the_blank has {blanks} {{{{blank}}}} token(s) "
                    f"but {len(answer)} answer entry/entries"
                )

    settings = data.get("settings")
    if isinstance(settings, dict):
        timing = settings.get("timing")
        if (isinstance(timing, dict) and timing.get("mode") not in (None, "none")
                and not isinstance(timing.get("seconds"), (int, float))):
            errors.append(
                "settings.timing: 'seconds' is required when mode is not 'none'"
            )

    return errors


def _image_errors(data: dict[str, Any], quiz_path: Path) -> list[str]:
    """Missing-image errors under the strict policy (the warn policy defers
    to load-time warnings collected in _build_quiz)."""
    policy = "warn"
    settings = data.get("settings")
    if isinstance(settings, dict) and isinstance(settings.get("on_missing_image"), str):
        policy = settings["on_missing_image"]

    errors: list[str] = []
    for q in data.get("questions", []):
        if not isinstance(q, dict):
            continue
        image = q.get("image")
        if isinstance(image, dict) and image.get("src"):
            img_path = quiz_path.parent / image["src"]
            if not img_path.is_file() and policy == "strict":
                errors.append(
                    f"question {q.get('id', '?')!r}: image not found: {image['src']}"
                )
    return errors


# ------------------------------------------------------------------ build

def _build_quiz(data: dict[str, Any], source_path: Path) -> Quiz:
    """Construct the in-memory Quiz, applying schema defaults."""
    settings = data.get("settings") or {}
    timing = settings.get("timing") or {}

    quiz = Quiz(
        id=data["id"],
        title=data["title"],
        questions=[_build_question(q) for q in data["questions"]],
        schema_version=data["schema_version"],
        description=data.get("description", ""),
        author=data.get("author", ""),
        shuffle_questions=bool(settings.get("shuffle_questions", False)),
        shuffle_options=bool(settings.get("shuffle_options", False)),
        random_seed=settings.get("random_seed"),
        pass_threshold=settings.get("pass_threshold"),
        timing_mode=timing.get("mode", "none"),
        timing_seconds=timing.get("seconds"),
        on_missing_image=settings.get("on_missing_image", "warn"),
        feedback_mode=settings.get("feedback_mode", "end"),
        confidence=bool(settings.get("confidence", False)),
        source_path=source_path,
    )

    # Warn-policy image findings are non-fatal: collect them as warnings
    # (blueprint §5) rather than failing validation.
    for q in quiz.questions:
        if q.image and not (source_path.parent / q.image.src).is_file():
            quiz.load_warnings.append(
                f"question {q.id!r}: image not found: {q.image.src} "
                "(on_missing_image=warn — question remains functional)"
            )
    return quiz


def _build_question(raw: dict[str, Any]) -> Question:
    """Normalize one raw question dict into a Question, applying defaults
    (points=1, weight=1, scoring/match/tolerance defaults per blueprint §3)."""
    qtype = QuestionType(raw["type"])
    q = Question(
        id=raw["id"],
        type=qtype,
        prompt=raw["prompt"],
        points=float(raw.get("points", 1)),
        weight=float(raw.get("weight", 1)),
        category=raw.get("category", ""),
        section=raw.get("section", ""),
        tags=list(raw.get("tags", [])),
        difficulty=raw.get("difficulty", ""),
        hint=raw.get("hint", ""),
        explanation=raw.get("explanation", ""),
    )

    if raw.get("image"):
        q.image = ImageRef(src=raw["image"]["src"], alt=raw["image"].get("alt", ""))

    if qtype is QuestionType.SINGLE_SELECT:
        q.options = list(raw["options"])
        q.answer = raw["answer"]

    elif qtype is QuestionType.MULTI_SELECT:
        q.options = list(raw["options"])
        q.answer = list(raw["answer"])
        q.scoring_mode = (raw.get("scoring") or {}).get("mode", "all_or_nothing")

    elif qtype is QuestionType.TRUE_FALSE:
        q.answer = bool(raw["answer"])

    elif qtype is QuestionType.FILL_IN_THE_BLANK:
        q.answer = list(raw["answer"])

    elif qtype is QuestionType.SHORT_ANSWER:
        q.answer = raw["answer"]
        match = raw.get("match") or {}
        q.match_mode = match.get("mode", "exact")
        q.case_sensitive = bool(match.get("case_sensitive", False))

    elif qtype is QuestionType.MATCHING:
        q.pairs = [(p["left"], p["right"]) for p in raw["pairs"]]
        q.distractors = list(raw.get("distractors", []))

    elif qtype is QuestionType.ORDERING:
        q.items = list(raw["items"])
        q.scoring_mode = (raw.get("scoring") or {}).get("mode", "position")

    elif qtype is QuestionType.NUMERIC:
        q.answer = float(raw["answer"])
        tol = raw.get("tolerance") or {}
        q.tolerance_type = tol.get("type", "absolute")
        q.tolerance_value = float(tol.get("value", 0))

    return q