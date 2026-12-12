"""Fulbright health exclusions use controlled profile taxonomy; Prolog reasons."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = "fulbright_vietnamese_student_program"
EXCLUSION_FIELDS = (
    "intended_field_is_medicine_dentistry_or_nursing",
    "intended_field_is_pharmacy",
)


def _rules():
    scholarships = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    scholarship = next(s for s in scholarships if s["id"] == SID)
    tree = normalize_review(scholarship, reviews[SID], sources)["proposed_eligibility_rules"]
    rules = [node for node in tree if node.get("operator") == "not"
             and node.get("rule", {}).get("field") in EXCLUSION_FIELDS]
    assert len(rules) == len(EXCLUSION_FIELDS)
    return scholarship, rules


@pytest.mark.parametrize("name", [
    "Computer Science", "computer_science", "Artificial Intelligence", "Data Science",
    "Software Engineering", "Cybersecurity", "Information Technology", "machine_learning",
])
def test_controlled_cs_it_field_supplies_both_non_health_facts(name):
    _, rules = _rules()
    for node in rules:
        assert get_actual_value({"field": name}, node["rule"]) is False


@pytest.mark.parametrize("profile", [
    {}, {"field": "Pharmacy"}, {"field": "Clinical AI"},
    {"field": "Data Science and Nursing"}, {"field": "Public Health"},
    {"field": {"name": "Computer Science"}}, {"field": "CS"},
    {"field": "Computer Science", "target_field_of_study": "Medicine"},
])
def test_unsupported_or_ambiguous_fields_remain_unknown(profile):
    _, rules = _rules()
    for node in rules:
        assert get_actual_value(profile, node["rule"]) is None


@pytest.mark.parametrize("attestation,expected", [
    (True, True), (False, False), ("false", None), (0, None),
])
def test_explicit_attestation_not_overridden_or_coerced(attestation, expected):
    _, rules = _rules()
    profile = {"field": "Computer Science", EXCLUSION_FIELDS[0]: attestation}
    observed = {node["rule"]["field"]: get_actual_value(profile, node["rule"])
                for node in rules}
    assert observed[EXCLUSION_FIELDS[0]] is expected
    assert observed[EXCLUSION_FIELDS[1]] is False


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("profile,status", [
    ({"field": "Computer Science"}, "satisfied"),
    ({"field": "Clinical AI"}, "unknown"),
    ({"field": "Computer Science", "intended_field_is_pharmacy": True}, "violated"),
    ({"field": "Computer Science", "intended_field_is_pharmacy": "false"}, "unknown"),
])
def test_real_prolog_evaluates_exclusion_using_profile_field(profile, status):
    scholarship, rules = _rules()
    result = evaluate_verified_tree(rules, profile, get_actual_value,
                                    set(scholarship["source_ids"]))
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["status"] == status
    assert all(condition["operator"] == "not" for condition in result["conditions"])

@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_full_staged_fulbright_preview_reuses_canonical_cs_field_without_extra_health_questions():
    """Target discipline is already in the student's common profile.

    The health exclusions receive normalized input facts, but only SWI-Prolog
    reasons over them, and the scholarship Evidence Gate remains closed.
    """
    from backend.tests.test_fulbright_cycle_integrity_1c4d72 import _applicant
    from backend.app.verified_partial_preview import preview_staged_requirements

    scholarship, _ = _rules()
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    profile = _applicant()
    profile["field"] = "Computer Science"
    for key in EXCLUSION_FIELDS:
        profile.pop(key)
    response = preview_staged_requirements([scholarship], sources, reviews, SID, profile)
    staged = response["staged_requirements_result"]
    assert staged["reasoning_engine"] == "swi_prolog"
    assert staged["status"] == "satisfied"
    assert response["unresolved_staged_inputs"] == []
    assert response["overall_scholarship_eligibility"] == "unknown"
    assert response["eligibility_automation_activated"] is False
