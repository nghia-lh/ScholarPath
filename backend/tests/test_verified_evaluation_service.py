
"""
ScholarPath - Verified Evaluation Service Tests.

Tests the evidence gate before SWI-Prolog eligibility.

Incomplete or unreviewed evidence must produce UNKNOWN.

The service must not filter historical scholarships
by deadline or current application status.
"""

from copy import deepcopy

import pytest

from backend.app import verified_evaluation_service as service


SOURCE = {
    "id": "synthetic_source",
    "url": "https://example.org/test-policy",
}


TARGET = {
    "id": "synthetic_program",
    "program_name": "Synthetic MSc",
    "verification": {
        "requirements_complete": True,
        "eligibility_automation_ready": True,
    },
    "eligibility_rules": [
        {
            "field": "ielts",
            "operator": "minimum",
            "expected": 7.0,
            "verified": True,
            "evidence_reviewed": True,
            "evidence_excerpt": (
                "Synthetic IELTS requirement for testing."
            ),
            "source_ids": ["synthetic_source"],
        }
    ],
}


def test_incomplete_target_is_not_evaluated(monkeypatch):
    target = deepcopy(TARGET)

    target["verification"][
        "requirements_complete"
    ] = False

    def forbidden_evaluation(*args, **kwargs):
        raise AssertionError(
            "Incomplete target reached the evaluator"
        )

    monkeypatch.setattr(
        service.profile_evaluator,
        "evaluate_target",
        forbidden_evaluation,
    )

    result = service.evaluate_documented_target(
        target,
        {"ielts": 8.0},
        "admission",
        sources=[SOURCE],
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["reasoning_engine"] == "not_evaluated"

    assert (
        result["evidence_audit"]["evidence_status"]
        == "incomplete"
    )


def test_unreviewed_rule_is_not_evaluated(monkeypatch):
    target = deepcopy(TARGET)

    target["eligibility_rules"][0][
        "evidence_reviewed"
    ] = False

    def forbidden_evaluation(*args, **kwargs):
        raise AssertionError(
            "Unreviewed rule reached the evaluator"
        )

    monkeypatch.setattr(
        service.profile_evaluator,
        "evaluate_target",
        forbidden_evaluation,
    )

    result = service.evaluate_documented_target(
        target,
        {"ielts": 8.0},
        "admission",
        sources=[SOURCE],
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False

    assert (
        result["evidence_audit"]["evidence_status"]
        == "needs_review"
    )


def test_missing_source_is_not_evaluated(monkeypatch):
    def forbidden_evaluation(*args, **kwargs):
        raise AssertionError(
            "Unknown source reached the evaluator"
        )

    monkeypatch.setattr(
        service.profile_evaluator,
        "evaluate_target",
        forbidden_evaluation,
    )

    result = service.evaluate_documented_target(
        deepcopy(TARGET),
        {"ielts": 8.0},
        "admission",
        sources=[],
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False


def test_reviewed_target_reaches_evaluator(monkeypatch):
    calls = []

    def fake_evaluate(target, profile, target_type):
        calls.append(
            (target["id"], profile["ielts"], target_type)
        )

        return {
            "target_id": target["id"],
            "target_type": target_type,
            "name": target["program_name"],
            "status": "satisfied",
            "reasoning_engine": "swi_prolog",
            "conditions": [{"field": "ielts", "status": "satisfied"}],
            "evaluation_performed": True,
        }

    monkeypatch.setattr(
        service.profile_evaluator,
        "evaluate_target",
        fake_evaluate,
    )

    result = service.evaluate_documented_target(
        deepcopy(TARGET),
        {"ielts": 7.5},
        "admission",
        sources=[SOURCE],
    )

    assert calls == [
        ("synthetic_program", 7.5, "admission")
    ]

    assert result["status"] == "satisfied"
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evaluation_performed"] is True

    assert (
        result["evidence_audit"]["evidence_status"]
        == "ready"
    )


def test_deadline_does_not_block_evaluation(monkeypatch):
    target = deepcopy(TARGET)

    target["application_deadline"] = "2021-01-01"
    target["application_status"] = "closed"

    def fake_evaluate(target, profile, target_type):
        return {
            "target_id": target["id"],
            "target_type": target_type,
            "name": target["program_name"],
            "status": "satisfied",
            "reasoning_engine": "swi_prolog",
            "conditions": [{"field": "ielts", "status": "satisfied"}],
            "evaluation_performed": True,
        }

    monkeypatch.setattr(
        service.profile_evaluator,
        "evaluate_target",
        fake_evaluate,
    )

    result = service.evaluate_documented_target(
        target,
        {"ielts": 7.5},
        "admission",
        sources=[SOURCE],
    )

    assert result["status"] == "satisfied"
    assert result["availability_checked"] is False


def test_invalid_target_type_is_rejected():
    with pytest.raises(ValueError):
        service.evaluate_documented_target(
            deepcopy(TARGET),
            {},
            "visa",
            sources=[SOURCE],
        )


def test_unknown_program_id_is_rejected(monkeypatch):
    monkeypatch.setattr(
        service.verified_catalog,
        "get_verified_programs",
        lambda: [],
    )

    monkeypatch.setattr(
        service.verified_catalog,
        "get_verified_sources",
        lambda: [],
    )

    with pytest.raises(ValueError):
        service.evaluate_documented_by_id(
            {"ielts": 7.5},
            program_id="does_not_exist",
        )
