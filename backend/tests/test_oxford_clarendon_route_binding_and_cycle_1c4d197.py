"""Oxford four-course evidence integrity and applicant cycle boundaries."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json
import shutil

import pytest

from backend.app.oxford_clarendon_route_preview import (
    preview_oxford_course_funding_deadline,
    _bounded_route_signoff_valid,
)
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
SID = "oxford_clarendon_scholarship"

def data():
    load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
    awards, sources, reviews = load("data/verified/scholarships.json"), load("data/verified/sources.json"), load("reports/requirement_reviews.json")
    return awards, sources, reviews, next(x for x in awards if x["id"] == SID), reviews[SID]

def applicant(code="TM_FB1", **kwargs):
    return {
        "preferred_course_code": code,
        "degree_level": "master_coursework",
        "oxford_application_submitted_at": "2027-01-07T11:00:00+00:00",
        "has_deferred_graduate_offer": False,
        "is_continuing_same_degree": False,
        **kwargs,
    }

@pytest.mark.parametrize("changed", [
    ("funding_deadline_local_date", "2027-01-08"),
    ("degree_level", "phd"),
    ("entry_cycle", "2028/29"),
    ("source_id", "src_oxford_dphil_computer_science_2027_28"),
    ("time_zone", "UTC"),
    ("official_url", "https://example.invalid"),
    ("attendance", "part_time"),
])
def test_one_route_fact_cannot_drift_after_bounded_signoff(changed):
    _, sources, _, scholarship, review = data()
    altered = deepcopy(review)
    routes = altered["policy_family_reviews"]["oxford_clarendon_course_routes_1c4d188"]["routes"]
    routes[2][changed[0]] = changed[1]
    assert not _bounded_route_signoff_valid(altered, routes)
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        result = preview_oxford_course_funding_deadline(scholarship, sources, altered, applicant())
    assert result["status"] == "unknown"
    assert result["reason"] == "bounded_route_signoff_mismatch"
    engine.assert_not_called()

@pytest.mark.parametrize("profile_change", [
    {"oxford_entry_cycle": "2026/27"},
    {"preferred_entry_cycle": "2028/29"},
    {"oxford_entry_cycle": ""},
    {"oxford_entry_cycle": 2027},
])
def test_explicit_different_cycle_does_not_use_2027_route(profile_change):
    _, sources, _, scholarship, review = data()
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        result = preview_oxford_course_funding_deadline(scholarship, sources, review, applicant(**profile_change))
    assert result["status"] == "unknown"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["reason"] == "unreviewed_oxford_entry_cycle"
    engine.assert_not_called()

def test_matching_explicit_cycle_still_delegates_to_prolog():
    _, sources, _, scholarship, review = data()
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        engine.return_value = {"status": "unknown", "reasoning_engine": "swi_prolog", "conditions": []}
        result = preview_oxford_course_funding_deadline(scholarship, sources, review,
            applicant(oxford_entry_cycle="2027/28", preferred_entry_cycle="2027/28"))
    assert engine.call_count == 1
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["status"] == "unknown"

def test_release_remains_closed_and_all_four_bound_routes_retained():
    _, _, _, scholarship, review = data()
    assert review["automated_eligibility_allowed"] is False
    assert scholarship["verification"]["eligibility_automation_ready"] is False
    signoff = review["policy_family_reviews"]["oxford_clarendon_bounded_programme_signoff_1c4d196"]
    assert len(signoff["route_fact_bindings"]) == 4
    assert {x["course_code"] for x in signoff["route_fact_bindings"]} == {"RD_CN1", "TM_MF1", "TM_FB1", "RD_SJ1"}
    row = next(x for x in summarize()["groups"]["primary"]["per_scholarship"] if x["id"] == SID)
    assert row["remaining_release_gates"] == ["automated_eligibility_allowed"]
    assert row["unresolved_review_items"] == 3

@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_real_prolog_never_uses_other_cycle_but_uses_reviewed_cycle():
    awards, sources, reviews, _, _ = data()
    wrong = preview_staged_requirements(awards, sources, reviews, SID,
        applicant(oxford_entry_cycle="2026/27"))
    assert wrong["verified_course_initial_scope_preview"]["status"] == "unknown"
    assert wrong["initial_preview_presentation"]["preferred_status"] == "unknown"
    correct = preview_staged_requirements(awards, sources, reviews, SID,
        applicant(oxford_entry_cycle="2027/28"))
    assert correct["verified_course_initial_scope_preview"]["reasoning_engine"] == "swi_prolog"
    assert correct["verified_course_initial_scope_preview"]["status"] == "satisfied"
    assert correct["overall_scholarship_eligibility"] == "unknown"
