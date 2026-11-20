import pytest

from backend.app import profile_evaluator as evaluator


def test_unverified_program_returns_unknown():
    target = {
        "id": "demo_program",
        "program_name": "Demo MSc",
        "verification": {
            "eligibility_automation_ready": False
        }
    }

    result = evaluator.evaluate_target(
        target,
        {"gpa": 3.5},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False


def test_verified_requirements_call_prolog(monkeypatch):
    target = {
        "id": "test_program",
        "program_name": "Synthetic Test Program",
        "verification": {
            "eligibility_automation_ready": True,
            "requirements_complete": True,
        },
        "eligibility_rules": [
            {
                "field": "ielts",
                "operator": "minimum",
                "expected": 7.0,
                "verified": True,
                "source_ids": ["synthetic_test_source"]
            }
        ],
    }

    calls = []

    def fake_check(operator, expected, actual):
        calls.append((operator, expected, actual))
        return {"status": "satisfied"}

    monkeypatch.setattr(
        evaluator,
        "check_with_prolog",
        fake_check,
    )
    monkeypatch.setattr(
        evaluator,
        "combine_with_prolog",
        lambda statuses: statuses[0],
    )

    result = evaluator.evaluate_target(
        target,
        {"ielts": 7.5},
        "admission",
    )

    assert calls == [("minimum", 7.0, 7.5)]
    assert result["status"] == "satisfied"
    assert result["evaluation_performed"] is True


def test_missing_rule_evidence_returns_unknown():
    target = {
        "id": "test_program",
        "verification": {
            "eligibility_automation_ready": True,
            "requirements_complete": True,
        },
        "eligibility_rules": [
            {
                "field": "ielts",
                "operator": "minimum",
                "expected": 7.0,
                "verified": False,
                "source_ids": [],
            }
        ],
    }

    result = evaluator.evaluate_target(
        target,
        {"ielts": 8.0},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False


def test_unknown_program_id():
    with pytest.raises(ValueError):
        evaluator.evaluate_profile(
            profile={},
            program_id="does_not_exist",
        )


def test_gpa_scale_mismatch_returns_unknown(monkeypatch):
    target = {
        "id": "synthetic_gpa_test",
        "verification": {
            "eligibility_automation_ready": True,
            "requirements_complete": True,
        },
        "eligibility_rules": [
            {
                "field": "gpa",
                "operator": "minimum",
                "expected": 3.0,
                "scale": "4.0",
                "verified": True,
                "source_ids": ["synthetic_test_source"],
            }
        ],
    }

    def unexpected_check(*args):
        raise AssertionError(
            "GPA must not be compared across scales"
        )

    monkeypatch.setattr(
        evaluator,
        "check_with_prolog",
        unexpected_check,
    )
    monkeypatch.setattr(
        evaluator,
        "combine_with_prolog",
        lambda statuses: "unknown",
    )

    result = evaluator.evaluate_target(
        target,
        {"gpa": 8.5, "gpa_scale": "10.0"},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["conditions"][0]["status"] == "unknown"
