import shutil

import pytest

from backend.app.profile_evaluator import evaluate_target


pytestmark = pytest.mark.skipif(
    shutil.which("swipl") is None,
    reason="SWI-Prolog is required",
)


def language_rule(
    certificate: str,
    minimum: float,
    source: str,
) -> dict:
    return {
        "field": "language_certificates",
        "certificate": certificate,
        "operator": "minimum",
        "expected": minimum,
        "verified": True,
        "source_ids": [source],
    }


def sample_target(rules: list[dict]) -> dict:
    return {
        "id": "synthetic_module11b_program",
        "program_name": "Synthetic Test Program",
        "verification": {
            "eligibility_automation_ready": True,
            "requirements_complete": True,
        },
        "eligibility_rules": rules,
    }


def language_or_group() -> dict:
    return {
        "operator": "any",
        "rules": [
            language_rule(
                "IELTS Academic",
                7.0,
                "synthetic_ielts_source",
            ),
            language_rule(
                "TOEFL iBT",
                100,
                "synthetic_toefl_source",
            ),
        ],
    }


def sample_profile(
    ielts: str | None = None,
    toefl: str | None = None,
) -> dict:
    certificates = []

    if ielts is not None:
        certificates.append({
            "certificate": "IELTS Academic",
            "score": ielts,
            "test_year": 2026,
        })

    if toefl is not None:
        certificates.append({
            "certificate": "TOEFL iBT",
            "score": toefl,
            "test_year": 2026,
        })

    return {
        "nationality": "Vietnam",
        "degree_level": "master",
        "language_certificates": certificates,
    }


def test_admission_target_type_matches_frontend_contract():
    result = evaluate_target(
        sample_target([language_or_group()]),
        sample_profile(ielts="7.5"),
        "admission",
    )

    assert result["target_type"] == "admission"
    assert result["target_id"] == "synthetic_module11b_program"
    assert result["evaluation_performed"] is True


def test_or_group_contains_child_condition_details():
    result = evaluate_target(
        sample_target([language_or_group()]),
        sample_profile(ielts="7.5"),
        "admission",
    )

    assert result["status"] == "satisfied"

    assert len(result["conditions"]) == 1

    group = result["conditions"][0]

    assert group["operator"] == "any"
    assert group["status"] == "satisfied"
    assert len(group["children"]) == 2

    ielts = group["children"][0]
    toefl = group["children"][1]

    assert ielts["certificate"] == "IELTS Academic"
    assert ielts["expected"] == 7.0
    assert ielts["actual"] == 7.5
    assert ielts["status"] == "satisfied"
    assert ielts["source_ids"] == ["synthetic_ielts_source"]

    assert toefl["certificate"] == "TOEFL iBT"
    assert toefl["actual"] is None
    assert toefl["status"] == "unknown"
    assert toefl["source_ids"] == ["synthetic_toefl_source"]


def test_missing_language_scores_remain_unknown():
    result = evaluate_target(
        sample_target([language_or_group()]),
        sample_profile(),
        "admission",
    )

    assert result["status"] == "unknown"

    group = result["conditions"][0]

    assert group["status"] == "unknown"

    assert all(
        child["status"] == "unknown"
        for child in group["children"]
    )


def test_nested_all_and_any_tree():
    target = sample_target([
        {
            "operator": "all",
            "rules": [
                language_or_group(),
                {
                    "field": "gpa",
                    "operator": "minimum",
                    "expected": 3.0,
                    "scale": "4.0",
                    "verified": True,
                    "source_ids": ["synthetic_gpa_source"],
                },
            ],
        }
    ])

    profile = sample_profile(ielts="7.5")
    profile["gpa"] = 3.6
    profile["gpa_scale"] = "4.0"

    result = evaluate_target(
        target,
        profile,
        "admission",
    )

    assert result["status"] == "satisfied"

    outer_group = result["conditions"][0]

    assert outer_group["operator"] == "all"
    assert outer_group["status"] == "satisfied"

    language_group = outer_group["children"][0]
    gpa = outer_group["children"][1]

    assert language_group["operator"] == "any"
    assert language_group["status"] == "satisfied"

    assert gpa["field"] == "gpa"
    assert gpa["status"] == "satisfied"
    assert gpa["actual"] == 3.6


def test_incomplete_rule_set_returns_no_tree():
    target = sample_target([
        language_rule(
            "IELTS Academic",
            7.0,
            "synthetic_source",
        )
    ])

    target["verification"]["requirements_complete"] = False

    result = evaluate_target(
        target,
        sample_profile(ielts="8.0"),
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["conditions"] == []
