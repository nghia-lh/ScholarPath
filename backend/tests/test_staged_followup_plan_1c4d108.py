"""Staged follow-up planning: metadata only, Prolog remains authoritative."""
import pytest

from backend.app.verified_partial_preview import (
    PartialPreviewError, _unresolved_staged_inputs, plan_staged_followups,
)


def leaf(field):
    return {"field": field, "operator": "equals", "source_ids": ["fixture"]}


def result(field, status="unknown"):
    return {"field": field, "operator": "equals", "status": status}


def test_applicability_before_specific_obligation():
    rule = {"operator": "all", "rules": [
        leaf("course_grade"),
        {"operator": "conditional", "condition": leaf("degree_level"),
         "rule": leaf("subject_gpa")},
        leaf("nationality"),
    ]}
    explanation = {"operator": "all", "status": "unknown", "children": [
        result("course_grade"),
        {"operator": "conditional", "status": "unknown", "applicability": "unknown",
         "children": [result("degree_level"), result("subject_gpa")]},
        result("nationality"),
    ]}
    unresolved = _unresolved_staged_inputs([rule], [explanation], {})
    plan = plan_staged_followups(unresolved, "unknown")
    assert plan["stage"] == "applicability_inputs_required"
    assert [q["field"] for q in plan["questions"]] == [
        "degree_level", "nationality", "course_grade"]
    assert "subject_gpa" not in [q["field"] for q in plan["questions"]]
    assert plan["overall_scholarship_eligibility"] == "unknown"
    assert plan["eligibility_automation_activated"] is False


def test_incomparable_supplied_value_not_repeated_as_question():
    unresolved = [{"field": "gpa", "is_applicability_prerequisite": False,
                   "input_state": "supplied_but_unresolved"},
                  {"field": "subject_gpa", "is_applicability_prerequisite": False,
                   "input_state": "missing_or_not_comparable"}]
    plan = plan_staged_followups(unresolved, "unknown")
    assert plan["stage"] == "specialized_inputs_required"
    assert [q["field"] for q in plan["questions"]] == ["subject_gpa"]
    assert [q["field"] for q in plan["known_but_unresolved_fields"]] == ["gpa"]


def test_violated_staged_group_does_not_request_irrelevant_data():
    unresolved = [{"field": "course_grade", "is_applicability_prerequisite": False,
                   "input_state": "missing_or_not_comparable"}]
    plan = plan_staged_followups(unresolved, "violated")
    assert plan["stage"] == "staged_hard_requirement_violated"
    assert plan["questions"] == []
    assert plan["overall_scholarship_eligibility"] == "unknown"


def test_satisfied_staged_group_still_not_scholarship_eligibility():
    plan = plan_staged_followups([], "satisfied")
    assert plan["stage"] == "no_staged_questions"
    assert plan["overall_scholarship_eligibility"] == "unknown"


def test_missing_explanation_fails_closed():
    plan = plan_staged_followups(None, "unknown")
    assert plan["stage"] == "explanation_unavailable"
    assert plan["questions"] == []


def test_unexpected_prolog_status_not_interpreted_in_python():
    with pytest.raises(PartialPreviewError, match="Unexpected"):
        plan_staged_followups([], "conditional")
