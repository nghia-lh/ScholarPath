"""Prolog explanation alignment & unknown-value follow-up regressions.

All fixtures are synthetic. Tests neither approve nor edit scholarship rules.
"""
from copy import deepcopy

from backend.app import scholarship_followup_service as followup

SOURCE = {"id": "fixture_src", "url": "https://example.edu/fixture",
          "verification_status": "verified"}


def leaf(field, **extra):
    return {"field": field, "operator": "equals", "expected": "fixture",
            "source_ids": ["fixture_src"], "verified": True,
            "evidence_reviewed": True, "evidence_excerpt": "Synthetic fixture only.", **extra}


def target(rule):
    return {"id": "synthetic_followup_case", "source_ids": ["fixture_src"],
            "verification": {"requirements_complete": True,
                             "eligibility_automation_ready": True},
            "eligibility_rules": [rule]}


def decision(monkeypatch, explanation):
    monkeypatch.setattr(followup, "evaluate_documented_target", lambda *a, **k: {
        "evaluation_performed": True,
        "reasoning_engine": "swi_prolog",
        "status": "unknown",
        "conditions": [deepcopy(explanation)],
    })


def test_mismatched_leaf_identity_fails_closed(monkeypatch):
    rule = leaf("nationality")
    decision(monkeypatch, {"field": "degree_level", "operator": "equals", "status": "unknown"})
    response = followup.plan_target_followups(target(rule), {}, [SOURCE])
    assert response["stage"] == "explanation_unavailable"
    assert response["questions"] == []
    assert "missing_basic_fields" not in response


def test_mismatched_group_tree_fails_closed(monkeypatch):
    rule = {"operator": "any", "rules": [leaf("nationality"), leaf("degree_level")]}
    decision(monkeypatch, {"operator": "any", "status": "unknown", "children": [
        {"field": "nationality", "operator": "equals", "status": "unknown"},
        {"field": "nationality", "operator": "equals", "status": "unknown"},
    ]})
    response = followup.plan_target_followups(target(rule), {}, [SOURCE])
    assert response["stage"] == "explanation_unavailable"
    assert response["questions"] == []


def test_malformed_conditional_explanation_fails_closed(monkeypatch):
    rule = {"operator": "conditional", "condition": leaf("degree_level"),
            "rule": leaf("course_grade", course_id="CS101")}
    decision(monkeypatch, {"operator": "conditional", "status": "unknown",
                           "applicability": "unknown", "children": []})
    result = followup.plan_target_followups(target(rule), {}, [SOURCE])
    assert result["stage"] == "explanation_unavailable"
    assert result["questions"] == []


def test_known_basic_value_remains_unresolved_not_missing(monkeypatch):
    decision(monkeypatch, {"field": "nationality", "operator": "equals", "status": "unknown"})
    result = followup.plan_target_followups(
        target(leaf("nationality")), {"nationality": "Vietnam"}, [SOURCE])
    assert result["stage"] == "basic_profile_incomplete"  # existing API stage
    assert result["missing_basic_fields"] == []
    assert result["known_but_unresolved_basic_fields"][0]["field"] == "nationality"
    assert "rather than re-entering" in result["reason"]


def test_nested_or_has_valid_specialized_question(monkeypatch):
    rule = {"operator": "any", "rules": [leaf("course_grade", course_id="CS101"),
                                          leaf("nationality")]}
    decision(monkeypatch, {"operator": "any", "status": "unknown", "children": [
        {"field": "course_grade", "operator": "equals", "status": "unknown"},
        {"field": "nationality", "operator": "equals", "status": "violated"},
    ]})
    result = followup.plan_target_followups(target(rule), {"nationality": "Vietnam"}, [SOURCE])
    assert result["stage"] == "specialized_inputs_required"
    assert [q["field"] for q in result["questions"]] == ["course_grade"]


def test_unreleased_rule_still_blocked_before_explanation(monkeypatch):
    t = target(leaf("course_grade", course_id="CS101"))
    t["verification"]["requirements_complete"] = False
    decision(monkeypatch, {"field": "course_grade", "operator": "equals", "status": "unknown"})
    result = followup.plan_target_followups(t, {}, [SOURCE])
    assert result["stage"] == "evidence_incomplete"
    assert result["questions"] == []


def test_known_specialized_value_unknown_is_reported_not_silently_dropped(monkeypatch):
    rule = leaf("course_grade", course_id="CS101")
    decision(monkeypatch, {"field": "course_grade", "operator": "equals", "status": "unknown"})
    # The resolver's exact data contract is tested elsewhere. For this test,
    # supply a comparable *value* while preserving Prolog's unknown verdict.
    monkeypatch.setattr(followup, "get_actual_value", lambda profile, requirement: 3.2)
    result = followup.plan_target_followups(target(rule), {}, [SOURCE])
    assert result["stage"] == "specialized_values_unresolved"
    assert result["questions"] == []
    assert result["documented_requirements_satisfied"] is False
    assert result["known_but_unresolved_specialized_fields"] == [{
        "field": "course_grade", "subject_code": None, "course_id": "CS101",
        "certificate": None, "scale": None, "source_ids": ["fixture_src"],
    }]


def test_known_specialized_unknown_is_not_hidden_by_other_missing_question(monkeypatch):
    rule = {"operator": "all", "rules": [
        leaf("course_grade", course_id="CS101"),
        leaf("subject_gpa", subject_code="CS"),
    ]}
    decision(monkeypatch, {"operator": "all", "status": "unknown", "children": [
        {"field": "course_grade", "operator": "equals", "status": "unknown"},
        {"field": "subject_gpa", "operator": "equals", "status": "unknown"},
    ]})
    monkeypatch.setattr(followup, "get_actual_value", lambda profile, requirement:
                        3.2 if requirement["field"] == "course_grade" else None)
    result = followup.plan_target_followups(target(rule), {}, [SOURCE])
    assert result["stage"] == "specialized_inputs_required"
    assert [q["field"] for q in result["questions"]] == ["subject_gpa"]
    assert [q["field"] for q in result["known_but_unresolved_specialized_fields"]] == ["course_grade"]


def test_satisfied_prolog_status_still_has_no_followup(monkeypatch):
    rule = leaf("course_grade", course_id="CS101")
    monkeypatch.setattr(followup, "evaluate_documented_target", lambda *args, **kw: {
        "evaluation_performed": True, "reasoning_engine": "swi_prolog",
        "status": "satisfied", "conditions": [
            {"field": "course_grade", "operator": "equals", "status": "satisfied"}],
    })
    result = followup.plan_target_followups(target(rule), {}, [SOURCE])
    assert result["stage"] == "no_missing_verified_requirements"
    assert result["questions"] == []
    assert result["documented_requirements_satisfied"] is True
