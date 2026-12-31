"""Schema-sync guard: the packaged schema must match the design contract.

The library ships a copy of design/schema/quiz.schema.json inside the
package (self-contained per ADR-004). These tests prevent drift between
the Architect's contract file and the packaged copy.
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DESIGN_SCHEMA = ROOT / "design" / "schema" / "quiz.schema.json"
PACKAGED_SCHEMA = ROOT / "src" / "quiz_engine" / "schema" / "quiz-1.x.schema.json"


def test_packaged_schema_exists():
    assert PACKAGED_SCHEMA.is_file(), "packaged schema copy is missing"


def test_packaged_schema_matches_design():
    if not DESIGN_SCHEMA.exists():
        pytest.skip("design schema not present")
    assert PACKAGED_SCHEMA.read_text(encoding="utf-8") == \
        DESIGN_SCHEMA.read_text(encoding="utf-8"), (
        "packaged schema drifted from design/schema/quiz.schema.json — "
        "re-copy the design file into src/quiz_engine/schema/"
    )


def test_packaged_schema_is_valid_draft_2020_12():
    from jsonschema import Draft202012Validator

    schema = json.loads(PACKAGED_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)  # raises on invalid meta-schema