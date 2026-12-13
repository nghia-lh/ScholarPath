"""Synthetic rule examples: NOT actual scholarship qualification thresholds."""
from copy import deepcopy
import shutil

import pytest

from backend.app.academic_background import resolve_subject_gpa, resolve_course_grade
from backend.app.profile_evaluator import validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.scholarship_followup_service import (
    plan_target_followups, plan_all_scholarship_followups,
)
from backend.app.verified_catalog import get_verified_scholarships, get_verified_sources

SRC = 'synthetic_source'

def leaf(field, operator, expected, **extra):
    return {"field": field, "operator": operator, "expected": expected,
            "source_ids": [SRC], "verified": True, "evidence_reviewed": True,
            "evidence_excerpt": "Synthetic fixture, no actual eligibility claim.", **extra}


def target(*rules):
    return {"id": "synthetic_award", "name": "Test only", "source_ids": [SRC],
            "eligibility_rules": list(rules),
            "verification": {"requirements_complete": True,
                             "eligibility_automation_ready": True}}


def course(id, grade, scale="4.0", subject="computer_science"):
    return {"course_id": id, "subject_code": subject, "status": "completed",
            "credits": 3, "credit_system": "ECTS", "grade": grade, "grade_scale": scale}


def test_same_scale_format_is_not_a_conversion():
    rule = leaf("subject_gpa", "minimum", 3.0, subject_code="computer_science",
                credit_system="ECTS", scale="4", calculation_method="credit_weighted_mean")
    profile = {"coursework_complete": True, "coursework": [course("A", 3.5, "4.0")]}
    assert resolve_subject_gpa(profile, rule) == 3.5
    assert resolve_subject_gpa({**profile, "coursework": [course("A", 8.5, "10")]}, rule) is None


def test_course_specific_grade_not_programme_average():
    rule = leaf("course_grade", "minimum", 3.0, course_id="CS101", scale="4")
    validate_rule(rule)
    p = {"coursework": [course("CS101", 3.5), course("CS102", 2.0)]}
    assert resolve_course_grade(p, rule) == 3.5
    assert resolve_course_grade({"coursework": [course("CS102", 4.0)]}, rule) is None
    assert resolve_course_grade({"coursework": [course("CS101", 5.0)]}, rule) is None
    assert resolve_course_grade({"coursework": [course("CS101", 3), course("CS101", 3)]}, rule) is None


def test_course_requirement_requires_explicit_id_and_scale():
    rule = leaf("course_grade", "minimum", 3, course_id="CS101", scale="4")
    for missing in ("course_id", "scale"):
        bad = {k: v for k, v in rule.items() if k != missing}
        with pytest.raises(ValueError):
            validate_rule(bad)


def test_normalizer_keeps_exact_course_id_for_verified_proposals():
    rule = {**leaf("course_grade", "minimum", 3.0, course_id="CS101", scale="4"),
            "id": "fixture", "kind": "mandatory", "family": "academic_grade",
            "evidence_locator": "Synthetic fixture"}
    review = {"application_cycle": "fixture", "reviewer_signoff": "fixture",
              "requirements": [rule], "unresolved_mandatory_requirements": ["not completed"],
              "mandatory_requirements_exhaustive": False,
              "exceptions_reviewed": False, "programme_routes_reviewed": False,
              "cycle_evidence_reviewed": False}
    result = normalize_review({"id": "synthetic_award", "source_ids": [SRC]}, review, [{"id": SRC}])
    assert result["proposed_eligibility_rules"][0]["course_id"] == "CS101"
    assert result["eligibility_automation_activated"] is False


