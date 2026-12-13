
"""Regression tests for the verified evidence gate and Prolog hand-off.

Run from ScholarPath repository root:
    python3 -m pytest backend/tests/test_evidence_gate_regression.py -q

No network calls or changes to the verified Knowledge Base.
"""

from __future__ import annotations

from copy import deepcopy

import pytest

from backend.app.source_evidence import audit_target_evidence
from backend.app import verified_evaluation_service


SOURCE = {
    "id": "test_official_source",
    "title": "Controlled test source",
    "url": "https://example.org/official/requirements",
    "source_type": "official",
}

RULE = {
    "field": "nationality",
    "operator": "one_of",
    "expected": ["Vietnam"],
    "verified": True,
    "evidence_reviewed": True,
    "evidence_excerpt": "Applicants from Vietnam may apply.",
    "source_ids": [SOURCE["id"]],
}

TARGET = {
    "id": "test_scholarship",
    "name": "Controlled test scholarship",
    "verification": {
        "requirements_complete": True,
        "eligibility_automation_ready": True,
    },
    "eligibility_rules": [RULE],
}


def test_complete_evidence_metadata_is_ready():
    audit = audit_target_evidence(
        deepcopy(TARGET),
        [deepcopy(SOURCE)],
    )

    assert audit["evidence_status"] == "ready"
    assert audit["total_atomic_rules"] == 1
    assert audit["reviewed_atomic_rules"] == 1


@pytest.mark.parametrize(
    "change",
    [
        lambda t: t["verification"].update(
            requirements_complete=False
        ),
        lambda t: t["verification"].update(
            eligibility_automation_ready=False
        ),
        lambda t: t.update(
            eligibility_rules=[]
        ),
    ],
)
def test_incomplete_targets_are_never_ready(change):
    target = deepcopy(TARGET)
    change(target)

    audit = audit_target_evidence(
        target,
        [deepcopy(SOURCE)],
    )

    assert audit["evidence_status"] != "ready"


@pytest.mark.parametrize(
    "field,value",
    [
        ("verified", False),
        ("evidence_reviewed", False),
        ("evidence_excerpt", ""),
        ("source_ids", []),
    ],
)
def test_missing_rule_evidence_requires_review(
    field,
    value,
):
    target = deepcopy(TARGET)

    target["eligibility_rules"][0][field] = value

    audit = audit_target_evidence(
        target,
        [deepcopy(SOURCE)],
    )

    assert audit["evidence_status"] == "needs_review"


def test_unknown_source_id_requires_review():
    target = deepcopy(TARGET)

    target["eligibility_rules"][0]["source_ids"] = [
        "absent_source"
    ]

    audit = audit_target_evidence(
        target,
        [deepcopy(SOURCE)],
    )

    assert audit["evidence_status"] == "needs_review"


def test_duplicate_source_id_requires_review():
    audit = audit_target_evidence(
        deepcopy(TARGET),
        [deepcopy(SOURCE), deepcopy(SOURCE)],
    )

    assert audit["evidence_status"] == "needs_review"


def test_evidence_gate_blocks_prolog_for_unverified_target(
    monkeypatch,
):
    def forbidden_evaluation(*args, **kwargs):
        pytest.fail(
            "Prolog hand-off must not run before "
            "evidence is ready"
        )

    monkeypatch.setattr(
        verified_evaluation_service.profile_evaluator,
        "evaluate_target",
        forbidden_evaluation,
    )

    target = deepcopy(TARGET)

    target["verification"][
        "requirements_complete"
    ] = False

    result = (
        verified_evaluation_service
        .evaluate_documented_target(
            target,
            {"nationality": "Vietnam"},
            "scholarship",
            sources=[deepcopy(SOURCE)],
        )
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["reasoning_engine"] == "not_evaluated"
    assert result["conditions"] == []

    assert (
        result["evidence_audit"]["evidence_status"]
        == "incomplete"
    )


def test_ready_evidence_reaches_existing_profile_evaluator(
    monkeypatch,
):
    called = []

    def fake_prolog_delegation(
        target,
        profile,
        target_type,
    ):
        called.append(
            (
                target["id"],
                profile["nationality"],
                target_type,
            )
        )

        return {
            "target_id": target["id"],
            "target_type": target_type,
            "name": target["name"],
            "status": "satisfied",
            "reasoning_engine": "swi_prolog",
            "evaluation_performed": True,
            "conditions": [{"status": "satisfied"}],
            "reason": (
                "Controlled hand-off test; "
                "not a real Prolog decision."
            ),
        }

    monkeypatch.setattr(
        verified_evaluation_service.profile_evaluator,
        "evaluate_target",
        fake_prolog_delegation,
    )

    result = (
        verified_evaluation_service
        .evaluate_documented_target(
            deepcopy(TARGET),
            {"nationality": "Vietnam"},
            "scholarship",
            sources=[deepcopy(SOURCE)],
        )
    )

    assert called == [
        (
            "test_scholarship",
            "Vietnam",
            "scholarship",
        )
    ]

    assert (
        result["evidence_audit"]["evidence_status"]
        == "ready"
    )

    assert result["evaluation_performed"] is True
    assert result["reasoning_engine"] == "swi_prolog"
