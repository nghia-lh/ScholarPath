"""Batch 190: route-specific applicant-stage tree is evaluated by SWI-Prolog.

Source-verified timestamp replaces a potentially contradictory self-report,
without changing the four signed-off scheme criteria or releasing Clarendon.
"""
import json
import shutil
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.oxford_clarendon_route_preview import (
    preview_oxford_verified_course_initial_scope,
)
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = "oxford_clarendon_scholarship"


def records():
    def load(p):
        return json.loads((ROOT / p).read_text(encoding="utf-8"))
    catalog = load("data/verified/scholarships.json")
    sources = load("data/verified/sources.json")
    reviews = load("reports/requirement_reviews.json")
    scholarship = next(x for x in catalog if x["id"] == SID)
    rules = normalize_review(scholarship, reviews[SID], sources)["proposed_eligibility_rules"]
    return catalog, sources, reviews, scholarship, rules


def profile(**extra):
    return {
        "degree_level": "phd",
        "preferred_course_code": "RD_CN1",
        "has_deferred_graduate_offer": False,
        "is_continuing_same_degree": False,
        "oxford_application_submitted_at": "2026-12-02T12:01:00+00:00",
        "institutional_claims": {"oxford": {
            "has_applied_to_oxford_new_degree_by_course_funding_deadline": True,
        }},
        **extra,
    }


def test_composed_preview_sends_exactly_four_reviewed_rules_to_prolog():
    _, sources, reviews, award, rules = records()
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        engine.return_value = {
            "reasoning_engine": "swi_prolog", "status": "unknown", "conditions": [],
        }
        outcome = preview_oxford_verified_course_initial_scope(
            award, sources, reviews[SID], profile(), rules,
        )
        assert outcome["status"] == "unknown"  # Python cannot decide status.
        assert engine.call_count == 2  # independent deadline + composite Prolog trees
        rule_tree = engine.call_args.args[0]
        assert len(rule_tree) == 7
        assert [r["operator"] for r in rule_tree] == ["one_of", "not", "not", "maximum", "equals", "equals", "equals"]
        assert rule_tree[4]["expected"] == "phd"
        assert rule_tree[5]["field"] == "preferred_course_code"
        assert rule_tree[5]["expected"] == "RD_CN1"
        assert rule_tree[6]["field"] == "is_full_time_study"
        assert rule_tree[6]["expected"] is True
        assert engine.call_args.args[1]["is_full_time_study"] is True
        assert rule_tree[4]["source_ids"] == ["src_oxford_dphil_computer_science_2027_28"]
        assert rule_tree[3]["source_ids"] == ["src_oxford_dphil_computer_science_2027_28"]
        assert engine.call_args.args[1]["oxford_application_submitted_at"] > rule_tree[3]["expected"]
        assert rules[3]["operator"] == "equals"  # no mutation of reviewed tree
        assert outcome["overall_scholarship_eligibility"] == "unknown"
        assert not outcome["eligibility_automation_activated"]


def test_unverified_course_never_executes_route_tree():
    _, sources, reviews, award, rules = records()
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        outcome = preview_oxford_verified_course_initial_scope(
            award, sources, reviews[SID], profile(preferred_course_code="unverified"), rules,
        )
        assert outcome["status"] == "unknown"
        engine.assert_not_called()


def test_invalid_reviewed_tree_cannot_produce_course_preview():
    _, sources, reviews, award, rules = records()
    bad = deepcopy(rules)
    bad[1] = {"operator": "equals", "field": "gpa", "expected": 2.0}
    with patch("backend.app.oxford_clarendon_route_preview.evaluate_verified_tree") as engine:
        engine.return_value = {
            "reasoning_engine": "swi_prolog", "status": "unknown", "conditions": [],
        }
        outcome = preview_oxford_verified_course_initial_scope(
            award, sources, reviews[SID], profile(), bad,
        )
        assert outcome["reason"] == "unrecognized_clarendon_reviewed_rule_tree"
        assert engine.call_count == 1  # route preview only, no new tree


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required on Mac")
@pytest.mark.parametrize("attrs,expected", [
    ({"oxford_application_submitted_at": "2026-12-02T12:00:00Z"}, "satisfied"),
    ({"oxford_application_submitted_at": "2026-12-02T12:01:00Z"}, "violated"),
    ({"oxford_application_submitted_at": None}, "unknown"),
    ({"has_deferred_graduate_offer": True,
      "oxford_application_submitted_at": "2026-12-02T11:00:00Z"}, "violated"),
    ({"is_continuing_same_degree": True,
      "oxford_application_submitted_at": "2026-12-02T11:00:00Z"}, "violated"),
    ({"degree_level": "master_coursework",
      "oxford_application_submitted_at": "2026-12-02T11:00:00Z"}, "violated"),
    ({"degree_level": "bachelor",
      "oxford_application_submitted_at": "2026-12-02T11:00:00Z"}, "violated"),
    ({"preferred_course_code": "TM_MF1", "degree_level": "master_coursework",
      "oxford_application_submitted_at": "2027-01-06T11:59:00Z"}, "satisfied"),
])
def test_real_prolog_combines_degree_exceptions_and_route(attrs, expected):
    catalog, sources, reviews, _, _ = records()
    outcome = preview_staged_requirements(catalog, sources, reviews, SID, profile(**attrs))
    scoped = outcome["verified_course_initial_scope_preview"]
    assert scoped["status"] == expected
    assert scoped["reasoning_engine"] == "swi_prolog"
    assert len(scoped["conditions"]) == 7
    assert outcome["overall_scholarship_eligibility"] == "unknown"
    assert not outcome["eligibility_automation_activated"]


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required on Mac")
def test_contradictory_yes_claim_cannot_override_real_late_route():
    catalog, sources, reviews, _, _ = records()
    outcome = preview_staged_requirements(catalog, sources, reviews, SID, profile())
    assert outcome["staged_requirements_result"]["status"] == "satisfied"
    assert outcome["course_route_deadline_preview"]["status"] == "violated"
    assert outcome["verified_course_initial_scope_preview"]["status"] == "violated"
    assert outcome["overall_scholarship_eligibility"] == "unknown"
