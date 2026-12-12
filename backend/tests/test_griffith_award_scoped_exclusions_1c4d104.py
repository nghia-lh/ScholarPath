"""Protect award-specific Griffith exclusions. Prolog alone decides the NOT rule."""
import json
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "griffith_international_academic_merit": "src_griffith_international_academic_merit",
    "griffith_vice_chancellor_international": "src_griffith_vice_chancellor_international",
}


def exclusion_rule(source):
    return {
        "field": "is_griffith_excluded_programme", "operator": "equals",
        "expected": True, "source_ids": [source], "verified": True,
    }


@pytest.mark.parametrize("merit,vc", [(True, False), (False, True), (None, None), (True, None), (None, False)])
def test_award_specific_claims_are_not_reused(merit, vc):
    profile = {
        "is_griffith_excluded_programme": False,  # conflicts with old shared value
        "institutional_claims": {"griffith": {
            "griffith_international_academic_merit": merit,
            "griffith_vice_chancellor_international": vc,
        }},
    }
    assert get_actual_value(profile, exclusion_rule(SOURCES["griffith_international_academic_merit"])) is merit
    assert get_actual_value(profile, exclusion_rule(SOURCES["griffith_vice_chancellor_international"])) is vc


def test_scoped_claims_missing_never_fall_back_to_other_award_or_legacy_value():
    p = {"is_griffith_excluded_programme": False,
         "institutional_claims": {"griffith": {"griffith_international_academic_merit": False}}}
    assert get_actual_value(p, exclusion_rule(SOURCES["griffith_vice_chancellor_international"])) is None
    assert get_actual_value(p, exclusion_rule("src_nus_asean_undergraduate")) is None
    assert get_actual_value({"is_griffith_excluded_programme": False},
                            exclusion_rule(SOURCES["griffith_vice_chancellor_international"])) is False


def test_54_scholarship_catalog_scope_and_release_still_blocked():
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    awards = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    assert len(awards) == len(reviews) == 54
    assert all(reviews[x]["automated_eligibility_allowed"] is (x == 'griffith_vice_chancellor_international' or x == 'griffith_international_academic_merit') for x in SOURCES)


@pytest.mark.parametrize("sid,other", [
    ("griffith_international_academic_merit", "griffith_vice_chancellor_international"),
    ("griffith_vice_chancellor_international", "griffith_international_academic_merit"),
])
def test_staged_prolog_does_not_conflate_awards(sid, other):
    import shutil
    if not shutil.which("swipl"):
        pytest.skip("SWI-Prolog is required for an actual eligibility test")
    def load(path):
        return json.loads((ROOT / path).read_text())
    awards = load("data/verified/scholarships.json")
    sources = load("data/verified/sources.json")
    reviews = load("reports/requirement_reviews.json")
    p = {
        "nationality": "Vietnam", "degree_level": "bachelor", "gpa": 6.5,
        "gpa_scale": "7.0", "is_full_time_study": True,
        "is_international_fee_paying": True,
        "meets_programme_entry_requirements": True,
        "has_programme_offer_by_deadline": True,
        "griffith_commencement_intake": "2027-T1",
        "is_new_commencing_student": True,
        "institutional_claims": {"griffith": {sid: False, other: True,
                                             "has_griffith_vc_au_nz_citizenship": False}},
    }
    if sid in SOURCES:
        from backend.app.verified_evaluation_service import evaluate_documented_target
        award = next(a for a in awards if a['id'] == sid)
        result = evaluate_documented_target(award, p, 'scholarship', sources=sources)
        assert result['reasoning_engine'] == 'swi_prolog'
        assert result['status'] == 'satisfied'
        assert result['evaluation_performed'] is True
    else:
        result = preview_staged_requirements(awards, sources, reviews, sid, p)
        assert result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert result['staged_requirements_result']['status'] == 'satisfied'
        assert result['overall_scholarship_eligibility'] == 'unknown'
        assert result['eligibility_automation_activated'] is False


def test_citizenship_scope_does_not_suppress_legacy_programme_declaration():
    from backend.app.scholarship_followup_service import _supplied_input_for_rule
    profile = {
        "is_griffith_excluded_programme": False,
        "institutional_claims": {"griffith": {
            "has_griffith_vc_au_nz_citizenship": False,
        }},
    }
    for source in SOURCES.values():
        rule = exclusion_rule(source)
        assert get_actual_value(profile, rule) is False
        assert _supplied_input_for_rule(profile, rule) is True


def test_scoped_award_claim_blocks_legacy_fallback_for_other_award_even_with_citizenship():
    from backend.app.scholarship_followup_service import _supplied_input_for_rule
    profile = {
        "is_griffith_excluded_programme": False,
        "institutional_claims": {"griffith": {
            "has_griffith_vc_au_nz_citizenship": False,
            "griffith_international_academic_merit": True,
        }},
    }
    merit = exclusion_rule(SOURCES["griffith_international_academic_merit"])
    vc = exclusion_rule(SOURCES["griffith_vice_chancellor_international"])
    assert get_actual_value(profile, merit) is True
    assert get_actual_value(profile, vc) is None
    assert _supplied_input_for_rule(profile, merit) is True
    assert _supplied_input_for_rule(profile, vc) is False


def test_explicit_unknown_or_invalid_scoped_answer_never_falls_back():
    from backend.app.scholarship_followup_service import _supplied_input_for_rule
    for invalid in (None, "false", 0):
        profile = {"is_griffith_excluded_programme": False,
                   "institutional_claims": {"griffith": {
                       "griffith_vice_chancellor_international": invalid,
                       "has_griffith_vc_au_nz_citizenship": False,
                   }}}
        rule = exclusion_rule(SOURCES["griffith_vice_chancellor_international"])
        assert get_actual_value(profile, rule) is None
        assert _supplied_input_for_rule(profile, rule) is (invalid is not None)
