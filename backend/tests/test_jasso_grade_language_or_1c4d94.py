"""JASSO Honors 2026 general policy: source-scoped grade and language OR.

These tests do NOT assert that the award is fully verified; institutional
nomination, cycle-specific grading and funding remain separate gates.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
SID = "jasso_honors"
EN = "src_jasso_honors_conditions_2026"
JP = "src_jasso_honors_japanese_conditions_2026"


def setup():
    load = lambda path: json.loads((ROOT / path).read_text())
    awards = load("data/verified/scholarships.json")
    reviews = load("reports/requirement_reviews.json")
    sources = load("data/verified/sources.json")
    award = next(a for a in awards if a["id"] == SID)
    rules = normalize_review(award, reviews[SID], sources)["proposed_eligibility_rules"]
    grade = next(r for r in rules if r.get("operator") == "any" and any(
        x.get("field") == "jasso_official_prior_year_grade_coefficient" for x in r["rules"]))
    language = next(r for r in rules if r.get("operator") == "conditional" and
                    r.get("condition", {}).get("field") == "is_jasso_language_exempt_preparatory_route")
    return awards, reviews, sources, award, grade, language


def prof(**values):
    return {"institutional_claims": {"jasso": values}}


def test_jasso_policy_tree_explicit_sources_and_no_release():
    awards, reviews, sources, award, grade, language = setup()
    assert len(awards) == len(reviews) == 54
    assert JP in award["source_ids"] and EN in award["source_ids"]
    assert any(x["id"] == JP and "jasso.go.jp/ryugaku" in x["url"] for x in sources)
    assert [x["field"] for x in grade["rules"]] == [
        "jasso_official_prior_year_grade_coefficient", "is_jasso_grade_equivalence_officially_confirmed"]
    assert all(x["source_ids"] == [JP] for x in grade["rules"])
    assert grade["rules"][0]["expected"] == 2.30
    assert language["condition"]["expected"] is False
    assert len(language["rule"]["rules"]) == 4
    assert all(x["source_ids"] == [EN] for x in language["rule"]["rules"])
    for sid,review in reviews.items():
        assert review["automated_eligibility_allowed"] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    audit = inventory()
    assert audit["scholarships"] == 54
    assert audit["staged_atomic_leaf_count"] >= 143  # Later source-scoped awards add leaves; JASSO tree checked above.
    assert audit["criteria_compatibility_summary"]["staged_backend_contract_blocked"] == 0
    assert audit["human_release_candidates"] == 10


@pytest.mark.parametrize("field,value", [
    ("jasso_official_prior_year_grade_coefficient", 2.3),
    ("jasso_eju_japanese_language_score", 200),
    ("is_jasso_language_exempt_preparatory_route", False),
    ("has_jasso_english_cefr_b2_or_higher", True),
])
def test_source_scoping_blocks_unrelated_scholarships(field, value):
    _, _, _, _, grade, language = setup()
    leaves = grade["rules"] + [language["condition"]] + language["rule"]["rules"]
    rule = next(x for x in leaves if x["field"] == field)
    assert get_actual_value(prof(**{field: value}), rule) == value
    assert get_actual_value({field: value}, rule) is None
    assert get_actual_value({"institutional_claims": {"unsw": {field: value}}}, rule) is None
    bad = {**rule, "source_ids": [EN if rule["source_ids"] == [JP] else JP]}
    assert get_actual_value(prof(**{field: value}), bad) is None
    with pytest.raises(ValueError):
        validate_rule(bad)


@pytest.mark.parametrize("value", ["2.8", "yes", False, True, -1, 3.1, 1e300, [], {}, None])
def test_official_grade_does_not_parse_generic_gpa(value):
    _, _, _, _, grade, _ = setup()
    rule = grade["rules"][0]
    assert get_actual_value(prof(jasso_official_prior_year_grade_coefficient=value), rule) is None
    assert get_actual_value({"gpa": 4, "institutional_claims": {"jasso": {}}}, rule) is None


@pytest.mark.parametrize("value", ["200", 200.0, 201.5, True, -1, 401, [], {}, None])
def test_eju_is_exact_integer_not_free_text(value):
    _, _, _, _, _, language = setup()
    rule = language["rule"]["rules"][1]
    assert get_actual_value(prof(jasso_eju_japanese_language_score=value), rule) is None


@pytest.mark.parametrize("coefficient,equivalence,expected", [
    (2.29, False, False),
    (2.29, True, None),
    (2.29, None, None),
    (2.30, False, False),
    (None, False, False),
    (None, True, True),
])
def test_grade_equivalence_branch_preserves_explicit_negative_evidence(
    coefficient, equivalence, expected,
):
    # The normalizer may suppress a conflicting positive equivalence claim,
    # but must NOT erase an explicit negative and turn OR(violation, False)
    # into OR(violation, unknown).
    _, _, _, _, grade, _ = setup()
    rule = grade["rules"][1]
    profile = prof(
        jasso_official_prior_year_grade_coefficient=coefficient,
        is_jasso_grade_equivalence_officially_confirmed=equivalence,
    )
    assert get_actual_value(profile, rule) is expected


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("value,equivalent,expected", [
    (2.30, None, "satisfied"), (2.29, False, "violated"),
    (2.29, True, "unknown"), (None, None, "unknown"),
    (None, False, "unknown"),
])
def test_grade_alternatives_evaluated_by_prolog(value, equivalent, expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    _, _, _, award, grade, _ = setup()
    result = evaluate_verified_tree([grade], prof(
        jasso_official_prior_year_grade_coefficient=value,
        is_jasso_grade_equivalence_officially_confirmed=equivalent,
    ), get_actual_value, set(award["source_ids"]))
    assert result["status"] == expected
    assert result["reasoning_engine"] == "swi_prolog"


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("exempt,jlpt,eju,cefr,recognized,expected", [
    (False, True, None, None, None, "satisfied"),
    (False, False, 200, None, None, "satisfied"),
    (False, False, 199, False, False, "violated"),
    (False, False, None, True, None, "satisfied"),
    (False, None, None, None, True, "satisfied"),
    (True, False, 0, False, False, "satisfied"),
    (None, False, 0, False, False, "unknown"),
    (False, False, None, False, False, "unknown"),
])
def test_jasso_language_or_exception_prolog(exempt, jlpt, eju, cefr, recognized, expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    _, _, _, award, _, language = setup()
    result = evaluate_verified_tree([language], prof(
        is_jasso_language_exempt_preparatory_route=exempt,
        has_jasso_jlpt_n2_or_higher=jlpt,
        jasso_eju_japanese_language_score=eju,
        has_jasso_english_cefr_b2_or_higher=cefr,
        has_jasso_recognized_japanese_level=recognized,
    ), get_actual_value, set(award["source_ids"]))
    assert result["status"] == expected
    assert result["reasoning_engine"] == "swi_prolog"


def test_frontend_questions_and_no_auto_conversion():
    code = (ROOT / "frontend/src/App.tsx").read_text()
    for name in (
        "jasso_official_prior_year_grade_coefficient",
        "jasso_eju_japanese_language_score",
        "is_jasso_grade_equivalence_officially_confirmed",
        "is_jasso_language_exempt_preparatory_route",
        "has_jasso_jlpt_n2_or_higher",
        "has_jasso_recognized_japanese_level",
        "has_jasso_english_cefr_b2_or_higher",
    ):
        assert name in code
        assert f"profile.{name}" in code
    assert "not GPA out of 4" in code
    assert "do not infer CEFR" in code
    assert code.count('jasso_official_prior_year_grade_coefficient: "",') == 2
