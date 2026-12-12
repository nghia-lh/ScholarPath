"""Retroactive catalog-wide regression across prior GPA, work and evidence modules.

The tests deliberately distinguish technical coverage from independent primary-
source verification. Only the Prolog engine can make eligibility decisions.
"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app.scholarship_criteria_service import (
    CriterionCoverageError, FAMILIES, build_criteria_matrix,
)
from backend.app.all_scholarships_service import inspect_catalog_criteria
from backend.app.professional_experience import resolve_post_bachelor_professional_years
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def fixtures():
    return (read("data/verified/scholarships.json"),
            read("data/verified/sources.json"),
            read("reports/requirement_reviews.json"),
            tuple(read(f"data/review/official_requirement_evidence_1c4d{i}.json") for i in (26, 27)),
            read("data/verified/gpa_reference_rules.json"))


def test_every_scholarship_and_family_including_historical_with_prior_gpa_registry():
    awards, sources, reviews, batches, gpa = fixtures()
    result = build_criteria_matrix(awards, sources, reviews, batches, gpa_reference_rules=gpa)
    assert len(awards) == result["catalog_count"] == 54
    assert [r["scholarship_id"] for r in result["scholarships"]] == [a["id"] for a in awards]
    assert all(set(row["criteria"]) == set(FAMILIES) for row in result["scholarships"])
    assert result["unclassified_total"] >= 96
    assert result["eligibility_decisions_made"] == 0
    assert all(not r["criterion_review_complete"] and not r["eligibility_automation_activated"]
               for r in result["scholarships"])


def test_griffith_registry_is_support_not_new_required_rule():
    a, s, r, b, g = fixtures()
    rows = {x["scholarship_id"]: x for x in
            build_criteria_matrix(a, s, r, b, gpa_reference_rules=g)["scholarships"]}
    assert rows["griffith_international_academic_merit"]["criteria"]["academic_grade"]["structured_claim_ids"] == ["griffith_merit_gpa_7_point"]
    support = rows["griffith_international_academic_merit"]["criteria"]["academic_grade"]["gpa_reference_support"]
    assert len(support) == 1
    assert support[0]["status"] == "reviewed_reference_not_eligibility"
    assert all(not item["criteria"]["academic_grade"]["gpa_reference_support"]
               for sid, item in rows.items() if sid != "griffith_international_academic_merit")


def test_draft_gpa_registry_is_not_promoted_or_inferred_as_required():
    a, s, r, b, g = fixtures()
    draft = {**g[0], "rule_id": "unreviewed_example", "scholarship_id": "mext_undergraduate",
             "verification_status": "pending_review"}
    g.append(draft)
    rows = {x["scholarship_id"]: x for x in
            build_criteria_matrix(a, s, r, b, gpa_reference_rules=g)["scholarships"]}
    assert not rows["mext_undergraduate"]["criteria"]["academic_grade"]["gpa_reference_support"]


def test_orphan_and_duplicate_gpa_registry_fail_closed():
    for change in (lambda x: x.update(scholarship_id="nonexistent"),
                   lambda x: x.update(rule_id="griffith_academic_merit_2026_2027_tertiary_threshold")):
        a, s, r, b, g = fixtures()
        extra = copy.deepcopy(g[0]); extra["rule_id"] = "new_rule"; change(extra); g.append(extra)
        with pytest.raises(CriterionCoverageError):
            build_criteria_matrix(a, s, r, b, gpa_reference_rules=g)


def test_same_scope_multiple_reviewed_conversions_fail_closed():
    a, s, r, b, g = fixtures()
    duplicate = {**g[0], "rule_id": "another_rule"}
    g.append(duplicate)
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a, s, r, b, gpa_reference_rules=g)


def test_existing_service_optional_crosswalk_preserves_old_contract():
    a, s, r, b, g = fixtures()
    old = inspect_catalog_criteria(r, b, include_gpa_registry=False)
    enriched = inspect_catalog_criteria(r, b)
    assert old["catalog_count"] == enriched["catalog_count"] == 54
    assert old["gpa_reference_registry_checked"] is False
    assert enriched["gpa_reference_registry_checked"] is True
    assert enriched["gpa_reference_count"] == 1


def test_work_experience_historical_cutoff_never_defaults_to_today():
    data = {"bachelor_completion_date": "2020-01-01", "professional_experiences": [
        {"start_date": "2021-01-01", "ongoing": True, "employment_type": "professional",
         "relevant_to_target": True}]}
    assert resolve_post_bachelor_professional_years(data) is None
    data["application_reference_date"] = "2022-01-01"
    assert 0.99 < resolve_post_bachelor_professional_years(data) < 1.01


@pytest.mark.parametrize("scale,score,expected", [
    ("4", 3.5, "satisfied"),
    ("4.0", 3.5, "satisfied"),
    ("7", 3.5, "unknown"),
    ("4.0", 5.0, "unknown"),
    (None, 3.5, "unknown"),
])
def test_gpa_scale_and_value_safe_with_real_prolog(scale, score, expected):
    if not shutil.which("swipl"):
        pytest.skip("SWI-Prolog not installed in this environment")
    rule = {"field": "gpa", "operator": "minimum", "expected": 3.0,
            "scale": "4.0", "verified": True, "source_ids": ["synthetic_source"]}
    result = evaluate_verified_tree([rule], {"gpa": score, "gpa_scale": scale},
                                    get_actual_value, {"synthetic_source"})
    assert result["status"] == expected
    assert result["reasoning_engine"] == "swi_prolog"
