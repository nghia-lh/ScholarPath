
from __future__ import annotations

import shutil

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import (
    RuleTreeError,
    evaluate_verified_tree,
)


SOURCE = "synthetic_test_source"
TRUSTED_SOURCES = {SOURCE}


def leaf(field, operator, expected, **extra):
    return {
        "field": field,
        "operator": operator,
        "expected": expected,
        "source_ids": [SOURCE],
        "verified": True,
        **extra,
    }


def evaluate(rules, profile):
    return evaluate_verified_tree(
        rules=rules,
        profile=profile,
        resolver=get_actual_value,
        trusted_sources=TRUSTED_SOURCES,
    )


def require_prolog():
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog is required")


def test_nested_and_or_single_prolog_evaluation():
    require_prolog()

    rules = [
        {
            "operator": "all",
            "rules": [
                leaf("gpa", "minimum", 3.0, scale="4.0"),
                {
                    "operator": "any",
                    "rules": [
                        leaf("ielts", "minimum", 7.0),
                        leaf("toefl", "minimum", 100),
                    ],
                },
            ],
        }
    ]

    result = evaluate(
        rules,
        {
            "gpa": 3.5,
            "gpa_scale": "4.0",
            "ielts": 6.5,
            "toefl": 105,
        },
    )

    assert result["status"] == "satisfied"
    assert result["reasoning_engine"] == "swi_prolog"

    tree = result["conditions"][0]
    assert tree["operator"] == "all"
    assert tree["status"] == "satisfied"

    language_group = tree["children"][1]
    assert language_group["operator"] == "any"
    assert language_group["status"] == "satisfied"

    assert [
        child["status"]
        for child in language_group["children"]
    ] == ["violated", "satisfied"]


def test_missing_language_is_unknown():
    require_prolog()

    result = evaluate(
        [leaf("ielts", "minimum", 7.0)],
        {},
    )

    assert result["status"] == "unknown"
    assert result["conditions"][0]["actual"] is None


def test_incompatible_gpa_scale_is_unknown():
    require_prolog()

    result = evaluate(
        [leaf("gpa", "minimum", 3.0, scale="4.0")],
        {
            "gpa": 3.8,
            "gpa_scale": "10.0",
        },
    )

    assert result["status"] == "unknown"
    assert result["conditions"][0]["actual"] is None


def test_source_trace_is_preserved():
    require_prolog()

    result = evaluate(
        [leaf("nationality", "equals", "Vietnam")],
        {"nationality": "Vietnam"},
    )

    condition = result["conditions"][0]

    assert condition["status"] == "satisfied"
    assert condition["source_ids"] == [SOURCE]
    assert condition["field"] == "nationality"


def test_unknown_source_is_rejected():
    require_prolog()

    rule = leaf("gpa", "minimum", 3.0, scale="4.0")
    rule["source_ids"] = ["invented_source"]

    with pytest.raises(RuleTreeError):
        evaluate(
            [rule],
            {"gpa": 3.5, "gpa_scale": "4.0"},
        )


def test_unverified_rule_is_rejected():
    require_prolog()

    rule = leaf("nationality", "equals", "Vietnam")
    rule["verified"] = False

    with pytest.raises(RuleTreeError):
        evaluate(
            [rule],
            {"nationality": "Vietnam"},
        )


def test_empty_rules_are_rejected():
    require_prolog()

    with pytest.raises(RuleTreeError):
        evaluate([], {})


def test_certificate_rule_preserves_identity():
    require_prolog()

    rules = [
        leaf(
            "language_certificates",
            "minimum",
            7.0,
            certificate="IELTS Academic",
        )
    ]

    profile = {
        "language_certificates": [
            {
                "certificate": "IELTS Academic",
                "score": "7.5",
            }
        ]
    }

    result = evaluate(rules, profile)
    condition = result["conditions"][0]

    assert result["status"] == "satisfied"
    assert condition["certificate"] == "IELTS Academic"
    assert condition["actual"] == 7.5


