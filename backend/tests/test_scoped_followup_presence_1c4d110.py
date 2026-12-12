"""Submitted scoped facts must not become repeated missing-input questions.

Synthetic Prolog explanation metadata only: no policy/evaluation changes.
"""
from copy import deepcopy

import pytest
from backend.app.scholarship_followup_service import (
    _supplied_input_for_rule, plan_target_followups,
)
from backend.app import scholarship_followup_service as svc
from backend.app.verified_partial_preview import (
    _unresolved_staged_inputs, plan_staged_followups,
)

CASES = [
    ("is_monash_merit_current_student", "src_monash_international_merit_undergraduate", "monash_merit"),
    ("is_deakin_excellence_health_quota_programme", "src_deakin_international_excellence", "deakin_excellence"),
    ("is_deakin_resident_in_india", "src_deakin_international_20_merit", "deakin_20_merit"),
    ("has_unsw_isa_tuition_payable_to_unsw", "src_unsw_international_student_award", "unsw"),
    ("is_bristol_in_person_programme", "src_bristol_think_big_2027_terms", "bristol"),
    ("has_applied_to_oxford_new_degree_by_course_funding_deadline", "src_oxford_clarendon_scholarship", "oxford"),
    ("has_gks_u_2027_officially_confirmed_uic_route", "src_gks_u_2027_official", "gks_u_2027"),
]

@pytest.mark.parametrize("field,source,bucket", CASES)
def test_staged_scoped_declared_false_is_supplied_but_unresolved(field, source, bucket):
    rule = {"field": field, "operator": "equals", "source_ids": [source]}
    explanation = {"field": field, "operator": "equals", "status": "unknown"}
    profile = {"institutional_claims": {bucket: {field: False}}}
    assert _supplied_input_for_rule(profile, rule)
    unknown = _unresolved_staged_inputs([rule], [explanation], profile)
    assert unknown[0]["input_state"] == "supplied_but_unresolved"
    plan = plan_staged_followups(unknown, "unknown")
    assert plan["stage"] == "review_supplied_values"
    assert plan["questions"] == []
    assert plan["known_but_unresolved_fields"][0]["field"] == field

@pytest.mark.parametrize("field,source,bucket", CASES)
def test_wrong_institution_claim_is_not_treated_as_supplied(field, source, bucket):
    rule = {"field": field, "operator": "equals", "source_ids": [source]}
    profile = {"institutional_claims": {"different_award": {field: True}}}
    assert not _supplied_input_for_rule(profile, rule)
    assert not _supplied_input_for_rule(
        {"institutional_claims": {bucket: {field: True}}},
        {**rule, "source_ids": ["wrong_source"]},
    )


def test_griffith_award_claims_remain_separate():
    profile = {"institutional_claims": {"griffith": {
        "griffith_vice_chancellor_international": False,
    }}}
    vice = {"field": "is_griffith_excluded_programme", "source_ids": ["src_griffith_vice_chancellor_international"]}
    merit = {"field": "is_griffith_excluded_programme", "source_ids": ["src_griffith_international_academic_merit"]}
    assert _supplied_input_for_rule(profile, vice)
    assert not _supplied_input_for_rule(profile, merit)


def test_invalid_scoped_claim_is_known_not_accepted():
    rule = {"field": "is_monash_merit_current_student", "operator": "equals",
            "source_ids": ["src_monash_international_merit_undergraduate"]}
    profile = {"institutional_claims": {"monash_merit": {rule["field"]: "not-a-boolean"}}}
    unresolved = _unresolved_staged_inputs(
        [rule], [{"field": rule["field"], "operator": "equals", "status": "unknown"}], profile
    )
    assert unresolved[0]["input_state"] == "supplied_but_unresolved"
    assert plan_staged_followups(unresolved, "unknown")["questions"] == []


def test_released_followup_uses_same_supplied_detection(monkeypatch):
    field = "is_monash_merit_current_student"
    rule = {"field": field, "operator": "equals", "expected": False,
            "source_ids": ["src_monash_international_merit_undergraduate"]}
    target = {"id": "synthetic", "eligibility_rules": [rule]}
    monkeypatch.setattr(svc, "audit_target_evidence", lambda *a: {"evidence_status": "ready"})
    monkeypatch.setattr(svc, "evaluate_documented_target", lambda *a, **kw: {
        "evaluation_performed": True, "reasoning_engine": "swi_prolog", "status": "unknown",
        "conditions": [{"field": field, "operator": "equals", "status": "unknown"}],
    })
    profile = {"institutional_claims": {"monash_merit": {field: False}}}
    plan = plan_target_followups(target, profile, [])
    assert plan["questions"] == []
    assert plan["stage"] == "specialized_values_unresolved"
    assert plan["known_but_unresolved_specialized_fields"][0]["field"] == field


def test_missing_claim_still_asked_for_correct_award():
    rule = {"field": "is_deakin_excellence_new_international_student", "operator": "equals",
            "source_ids": ["src_deakin_international_excellence"]}
    exp = {"field": rule["field"], "operator": "equals", "status": "unknown"}
    unresolved = _unresolved_staged_inputs([rule], [exp], {"institutional_claims": {"deakin_20_merit": {rule["field"]: True}}})
    assert unresolved[0]["input_state"] == "missing_or_not_comparable"
    assert plan_staged_followups(unresolved, "unknown")["questions"][0]["field"] == rule["field"]
