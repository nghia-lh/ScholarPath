"""Batch 191: a verified Oxford course gets one route check and one composed Prolog tree.

The generic staged self-report is still preserved for transparency; the UI is
explicitly directed to the stricter course-specific Prolog preview when present.
Nothing here releases Clarendon or uses Python for eligibility inference.
"""
import json
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.verified_partial_preview import preview_staged_requirements
from backend.app.oxford_clarendon_route_preview import (
    preview_oxford_verified_course_initial_scope,
)
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
SID = "oxford_clarendon_scholarship"


def _data():
    catalog = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    scholarship = next(s for s in catalog if s["id"] == SID)
    return catalog, sources, reviews, scholarship


def _profile(course="RD_CN1", submitted="2026-12-02T12:01:00Z"):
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


def test_route_preview_is_reused_without_extra_prolog_call():
    catalog, sources, reviews, scholarship = _data()
    rules = normalize_review(scholarship, reviews[SID], sources)["proposed_eligibility_rules"]
    route = {
        "reason": "evaluated_verified_course_deadline",
        "reasoning_engine": "swi_prolog", "course_code": "RD_CN1",
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "official_deadline": "2026-12-02T12:00",
        "official_time_zone": "Europe/London",
        "course_degree_level": "phd", "entry_cycle": "2027/28",
        "source_ids": ["src_oxford_dphil_computer_science_2027_28"],
    }
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as prolog:
        prolog.return_value = {
            "reasoning_engine": "swi_prolog", "status": "unknown", "conditions": [],
        }
        out = preview_oxford_verified_course_initial_scope(
            scholarship, sources, reviews[SID], _profile(), rules,
            verified_deadline_preview=route,
        )
        assert prolog.call_count == 1
        assert out["reasoning_engine"] == "swi_prolog"
        assert len(out["conditions"]) == 0
        assert set(out["source_ids"]) == {
            *route["source_ids"],
            *(sid for rule in rules for sid in rule.get("source_ids", [])),
        }


def test_reused_route_cannot_be_for_different_course_or_fake_prolog():
    _, sources, reviews, scholarship = _data()
    rules = normalize_review(scholarship, reviews[SID], sources)["proposed_eligibility_rules"]
    for mutation in (
        {"course_code": "TM_MF1"},
        {"reasoning_engine": "python"},
        {"eligibility_automation_activated": True},
    ):
        route = {
            "reason": "evaluated_verified_course_deadline",
            "reasoning_engine": "swi_prolog", "course_code": "RD_CN1",
            "overall_scholarship_eligibility": "unknown",
            "eligibility_automation_activated": False,
            **mutation,
        }
        with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as prolog:
            out = preview_oxford_verified_course_initial_scope(
                scholarship, sources, reviews[SID], _profile(), rules,
                verified_deadline_preview=route,
            )
            assert out["status"] == "unknown"
            prolog.assert_not_called()


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required on Mac")
def test_late_timestamp_preview_is_preferred_to_yes_self_report():
    catalog, sources, reviews, _ = _data()
    result = preview_staged_requirements(catalog, sources, reviews, SID, _profile())
    assert result["staged_requirements_result"]["status"] == "satisfied"
    assert result["verified_course_initial_scope_preview"]["status"] == "violated"
    assert result["initial_preview_presentation"]["preferred_result_key"] == "verified_course_initial_scope_preview"
    assert result["initial_preview_presentation"]["basis"] == "verified_course_prolog_tree"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["eligibility_automation_activated"] is False


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required on Mac")
def test_unverified_course_never_promotes_self_report_to_full_eligibility():
    catalog, sources, reviews, _ = _data()
    result = preview_staged_requirements(catalog, sources, reviews, SID, _profile(course="UNKNOWN"))
    assert result["verified_course_initial_scope_preview"]["status"] == "unknown"
    assert result["initial_preview_presentation"]["preferred_result_key"] == "verified_course_initial_scope_preview"
    assert result["initial_preview_presentation"]["preferred_status"] == "unknown"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["eligibility_automation_activated"] is False
