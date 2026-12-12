"""1C.4d.24: metadata handoff to Evidence Gate; Prolog remains sole eligibility engine.

All scholarship eligibility examples in this file are SYNTHETIC. Catalog assertions
cover every real ID, never assert that its real requirements are complete.
"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review
from backend.app.source_evidence import audit_target_evidence
from backend.app.verified_tree_bridge import evaluate_verified_tree
from backend.app.profile_evaluator import get_actual_value

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [{"id": "fixture_src", "url": "https://example.edu/synthetic-rules"}]
AWARD = {"id": "synthetic", "source_ids": ["fixture_src"]}


def leaf(identifier="synthetic_gpa"):
    return {
        "id": identifier,
        "family": "academic_grade",
        "kind": "mandatory",
        "field": "gpa",
        "operator": "minimum",
        "expected": 3.0,
        "scale": "4.0",
        "source_ids": ["fixture_src"],
        "evidence_locator": "Synthetic chapter, section 1",
        "evidence_excerpt": "Synthetic minimum GPA policy text solely for unit tests.",
        "evidence_reviewed": True,
    }


def review(claims=None):
    return {
        "application_cycle": "SYNTHETIC-2025", "requirements": claims if claims is not None else [leaf()],
        "mandatory_requirements_exhaustive": True,
        "exceptions_reviewed": True,
        "programme_routes_reviewed": True,
        "cycle_evidence_reviewed": True,
        "reviewer_signoff": "Synthetic reviewer fixture",
        "unresolved_mandatory_requirements": [],
    }


def test_complete_synthetic_review_passes_metadata_gate_without_activation():
    result = normalize_review(AWARD, review(), SOURCES)
    assert result["status"] == "ready_for_human_release_review"
    assert result["evidence_gate_status"] == "ready"
    assert result["evidence_metadata_issues"] == []
    assert result["eligibility_automation_activated"] is False
    assert result["source_content_reverified_in_this_run"] is False
    rule = result["proposed_eligibility_rules"][0]
    assert rule["evidence_reviewed"] is True
    assert rule["evidence_excerpt"] == leaf()["evidence_excerpt"]
    assert result["source_trace"][0]["evidence_excerpt_present"] is True
    target = {"id": "synthetic", "verification": {"requirements_complete": True,
              "eligibility_automation_ready": True}, "eligibility_rules": [rule]}
    assert audit_target_evidence(target, SOURCES)["evidence_status"] == "ready"


def test_absent_excerpt_blocks_release_but_partial_proposal_remains():
    claim = leaf()
    del claim["evidence_excerpt"]
    result = normalize_review(AWARD, review([claim]), SOURCES)
    assert result["status"] == "incomplete_review"
    assert result["evidence_gate_status"] == "needs_review"
    assert any("missing evidence excerpt" in x for x in result["evidence_metadata_issues"])
    assert "evidence_excerpt" not in result["proposed_eligibility_rules"][0]
    assert result["source_trace"][0]["evidence_excerpt_present"] is False


@pytest.mark.parametrize("bad_excerpt", ["", "   ", None, 123, ["text"]])
def test_invalid_excerpts_never_become_releasable(bad_excerpt):
    claim = leaf()
    claim["evidence_excerpt"] = bad_excerpt
    result = normalize_review(AWARD, review([claim]), SOURCES)
    assert result["status"] == "incomplete_review"
    assert result["evidence_gate_status"] == "needs_review"


def test_invalid_source_url_blocks_complete_review():
    result = normalize_review(AWARD, review(), [{"id": "fixture_src", "url": "http://example.edu"}])
    assert result["status"] == "incomplete_review"
    assert result["evidence_gate_status"] == "needs_review"
    assert any("invalid source URL" in x for x in result["evidence_metadata_issues"])


def test_conditional_scope_and_requirement_both_need_excerpts():
    scope = leaf("scope")
    scope.update({"field": "field", "operator": "equals", "expected": "CS"})
    scope.pop("scale")
    requirement = leaf("threshold")
    del requirement["evidence_excerpt"]
    result = normalize_review(AWARD, review([{"operator": "conditional", "condition": scope, "rule": requirement}]), SOURCES)
    assert result["status"] == "incomplete_review"
    assert len(result["source_trace"]) == 2
    assert result["proposed_eligibility_rules"][0]["condition"]["evidence_excerpt"] == scope["evidence_excerpt"]
    assert any("missing evidence excerpt" in x for x in result["evidence_metadata_issues"])


def test_complete_signoffs_do_not_override_outstanding_review_items():
    pending = review()
    pending["unresolved_mandatory_requirements"] = ["Need check program-specific exceptions"]
    result = normalize_review(AWARD, pending, SOURCES)
    assert result["evidence_gate_status"] == "ready"
    assert result["status"] == "incomplete_review"


def test_input_never_modified():
    source = copy.deepcopy(SOURCES)
    award = copy.deepcopy(AWARD)
    data = review()
    snapshot = copy.deepcopy((source, award, data))
    normalize_review(award, data, source)
    assert (source, award, data) == snapshot


def test_all_catalog_scholarships_still_unreleased_with_full_review_gate():
    catalog = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    assert len(catalog) == len(reviews) == 54
    assert {x["id"] for x in catalog} == set(reviews)
    results = [normalize_review(a, reviews[a["id"]], sources) for a in catalog]
    assert len(results) == 54
    assert all(not x["eligibility_automation_activated"] for x in results)
    assert {x['scholarship_id'] for x in results if x['status'] == 'ready_for_human_release_review'} == {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
    assert all(x["source_content_reverified_in_this_run"] is False for x in results)


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Requires real SWI-Prolog")
def test_real_prolog_keeps_eligibility_authority_on_synthetic_claim():
    candidate = {"gpa": 3.4, "gpa_scale": "4.0"}
    rule = normalize_review(AWARD, review(), SOURCES)["proposed_eligibility_rules"][0]
    decision = evaluate_verified_tree([rule], candidate, get_actual_value, {"fixture_src"})
    assert decision["reasoning_engine"] == "swi_prolog"
    assert decision["status"] == "satisfied"


def test_primary_crosschecks_are_scoped_not_catalog_releases():
    packet = json.loads((ROOT / "data/review/official_primary_crosscheck_1c4d24.json").read_text())
    catalog = {x["id"] for x in json.loads((ROOT / "data/verified/scholarships.json").read_text())}
    source_registry = {x["id"]: x for x in json.loads((ROOT / "data/verified/sources.json").read_text())}
    assert packet["all_54_scholarships_reviewed_against_primary_sources"] is False
    assert packet["eligibility_automation_activated"] is False
    seen = set()
    for record in packet["crosschecks"]:
        assert record["scholarship_id"] in catalog
        assert record["scholarship_id"] not in seen
        seen.add(record["scholarship_id"])
        assert record["source_id"] in source_registry
        assert record["official_url"].startswith("https://")
        assert record["prolog_rules_added"] == 0
        assert record["eligible_conclusion_permitted"] is False
        assert record["still_unresolved"]
    assert seen == {"daad_epos", "griffith_international_academic_merit"}
