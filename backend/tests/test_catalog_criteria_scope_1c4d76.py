"""Catalog-wide regression for source-scoped facts and mandatory finding reconciliation.

No test in this file grants scholarship eligibility or invents a policy rule.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree
from scripts.audit_eligibility_readiness import _pending_research_findings, _leaves, inventory

ROOT = Path(__file__).resolve().parents[2]
FULBRIGHT_SOURCE = "src_fulbright_us_mission_2027_2028_announcement"
HEALTH_FIELDS = {"intended_field_is_pharmacy", "intended_field_is_medicine_dentistry_or_nursing"}


def _catalog():
    scholarships = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    return scholarships, reviews


def _rule(source=FULBRIGHT_SOURCE, field="intended_field_is_pharmacy", **extra):
    return {"field": field, "operator": "equals", "expected": True,
            "verified": True, "source_ids": [source], **extra}


def test_fulbright_negative_fact_is_only_derived_for_exact_scoped_rule():
    profile = {"field": "Computer Science"}
    assert get_actual_value(profile, _rule()) is False
    assert get_actual_value(profile, _rule(field="intended_field_is_medicine_dentistry_or_nursing")) is False
    # Another scholarship could define a differently scoped exclusion.
    assert get_actual_value(profile, _rule("some_other_official_source")) is None
    # A different operator, expected value or added source must not inherit it.
    assert get_actual_value(profile, _rule(operator="one_of")) is None
    assert get_actual_value(profile, _rule(expected=False)) is None
    assert get_actual_value(profile, _rule(source_ids=[FULBRIGHT_SOURCE, "other_source"])) is None
    assert get_actual_value({"field": "Computer Science", "intended_field_is_pharmacy": True}, _rule()) is True
    assert get_actual_value({"field": "Biomedical Informatics"}, _rule()) is None


def test_all_54_staged_criteria_only_infer_non_health_under_fulbright_source():
    scholarships, reviews = _catalog()
    assert len(scholarships) == len(reviews) == 54
    assert {s["id"] for s in scholarships} == set(reviews)
    matched = []
    for sid, review in reviews.items():
        for claim in review.get("requirements", []):
            for leaf in _leaves(claim):
                if leaf.get("field") not in HEALTH_FIELDS:
                    continue
                value = get_actual_value({"field": "Computer Science"}, leaf)
                expected_scope = (sid == "fulbright_vietnamese_student_program"
                                  and leaf.get("source_ids") == [FULBRIGHT_SOURCE]
                                  and leaf.get("operator") == "equals"
                                  and leaf.get("expected") is True)
                assert value is (False if expected_scope else None), (sid, leaf)
                matched.append((sid, leaf["field"]))
    assert {field for _, field in matched} == HEALTH_FIELDS


def test_status_text_alone_does_not_hide_an_unmapped_mandatory_policy():
    finding = {"kind": "mandatory", "mapping_status": "staged_verified_nationality",
               "requirement_id": "nonexistent", "source_ids": ["s1"]}
    rows = _pending_research_findings({"research_findings": [finding]})
    assert len(rows) == 1 and rows[0]["mapping_claim_not_reconciled"] is True


def test_reconciled_finding_requires_explicit_exact_source_match():
    leaf = {"id": "r1", "field": "nationality", "operator": "equals",
            "source_ids": ["s1", "s2"]}
    review = {"requirements": [leaf], "research_findings": [{"kind": "mandatory",
              "mapping_status": "mapped_to_reviewed_rule", "requirement_id": "r1",
              "source_ids": ["s2", "s1"]}]}
    assert _pending_research_findings(review) == []
    review["research_findings"][0]["source_ids"] = ["s2"]
    assert len(_pending_research_findings(review)) == 1
    review["research_findings"][0]["source_ids"] = ["s1", "s2"]
    review["research_findings"][0]["requirement_id"] = "missing"
    assert len(_pending_research_findings(review)) == 1


def test_54_review_inventory_is_not_an_eligibility_release():
    result = inventory()
    assert result["scholarships"] == 54
    # Batch 180 explicitly linked existing GUPRS exception leaves and moved
    # application-stage language evidence out of initial eligibility. The
    # inventory must reconcile by source, not enforce a stale findings count.
    assert result["pending_mandatory_finding_count"] == sum(
        len(row["pending_mandatory_findings"]) for row in result["rows"]
    )
    for sid in ("griffith_guiprs", "griffith_guprs"):
        entry = next(row for row in result["rows"] if row["id"] == sid)
        assert entry["pending_mandatory_findings"] == []
        assert entry["catalog_automation_flag"] is True
    assert result["completion_claim"] == "NOT_VERIFIED_FOR_ANY_SCHOLARSHIP"
    assert result["eligibility_automation_activated"] is False
    assert result["human_release_candidates"] == 10
    for row in result["rows"]:
        assert row["catalog_automation_flag"] is (row["id"] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Requires real SWI-Prolog")
def test_source_scoped_fact_only_becomes_prolog_result_for_fulbright():
    profile = {"field": "Computer Science"}
    rule = {"operator": "not", "rule": _rule()}
    result = evaluate_verified_tree([rule], profile, get_actual_value, {FULBRIGHT_SOURCE})
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["conditions"][0]["status"] == "satisfied"
    other_rule = {"operator": "not", "rule": _rule("other_source")}
    result2 = evaluate_verified_tree([other_rule], profile, get_actual_value, {"other_source"})
    assert result2["conditions"][0]["status"] == "unknown"
