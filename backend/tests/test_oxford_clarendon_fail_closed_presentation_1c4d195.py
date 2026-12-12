"""Batch 195: Oxford presentation must not borrow scheme self-report for an unknown route.

The Oxford scholarship's global release gate remains CLOSED. This verifies
selection of outputs, not an additional Python eligibility engine.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = "oxford_clarendon_scholarship"


def _records():
    read = lambda name: json.loads((ROOT / name).read_text(encoding="utf-8"))
    return (read("data/verified/scholarships.json"),
            read("data/verified/sources.json"),
            read("reports/requirement_reviews.json"))


def _profile(course, submitted="2026-12-01T11:00:00Z"):
    return {
        "preferred_course_code": course,
        "degree_level": "phd",
        "has_deferred_graduate_offer": False,
        "is_continuing_same_degree": False,
        "oxford_application_submitted_at": submitted,
        "institutional_claims": {"oxford": {
            "has_applied_to_oxford_new_degree_by_course_funding_deadline": True,
        }},
    }


@pytest.mark.parametrize("course", [None, "", "NOT_IN_REGISTRY", "RD_999"])
def test_unverified_course_never_preferred_as_satisfied_despite_generic_prolog_yes(course):
    catalog, sources, reviews = _records()
    with patch("backend.app.verified_partial_preview.evaluate_verified_tree") as generic:
        generic.return_value = {"status": "satisfied", "reasoning_engine": "swi_prolog", "conditions": []}
        output = preview_staged_requirements(catalog, sources, reviews, SID, _profile(course))
    assert output["staged_requirements_result"]["status"] == "satisfied"
    assert output["verified_course_initial_scope_preview"]["status"] == "unknown"
    presentation = output["initial_preview_presentation"]
    assert presentation["preferred_result_key"] == "verified_course_initial_scope_preview"
    assert presentation["preferred_status"] == "unknown"
    assert presentation["route_evidence_status"] == "unknown"
    assert presentation["basis"] == "route_not_verified_or_applicant_facts_unresolved"
    assert output["overall_scholarship_eligibility"] == "unknown"
    assert output["eligibility_automation_activated"] is False


def test_unsupported_route_source_keeps_unknown_even_when_generic_satisfied():
    catalog, sources, reviews = _records()
    tampered = [dict(s) for s in sources]
    source = next(s for s in tampered if s["id"] == "src_oxford_dphil_computer_science_2027_28")
    source["url"] = "https://invalid.example/fake"
    with patch("backend.app.verified_partial_preview.evaluate_verified_tree") as generic:
        generic.return_value = {"status": "satisfied", "reasoning_engine": "swi_prolog", "conditions": []}
        output = preview_staged_requirements(catalog, tampered, reviews, SID, _profile("RD_CN1"))
    assert output["verified_course_initial_scope_preview"]["status"] == "unknown"
    assert output["initial_preview_presentation"]["preferred_status"] == "unknown"
    assert output["overall_scholarship_eligibility"] == "unknown"


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("course,submitted,expected", [
    ("RD_CN1", "2026-12-02T12:00:00Z", "satisfied"),
    ("RD_CN1", "2026-12-02T12:00:01Z", "violated"),
    ("RD_CN1", None, "unknown"),
    ("TM_FB1", "2027-01-07T12:00:00Z", "violated"),  # DPhil target != MSc
    ("RD_SJ1", "2027-01-07T12:00:00Z", "satisfied"),
])
def test_presentation_status_is_exact_scoped_prolog_verdict(course, submitted, expected):
    catalog, sources, reviews = _records()
    output = preview_staged_requirements(catalog, sources, reviews, SID, _profile(course, submitted))
    preview = output["verified_course_initial_scope_preview"]
    presentation = output["initial_preview_presentation"]
    assert preview["reasoning_engine"] == "swi_prolog"
    assert presentation["preferred_status"] == preview["status"] == expected
    assert presentation["preferred_result_key"] == "verified_course_initial_scope_preview"
    assert presentation["route_evidence_status"] == "source_verified"
    assert output["overall_scholarship_eligibility"] == "unknown"
    assert output["eligibility_automation_activated"] is False


def test_global_oxford_gate_stays_closed_even_when_route_is_supported():
    catalog, _, reviews = _records()
    award = next(s for s in catalog if s["id"] == SID)
    review = reviews[SID]
    assert review["programme_routes_reviewed"] is True
    assert review["automated_eligibility_allowed"] is False
    assert award["verification"]["eligibility_automation_ready"] is False
