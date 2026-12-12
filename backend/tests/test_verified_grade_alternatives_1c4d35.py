"""Regression: GKS 2026 alternatives, NUS nationality, and all 54 remain gated.

The ONLY eligibility inference for staged claims is SWI-Prolog; Python checks
source provenance, shape and safe profile input ranges.
"""
import json
import shutil
from pathlib import Path
import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.scholarship_criteria_service import build_criteria_matrix, FAMILIES
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT=Path(__file__).resolve().parents[2]

def load():
    def data(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
    return (data('data/verified/scholarships.json'),
            data('data/verified/sources.json'),
            data('reports/requirement_reviews.json'))


def test_full_catalog_including_historical_has_no_implicit_release():
    a,s,r=load()
    m=build_criteria_matrix(a,s,r)
    assert len(a)==len(r)==m['catalog_count']==54
    assert len({x['id'] for x in a})==54
    assert set(r)=={x['id'] for x in a}
    assert all(set(row['criteria'])==set(FAMILIES) for row in m['scholarships'])
    assert all(not x.get('eligibility_rules') and x['verification']['eligibility_automation_ready'] is False for x in a if x['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert all(not row['eligibility_automation_activated'] for row in m['scholarships'])


def test_gks_2026_has_six_verified_disjunctive_branches_not_2027():
    a,s,r=load()
    g=next(x for x in a if x['id']=='gks_graduate')
    n=normalize_review(g,r['gks_graduate'],s)
    assert n['status']=='incomplete_review'
    assert n['evidence_gate_status']=='ready'
    rules=n['proposed_eligibility_rules']
    assert len(rules)==1 and rules[0]['operator']=='any'
    parts=rules[0]['rules']
    assert len(parts)==6
    assert {(p['scale'],p['expected']) for p in parts if p['field']=='gpa'}=={
        ('4.0',2.64),('4.3',2.80),('4.5',2.91),('5.0',3.23),('100',80)}
    assert [(p['operator'],p['expected']) for p in parts if p['field']=='class_rank_top_percent']==[('maximum',20)]
    assert all(p['source_ids']==['src_gks_g_2026_graduate_user_guide'] for p in parts)
    assert r['gks_undergraduate']['requirements']
    gks_u_grade=next(x for x in r['gks_undergraduate']['requirements'] if x.get('operator')=='any' and any(child.get('field')=='gpa' for child in x['rules']))
    assert len(gks_u_grade['rules'])==6
    assert all(p['source_ids']==['src_gks_u_2027_official'] for p in gks_u_grade['rules'])
    assert not g.get('eligibility_rules')


@pytest.mark.parametrize('rank,expected', [(15,15.0),(0,0.0),(20,20.0),(21,21.0),(100,100.0),(-1,None),(101,None),(float('nan'),None),(True,None),('bad',None)])
def test_rank_has_no_fabricated_conversion(rank,expected):
    rule={'field':'class_rank_top_percent'}
    assert get_actual_value({'class_rank_top_percent':rank},rule)==expected


@pytest.mark.parametrize('provided,canonical', [('SG','Singapore'),('sgp','Singapore'),('republic of singapore','Singapore'),('Viet Nam','Vietnam'),('VN','Vietnam'),('France','France')])
def test_unambiguous_nationality_aliases_do_not_escape_exclusion(provided,canonical):
    assert get_actual_value({'nationality':provided},{'field':'nationality'})==canonical


def test_no_new_eligibility_without_complete_rules():
    a,s,r=load()
    n=next(x for x in a if x['id']=='nus_asean_research_scholarship')
    review=normalize_review(n,r[n['id']],s)
    assert review['status']=='incomplete_review'
    assert review['evidence_gate_status']=='ready'
    assert any(x['id']=='nus_asean_research_not_singapore' for x in review['source_trace'])
    assert any('ASEAN' in x for x in r[n['id']]['unresolved_mandatory_requirements'])
    assert not n['verification']['eligibility_automation_ready']


def test_nus_critical_documents_not_promoted_and_optional_tests_stay_optional():
    _,_,r=load()
    for sid in ['nus_research_scholarship','nus_asean_research_scholarship']:
        findings=r[sid]['research_findings']
        assert any(x.get('key')=='nus_2026_compulsory_application_documents' and (x['kind']=='mandatory' or (x['kind']=='evidence' and x.get('policy_stage')=='application_readiness' and x.get('mandatory_at_own_stage') is True)) for x in findings)
        assert any(x.get('key')=='nus_2026_optional_research_tests' and x['kind']=='optional_competitive' for x in findings)
        assert not any(x.get('family')=='documents' for x in r[sid]['requirements'])


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog needed')
@pytest.mark.parametrize('profile,status',[
    ({'gpa':2.70,'gpa_scale':4.0},'satisfied'),
    ({'gpa':2.90,'gpa_scale':'4.3'},'satisfied'),
    ({'gpa':3.01,'gpa_scale':'4.5'},'satisfied'),
    ({'gpa':3.30,'gpa_scale':'5.0'},'satisfied'),
    ({'gpa':83,'gpa_scale':'100'},'satisfied'),
    ({'class_rank_top_percent':15},'satisfied'),
    ({'gpa':3.0,'gpa_scale':7},'unknown'),
    ({'gpa':2.0,'gpa_scale':4},'unknown'),
    ({'class_rank_top_percent':25},'unknown'),
    ({},'unknown'),
])
def test_gks_real_prolog_disjunction_never_implies_full_eligibility(profile,status):
    a,s,r=load()
    out=preview_staged_requirements(a,s,r,'gks_graduate',profile)
    assert out['status']=='partial_prolog_preview'
    assert out['staged_requirements_result']['status']==status
    assert out['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert out['overall_scholarship_eligibility']=='unknown'
    assert out['eligibility_automation_activated'] is False


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog needed')
@pytest.mark.parametrize('nationality,status', [('Singapore','violated'),('Vietnam','unknown'),('France','violated'),(None,'unknown')])
def test_nus_singapore_exclusion_only_not_complete_asean_check(nationality,status):
    a,s,r=load()
    # Nationality + PhD alone no longer satisfies the expanded 2026 NUS ASEAN
    # staged requirements. Missing official honours and programme route are UNKNOWN.
    profile={'degree_level':'phd', **({'nationality':nationality} if nationality else {})}
    out=preview_staged_requirements(a,s,r,'nus_asean_research_scholarship',profile)
    assert out['staged_requirements_result']['status']==status
    assert out['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert out['overall_scholarship_eligibility']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Real SWI-Prolog needed')
def test_nus_asean_all_verified_staged_requirements_satisfied_still_not_released():
    a,s,r=load()
    profile={
        'degree_level':'phd',
        'nationality':'Vietnam',
        'has_nus_asean_official_upper_honours_or_equivalent':True,
        'is_nus_asean_research_degree_at_nus':True,
    }
    out=preview_staged_requirements(a,s,r,'nus_asean_research_scholarship',profile)
    assert out['staged_requirements_result']['status']=='satisfied'
    assert out['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert out['overall_scholarship_eligibility']=='unknown'
    assert out['eligibility_automation_activated'] is False
