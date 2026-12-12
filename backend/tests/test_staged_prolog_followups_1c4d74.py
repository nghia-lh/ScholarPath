"""The partial Prolog preview exposes missing facts, never final eligibility.

No scholarship-specific eligibility rules or Python eligibility comparisons.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.verified_partial_preview import (
    PartialPreviewError, _unresolved_staged_inputs, preview_staged_requirements,
)

ROOT = Path(__file__).resolve().parents[2]
SID = "fulbright_vietnamese_student_program"


def _data():
    scholarships = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    review = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    return scholarships, sources, review


def _leaf(field):
    return {"field": field, "operator": "equals", "source_ids": ["fixture"]}


def _explanation(field, status="unknown"):
    return {"field": field, "operator": "equals", "status": status}


def test_missing_and_supplied_boolean_distinguished_without_guessing():
    rule = _leaf("has_us_permanent_residency")
    explanation = _explanation("has_us_permanent_residency")
    missing = _unresolved_staged_inputs([rule], [explanation], {})
    assert len(missing) == 1
    assert missing[0]["input_state"] == "missing_or_not_comparable"
    supplied_invalid = _unresolved_staged_inputs(
        [rule], [explanation], {"has_us_permanent_residency": "false"}
    )
    assert supplied_invalid[0]["input_state"] == "supplied_but_unresolved"


def test_leaf_identity_mismatch_is_rejected():
    with pytest.raises(PartialPreviewError, match="does not match"):
        _unresolved_staged_inputs([_leaf("nationality")],
                                  [_explanation("degree_level")], {})


def test_or_already_satisfied_does_not_ask_for_spare_branches():
    rule = {"operator": "any", "rules": [_leaf("nationality"), _leaf("degree_level")]}
    result = {"operator": "any", "status": "satisfied", "children": [
        _explanation("nationality", "satisfied"),
        _explanation("degree_level", "unknown"),
    ]}
    assert _unresolved_staged_inputs([rule], [result], {}) == []


def test_not_unknown_exposes_underlying_fact_only():
    rule = {"operator": "not", "rule": _leaf("has_dual_citizenship")}
    result = {"operator": "not", "status": "unknown", "children": [
        _explanation("has_dual_citizenship"),
    ]}
    items = _unresolved_staged_inputs([rule], [result], {})
    assert [item["field"] for item in items] == ["has_dual_citizenship"]


def test_conditional_unknown_asks_scope_before_consequence():
    rule = {"operator": "conditional", "condition": _leaf("target_is_engineering_or_physical_sciences"),
            "rule": _leaf("undergraduate_field_related_to_proposed_master")}
    result = {"operator": "conditional", "status": "unknown", "applicability": "unknown",
              "children": [
                  _explanation("target_is_engineering_or_physical_sciences"),
                  _explanation("undergraduate_field_related_to_proposed_master"),
              ]}
    items = _unresolved_staged_inputs([rule], [result], {})
    assert [item["field"] for item in items] == ["target_is_engineering_or_physical_sciences"]
    assert items[0]["is_applicability_prerequisite"] is True


def test_duplicate_missing_fields_are_deduplicated():
    rule = _leaf("nationality")
    result = _explanation("nationality")
    assert len(_unresolved_staged_inputs([rule, rule], [result, result], {})) == 1


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_fulbright_missing_facts_from_real_prolog_and_re_evaluation():
    catalog, sources, reviews = _data()
    # The staged preview still cannot grant eligibility, even when every
    # staged item passes. Supply only the data used by the relevant test.
    from backend.tests.test_fulbright_cycle_integrity_1c4d72 import _applicant
    complete = _applicant()
    before = preview_staged_requirements(catalog, sources, reviews, SID, {
        **complete, "has_us_permanent_residency": None,
        "target_is_engineering_or_physical_sciences": None,
    })
    assert before["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert before["staged_requirements_result"]["status"] == "unknown"
    missing = {item["field"]: item for item in before["unresolved_staged_inputs"]}
    assert "has_us_permanent_residency" in missing
    assert "target_is_engineering_or_physical_sciences" in missing
    assert "undergraduate_field_related_to_proposed_master" not in missing
    assert before["overall_scholarship_eligibility"] == "unknown"
    assert before["eligibility_automation_activated"] is False

    after = preview_staged_requirements(catalog, sources, reviews, SID, complete)
    assert after["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert after["staged_requirements_result"]["status"] == "satisfied"
    assert after["unresolved_staged_inputs"] == []
    assert after["overall_scholarship_eligibility"] == "unknown"
    assert after["eligibility_automation_activated"] is False
