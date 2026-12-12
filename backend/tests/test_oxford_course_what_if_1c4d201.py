"""Oxford course-choice what-if is source-bound, Prolog-only, and not a release."""
import copy
import shutil
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.oxford_route_what_if import compare_oxford_course_choices, OxfordRouteWhatIfError

PROFILE = {
    "degree_level": "phd",
    "oxford_entry_cycle": "2027/28",
    "has_deferred_graduate_offer": False,
    "is_continuing_same_degree": False,
    "oxford_application_submitted_at": "2026-12-01T10:00:00Z",
}


def test_requires_explicit_hypothetical_semantics_and_rejects_chosen_route():
    with pytest.raises(OxfordRouteWhatIfError):
        compare_oxford_course_choices(PROFILE)
    with pytest.raises(OxfordRouteWhatIfError):
        compare_oxford_course_choices({**PROFILE, "preferred_course_code": "RD_CN1"}, acknowledge_hypothetical=True)
    client = TestClient(app)
    assert client.post("/api/verified/oxford-course-what-if", json={"profile": PROFILE}).status_code == 422


def test_missing_swi_prolog_never_falls_back_to_python():
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree", side_effect=RuntimeError("no swipl")):
        response = TestClient(app).post("/api/verified/oxford-course-what-if", json={"profile": PROFILE, "acknowledge_hypothetical": True})
    assert response.status_code == 503


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_four_real_route_scenarios_are_independent_and_not_releases():
    out = compare_oxford_course_choices(PROFILE, acknowledge_hypothetical=True)
    assert out["route_count"] == 4
    assert [r["course_code"] for r in out["alternatives"]] == ["RD_CN1", "TM_MF1", "TM_FB1", "RD_SJ1"]
    assert [r["initial_conditions_status"] for r in out["alternatives"]] == ["satisfied", "satisfied", "satisfied", "satisfied"]
    assert [r["scenario_degree_level"] for r in out["alternatives"]] == ["phd", "master_coursework", "master_coursework", "phd"]
    assert [r["degree_changed_with_course"] for r in out["alternatives"]] == [False, True, True, False]
    assert out["scenario_dimensions"] == ["preferred_course_code", "degree_level"]
    assert all(r["reasoning_engine"] == "swi_prolog" for r in out["alternatives"])
    assert all(r["admission_eligibility"] == "not_evaluated" for r in out["alternatives"])
    assert out["overall_scholarship_eligibility"] == "unknown"
    assert out["eligibility_automation_activated"] is False


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_unverified_cycle_never_borrows_verified_deadlines():
    other = {**PROFILE, "oxford_entry_cycle": "2028/29"}
    out = compare_oxford_course_choices(other, acknowledge_hypothetical=True)
    assert {r["initial_conditions_status"] for r in out["alternatives"]} == {"unknown"}
    assert {r["reason"] for r in out["alternatives"]} == {"unreviewed_oxford_entry_cycle"}


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_unknown_application_timestamp_stays_unknown():
    other = {**PROFILE, "oxford_application_submitted_at": None}
    out = compare_oxford_course_choices(other, acknowledge_hypothetical=True)
    assert set(r["initial_conditions_status"] for r in out["alternatives"]) == {"unknown"}
    assert out["overall_scholarship_eligibility"] == "unknown"


def test_existing_staged_what_if_does_not_borrow_generic_oxford_satisfied(monkeypatch):
    """The original what-if endpoint must use Oxford course-scoped status."""
    from backend.app import staged_what_if as module

    def staged_response(profile, scholarship_id):
        preferred = "unknown" if profile.get("preferred_course_code") == "UNVERIFIED" else "violated"
        return {
            "scope": "staged_subset_only_NOT_overall_eligibility",
            "catalog_count": 54, "selected_count": 1,
            "overall_scholarship_eligibility": "unknown", "eligibility_automation_activated": False,
            "results": [{
                "scholarship_id": "oxford_clarendon_scholarship",
                "status": "partial_prolog_preview",
                "staged_requirement_count": 4,
                "source_trace": [{"id": "stable"}],
                "unresolved_mandatory_requirements": ["selection is separate"],
                "missing_attestations": [],
                "staged_requirements_result": {"reasoning_engine": "swi_prolog", "status": "satisfied"},
                "initial_preview_presentation": {
                    "preferred_result_key": "verified_course_initial_scope_preview",
                    "preferred_status": preferred,
                },
                "verified_course_initial_scope_preview": {
                    "status": preferred,
                    "overall_scholarship_eligibility": "unknown",
                    "eligibility_automation_activated": False,
                    **({"reasoning_engine": "swi_prolog", "reason": "verified_course_initial_rule_tree_evaluated_by_prolog"}
                       if preferred != "unknown" else {}),
                },
                "overall_scholarship_eligibility": "unknown", "eligibility_automation_activated": False,
            }],
        }

    monkeypatch.setattr(module, "compare_student_to_staged_catalog", staged_response)
    result = module.compare_staged_what_if(
        {"preferred_course_code": "UNVERIFIED"}, {"preferred_course_code": "RD_CN1"},
        "oxford_clarendon_scholarship",
    )
    row = result["results"][0]
    assert row["baseline_staged_status"] == "unknown"
    assert row["scenario_staged_status"] == "violated"
    assert row["comparison_basis"] == "verified_course_initial_scope_preview"
    assert result["changed_staged_status_count"] == 1


def test_existing_staged_what_if_rejects_fake_oxford_route_status(monkeypatch):
    from backend.app import staged_what_if as module
    def forged(profile, scholarship_id):
        return {
            "scope": "staged_subset_only_NOT_overall_eligibility", "catalog_count": 54,
            "selected_count": 1, "overall_scholarship_eligibility": "unknown",
            "eligibility_automation_activated": False,
            "results": [{
                "scholarship_id": "oxford_clarendon_scholarship", "status": "partial_prolog_preview",
                "staged_requirement_count": 4,
                "staged_requirements_result": {"reasoning_engine": "swi_prolog", "status": "satisfied"},
                "initial_preview_presentation": {"preferred_result_key": "verified_course_initial_scope_preview", "preferred_status": "satisfied"},
                "verified_course_initial_scope_preview": {"status": "satisfied", "reasoning_engine": "python", "overall_scholarship_eligibility": "unknown", "eligibility_automation_activated": False},
                "overall_scholarship_eligibility": "unknown", "eligibility_automation_activated": False,
            }],
        }
    monkeypatch.setattr(module, "compare_student_to_staged_catalog", forged)
    from backend.app.verified_partial_preview import PartialPreviewError
    with pytest.raises(PartialPreviewError, match="SWI-Prolog"):
        module.compare_staged_what_if({"preferred_course_code": "X"}, {"preferred_course_code": "Y"}, "oxford_clarendon_scholarship")
