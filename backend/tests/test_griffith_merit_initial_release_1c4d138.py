"""Regression for audited Griffith Merit initial eligibility, not scholarship award."""
import json
from pathlib import Path
import shutil
import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_evaluation_service import evaluate_documented_target

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_international_academic_merit'
SRC = 'src_griffith_international_academic_merit'


def _data():
    awards = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    return next(a for a in awards if a['id'] == SID), sources, reviews[SID]


def profile(**updates):
    baseline = {'nationality': 'Vietnam', 'degree_level': 'bachelor',
                'gpa': 4.8, 'gpa_scale': '7.0',
                'is_full_time_study': True, 'is_international_fee_paying': True,
                'meets_programme_entry_requirements': True,
                'griffith_commencement_intake': '2027-T1',
                'institutional_claims': {'griffith': {'griffith_international_academic_merit': False}}}
    return {**baseline, **updates}


def test_initial_scope_exhaustive_review_and_award_not_promised():
    award, sources, review = _data()
    assert award['verification']['eligibility_automation_ready'] is True
    assert award['verification']['award_selection_guaranteed'] is False
    assert award['funding_details']['tuition']['percent'] == 20
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['exceptions_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    normalized = normalize_review(award, review, sources)
    assert normalized['status'] == 'ready_for_human_release_review'
    assert normalized['evidence_gate_status'] == 'ready'
    assert len(normalized['proposed_eligibility_rules']) == len(award['eligibility_rules']) == 8
    assert normalized['eligibility_blocking_finding_count'] == 0
    assert {r['source_ids'][0] for r in normalized['proposed_eligibility_rules'] if r.get('source_ids')} == {SRC}


def test_no_cross_scale_conversion_or_unknown_course_approval():
    award, _, _ = _data()
    gpa = next(r for r in award['eligibility_rules'] if r.get('field') == 'gpa')
    assert gpa['scale'] == '7.0' and gpa['expected'] == 4.5
    # The trusted Prolog bridge checks GPA scale comparability before dispatch;
    # get_actual_value only extracts the numeric applicant fact.
    assert get_actual_value(profile(gpa=3.9, gpa_scale='4.0'), gpa) == 3.9
    exclusion = next(r['rule'] for r in award['eligibility_rules'] if r.get('operator') == 'not' and r.get('rule',{}).get('field') == 'is_griffith_excluded_programme')
    assert get_actual_value({'institutional_claims': {'griffith': {'griffith_vc_programme_code': '9999'}}}, exclusion) is None
    assert get_actual_value({'institutional_claims': {'griffith': {'griffith_vc_programme_code': '5099'}}}, exclusion) is True


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('overrides, expected', [
    ({}, 'satisfied'),
    ({'nationality': 'Australia'}, 'violated'),
    ({'gpa_scale': '4.0'}, 'unknown'),
    ({'meets_programme_entry_requirements': None}, 'unknown'),
    ({'griffith_commencement_intake': '2028-T1'}, 'unknown'),
    ({'institutional_claims': {'griffith': {'griffith_vc_programme_code': '5099'}}}, 'violated'),
    ({'institutional_claims': {'griffith': {'griffith_vc_programme_code': '9999'}}}, 'unknown'),
])
def test_prolog_only_initial_eligibility(overrides, expected):
    award, sources, _ = _data()
    out = evaluate_documented_target(award, profile(**overrides), 'scholarship', sources=sources)
    assert out['status'] == expected
    if overrides.get('griffith_commencement_intake') == '2028-T1':
        # Outside reviewed policy: evidence gate must not ask Prolog to
        # reject a student on the basis of an unverified application cycle.
        assert out['reasoning_engine'] == 'not_evaluated'
        assert out['evaluation_performed'] is False
        assert out['evidence_audit']['evidence_status'] == 'out_of_reviewed_application_cycle_scope'
    else:
        assert out['reasoning_engine'] == 'swi_prolog'
        assert out['evaluation_performed'] is True
        assert out['evidence_audit']['evidence_status'] == 'ready'
