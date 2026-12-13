"""Progressive coursework regression: evidence gate -> Prolog -> profile update.

Synthetic opportunity/source exist ONLY inside this test; nothing is written
into the production verified catalog. This test does not assert DOM behavior.
"""

from __future__ import annotations

from copy import deepcopy
import shutil

import pytest
from fastapi.testclient import TestClient

from backend.app import main as api
from backend.app import profile_evaluator
from backend.app import verified_evaluation_service as service


SOURCE = {
    "id": "test_coursework_source",
    "url": "https://example.org/synthetic-coursework-fixture",
    "source_type": "official",
}

COURSEWORK_RULE = {
    "field": "completed_subject_credits",
    "subject_code": "mathematics",
    "credit_system": "ECTS",
    "operator": "minimum",
    "expected": 15,
    "verified": True,
    "evidence_reviewed": True,
    "evidence_excerpt": "Synthetic test fixture: 15 ECTS of mathematics.",
    "source_ids": [SOURCE["id"]],
}

PROGRAM = {
    "id": "test_coursework_program",
    "program_name": "Synthetic Coursework Programme (test only)",
    "verification": {
        "requirements_complete": True,
        "eligibility_automation_ready": True,
    },
    "eligibility_rules": [COURSEWORK_RULE],
}


@pytest.fixture
def ready_program(monkeypatch):
    """Replace lookups in memory only, never modify JSON catalog files."""
    monkeypatch.setattr(
        service.verified_catalog, "get_verified_sources",
        lambda: [deepcopy(SOURCE)],
    )
    monkeypatch.setattr(
        service.verified_catalog, "get_verified_programs",
        lambda: [deepcopy(PROGRAM)],
    )
    monkeypatch.setattr(
        profile_evaluator, "get_verified_sources",
        lambda: [deepcopy(SOURCE)],
    )
    return TestClient(api.app)


def _first_condition(result):
    assert result["evaluation_performed"] is True
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evidence_audit"]["evidence_status"] == "ready"
    assert len(result["conditions"]) == 1
    condition = result["conditions"][0]
    assert condition["field"] == "completed_subject_credits"
    return condition


def _course(course_id, credits, *, system="ECTS", status="completed"):
    return {
        "course_id": course_id,
        "subject_code": "mathematics",
        "credit_system": system,
        "credits": credits,
        "status": status,
    }


def test_incomplete_evidence_blocks_coursework_reasoning(monkeypatch):
    target = deepcopy(PROGRAM)
    target["verification"]["eligibility_automation_ready"] = False

    def forbidden(*args, **kwargs):
        pytest.fail("Unready evidence must never reach eligibility engine")

    monkeypatch.setattr(service.profile_evaluator, "evaluate_target", forbidden)
    result = service.evaluate_documented_target(
        target, {}, "admission", sources=[SOURCE]
    )
    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["reasoning_engine"] == "not_evaluated"
    assert result["conditions"] == []
    assert result["evidence_audit"]["evidence_status"] == "incomplete"


@pytest.mark.parametrize("evidence_change", [
    {"evidence_reviewed": False},
    {"source_ids": ["nonexistent_source"]},
    {"evidence_excerpt": ""},
])
def test_unverified_coursework_rule_does_not_reach_prolog(
    monkeypatch, evidence_change
):
    target = deepcopy(PROGRAM)
    target["eligibility_rules"][0].update(evidence_change)

    def forbidden(*args, **kwargs):
        pytest.fail("Unreviewed rule must never reach eligibility engine")

    monkeypatch.setattr(service.profile_evaluator, "evaluate_target", forbidden)
    result = service.evaluate_documented_target(
        target, {}, "admission", sources=[SOURCE]
    )
    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["conditions"] == []
    assert result["evidence_audit"]["evidence_status"] == "needs_review"


@pytest.mark.skipif(shutil.which("swipl") is None,
                    reason="Real SWI-Prolog required for integration")