@pytest.mark.parametrize(
    "bad_operator",
    [
        None,
        [],
        ["all"],
        {"kind": "minimum"},
        123,
    ],
)
def test_malformed_operator_rejected_before_prolog(
    monkeypatch,
    bad_operator,
):
    import backend.app.verified_tree_bridge as bridge

    monkeypatch.setattr(
        bridge.shutil,
        "which",
        lambda name: "/fake/swipl",
    )

    def forbid_prolog(*args, **kwargs):
        pytest.fail(
            "Malformed rule must not reach Prolog"
        )

    monkeypatch.setattr(
        bridge,
        "evaluate_requirements",
        forbid_prolog,
    )

    rule = leaf(
        "nationality",
        "equals",
        "Vietnam",
    )
    rule["operator"] = bad_operator

    with pytest.raises(
        RuleTreeError,
        match="operator",
    ):
        evaluate(
            [rule],
            {"nationality": "Vietnam"},
        )


def test_malformed_trusted_source_registry_rejected(
    monkeypatch,
):
    import backend.app.verified_tree_bridge as bridge

    monkeypatch.setattr(
        bridge.shutil,
        "which",
        lambda name: "/fake/swipl",
    )

    with pytest.raises(
        RuleTreeError,
        match="set of strings",
    ):
        evaluate_verified_tree(
            rules=[
                leaf(
                    "nationality",
                    "equals",
                    "Vietnam",
                )
            ],
            profile={"nationality": "Vietnam"},
            resolver=get_actual_value,
            trusted_sources={SOURCE, 123},
        )


def test_malformed_rule_field_rejected_before_prolog(
    monkeypatch,
):
    import backend.app.verified_tree_bridge as bridge

    monkeypatch.setattr(
        bridge.shutil,
        "which",
        lambda name: "/fake/swipl",
    )

    rule = leaf(
        "nationality",
        "equals",
        "Vietnam",
    )
    rule["field"] = "   "

    with pytest.raises(
        RuleTreeError,
        match="field",
    ):
        evaluate(
            [rule],
            {"nationality": "Vietnam"},
        )

def test_verified_not_prolog_status_and_explanation():
    require_prolog()

    result = evaluate(
        [{
            "operator": "not",
            "rule": leaf(
                "nationality", "equals", "Japan"
            ),
        }],
        {"nationality": "Vietnam"},
    )

    assert result["status"] == "satisfied"

    group = result["conditions"][0]

    assert group["operator"] == "not"
    assert group["children"][0]["status"] == "violated"


def test_verified_not_unknown_stays_unknown():
    require_prolog()

    result = evaluate(
        [{
            "operator": "not",
            "rule": leaf(
                "nationality", "equals", "Japan"
            ),
        }],
        {},
    )

    assert result["status"] == "unknown"


def test_verified_at_least_prolog_status_and_explanation():
    require_prolog()

    rules = [{
        "operator": "at_least",
        "count": 2,
        "rules": [
            leaf(
                "nationality", "equals", "Vietnam"
            ),
            leaf("ielts", "minimum", 7.0),
            leaf("toefl", "minimum", 90),
        ],
    }]

    result = evaluate(
        rules,
        {
            "nationality": "Vietnam",
            "ielts": 6.0,
            "toefl": 100,
        },
    )

    assert result["status"] == "satisfied"
    assert (
        result["conditions"][0]["operator"]
        == "at_least"
    )
    assert result["conditions"][0]["expected"] == 2
    assert len(
        result["conditions"][0]["children"]
    ) == 3


@pytest.mark.parametrize(
    "count",
    [-1, 0, True, 4, 1.5],
)
def test_verified_at_least_invalid_count_rejected(count):
    require_prolog()

    with pytest.raises(RuleTreeError):
        evaluate(
            [{
                "operator": "at_least",
                "count": count,
                "rules": [
                    leaf(
                        "nationality",
                        "equals",
                        "Vietnam",
                    )
                ],
            }],
            {"nationality": "Vietnam"},
        )
