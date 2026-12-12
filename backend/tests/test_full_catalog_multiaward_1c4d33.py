"""1C.4d.33: all-catalog criterion audit plus multi-provider staged rules.

These are NOT complete 54-scholarship requirement attestations and do NOT
promote staged requirements into live eligibility. Rules remain Prolog-only.
"""
from __future__ import annotations
import copy
import json
import shutil
from pathlib import Path
import pytest
from backend.app.requirement_normalizer import normalize_review
from backend.app.scholarship_criteria_service import FAMILIES, build_criteria_matrix, CriterionCoverageError
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT=Path(__file__).resolve().parents[2]
NEW={
    'nus_asean_undergraduate':6,
    'nus_science_technology_undergraduate':8,
    'nus_asean_masters_coursework':2,
}
AUDITED={*NEW, 'anu_chancellors_international_scholarship', 'unsw_international_student_award', 'monash_graduate_scholarship'}

def load():
    def read(name):return json.loads((ROOT / name).read_text(encoding='utf-8'))
    return read('data/verified/scholarships.json'),read('data/verified/sources.json'),read('reports/requirement_reviews.json'),tuple(read(f'data/review/official_requirement_evidence_1c4d{i}.json') for i in (26,27))

def index():
    a,s,r,b=load()
    return {x['scholarship_id']:x for x in build_criteria_matrix(a,s,r,b)['scholarships']}

def test_all_54_scholarships_all_known_families_are_scanned_without_release():
    a,s,r,b=load()
    m=build_criteria_matrix(a,s,r,b)
    assert len(a)==len(r)==m['catalog_count']==54
    assert [x['scholarship_id'] for x in m['scholarships']]==[x['id'] for x in a]
    assert all(set(x['criteria'])==set(FAMILIES) and x['criterion_review_complete'] is False for x in m['scholarships'])
    assert all(not x['verification'].get('eligibility_automation_ready') and not x.get('eligibility_rules') for x in a if x['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert all(not x['automated_eligibility_allowed'] for sid,x in r.items() if sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert all(cell['status'] in {'structured_claim_unreleased','observed_needs_rule_review','unknown_not_verified'} for row in m['scholarships'] for cell in row['criteria'].values())


def test_multiple_distinct_scholarships_are_source_staged_not_one_school():
    a,s,r,_=load(); awards={x['id']:x for x in a}
    for sid,n in NEW.items():
        result=normalize_review(awards[sid],r[sid],s)
        assert len(result['source_trace'])==n
        assert result['status']=='incomplete_review'
        assert result['eligibility_automation_activated'] is False
        assert result['proposed_eligibility_rules']
        assert all(x['source_ids']==['src_'+sid] for x in result['source_trace'])
    for sid in AUDITED:
        assert r[sid]['research_findings']


def test_asean_undergraduate_and_asean_masters_citizenship_have_distinct_staged_rules():
    _,_,r,_=load()
    for sid in ('nus_asean_undergraduate','nus_asean_masters_coursework'):
        citizenship=next(x for x in r[sid]['requirements'] if x['field']=='nationality')
        assert citizenship['operator']=='one_of'
        assert 'Vietnam' in citizenship['expected'] and 'Singapore' not in citizenship['expected']
        assert citizenship['evidence_reviewed'] and citizenship['evidence_excerpt']
    # These distinct schemes must NOT be conflated: Masters has prerequisite DiscoverNUS
    masters=r['nus_asean_masters_coursework']['research_findings']
    assert any(x['key']=='nam_20261208_discovernus' and x['kind']=='mandatory' for x in masters)
    assert any(x['key']=='nam_20261208_semester2_exclusion' for x in masters)


def test_gpa_350_in_nus_scholarships_is_renewal_only():
    rows=index()
    for sid in ('nus_asean_undergraduate','nus_science_technology_undergraduate'):
        grade=rows[sid]['criteria']['academic_grade']
        assert not grade['structured_claim_ids']
        assert any(x['key'].endswith('renewal_gpa') and x['classification']=='informational_not_an_exemption' for x in grade['observations'])
    assert any(x['classification']=='competitive' for x in rows['anu_chancellors_international_scholarship']['criteria']['academic_grade']['observations'])
    assert any(x['classification']=='competitive' for x in rows['unsw_international_student_award']['criteria']['academic_grade']['observations'])


def test_independent_scholarship_scopes_remain_distinct():
    rows=index()
    m=rows['monash_graduate_scholarship']
    assert any(x['key']=='monash_mgs_20261208_research_scope' for x in m['criteria']['degree_and_study_mode']['observations'])
    assert any(x['key']=='monash_mgs_20261208_stipend' for x in m['criteria']['funding_components']['observations'])
    anu=rows['anu_chancellors_international_scholarship']
    assert any(x['key']=='anu_chancellor_20261208_sponsorship' for x in anu['criteria']['prior_funding_or_enrolment']['observations'])
    unsw=rows['unsw_international_student_award']
    assert any(x['key']=='unsw_isa_2026_27_previous_student' for x in unsw['criteria']['prior_funding_or_enrolment']['observations'])
    assert any(x['key']=='unsw_isa_2026_27_personal_statement' for x in unsw['criteria']['documents']['observations'])


def test_no_implied_gpa_conversion_or_work_requirement():
    _,_,r,_=load(); rows=index()
    for sid in AUDITED:
        assert not any(x.get('field') in ('gpa','subject_gpa','course_grade','professional_experience_years') for x in r[sid]['requirements'])
        assert rows[sid]['criteria']['experience']['status']!='structured_claim_unreleased'


def test_orphan_duplicate_staged_claim_fails_closed():
    a,s,r,b=load()
    sid='nus_asean_undergraduate'
    r[sid]['requirements'].append(copy.deepcopy(r[sid]['requirements'][0]))
    with pytest.raises(CriterionCoverageError,match='Duplicate'):
        build_criteria_matrix(a,s,r,b)


def test_unowned_staged_evidence_fails_closed():
    a,s,r,b=load()
    r['nus_asean_masters_coursework']['requirements'][0]['source_ids']=['src_other_school']
    with pytest.raises(CriterionCoverageError,match='unowned'):
        build_criteria_matrix(a,s,r,b)

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog is required')
@pytest.mark.parametrize('profile,expected',[
    ({'nationality':'Vietnam','degree_level':'bachelor','is_transfer_applicant':False,'is_full_time_study':True,'is_nus_melbourne_dvm_concurrent_route':False, 'is_applying_to_nus_undergraduate_admission':True},'satisfied'),
    ({'nationality':'Singapore','degree_level':'bachelor','is_transfer_applicant':False,'is_full_time_study':True,'is_nus_melbourne_dvm_concurrent_route':False, 'is_applying_to_nus_undergraduate_admission':True},'violated'),
    ({'nationality':'Vietnam','degree_level':'master','is_transfer_applicant':False,'is_full_time_study':True,'is_nus_melbourne_dvm_concurrent_route':False, 'is_applying_to_nus_undergraduate_admission':True},'violated'),
    ({'degree_level':'bachelor','is_transfer_applicant':False,'is_full_time_study':True,'is_nus_melbourne_dvm_concurrent_route':False, 'is_applying_to_nus_undergraduate_admission':True},'unknown'),
])
def test_nus_asean_undergrad_staged_atoms_use_real_prolog_not_auto_release(profile,expected):
    a,s,r,_=load()
    out=preview_staged_requirements(a,s,r,'nus_asean_undergraduate',profile)
    assert out['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert out['staged_requirements_result']['status']==expected
    assert out['overall_scholarship_eligibility']=='unknown'
