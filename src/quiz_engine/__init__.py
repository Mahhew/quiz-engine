"""Quiz Engine — comprehensive quiz testing software (blueprint v1).

Public API (library-first per ADR-004; importable without the CLI):

    from quiz_engine import load_quiz, score_attempt

    quiz = load_quiz("quizzes/demo.json")   # validates schema + images
    report = score_attempt(quiz, {"q1": "Mars", ...})
    report.total / report.by_category / report.by_section / report.questions

The JSON format contract is design/schema/quiz.schema.json (draft
2020-12, schema_version 1.x); a packaged copy ships inside the package.
"""

from .export import (
    export_csv,
    export_json,
    list_attempts,
    load_attempt,
    persist_attempt,
    report_to_csv_rows,
    results_dir,
)
from .graders import GradeResult, grade
from .loader import QuizLoadError, load_quiz
from .models import ImageRef, Question, QuestionType, Quiz, normalize_text
from .scoring import (
    QuestionResult,
    Report,
    build_report,
    grade_response,
    make_question_result,
    new_attempt_id,
    score_attempt,
)
from .session import QuizSession, Response

__version__ = "0.1.0"

__all__ = [
    "GradeResult",
    "ImageRef",
    "Question",
    "QuestionResult",
    "QuestionType",
    "Quiz",
    "QuizLoadError",
    "QuizSession",
    "Report",
    "Response",
    "build_report",
    "export_csv",
    "export_json",
    "grade",
    "grade_response",
    "list_attempts",
    "load_attempt",
    "load_quiz",
    "make_question_result",
    "new_attempt_id",
    "normalize_text",
    "persist_attempt",
    "report_to_csv_rows",
    "results_dir",
    "score_attempt",
]