
import shutil

import pytest

from backend.app.engine import (
    evaluate,
    evaluate_set,
)
from backend.app.prolog_bridge import (
    evaluate_requirements,
)


def test_empty_requirements_are_unknown():
    result = evaluate_set([], {})

    assert result["status"] == "unknown"
    assert result["checks"] == []


def test_empty_and_is_unknown():
    result = evaluate(
        {
            "kind": "all",
            "items": [],
        },
        {},
    )

    assert result["status"] == "unknown"


def test_empty_or_is_unknown():
    result = evaluate(
        {
            "kind": "any",
            "items": [],
        },
        {},
    )

    assert result["status"] == "unknown"


@pytest.mark.parametrize(
    "requirements,profile,expected",
    [
        ([], {}, "unknown"),
        (
            [
                {
                    "id": "gpa",
                    "expr": {
                        "kind": "min",
                        "field": "gpa",
                        "value": 3.0,
                    },
                }
            ],
            {"gpa": 3.5},
            "eligible",
        ),
        (
            [
                {
                    "id": "gpa",
                    "expr": {
                        "kind": "min",
                        "field": "gpa",
                        "value": 3.0,
                    },
                }
            ],
            {"gpa": 2.5},
            "ineligible",
        ),
        (
            [
                {
                    "id": "gpa",
                    "expr": {
                        "kind": "min",
                        "field": "gpa",
                        "value": 3.0,
                    },
                }
            ],
            {},
            "unknown",
        ),
    ],
)
def test_reference_and_prolog_agree(
    requirements,
    profile,
    expected,
):
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog is not installed")

    reference = evaluate_set(
        requirements,
        profile,
    )

    actual = evaluate_requirements(
        requirements,
        profile,
    )

    assert reference["status"] == expected
    assert actual["status"] == expected
    assert actual["reasoning_engine"] == "swi_prolog"
