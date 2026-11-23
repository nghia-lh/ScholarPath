
import shutil

import pytest

from backend.app.prolog_bridge import evaluate_requirements
from backend.app.scholarship_prolog_bridge import (
    check_with_prolog,
    combine_with_prolog,
)


pytestmark = pytest.mark.skipif(
    shutil.which("swipl") is None,
    reason="SWI-Prolog is required",
)


def legacy_rule(rule_id, expression):
    return {
        "id": rule_id,
        "expr": expression,
    }


def test_legacy_json_uses_prolog():
    result = evaluate_requirements(
        [
            legacy_rule(
                "gpa",
                {
                    "kind": "min",
                    "field": "gpa",
                    "value": 3.0,
                },
            )
        ],
        {"gpa": 3.6},
    )

    assert result["status"] == "eligible"
    assert result["reasoning_engine"] == "swi_prolog"


def test_missing_data_is_unknown():
    result = evaluate_requirements(
        [
            legacy_rule(
                "gpa",
                {
                    "kind": "min",
                    "field": "gpa",
                    "value": 3.0,
                },
            )
        ],
        {},
    )

    assert result["status"] == "unknown"
    assert result["checks"][0]["actual"] is None


def test_empty_requirements_unknown():
    result = evaluate_requirements([], {})

    assert result["status"] == "unknown"


def test_nested_logic():
    result = evaluate_requirements(
        [
            legacy_rule(
                "academic_requirements",
                {
                    "kind": "all",
                    "items": [
                        {
                            "kind": "min",
                            "field": "gpa",
                            "value": 3.0,
                        },
                        {
                            "kind": "any",
                            "items": [
                                {
                                    "kind": "min",
                                    "field": "ielts",
                                    "value": 7.0,
                                },
                                {
                                    "kind": "min",
                                    "field": "toefl",
                                    "value": 100,
                                },
                            ],
                        },
                    ],
                },
            )
        ],
        {
            "gpa": 3.5,
            "ielts": 6.5,
            "toefl": 105,
        },
    )

    assert result["status"] == "eligible"

    tree = result["checks"][0]
    assert tree["status"] == "satisfied"
    assert len(tree["children"]) == 2


def test_not_preserves_unknown():
    result = evaluate_requirements(
        [
            legacy_rule(
                "not_restricted",
                {
                    "kind": "not",
                    "item": {
                        "kind": "equals",
                        "field": "restricted",
                        "value": True,
                    },
                },
            )
        ],
        {},
    )

    assert result["status"] == "unknown"


def test_at_least_two():
    result = evaluate_requirements(
        [
            legacy_rule(
                "two_achievements",
                {
                    "kind": "at_least",
                    "count": 2,
                    "items": [
                        {
                            "kind": "equals",
                            "field": "research",
                            "value": True,
                        },
                        {
                            "kind": "equals",
                            "field": "publication",
                            "value": True,
                        },
                        {
                            "kind": "equals",
                            "field": "internship",
                            "value": True,
                        },
                    ],
                },
            )
        ],
        {
            "research": True,
            "publication": False,
            "internship": True,
        },
    )

    assert result["status"] == "eligible"


def test_verified_atomic_bridge_still_works():
    result = check_with_prolog(
        "minimum",
        3.0,
        3.6,
    )

    assert result["status"] == "satisfied"
    assert result["reasoning_engine"] == "swi_prolog"


def test_verified_and_or_bridge_still_works():
    assert combine_with_prolog(
        ["satisfied", "unknown"],
        mode="and",
    ) == "unknown"

    assert combine_with_prolog(
        ["satisfied", "unknown"],
        mode="or",
    ) == "satisfied"


def test_empty_group_unknown():
    for kind in ("all", "any"):
        result = evaluate_requirements(
            [
                legacy_rule(
                    "empty_group",
                    {
                        "kind": kind,
                        "items": [],
                    },
                )
            ],
            {},
        )

        assert result["status"] == "unknown"
