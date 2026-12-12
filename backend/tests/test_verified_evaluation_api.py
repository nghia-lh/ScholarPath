
"""
ScholarPath - Verified Evaluation API Tests.

Tests:
- FastAPI routes through the evidence-gated service.
- Incomplete evidence stays UNKNOWN.
- Invalid requests are rejected.
- SWI-Prolog failures are surfaced.
- Real catalog records do not bypass evidence checks.

Endpoint:
    POST /api/verified/evaluate-profile
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import main as api


client = TestClient(api.app)


def test_verified_api_uses_evidence_gate(monkeypatch):
    calls = []

    def fake_service(
        profile,
        *,
        program_id=None,
        scholarship_id=None,
    ):
        calls.append({
            "profile": profile,
            "program_id": program_id,
            "scholarship_id": scholarship_id,
        })

        return {
            "overall_status": "unknown",
            "reasoning_engine": "swi_prolog",
            "results": [
                {
                    "target_id": program_id,
                    "target_type": "admission",
                    "status": "unknown",
                    "reasoning_engine": "not_evaluated",
                    "evaluation_performed": False,
                    "conditions": [],
                    "evidence_audit": {
                        "evidence_status": "incomplete",
                    },
                }
            ],
            "evaluation_scope": "documented_requirements",
            "availability_checked": False,
        }

    monkeypatch.setattr(
        api,
        "evaluate_documented_by_id",
        fake_service,
    )

    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {
                "gpa": 3.4,
                "gpa_scale": "4.0",
                "ielts": 7.0,
            },
            "program_id": "synthetic_program",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["overall_status"] == "unknown"
    assert data["availability_checked"] is False
    assert data["results"][0][
        "evaluation_performed"
    ] is False

    assert len(calls) == 1
    assert calls[0]["program_id"] == "synthetic_program"
    assert calls[0]["scholarship_id"] is None
    assert calls[0]["profile"]["gpa"] == 3.4


def test_missing_profile_returns_422():
    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "program_id": "synthetic_program",
        },
    )

    assert response.status_code == 422


def test_missing_target_ids_returns_422():
    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {
                "ielts": 7.5,
            },
        },
    )

    assert response.status_code == 422


def test_invalid_target_id_returns_422():
    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {},
            "program_id": 123,
        },
    )

    assert response.status_code == 422


def test_empty_target_id_returns_422():
    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {},
            "program_id": "   ",
        },
    )

    assert response.status_code == 422


def test_unknown_catalog_id_returns_422(monkeypatch):
    def fake_service(*args, **kwargs):
        raise ValueError(
            "Unknown target ID: missing_program"
        )

    monkeypatch.setattr(
        api,
        "evaluate_documented_by_id",
        fake_service,
    )

    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {},
            "program_id": "missing_program",
        },
    )

    assert response.status_code == 422


def test_prolog_failure_returns_503(monkeypatch):
    def fake_service(*args, **kwargs):
        raise RuntimeError(
            "SWI-Prolog execution failed"
        )

    monkeypatch.setattr(
        api,
        "evaluate_documented_by_id",
        fake_service,
    )

    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {
                "ielts": 7.5,
            },
            "program_id": "synthetic_program",
        },
    )

    assert response.status_code == 503

    assert (
        "reasoning service unavailable"
        in response.json()["detail"].lower()
    )


def test_both_target_ids_are_forwarded(monkeypatch):
    received = {}

    def fake_service(
        profile,
        *,
        program_id=None,
        scholarship_id=None,
    ):
        received["program_id"] = program_id
        received["scholarship_id"] = scholarship_id

        return {
            "overall_status": "unknown",
            "results": [],
            "evaluation_scope": "documented_requirements",
            "availability_checked": False,
        }

    monkeypatch.setattr(
        api,
        "evaluate_documented_by_id",
        fake_service,
    )

    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {
                "degree_level": "master",
            },
            "program_id": "test_program",
            "scholarship_id": "test_scholarship",
        },
    )

    assert response.status_code == 200
    assert received["program_id"] == "test_program"
    assert received["scholarship_id"] == "test_scholarship"


def test_real_catalog_incomplete_scholarship_stays_unknown():
    import shutil, pytest
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog needed when a catalog scholarship is released")
    """
    Integration test using the real local Knowledge Base.

    MEXT undergraduate currently has no complete,
    reviewed executable eligibility rules.

    A strong student profile must not cause the
    system to claim scholarship eligibility.
    """

    response = client.post(
        "/api/verified/evaluate-profile",
        json={
            "profile": {
                "gpa": 4.0,
                "gpa_scale": "4.0",
                "ielts": 9.0,
                "degree_level": "bachelor",
            },
            "scholarship_id": "mext_undergraduate",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["overall_status"] == "unknown"
    assert data["evaluation_scope"] == (
        "documented_requirements"
    )
    assert data["availability_checked"] is False

    assert len(data["results"]) == 1

    scholarship = data["results"][0]

    assert scholarship["target_id"] == "mext_undergraduate"
    assert scholarship["status"] == "unknown"
    assert scholarship["evaluation_performed"] is False
    assert scholarship["reasoning_engine"] == "not_evaluated"

    assert scholarship["evidence_audit"][
        "evidence_status"
    ] == "incomplete"
