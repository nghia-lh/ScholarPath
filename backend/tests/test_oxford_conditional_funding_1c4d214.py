"""Official Oxford award-value disclosure is conditional, never a Prolog award verdict."""
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.oxford_selected_course_assessment import (
    assess_selected_oxford_course, OxfordSelectedCourseError,
)
from backend.app import verified_catalog

PROFILE = {
    "oxford_entry_cycle": "2027/28",
    "preferred_course_code": "RD_CN1",
    "degree_level": "phd",
    "has_deferred_graduate_offer": False,
    "is_continuing_same_degree": False,
    "oxford_application_submitted_at": "2026-12-01T10:00:00Z",
}


def test_unverified_route_never_displays_funding_offer():
    for changes in ({"preferred_course_code": "nonexistent"},
                    {"oxford_entry_cycle": "2028/29"},
                    {"preferred_course_code": None}):
        got = assess_selected_oxford_course({**PROFILE, **changes})
        assert got["conditional_funding"] is None
        assert got["overall_scholarship_eligibility"] == "unknown"
        assert got["funding_award_outcome"] == "not_evaluated"


def test_official_source_binding_fails_closed_on_mismatched_url():
    actual = verified_catalog.get_verified_sources()
    forged = [dict(x) for x in actual]
    for item in forged:
        if item["id"] == "src_oxford_clarendon_scholarship":
            item["url"] = "https://example.invalid/forged"
    with patch("backend.app.oxford_selected_course_assessment.verified_catalog.get_verified_sources", return_value=forged):
        with pytest.raises(OxfordSelectedCourseError, match="funding"):
            assess_selected_oxford_course(PROFILE)


def test_funding_never_changes_definitive_prolog_boundary():
    fake = {
        "status": "unknown", "reason": "swipl_unavailable",
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
    }
    with patch("backend.app.oxford_selected_course_assessment.preview_oxford_verified_course_initial_scope", return_value=fake):
        result = assess_selected_oxford_course(PROFILE)
    funding = result["conditional_funding"]
    assert result["initial_conditions_status"] == "unknown"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["funding_award_outcome"] == "not_evaluated"
    assert funding["award_confirmed"] is False
    assert funding["course_fees"] == "full_coverage_if_awarded"
    assert funding["living_grant_amount_gbp_2027_28"] is None
    assert funding["living_grant_amount_verified_for_2027_28"] is False
    assert funding["continuation_charges"] == "not_covered"
    assert funding["award_selection"] == "not_evaluated"
    assert funding["official_source_id"] == "src_oxford_clarendon_scholarship"


def test_api_unknown_facts_do_not_become_confirmed_award():
    client = TestClient(app)
    result = client.post("/api/verified/oxford-selected-course-initial", json={"profile": {
        **PROFILE, "has_deferred_graduate_offer": None,
        "is_continuing_same_degree": None, "oxford_application_submitted_at": None,
    }})
    # On a Mac with SWI-Prolog available, unknown inputs stay unknown.
    # On a CI runner without SWI-Prolog, the endpoint correctly returns 503.
    assert result.status_code in {200, 503}
    if result.status_code == 200:
        body = result.json()
        assert body["overall_scholarship_eligibility"] == "unknown"
        assert body["conditional_funding"]["award_confirmed"] is False
