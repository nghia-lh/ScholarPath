
import shutil

import pytest

from backend.app.profile_evaluator import (
    evaluate_target,
)


pytestmark = pytest.mark.skipif(
    shutil.which("swipl") is None,
    reason="SWI-Prolog is required",
)


def make_rule(certificate: str, minimum: float) -> dict:
    return {
        "field": "language_certificates",
        "certificate": certificate,
        "operator": "minimum",
        "expected": minimum,
        "verified": True,
        "source_ids": ["synthetic_test_source"],
    }


def make_target(rules: list) -> dict:
    return {
        "id": "synthetic_test_program",
        "program_name": "Synthetic Test Program",
        "verification": {
            "eligibility_automation_ready": True,
            "requirements_complete": True,
        },
        "eligibility_rules": rules,
    }


def make_profile(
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


def evaluate(rules: list, profile: dict) -> dict:
    return evaluate_target(
        make_target(rules),
        profile,
        "admission",
    )


def language_or_rule() -> dict:
    return {
        "operator": "any",
        "rules": [
            make_rule("IELTS Academic", 7.0),
            make_rule("TOEFL iBT", 100),
        ],
    }


def test_ielts_satisfies_or_without_toefl():
    result = evaluate(
        [language_or_rule()],
        make_profile(ielts="7.5"),
    )

    assert result["status"] == "satisfied"
    assert result["evaluation_performed"] is True


def test_toefl_satisfies_or_when_ielts_fails():
    result = evaluate(
        [language_or_rule()],
        make_profile(ielts="6.5", toefl="105"),
    )

    assert result["status"] == "satisfied"


def test_both_scores_below_threshold():
    result = evaluate(
        [language_or_rule()],
        make_profile(ielts="6.5", toefl="90"),
    )

    assert result["status"] == "violated"


def test_missing_both_certificates_is_unknown():
    result = evaluate(
        [language_or_rule()],
        make_profile(),
    )

    assert result["status"] == "unknown"


def test_failed_ielts_missing_toefl_is_unknown():
    result = evaluate(
        [language_or_rule()],
        make_profile(ielts="6.5"),
    )

    assert result["status"] == "unknown"


def test_sat_is_not_treated_as_ielts():
    profile = make_profile()

    profile["academic_tests"] = [
        {
            "exam": "SAT",
            "score": "1500",
            "test_year": 2026,
        }
    ]

    result = evaluate(
        [make_rule("IELTS Academic", 7.0)],
        profile,
    )

    assert result["status"] == "unknown"


def test_unverified_rule_is_not_evaluated():
    rule = make_rule("IELTS Academic", 7.0)
    rule["verified"] = False

    result = evaluate(
        [rule],
        make_profile(ielts="8.0"),
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False


def test_incomplete_requirement_set_is_not_evaluated():
    target = make_target([
        make_rule("IELTS Academic", 7.0)
    ])

    target["verification"]["requirements_complete"] = False

    result = evaluate_target(
        target,
        make_profile(ielts="8.0"),
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False


def test_gpa_scale_mismatch_is_unknown():
    target = make_target([
        {
            "field": "gpa",
            "operator": "minimum",
            "expected": 3.0,
            "scale": "4.0",
            "verified": True,
            "source_ids": ["synthetic_test_source"],
        }
    ])

    result = evaluate_target(
        target,
        {
            "gpa": 8.5,
            "gpa_scale": "10.0",
        },
        "admission",
    )

    assert result["status"] == "unknown"


def test_group_all_requires_every_condition():
    rules = [
        {
            "operator": "all",
            "rules": [
                make_rule("IELTS Academic", 7.0),
                {
                    "field": "gpa",
                    "operator": "minimum",
                    "expected": 3.0,
                    "scale": "4.0",
                    "verified": True,
                    "source_ids": ["synthetic_test_source"],
                },
            ],
        }
    ]

    profile = make_profile(ielts="7.5")
    profile["gpa"] = 3.5
    profile["gpa_scale"] = "4.0"

    result = evaluate(rules, profile)

    assert result["status"] == "satisfied"
