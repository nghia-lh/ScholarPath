"""Griffith VC 2026/27: multiple citizenship is not implied by primary nationality.

Only SWI-Prolog combines the distinct nationality and all-citizenships facts.
Review is staged; overall scholarship eligibility remains unknown.
"""
import json
import shutil
from pathlib import Path

import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.scholarship_followup_service import _supplied_input_for_rule
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_vice_chancellor_international'
FIELD = 'has_griffith_vc_au_nz_citizenship'
SOURCE = 'src_griffith_vice_chancellor_international'

def dataset():
    def load(name):
        return json.loads((ROOT/name).read_text())
    return load('data/verified/scholarships.json'), load('data/verified/sources.json'), load('reports/requirement_reviews.json')

def rule():
    return next(r for r in dataset()[2][SID]['requirements'] if r.get('field') == FIELD)

def profile(raw=None, nationality='Vietnam'):
    p = {'nationality': nationality, 'degree_level': 'bachelor',
         'gpa': 6.5, 'gpa_scale': '7.0', 'is_full_time_study': True,
         'is_international_fee_paying': True, 'meets_programme_entry_requirements': True,
         'is_griffith_excluded_programme': False,
         'has_programme_offer_by_deadline': True,
         'griffith_commencement_intake': '2027-T1',
         'is_new_commencing_student': True}
    if raw != 'OMIT':
        p['institutional_claims'] = {'griffith': {FIELD: raw}}
    return p

def test_contract_and_unreleased_54_awards():
    catalog, sources, reviews = dataset()
    assert len(catalog) == len(reviews) == 54
    r = rule()
    assert r['expected'] is False and r['operator'] == 'equals'
    assert r['source_ids'] == [SOURCE]
    assert r['evidence_reviewed'] and r['evidence_excerpt'] and r['evidence_locator']
    validate_rule({**r, 'verified': True})
    with pytest.raises(ValueError):
        validate_rule({**r, 'verified': True, 'source_ids': ['src_griffith_international_academic_merit']})
    with pytest.raises(ValueError):
        validate_rule({**r, 'verified': True, 'expected': True})
    assert reviews[SID]['automated_eligibility_allowed'] is True
    assert reviews[SID]['mandatory_requirements_exhaustive'] is True
    assert reviews[SID]['cycle_evidence_reviewed'] is True

@pytest.mark.parametrize('value,actual', [(True,True),(False,False),(None,None),('false',None),(0,None),('OMIT',None)])
def test_tri_state_and_invalid_values(value,actual):
    p=profile(value)
    assert get_actual_value(p,rule()) is actual
    assert _supplied_input_for_rule(p,rule()) is (value != 'OMIT' and value is not None)

def test_no_leak_to_other_awards_or_unscoped_facts():
    r=rule()
    assert get_actual_value({'nationality':'Vietnam',FIELD:False},r) is None
    assert get_actual_value({'institutional_claims':{'monash_merit':{FIELD:False}}},r) is None
    assert get_actual_value({'institutional_claims':{'griffith':{FIELD:False}}},{**r,'source_ids':['src_nus_asean_undergraduate']}) is None

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('value,nationality,expected',[
    (False,'Vietnam','satisfied'),(True,'Vietnam','violated'),
    (None,'Vietnam','unknown'),('OMIT','Vietnam','unknown'),
    (False,'Australia','violated'),(False,'New Zealand','violated'),
])
def test_prolog_multiple_citizenship_and_release_safety(value,nationality,expected):
    award,sources,reviews=dataset()
    from backend.app.verified_evaluation_service import evaluate_documented_target
    released = next(a for a in award if a['id'] == SID)
    result = evaluate_documented_target(released, profile(value,nationality), 'scholarship', sources=sources)
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected
    assert result['evaluation_performed'] is True
    assert result['availability_checked'] is False
