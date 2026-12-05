
import shutil

import pytest

from backend.app import profile_evaluator as evaluator


# ============================================================
# SCHOLARPATH - VERIFIED PROFILE EVALUATOR TESTS
#
# SWI-Prolog is the authoritative reasoning engine.
#
# Tests use synthetic requirements and synthetic sources.
# No synthetic source is added to the real knowledge base.
# ============================================================


SOURCE_ID = "synthetic_test_source"


@pytest.fixture
def synthetic_source_registry(monkeypatch):
    """
    Provide a synthetic source registry for tests only.

    This fixture does not modify:
        data/verified/sources.json

    Source validation in production remains unchanged.
    """

    sources = [
        {
            "id": SOURCE_ID,
            "url": "https://example.org/test-only",
        }
    ]

    monkeypatch.setattr(
        evaluator,
        "get_verified_sources",
        lambda: sources,
    )

    return sources


# ============================================================
# 1. INCOMPLETE / UNVERIFIED PROGRAM
# ============================================================


def test_unverified_program_returns_unknown():
    target = {
        "id": "demo_program",
        "program_name": "Demo MSc",
        "verification": {
            "eligibility_automation_ready": False,
        },
    }

    result = evaluator.evaluate_target(
        target,
        {"gpa": 3.5},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["reasoning_engine"] == "not_evaluated"
    assert result["conditions"] == []


# ============================================================
# 2. VERIFIED REQUIREMENTS USE REAL SWI-PROLOG
# ============================================================


def test_verified_requirements_call_prolog(
    synthetic_source_registry,
):
    """
    The full verified requirement tree must be evaluated
    by SWI-Prolog, not by Python comparisons.

    This replaces the old check_with_prolog monkeypatch.
    """

    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog is required")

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
                "source_ids": [SOURCE_ID],
            }
        ],
    }

    result = evaluator.evaluate_target(
        target,
        {"ielts": 7.5},
        "admission",
    )

    assert result["target_id"] == "test_program"
    assert result["target_type"] == "admission"

    assert result["status"] == "satisfied"
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evaluation_performed"] is True

    assert len(result["conditions"]) == 1

    condition = result["conditions"][0]

    assert condition["field"] == "ielts"
    assert condition["operator"] == "minimum"
    assert condition["expected"] == 7.0
    assert condition["actual"] == 7.5
    assert condition["status"] == "satisfied"
    assert condition["source_ids"] == [SOURCE_ID]


# ============================================================
# 3. MISSING VERIFICATION EVIDENCE
# ============================================================


def test_missing_rule_evidence_returns_unknown():
    """
    An unverified requirement must never be evaluated
    as satisfied, even if the student has a high score.
    """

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
    assert result["reasoning_engine"] == "not_evaluated"
    assert result["conditions"] == []


# ============================================================
# 4. UNKNOWN PROGRAM ID
# ============================================================


def test_unknown_program_id():
    """
    An unknown program ID must not be silently matched
    to another program.
    """

    with pytest.raises(ValueError):
        evaluator.evaluate_profile(
            profile={},
            program_id="does_not_exist",
        )


# ============================================================
# 5. GPA SCALE MISMATCH
# ============================================================


def test_gpa_scale_mismatch_returns_unknown(
    synthetic_source_registry,
):
    """
    GPA 8.5/10 cannot be directly compared with
    a minimum requirement of 3.0/4.

    Python detects incompatible grading scales.
    SWI-Prolog receives a missing comparable value
    and returns UNKNOWN.

    No guessed GPA conversion is allowed.
    """

    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog is required")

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
                "source_ids": [SOURCE_ID],
            }
        ],
    }

    result = evaluator.evaluate_target(
        target,
        {
            "gpa": 8.5,
            "gpa_scale": "10.0",
        },
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evaluation_performed"] is True

    assert len(result["conditions"]) == 1

    condition = result["conditions"][0]

    assert condition["field"] == "gpa"
    assert condition["operator"] == "minimum"
    assert condition["expected"] == 3.0
    assert condition["actual"] is None
    assert condition["status"] == "unknown"
    assert condition["source_ids"] == [SOURCE_ID]

def test_new_group_rules_are_validated_without_python_decision():
    from backend.app.profile_evaluator import validate_rule

    atomic = {
        "operator": "equals",
        "field": "nationality",
        "expected": "Vietnam",
        "verified": True,
        "source_ids": ["synthetic_test_source"],
    }

    validate_rule({
        "operator": "not",
        "rule": atomic,
    })

    validate_rule({
        "operator": "at_least",
        "count": 1,
        "rules": [atomic],
    })

    with pytest.raises(ValueError):
        validate_rule({
            "operator": "at_least",
            "count": True,
            "rules": [atomic],
        })
