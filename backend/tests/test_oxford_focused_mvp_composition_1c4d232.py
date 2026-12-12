"""Reuse existing course-level Oxford Prolog result in the 15-award DSS.

The nested result must NOT become a published scholarship eligibility verdict.
"""
import shutil
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import all_scholarships_service as service

PROFILE = {
    "oxford_entry_cycle": "2027/28", "preferred_course_code": "RD_CN1",
    "degree_level": "phd", "has_deferred_graduate_offer": False,
    "is_continuing_same_degree": False,
    "oxford_application_submitted_at": "2026-12-01T10:00:00Z",
}

def row(result):
    return next(x for x in result["results"] if x["target_id"] == "oxford_clarendon_scholarship")

@pytest.fixture
def no_prolog_decisions(monkeypatch):
    # These tests check composition/release gating, not applicant inference.
    # Real inference is exercised separately on a Mac with SWI-Prolog.
    def unresolved(target, profile, target_type, *, sources):
        return {"target_id": target["id"], "status": "unknown",
                "evaluation_performed": False, "reasoning_engine": "not_evaluated"}
    monkeypatch.setattr(service, "evaluate_documented_target", unresolved)

def test_no_user_choice_does_not_implicitly_choose_oxford_course(no_prolog_decisions):
    r = service.screen_focused_mvp({"field": "computer_science", "degree_level": "phd"})
    assert "oxford_selected_course_initial" not in row(r)
    assert r["screened_count"] == 15

@pytest.mark.parametrize("updates,reason", [
    ({"oxford_entry_cycle": "2028/29"}, "unverified_or_missing_entry_cycle"),
    ({"preferred_course_code": "FORGED"}, "unverified_or_missing_course_route"),
    ({"preferred_course_code": None}, "unverified_or_missing_course_route"),
])
def test_unverified_course_is_unknown_with_no_eligibility_release(no_prolog_decisions, updates,reason):
    r = service.screen_focused_mvp({**PROFILE, **updates})
    ox = row(r)
    bounded = ox["oxford_selected_course_initial"]
    assert ox["status"] == "unknown" and ox["evaluation_performed"] is False
    assert bounded["initial_conditions_status"] == "unknown"
    assert bounded["reason"] == reason
    assert bounded["overall_scholarship_eligibility"] == "unknown"
    assert bounded["award_selection"] == "not_evaluated"
    assert r["screened_count"] == 15


def test_reject_forged_bound_course_release(no_prolog_decisions):
    with patch("backend.app.oxford_selected_course_assessment.assess_selected_oxford_course",
               return_value={"scholarship_id": "oxford_clarendon_scholarship",
                             "overall_scholarship_eligibility": "eligible",
                             "eligibility_automation_activated": True,
                             "catalog_wide_release": True}):
        with pytest.raises(RuntimeError, match="release boundary"):
            service.screen_focused_mvp(PROFILE)


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Real SWI-Prolog required")
@pytest.mark.parametrize("updates,expected", [
    ({}, "satisfied"),
    ({"has_deferred_graduate_offer": True}, "violated"),
    ({"oxford_application_submitted_at": None}, "unknown"),
    ({"oxford_application_submitted_at": "2026-12-03T10:00:00Z"}, "violated"),
])
def test_real_prolog_mvp_oxford_nested_status_and_released_counts(updates, expected):
    r = service.screen_focused_mvp({**PROFILE, **updates})
    ox = row(r)
    b = ox["oxford_selected_course_initial"]
    assert b["initial_conditions_status"] == expected
    assert b["reasoning_engine"] == "swi_prolog"
    assert b["overall_scholarship_eligibility"] == "unknown"
    assert ox["status"] == "unknown" and ox["evaluation_performed"] is False
    assert r["evaluated_count"] == 10
    assert r["screened_count"] == 15
    assert b["admission_eligibility"] == "not_evaluated"
    assert b["funding_award_outcome"] == "not_evaluated"


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Real SWI-Prolog required")
def test_focused_endpoint_exposes_bounded_oxford_preview():
    response = TestClient(app).post("/api/verified/screen-mvp-scholarships", json={"profile": PROFILE})
    assert response.status_code == 200
    payload = response.json()
    assert row(payload)["oxford_selected_course_initial"]["initial_conditions_status"] == "satisfied"
    assert payload["screened_count"] == 15
