"""Official Bristol Think Big 2027/28 course-duration eligibility, SWI-Prolog only."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = "bristol_think_big_scholarship"
SOURCE = "src_bristol_think_big_scholarship"
FIELD = "bristol_2027_programme_duration_years"


def setup():
    awards = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    review = json.loads((ROOT / "reports/requirement_reviews.json").read_text())[SID]
    award = next(x for x in awards if x["id"] == SID)
    rules = [r for r in review["requirements"] if r.get("operator") == "conditional"
             and r.get("rule", {}).get("field") == FIELD]
    return award, sources, review, rules


def test_award_duration_not_mistaken_for_course_eligibility():
    award, sources, review, rules = setup()
    assert rules == [], "Award coverage years must not be mandatory course length"
    norm = normalize_review(award, review, sources)
    assert norm["status"] == "ready_for_human_release_review"
    assert review["automated_eligibility_allowed"] is True
    assert award["verification"]["eligibility_automation_ready"] is True
    assert all("bristol_2027_programme_duration_years" not in json.dumps(r)
               for r in norm["proposed_eligibility_rules"])
    invalid_legacy_rule = {"id": "deprecated_bristol_duration", "kind": "mandatory",
                           "family": "degree_and_study_mode", "field": FIELD,
                           "operator": "equals", "expected": 1,
                           "source_ids": [SOURCE], "verified": True}
    with pytest.raises(ValueError):
        validate_rule(invalid_legacy_rule)
    assert get_actual_value({"institutional_claims": {"bristol": {FIELD: 1}}}, invalid_legacy_rule) is None


@pytest.mark.skipif(shutil.which("swipl") is None, reason="requires SWI-Prolog")
@pytest.mark.parametrize("level,years", [
    ("master_coursework", 1), ("master_coursework", 2),
    ("research_master", 3), ("bachelor", 4), ("bachelor", 5),
])
def test_swi_prolog_no_award_duration_restriction(level, years):
    award, sources, review, rules = setup()
    norm = normalize_review(award, review, sources)
    compiled = norm["proposed_eligibility_rules"]
    base = {"degree_level": level, "institutional_claims": {"bristol": {}}}
    with_duration = {"degree_level": level,
                     "institutional_claims": {"bristol": {FIELD: years}}}
    one = evaluate_verified_tree(compiled, base, get_actual_value, {SOURCE, "src_bristol_think_big_2027_terms"})
    two = evaluate_verified_tree(compiled, with_duration, get_actual_value, {SOURCE, "src_bristol_think_big_2027_terms"})
    assert one["reasoning_engine"] == two["reasoning_engine"] == "swi_prolog"
    assert one["status"] == two["status"]


def test_no_inapplicable_duration_followup_field():
    app = (ROOT / "frontend/src/App.tsx").read_text()
    assert "Bristol programme duration (years; optional)" not in app
    assert "bristol_programme_duration_years" not in app
    assert '{bristolFollowUpOpen && (' in app
    assert 'clearEvaluation();' in app.split('  function updateProfile(', 1)[1].split('  function updateDegree(', 1)[0]


def test_bristol_2027_funding_options_are_alternatives_not_stackable():
    award, sources, review, rules = setup()
    f = award["funding_details"]
    assert f["review_status"] == "verified_components_not_exhaustive"
    assert f["living_support"]["coverage"] == "not_included_in_this_award"
    assert f["coverage_class"] == "partial_tuition"
    assert [(r["route"], r["fixed_tuition_contribution"]["amount"]) for r in f["award_options"]] == [
        ("undergraduate", 6500), ("undergraduate", 13000),
        ("postgraduate", 3000), ("postgraduate", 6500), ("postgraduate", 13000), ("postgraduate", 26000),
    ]
    assert f["award_duration"]["undergraduate_years_max"] == 4
    assert f["award_duration"]["postgraduate_years_max"] == 1
    assert f["source_ids"] == ["src_bristol_think_big_funding_2027", "src_bristol_think_big_2027_terms"]
    assert {"src_bristol_think_big_funding_2027"} <= set(award["source_ids"])
    ui = (ROOT / "frontend/src/components/scholarships/ScholarshipDashboard.tsx").read_text()
    assert 'data-testid="funding-alternative-options"' in ui
    assert 'Do not sum these options.' in ui
