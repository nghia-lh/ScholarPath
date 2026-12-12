"""Focused scholarship screening contracts: Prolog-only; no fabricated award decisions."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app import all_scholarships_service as service
from backend.app.verified_catalog import get_mvp_scope


FOCUS = get_mvp_scope()["completion_target_15"]["ids"]


def _unknown(target, profile, target_type, *, sources):
    return {
        "target_id": target["id"],
        "target_type": target_type,
        "status": "unknown",
        "evaluation_performed": False,
        "reasoning_engine": "not_evaluated",
        "evidence_audit": {"evidence_status": "incomplete"},
        "reason": "Policy still under review",
        "conditions": [],
    }


def test_focus_15_exact_scope_and_unverified_remain_unknown(monkeypatch):
    called = []
    def fake(target, profile, target_type, *, sources):
        called.append(target["id"])
        return _unknown(target, profile, target_type, sources=sources)
    monkeypatch.setattr(service, "evaluate_documented_target", fake)
    data = service.screen_focused_mvp({"nationality": "Vietnam", "gpa": 3.6})
    assert data["scope"] == "focused_15_verified_scholarship_eligibility"
    assert data["catalog_count"] == 54
    assert data["screened_count"] == 15
    assert called == FOCUS
    assert [item["target_id"] for item in data["results"]] == FOCUS
    assert data["status_counts"] == {"eligible": 0, "ineligible": 0, "conditional": 0, "unknown": 15}
    assert data["evaluated_count"] == 0
    assert data["award_selection_checked"] is False
    assert data["availability_checked"] is False
    assert all(item["award_received"] == "not_determined" for item in data["results"])
    assert all(item["official_scholarship_url"] for item in data["results"])


def test_prolog_only_mapping_for_released_award(monkeypatch):
    def fake(target, profile, target_type, *, sources):
        if target["id"] != FOCUS[0]:
            return _unknown(target, profile, target_type, sources=sources)
        return {
            "target_id": target["id"], "target_type": "scholarship",
            "status": "satisfied", "evaluation_performed": True,
            "reasoning_engine": "swi_prolog",
            "evidence_audit": {"evidence_status": "ready"},
            "conditions": [{"status": "satisfied", "field": "is_full_time_study"}],
        }
    monkeypatch.setattr(service, "evaluate_documented_target", fake)
    data = service.screen_focused_mvp({})
    assert data["status_counts"] == {"eligible": 1, "ineligible": 0, "conditional": 0, "unknown": 14}
    assert data["evaluated_count"] == 1
    assert data["results"][0]["conditions"]
    assert data["results"][0]["award_received"] == "not_determined"


@pytest.mark.parametrize("status", ["eligible", "satisfied", "violated", "ineligible"])
def test_forbid_non_prolog_or_unverified_decisions(monkeypatch, status):
    def fake(target, profile, target_type, *, sources):
        return {
            "target_id": target["id"], "status": status,
            "evaluation_performed": True, "reasoning_engine": "python",
        }
    monkeypatch.setattr(service, "evaluate_documented_target", fake)
    with pytest.raises(RuntimeError, match="SWI-Prolog"):
        service.screen_focused_mvp({})


def test_forbid_non_evaluated_positive(monkeypatch):
    def fake(target, profile, target_type, *, sources):
        return {"target_id": target["id"], "status": "eligible", "evaluation_performed": False}
    monkeypatch.setattr(service, "evaluate_documented_target", fake)
    with pytest.raises(RuntimeError, match="Unverified"):
        service.screen_focused_mvp({})


def test_screening_endpoint_rejects_nonobject_profile():
    response = TestClient(app).post("/api/verified/screen-mvp-scholarships", json={"profile": []})
    assert response.status_code == 422


def test_screening_endpoint_retains_evidence_gate(monkeypatch):
    monkeypatch.setattr(service, "evaluate_documented_target", _unknown)
    response = TestClient(app).post("/api/verified/screen-mvp-scholarships", json={"profile": {"gpa": 3.6}})
    assert response.status_code == 200
    data = response.json()
    assert data["screened_count"] == 15 and data["evaluated_count"] == 0
    assert data["status_counts"]["unknown"] == 15
