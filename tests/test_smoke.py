"""Smoke test: verifies the pytest harness runs in this repo.

Bootstrap artifact from the DevOps pipeline setup — replace/extend with
real application tests as the project is scaffolded.
"""


def test_pytest_harness_runs():
    assert 1 + 1 == 2