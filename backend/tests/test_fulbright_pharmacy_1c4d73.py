"""Fulbright 2027–2028 pharmacy exclusion: separate evidence, safe unknown, Prolog only."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import ALLOWED_FIELDS, get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = "fulbright_vietnamese_student_program"


def records():
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    scholarships = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    scholarship = next(s for s in scholarships if s["id"] == SID)
    return scholarship, sources, reviews[SID]


def test_separate_pharmacy_condition_is_source_scoped_and_never_released():
    scholarship, sources, review = records()
    pharmacy = [node for node in review["requirements"]
                if node.get("operator") == "not"
                and node.get("rule", {}).get("field") == "intended_field_is_pharmacy"]
    assert len(pharmacy) == 1
    rule = pharmacy[0]["rule"]
    assert rule["expected"] is True
    assert rule["source_ids"][0] in scholarship["source_ids"]
    assert rule["evidence_reviewed"] is True
    assert "dược" in rule["evidence_excerpt"]
    assert rule["field"] in ALLOWED_FIELDS
    normalized = normalize_review(scholarship, review, sources)
    assert normalized["status"] == "incomplete_review"
    assert normalized["eligibility_automation_activated"] is False
    assert len(normalized["source_trace"]) == 20
    assert review["mandatory_requirements_exhaustive"] is False
    assert any("pharmaceutical" in item for item in review["unresolved_mandatory_requirements"])


@pytest.mark.parametrize("profile,expected", [
    ({}, None),
    ({"field": "pharmacy"}, None),
    ({"intended_field_is_pharmacy": "false"}, None),
    ({"intended_field_is_pharmacy": 0}, None),
    ({"intended_field_is_pharmacy": False}, False),
    ({"intended_field_is_pharmacy": True}, True),
])
def test_no_field_inference_or_string_truthiness(profile, expected):
    _, _, review = records()
    rule = next(node["rule"] for node in review["requirements"]
                if node.get("rule", {}).get("field") == "intended_field_is_pharmacy")
    assert get_actual_value(profile, rule) is expected
    with pytest.raises(ValueError, match="boolean equals"):
        validate_rule({**rule, "verified": True, "expected": "false"})


@pytest.mark.skipif(shutil.which("swipl") is None, reason="requires real SWI-Prolog")
@pytest.mark.parametrize("value,status", [(False,"satisfied"),(True,"violated"),
                                         (None,"unknown"),("false","unknown")])
def test_real_swi_prolog_pharmacy_not(value, status):
    scholarship, sources, review = records()
    rule = next(node for node in normalize_review(scholarship, review, sources)
                ["proposed_eligibility_rules"]
                if node.get("rule", {}).get("field") == "intended_field_is_pharmacy")
    result = evaluate_verified_tree([rule], {"intended_field_is_pharmacy":value},
                                    get_actual_value, set(scholarship["source_ids"]))
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["status"] == status
    assert result["conditions"][0]["operator"] == "not"


@pytest.mark.skipif(shutil.which("swipl") is None, reason="requires real SWI-Prolog")
def test_partial_preview_with_pharmacy_violation_cannot_grant_scholarship():
    scholarship, sources, review = records()
    result = preview_staged_requirements([scholarship], sources, {SID: review}, SID,
                                         {"intended_field_is_pharmacy": True})
    assert result["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert result["staged_requirements_result"]["status"] == "violated"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["eligibility_automation_activated"] is False