def test_api_coursework_missing_then_completed_then_insufficient(ready_program):
    """Real HTTP handler, evidence audit, resolver and real SWI-Prolog.

    The test must not silently pass using Python's fallback evaluator.
    """
    def evaluate(profile):
        response = ready_program.post(
            "/api/verified/evaluate-profile",
            json={"program_id": PROGRAM["id"], "profile": profile},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert len(body["results"]) == 1
        return body["results"][0]

    # The student hasn't provided transcript information. This is unknown,
    # not proof of failure; the UI may offer "Add relevant courses".
    missing = evaluate({})
    missing_rule = _first_condition(missing)
    assert missing["status"] == "unknown"
    assert missing_rule["status"] == "unknown"
    assert missing_rule["actual"] is None

    # Completed comparable credits now satisfy the synthetic prerequisite.
    completed = evaluate({
        "coursework": [_course("MATH101", 6), _course("MATH102", 9)],
        "coursework_complete": False,
    })
    complete_rule = _first_condition(completed)
    assert completed["status"] == "satisfied"
    assert complete_rule["status"] == "satisfied"
    assert complete_rule["actual"] == 15

    # Explicitly incomplete total, with a completed comparable course:
    # Prolog must NOT report this as satisfied.
    insufficient = evaluate({
        "coursework": [_course("MATH101", 6)],
        "coursework_complete": True,
    })
    insufficient_rule = _first_condition(insufficient)
    assert insufficient["status"] == "violated"
    assert insufficient_rule["status"] == "violated"
    assert insufficient_rule["actual"] == 6


@pytest.mark.skipif(shutil.which("swipl") is None,
                    reason="Real SWI-Prolog required for integration")
@pytest.mark.parametrize("profile", [
    {"coursework": [_course("MATH101", 15, system="US")]},
    {"coursework": [_course("MATH101", 15, status="in_progress")]},
    {"coursework": [_course("MATH101", 9), _course("MATH101", 6)]},
    {"coursework": [], "coursework_complete": False},
])
def test_uncomparable_or_unfinished_coursework_remains_unknown(
    ready_program, profile
):
    response = ready_program.post(
        "/api/verified/evaluate-profile",
        json={"program_id": PROGRAM["id"], "profile": profile},
    )
    assert response.status_code == 200, response.text
    decision = response.json()["results"][0]
    condition = _first_condition(decision)
    assert decision["status"] == "unknown"
    assert condition["status"] == "unknown"
    assert condition["actual"] is None


@pytest.mark.skipif(shutil.which("swipl") is None,
                    reason="Real SWI-Prolog required for integration")
def test_complete_transcript_without_matching_courses_is_zero(ready_program):
    response = ready_program.post(
        "/api/verified/evaluate-profile",
        json={"program_id": PROGRAM["id"], "profile": {
            "coursework": [], "coursework_complete": True
        }},
    )
    assert response.status_code == 200, response.text
    decision = response.json()["results"][0]
    condition = _first_condition(decision)
    assert decision["status"] == "violated"
    assert condition["actual"] == 0


def test_partial_transcript_below_threshold_is_not_a_proven_failure():
    # This is a safety requirement for a future backend fix. A transcript
    # with one known course may still contain other unreported courses.
    from backend.app.academic_background import resolve_subject_credits, CreditLowerBound

    partial = {
        "coursework": [_course("MATH101", 6)],
        "coursework_complete": False,
    }
    assert resolve_subject_credits(partial, COURSEWORK_RULE) == CreditLowerBound(6)


@pytest.mark.skipif(
    shutil.which("swipl") is None,
    reason="Real SWI-Prolog required for integration",
)
def test_api_partial_transcript_does_not_prove_missing_credits(ready_program):
    response = ready_program.post(
        "/api/verified/evaluate-profile",
        json={
            "program_id": PROGRAM["id"],
            "profile": {
                "coursework": [_course("MATH101", 6)],
                "coursework_complete": False,
            },
        },
    )
    assert response.status_code == 200, response.text
    decision = response.json()["results"][0]
    condition = _first_condition(decision)
    assert decision["status"] == "unknown"
    assert condition["status"] == "unknown"
    assert condition["actual"] is None