def test_catalog_includes_released_and_unreleased_without_prompts_for_unreleased():
    import shutil, pytest
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog needed when a catalog scholarship is released")
    originals = get_verified_scholarships()
    result = plan_all_scholarship_followups({"gpa": 3.7})
    assert result["catalog_count"] == len(originals) == 54
    assert [x["target_id"] for x in result["scholarships"]] == [x["id"] for x in originals]
    released = {award["id"] for award in originals
                if award.get("verification", {}).get("eligibility_automation_ready") is True}
    assert {"monash_international_merit_undergraduate", "griffith_vice_chancellor_international", "unsw_international_student_award", "griffith_international_academic_merit", 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'} <= released
    for row in result["scholarships"]:
        if row["target_id"] in released:
            # The released scholarship may ask follow-up questions, but only
            # after its evidence gate and authoritative Prolog evaluation.
            assert row["stage"] != "evidence_incomplete"
        else:
            assert row["stage"] == "evidence_incomplete"
            assert row["questions"] == []


def test_missing_evidence_cannot_trigger_questions():
    t = target(leaf("course_grade", "minimum", 3, course_id="CS101", scale="4"))
    t["verification"]["requirements_complete"] = False
    r = plan_target_followups(t, {}, [{"id": SRC}])
    assert r["stage"] == "evidence_incomplete" and r["questions"] == []


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_progressive_questions_only_after_basic_screening(monkeypatch):
    monkeypatch.setattr("backend.app.profile_evaluator.trusted_source_ids", lambda: {SRC})
    basic = leaf("nationality", "equals", "VN")
    major = leaf("subject_gpa", "minimum", 3.0, subject_code="computer_science",
                 credit_system="ECTS", scale="4", calculation_method="credit_weighted_mean")
    t = target({"operator": "all", "rules": [basic, major]})
    sources = [{"id": SRC, "url": "https://example.edu/fixtures", "verification_status": "verified"}]
    # All source metadata and full-cycle evidence are synthetic fixtures.
    # No prompts for real, unverified catalog entries.
    assert plan_target_followups(t, {"nationality": "US"}, sources)["questions"] == []
    assert plan_target_followups(t, {}, sources)["questions"] == []
    result = plan_target_followups(t, {"nationality": "VN"}, sources)
    assert result["stage"] == "specialized_inputs_required"
    assert [q["field"] for q in result["questions"]] == ["subject_gpa"]
    profile = {"nationality": "VN", "coursework_complete": True,
               "coursework": [course("CS101", 3.5)]}
    assert plan_target_followups(t, profile, sources)["questions"] == []


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_conditional_nonapplicable_does_not_ask_coursework(monkeypatch):
    monkeypatch.setattr("backend.app.profile_evaluator.trusted_source_ids", lambda: {SRC})
    scope = leaf("degree_level", "equals", "phd")
    major = leaf("course_grade", "minimum", 3, course_id="CS101", scale="4")
    t = target({"operator": "conditional", "condition": scope, "rule": major})
    sources = [{"id": SRC, "url": "https://example.edu/fixtures", "verification_status": "verified"}]
    assert plan_target_followups(t, {"degree_level": "master"}, sources)["questions"] == []
    assert plan_target_followups(t, {}, sources)["questions"] == []
    r = plan_target_followups(t, {"degree_level": "phd"}, sources)
    assert [q["field"] for q in r["questions"]] == ["course_grade"]


def test_unknown_not_requirement_requests_missing_specialized_fact(monkeypatch):
    """A NOT group must not swallow Prolog's unknown child explanation."""
    from backend.app import scholarship_followup_service as service
    from backend.app import profile_evaluator as profile_module
    monkeypatch.setattr(profile_module, "trusted_source_ids", lambda: {SRC})
    condition = leaf("is_transfer_applicant", "equals", True)
    t = target({"operator": "not", "rule": condition})
    explanation = {"operator": "not", "status": "unknown", "children": [
        {"field": "is_transfer_applicant", "status": "unknown"}]}
    monkeypatch.setattr(service, "evaluate_documented_target", lambda *args, **kwargs: {
        "evaluation_performed": True, "reasoning_engine": "swi_prolog",
        "status": "unknown", "conditions": [explanation]})
    sources = [{"id": SRC, "url": "https://example.edu/policy", "verification_status": "verified"}]
    result = service.plan_target_followups(t, {}, sources)
    assert result["stage"] == "specialized_inputs_required"
    assert [q["field"] for q in result["questions"]] == ["is_transfer_applicant"]
    # A known, valid Boolean is not treated as a missing input.
    assert service.plan_target_followups(t, {"is_transfer_applicant": False}, sources)["questions"] == []
    # Strings are not valid substitutes for Booleans.
    assert [q["field"] for q in service.plan_target_followups(
        t, {"is_transfer_applicant": "false"}, sources)["questions"]] == ["is_transfer_applicant"]


def test_unknown_conditional_scope_never_prompts_its_obligation(monkeypatch):
    """Missing applicability blocks asking an unrelated course-grade fact."""
    from backend.app import scholarship_followup_service as service
    from backend.app import profile_evaluator as profile_module
    monkeypatch.setattr(profile_module, "trusted_source_ids", lambda: {SRC})
    scope = leaf("degree_level", "equals", "phd")
    course = leaf("course_grade", "minimum", 3, course_id="CS101", scale="4")
    t = target({"operator": "conditional", "condition": scope, "rule": course})
    explanation = {"operator": "conditional", "status": "unknown", "applicability": "unknown",
        "children": [{"field": "degree_level", "status": "unknown"},
                     {"field": "course_grade", "status": "unknown"}]}
    monkeypatch.setattr(service, "evaluate_documented_target", lambda *args, **kwargs: {
        "evaluation_performed": True, "reasoning_engine": "swi_prolog",
        "status": "unknown", "conditions": [explanation]})
    sources = [{"id": SRC, "url": "https://example.edu/policy", "verification_status": "verified"}]
    result = service.plan_target_followups(t, {}, sources)
    assert result["stage"] == "basic_profile_incomplete"
    assert result["questions"] == []


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_negative_transfer_requirement_real_prolog_followup(monkeypatch):
    from backend.app import profile_evaluator as profile_module
    monkeypatch.setattr(profile_module, "trusted_source_ids", lambda: {SRC})
    t = target({"operator": "not", "rule": leaf("is_transfer_applicant", "equals", True)})
    sources = [{"id": SRC, "url": "https://example.edu/policy", "verification_status": "verified"}]
    missing = plan_target_followups(t, {}, sources)
    assert missing["stage"] == "specialized_inputs_required"
    assert [q["field"] for q in missing["questions"]] == ["is_transfer_applicant"]
    assert plan_target_followups(t, {"is_transfer_applicant": True}, sources)["stage"] == "basic_or_other_hard_requirement_failed"
    assert plan_target_followups(t, {"is_transfer_applicant": False}, sources)["stage"] == "no_missing_verified_requirements"


def test_public_api_prompts_only_for_released_scholarships():
    import shutil, pytest
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog needed when a catalog scholarship is released")
    from fastapi.testclient import TestClient
    from backend.app.main import app
    client = TestClient(app)
    response = client.post("/api/verified/followup-questions", json={"profile": {"gpa": 3.5}})
    assert response.status_code == 200
    body = response.json()
    assert body["catalog_count"] == 54
    unreleased = [award for award in get_verified_scholarships()
                  if not award.get("verification", {}).get("eligibility_automation_ready")]
    assert len(unreleased) == 54 - len({award["id"] for award in get_verified_scholarships() if award.get("verification", {}).get("eligibility_automation_ready") is True})
    rows = {row["target_id"]: row for row in body["scholarships"]}
    assert set(rows) == {award["id"] for award in get_verified_scholarships()}
    for award in unreleased:
        assert rows[award["id"]]["questions"] == []
        assert rows[award["id"]]["stage"] == "evidence_incomplete"
    for sid in ("monash_international_merit_undergraduate", "griffith_vice_chancellor_international", "unsw_international_student_award"):
        assert rows[sid]["stage"] != "evidence_incomplete"

    single = client.post("/api/verified/followup-questions", json={
        "profile": {}, "scholarship_id": unreleased[0]["id"]})
    assert single.status_code == 200
    assert single.json()["stage"] == "evidence_incomplete"
    monash = client.post("/api/verified/followup-questions", json={
        "profile": {}, "scholarship_id": "monash_international_merit_undergraduate"})
    assert monash.status_code == 200
    assert monash.json()["stage"] != "evidence_incomplete"
    griffith = client.post("/api/verified/followup-questions", json={
        "profile": {}, "scholarship_id": "griffith_vice_chancellor_international"})
    assert griffith.status_code == 200
    assert griffith.json()["stage"] != "evidence_incomplete"


def test_public_api_rejects_bad_target_selection():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    client = TestClient(app)
    assert client.post("/api/verified/followup-questions", json={"profile": [], "scholarship_id": "x"}).status_code == 422
    assert client.post("/api/verified/followup-questions", json={"profile": {}, "scholarship_id": "not-a-real-award"}).status_code == 422
    assert client.post("/api/verified/followup-questions", json={"profile": {}, "scholarship_id": "x", "program_id": "y"}).status_code == 422


def test_catalog_evaluation_normalizes_real_prolog_status_without_new_reasoning(monkeypatch):
    from backend.app import all_scholarships_service as service
    all_scholarships = get_verified_scholarships()
    released = [x for x in all_scholarships if x.get("verification", {}).get("eligibility_automation_ready") is True]
    statuses = {released[0]["id"]: "satisfied", released[1]["id"]: "violated"}
    def fake_evaluation(award, profile, target_type, *, sources):
        status = statuses.get(award["id"], "unknown")
        return {"target_id": award["id"], "status": status,
                "reasoning_engine": "swi_prolog" if status != "unknown" else "not_evaluated",
                "evaluation_performed": status != "unknown",
                "evidence_audit": {"evidence_status": "ready" if status != "unknown" else "incomplete"},
                "conditions": [{"status": status}] if status != "unknown" else []}
    monkeypatch.setattr(service, "evaluate_documented_target", fake_evaluation)
    result = service.evaluate_all_scholarships({})
    assert result["catalog_count"] == 54
    assert result["status_counts"]["eligible"] == 1
    assert result["status_counts"]["ineligible"] == 1
    assert result["status_counts"]["unknown"] == 52
    assert next(r for r in result["results"] if r["target_id"] == released[0]["id"])["prolog_status"] == "satisfied"
    assert result["evaluated_count"] == 2


def test_no_eligibility_result_without_prolog(monkeypatch):
    from backend.app import all_scholarships_service as service
    monkeypatch.setattr(service, "evaluate_documented_target", lambda award, profile, kind, *, sources: {
        "target_id": award["id"], "status": "satisfied",
        "reasoning_engine": "not_evaluated", "evaluation_performed": False})
    with pytest.raises(RuntimeError):
        service.evaluate_all_scholarships({})


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("grade, expected", [(3.5, "satisfied"), (2.5, "violated"), (None, "unknown")])
def test_course_grade_is_decided_only_by_real_prolog(grade, expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    from backend.app.profile_evaluator import get_actual_value
    rule = leaf("course_grade", "minimum", 3.0, course_id="CS101", scale="4")
    profile = {"coursework": [course("CS101", grade)]} if grade is not None else {"coursework": []}
    actual = evaluate_verified_tree([rule], profile, get_actual_value, {SRC})
    assert actual["reasoning_engine"] == "swi_prolog"
    assert actual["status"] == expected
