"""Source-scoped NUS Science & Technology programme checks.

These are staged eligibility facts, not an endorsement of a programme or
an overall scholarship eligibility decision. No generic CS/AI field can
stand in for an exact NUS university programme classification.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_all, normalize_review
from backend.app.scholarship_followup_service import SPECIALIZED_FIELDS
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
SNT = 'nus_science_technology_undergraduate'
SOURCE = 'src_nus_science_technology_undergraduate'
SCHOOL = 'nus_undergraduate_school'
EXCLUDED = 'is_nus_scitech_excluded_programme'


def catalog():
    def read(p):
        return json.loads((ROOT / p).read_text(encoding='utf-8'))
    return (read('data/verified/scholarships.json'),
            read('data/verified/sources.json'),
            read('reports/requirement_reviews.json'))


def test_54_scholarships_exact_rule_scope_and_no_release():
    scholarships, sources, reviews = catalog()
    assert len(scholarships) == len(reviews) == 54
    for s in scholarships:
        sid = s['id']
        claims = reviews[sid]['requirements']
        schools = [r for r in claims if r.get('field') == SCHOOL]
        exceptions = [r for r in claims if r.get('operator') == 'not' and
                      isinstance(r.get('rule'),dict) and
                      r['rule'].get('field') == EXCLUDED]
        assert len(schools) == len(exceptions) == int(sid == SNT), sid
        if sid == SNT:
            school, exclusion = schools[0], exceptions[0]['rule']
            assert school['expected'] == ['Computing','Engineering','Science']
            assert school['source_ids'] == exclusion['source_ids'] == [SOURCE]
            assert school['evidence_reviewed'] and exclusion['evidence_reviewed']
            validate_rule({**school, 'verified':True})
            validate_rule({**exclusion, 'verified':True})
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    result = normalize_all(scholarships,sources,reviews)
    assert all(not s['eligibility_automation_activated'] for s in result['scholarships'])
    assert inventory()['human_release_candidates'] == 10


def test_inexact_or_missing_school_and_course_information_fail_closed():
    school = {'field': SCHOOL, 'operator': 'one_of',
              'expected':['Computing','Engineering','Science'],
              'source_ids':[SOURCE], 'verified':True}
    exclude = {'field':EXCLUDED, 'operator':'equals', 'expected':True,
               'source_ids':[SOURCE], 'verified':True}
    assert SCHOOL in SPECIALIZED_FIELDS and EXCLUDED in SPECIALIZED_FIELDS
    for profile in ({}, {'field':'Computer Science'}, {'field':'Artificial Intelligence'},
                    {SCHOOL:'computing'}, {SCHOOL:'Computer Science'},
                    {SCHOOL:'Pharmacy'}, {SCHOOL:False}, {SCHOOL:'Science and Technology'}):
        assert get_actual_value(profile,school) is None
    for value in ('Computing','Engineering','Science','Other NUS programme'):
        assert get_actual_value({SCHOOL:value},school) == value
    for profile in ({}, {EXCLUDED:'false'}, {EXCLUDED:0}, {EXCLUDED:'true'}):
        assert get_actual_value(profile,exclude) is None
    assert get_actual_value({EXCLUDED:True},exclude) is True
    assert get_actual_value({EXCLUDED:False},exclude) is False
    with pytest.raises(ValueError):
        validate_rule({**school,'expected':['Computing','Engineering']})
    with pytest.raises(ValueError):
        validate_rule({**school,'source_ids':['src_nus_asean_undergraduate']})
    with pytest.raises(ValueError):
        validate_rule({**exclude,'expected':False})
    with pytest.raises(ValueError):
        validate_rule({**exclude,'source_ids':['src_nus_asean_undergraduate']})


def test_policy_evidence_and_incomplete_cycle():
    awards,sources,reviews = catalog()
    award=next(x for x in awards if x['id']==SNT)
    result=normalize_review(award,reviews[SNT],sources)
    assert result['status']=='incomplete_review'
    assert result['eligibility_automation_activated'] is False
    assert reviews[SNT]['mandatory_requirements_exhaustive'] is False
    assert any('Asian' in str(f) for f in reviews[SNT]['research_findings'])


@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('school,excluded,status', [
    ('Computing',False,'satisfied'),
    ('Engineering',True,'violated'),
    ('Other NUS programme',False,'violated'),
    ('Science',None,'unknown'),
    (None,False,'unknown'),
    ('computing',False,'unknown'),
    ('Computing','false','unknown'),
])
def test_actual_prolog_school_and_exclusion_staged_tree(school,excluded,status):
    awards,sources,reviews=catalog()
    profile={'nationality':'Vietnam','degree_level':'bachelor', 'is_nus_scitech_asian_citizen':True,
             'is_transfer_applicant':False,'is_full_time_study':True,
             'is_applying_to_nus_undergraduate_admission':True}
    if school is not None:
        profile[SCHOOL]=school
    if excluded is not None:
        profile[EXCLUDED]=excluded
    out=preview_staged_requirements(awards,sources,reviews,SNT,profile)
    assert out['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert out['staged_requirements_result']['status']==status
    assert out['overall_scholarship_eligibility']=='unknown'
    assert not out['eligibility_automation_activated']
    if status=='unknown':
        assert out['unresolved_staged_inputs_status']=='from_prolog_explanation'
