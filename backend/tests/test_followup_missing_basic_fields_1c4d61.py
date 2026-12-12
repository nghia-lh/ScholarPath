"""Regression for Prolog-grounded basic follow-up metadata (synthetic only).

No catalog writes, external scholarship facts, or Python eligibility evaluator.
"""
from __future__ import annotations

from copy import deepcopy

from backend.app import scholarship_followup_service as followup

SOURCE = {"id": "test_src", "url": "https://example.edu/fixture",
          "verification_status": "verified"}


def leaf(field, **kw):
    return {"field": field, "operator": "equals", "expected": "fixture",
            "source_ids": ["test_src"], "verified": True,
            "evidence_reviewed": True, "evidence_excerpt": "Synthetic test data.", **kw}


def target(*rules):
    return {"id": "synthetic_only", "source_ids": ["test_src"],
            "verification": {"requirements_complete": True,
                             "eligibility_automation_ready": True},
            "eligibility_rules": list(rules)}


def patch_prolog_decision(monkeypatch, conditions):
    monkeypatch.setattr(followup, "evaluate_documented_target", lambda *a, **kw: {
        "evaluation_performed": True, "reasoning_engine": "swi_prolog",
        "status": "unknown", "conditions": deepcopy(conditions),
    })


def test_basic_missing_input_is_named_not_decided(monkeypatch):
    t = target(leaf("nationality"))
    patch_prolog_decision(monkeypatch, [{"status": "unknown", "field": "nationality"}])
    result = followup.plan_target_followups(t, {}, [SOURCE])
    assert result["stage"] == "basic_profile_incomplete"
    assert result["questions"] == []
    assert result["documented_requirements_satisfied"] is False
    assert result["missing_basic_fields"] == [{
        "field": "nationality", "source_ids": ["test_src"],
        "is_applicability_prerequisite": False,
    }]


def test_known_but_inconclusive_input_is_not_claimed_missing(monkeypatch):
    t = target(leaf("nationality"))
    patch_prolog_decision(monkeypatch, [{"status": "unknown", "field": "nationality"}])
    result = followup.plan_target_followups(t, {"nationality": "VN"}, [SOURCE])
    assert result["stage"] == "basic_profile_incomplete"
    assert result["missing_basic_fields"] == []


def test_conditional_scope_is_reported_before_specialized_obligation(monkeypatch):
    scope = leaf("degree_level")
    obligation = leaf("course_grade", course_id="CS101", scale="4")
    t = target({"operator": "conditional", "condition": scope, "rule": obligation})
    patch_prolog_decision(monkeypatch, [{
        "operator": "conditional", "status": "unknown", "applicability": "unknown",
        "children": [{"field": "degree_level", "status": "unknown"},
                     {"field": "course_grade", "status": "unknown"}],
    }])
    result = followup.plan_target_followups(t, {}, [SOURCE])
    assert result["stage"] == "basic_profile_incomplete"
    assert result["questions"] == []
    assert result["missing_basic_fields"] == [{
        "field": "degree_level", "source_ids": ["test_src"],
        "is_applicability_prerequisite": True,
    }]


def test_unreleased_target_never_exposes_form_fields(monkeypatch):
    t = target(leaf("nationality"))
    t["verification"]["requirements_complete"] = False
    patch_prolog_decision(monkeypatch, [{"status": "unknown", "field": "nationality"}])
    result = followup.plan_target_followups(t, {}, [SOURCE])
    assert result["stage"] == "evidence_incomplete"
    assert result["questions"] == []
    assert "missing_basic_fields" not in result


def test_duplicate_basic_conditions_only_request_once(monkeypatch):
    t = target(leaf("nationality"), leaf("nationality"))
    patch_prolog_decision(monkeypatch, [
        {"status": "unknown", "field": "nationality"},
        {"status": "unknown", "field": "nationality"},
    ])
    result = followup.plan_target_followups(t, {}, [SOURCE])
    assert [q["field"] for q in result["missing_basic_fields"]] == ["nationality"]
