"""Batch 192: source-trust hardening of cached Oxford route Prolog operands.

A previously computed deadline result can be reused, but MUST NOT be able to
replace the reviewed official course deadline or degree with synthetic data.
SWI-Prolog is still the only entity evaluating the resulting rule tree.
"""
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.oxford_clarendon_route_preview import (
    preview_oxford_verified_course_initial_scope,
)
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
SID = "oxford_clarendon_scholarship"


def _fixture():
    catalog = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    scholarship = next(s for s in catalog if s["id"] == SID)
    rules = normalize_review(scholarship, reviews[SID], sources)["proposed_eligibility_rules"]
    return scholarship, sources, reviews[SID], rules


def _profile():
    return {
        "preferred_course_code": "RD_CN1", "degree_level": "phd",
        "has_deferred_graduate_offer": False,
        "is_continuing_same_degree": False,
        "oxford_application_submitted_at": "2026-12-02T11:59:59Z",
    }


def _cached():
    return {
        "reason": "evaluated_verified_course_deadline", "reasoning_engine": "swi_prolog",
        "course_code": "RD_CN1", "entry_cycle": "2027/28",
        "course_degree_level": "phd",
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "official_deadline": "2026-12-02T12:00",
        "official_time_zone": "Europe/London",
        "source_ids": ["src_oxford_dphil_computer_science_2027_28"],
    }


@pytest.mark.parametrize("mutation", [
    {"official_deadline": "2038-12-02T12:00"},
    {"official_deadline": "2026-12-02T14:00"},
    {"official_time_zone": "Asia/Ho_Chi_Minh"},
    {"course_degree_level": "master_coursework"},
    {"entry_cycle": "2026/27"},
    {"source_ids": ["src_oxford_msc_advanced_computer_science_2027_28"]},
    {"source_ids": []},
])
def test_cached_deadline_metadata_cannot_override_official_route(mutation):
    scholarship, sources, review, rules = _fixture()
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        out = preview_oxford_verified_course_initial_scope(
            scholarship, sources, review, _profile(), rules,
            verified_deadline_preview={**_cached(), **mutation},
        )
    assert out["status"] == "unknown"
    assert out["reason"] == "reused_route_metadata_mismatch"
    assert out["overall_scholarship_eligibility"] == "unknown"
    engine.assert_not_called()


def test_reused_preview_is_still_one_prolog_call_when_metadata_matches():
    scholarship, sources, review, rules = _fixture()
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        engine.return_value = {
            "reasoning_engine": "swi_prolog", "status": "unknown", "conditions": [],
        }
        out = preview_oxford_verified_course_initial_scope(
            scholarship, sources, review, _profile(), rules,
            verified_deadline_preview=_cached(),
        )
        assert engine.call_count == 1
        tree = engine.call_args.args[0]
        assert tree[3]["operator"] == "maximum"
        assert tree[4]["expected"] == "phd"
    assert out["reasoning_engine"] == "swi_prolog"
    assert out["overall_scholarship_eligibility"] == "unknown"


def test_mutated_review_route_cannot_be_used_as_cached_eligibility_fact():
    scholarship, sources, review, rules = _fixture()
    review["policy_family_reviews"]["oxford_clarendon_course_routes_1c4d188"]["routes"][0][
        "funding_deadline_local_date"
    ] = "2038-12-02"
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        out = preview_oxford_verified_course_initial_scope(
            scholarship, sources, review, _profile(), rules,
            verified_deadline_preview=_cached(),
        )
    assert out["reason"] == "bounded_route_signoff_mismatch"
    engine.assert_not_called()

@pytest.mark.skipif(__import__("shutil").which("swipl") is None,
                    reason="SWI-Prolog required")
@pytest.mark.parametrize("submitted,expected", [
    ("2026-12-02T12:00:00Z", "satisfied"),
    ("2026-12-02T12:00:01Z", "violated"),
])
def test_reused_provenance_with_real_prolog_at_boundary(submitted, expected):
    scholarship, sources, review, rules = _fixture()
    facts = _profile()
    facts["oxford_application_submitted_at"] = submitted
    out = preview_oxford_verified_course_initial_scope(
        scholarship, sources, review, facts, rules,
        verified_deadline_preview=_cached(),
    )
    assert out["reasoning_engine"] == "swi_prolog"
    assert out["status"] == expected
    assert out["overall_scholarship_eligibility"] == "unknown"
    assert out["eligibility_automation_activated"] is False
