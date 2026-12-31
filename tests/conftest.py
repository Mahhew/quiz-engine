"""Shared test fixtures: build quizzes in blueprint format."""

import json
import sys
from pathlib import Path

# Make src/ importable even if the package isn't installed (belt-and-braces
# alongside the pythonpath ini setting in pyproject.toml).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from quiz_engine.models import ImageRef, Question, QuestionType, Quiz


@pytest.fixture
def sample_quiz() -> Quiz:
    """An in-memory quiz covering all eight types (blueprint §3)."""
    questions = [
        Question(
            id="q1", type=QuestionType.SINGLE_SELECT,
            prompt="Which planet is known as the Red Planet?",
            options=["Venus", "Mars", "Jupiter"], answer="Mars",
            points=1, category="astronomy", section="Basics", difficulty="easy",
        ),
        Question(
            id="q2", type=QuestionType.MULTI_SELECT,
            prompt="Select ALL base SI units.",
            options=["metre", "second", "newton", "kilogram"],
            answer=["metre", "second", "kilogram"],
            scoring_mode="partial", points=2, weight=1.5,
            category="physics", section="Basics", difficulty="medium",
        ),
        Question(
            id="q3", type=QuestionType.TRUE_FALSE,
            prompt="Sound travels faster in water than in air.",
            answer=True, points=1, category="physics", section="Basics",
        ),
        Question(
            id="q4", type=QuestionType.FILL_IN_THE_BLANK,
            prompt="H₂O is the chemical formula for {{blank}}, also known as {{blank}}.",
            answer=[["Water", "water"], "dihydrogen monoxide"],
            points=2, category="chemistry", section="Core",
        ),
        Question(
            id="q5", type=QuestionType.SHORT_ANSWER,
            prompt="What gas do plants absorb from the atmosphere for photosynthesis?",
            answer=["carbon dioxide", "CO2"], match_mode="contains",
            image=ImageRef(src="assets/photosynthesis.png", alt="Diagram"),
            points=1, category="biology", section="Core",
        ),
        Question(
            id="q6", type=QuestionType.MATCHING,
            prompt="Match each element to its chemical symbol.",
            pairs=[("Sodium", "Na"), ("Iron", "Fe"), ("Gold", "Au")],
            distractors=["Ag", "Gd"], points=3,
            category="chemistry", section="Core",
        ),
        Question(
            id="q7", type=QuestionType.ORDERING,
            prompt="Order these biological structures from smallest to largest.",
            items=["cell", "tissue", "organ", "organ system"],
            scoring_mode="position", points=2,
            category="biology", section="Advanced",
        ),
        Question(
            id="q8", type=QuestionType.NUMERIC,
            prompt="What is the boiling point of water at sea level, in °C?",
            answer=100.0, tolerance_type="absolute", tolerance_value=0.5,
            points=1, category="physics", section="Advanced",
        ),
    ]
    return Quiz(
        id="sample-science", title="Sample Science Quiz", questions=questions,
        pass_threshold=0.6,
    )


@pytest.fixture
def write_quiz(tmp_path):
    """Helper writing a quiz dict as a JSON file; returns the path."""

    def _write(data: dict, name: str = "quiz.json") -> Path:
        path = tmp_path / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    return _write