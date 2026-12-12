"""1C.4d.21: SWI-Prolog is the sole authority for conditional requirements.

Every real scholarship is also audited; examples here are SYNTHETIC rules,
not claims about real scholarship conditions.
"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app import source_evidence
from backend.app import verified_tree_bridge as bridge
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review, RequirementReviewError

ROOT = Path(__file__).resolve().parents[2]
SRC = "synthetic_official_source"
SOURCE = {"id": SRC, "url": "https://example.edu/policy"}


def leaf(field, expected, *, operator="equals", rid=None):
    return {
        "id": rid or f"{field}_claim", "family": "eligible_programme_or_route",
        "kind": "mandatory", "field": field,
        "operator": operator, "expected": expected,
        "verified": True, "evidence_reviewed": True,
        "evidence_locator": "Synthetic policy clause",
        "evidence_excerpt": "Synthetic policy text for tests only.",
        "source_ids": [SRC],
    }


def conditional_rule():
    return {
        "operator": "conditional",
        "condition": leaf("field", "Artificial Intelligence", rid="scope_major"),
        "rule": leaf("ielts", 7.0, operator="minimum", rid="ielts_requirement"),
    }


def evaluate(profile):
    return bridge.evaluate_verified_tree(
        [conditional_rule()], profile, get_actual_value, {SRC}
    )


def test_validator_accepts_conditional_only_with_valid_children():
    validate_rule(conditional_rule())
    for bad in (None, [], "ai", {}):
        rule = conditional_rule()
        rule["condition"] = bad
        with pytest.raises(ValueError):
            validate_rule(rule)


def test_source_gate_recurses_both_conditional_branches():
    target = {
        "id": "synthetic", "verification": {
            "requirements_complete": True, "eligibility_automation_ready": True
        }, "eligibility_rules": [conditional_rule()],
    }
    result = source_evidence.audit_target_evidence(target, [SOURCE])
    assert result["evidence_status"] == "ready"
    assert result["total_atomic_rules"] == 2
    for branch in ("condition", "rule"):
        damaged = copy.deepcopy(target)
        damaged["eligibility_rules"][0][branch]["evidence_reviewed"] = False
        result = source_evidence.audit_target_evidence(damaged, [SOURCE])
        assert result["evidence_status"] == "needs_review"
        assert result["reviewed_atomic_rules"] == 1


def test_normalizer_preserves_scoped_tree_without_activating():
    claim = conditional_rule()
    scholarship = {"id": "synthetic_scholarship", "source_ids": [SRC]}
    review = {
        "application_cycle": "SYNTHETIC", "requirements": [claim],
        "reviewer_signoff": "Synthetic reviewer only",
        "unresolved_mandatory_requirements": ["Other synthetic rules still unreviewed"],
        "mandatory_requirements_exhaustive": False,
        "exceptions_reviewed": False,
        "programme_routes_reviewed": False,
        "cycle_evidence_reviewed": False,
    }
    result = normalize_review(scholarship, review, [SOURCE])
    assert result["proposed_eligibility_rules"][0]["operator"] == "conditional"
    assert len(result["source_trace"]) == 2
    assert result["status"] == "incomplete_review"
    assert result["eligibility_automation_activated"] is False


def test_normalizer_fails_when_scope_evidence_missing():
    scholarship = {"id": "synthetic_scholarship", "source_ids": [SRC]}
    rule = conditional_rule()
    rule["condition"]["evidence_locator"] = ""
    review = {
        "application_cycle": "SYNTHETIC", "requirements": [rule],
        "reviewer_signoff": "Reviewer", "unresolved_mandatory_requirements": [],
    }
    with pytest.raises(RequirementReviewError):
        normalize_review(scholarship, review, [SOURCE])


def test_invalid_condition_fails_before_prolog(monkeypatch):
    monkeypatch.setattr(bridge.shutil, "which", lambda _: "/fake/swipl")
    def forbidden(*args, **kwargs):
        raise AssertionError("Unsafe rule reached Prolog")
    monkeypatch.setattr(bridge, "evaluate_requirements", forbidden)
    rule = conditional_rule()
    rule["condition"]["source_ids"] = ["untrusted"]
    with pytest.raises(bridge.RuleTreeError, match="untrusted"):
        bridge.evaluate_verified_tree([rule], {}, get_actual_value, {SRC})


def test_all_54_catalog_records_preserved_and_unreleased():
    scholarships = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    assert len(scholarships) == 54 and len(reviews) == 54
    assert len({record["id"] for record in scholarships}) == 54
    assert {record["id"] for record in scholarships} == set(reviews)
    assert all(not (record.get("verification", {}).get("requirements_complete") is True
                        and record.get("verification", {}).get("eligibility_automation_ready") is True)
               for record in scholarships if record["id"] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    # This test checks inventory and release flags only; it does not assert
    # that all mandatory scholarship requirements have been reviewed.


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Requires SWI-Prolog")
@pytest.mark.parametrize("profile,status,applicability", [
    ({"field": "Artificial Intelligence", "ielts": 7.5}, "satisfied", "applies"),
    ({"field": "Artificial Intelligence", "ielts": 6.0}, "violated", "applies"),
    ({"field": "Artificial Intelligence"}, "unknown", "applies"),
    ({"field": "Computer Science", "ielts": 6.0}, "satisfied", "not_applicable"),
    ({"ielts": 7.5}, "unknown", "unknown"),
    ({"ielts": 6.0}, "unknown", "unknown"),
])
def test_real_prolog_scoped_logic(profile, status, applicability):
    result = evaluate(profile)
    assert result["status"] == status
    assert result["reasoning_engine"] == "swi_prolog"
    tree = result["conditions"][0]
    assert tree["operator"] == "conditional"
    assert tree["applicability"] == applicability
    assert tree["status"] == status
    assert len(tree["children"]) == 2
    assert tree["children"][0]["source_ids"] == [SRC]
    assert tree["children"][1]["source_ids"] == [SRC]


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Requires SWI-Prolog")
def test_conditional_nested_with_mandatory_language_requirement():
    rule = {"operator": "all", "rules": [
        conditional_rule(),
        leaf("toefl", 90, operator="minimum", rid="required_toefl"),
    ]}
    result = bridge.evaluate_verified_tree(
        [rule], {"field": "Computer Science", "toefl": 80},
        get_actual_value, {SRC}
    )
    assert result["status"] == "violated"  # Non-applicable branch cannot mask failure
    assert result["conditions"][0]["children"][0]["applicability"] == "not_applicable"
