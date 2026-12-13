"""Scope, same-report and self-declaration regression for Batch 309."""
from copy import deepcopy
from datetime import date
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.verified_tree_bridge import _compile_rule, evaluate_verified_tree

UNSW='unsw_international_student_award'
CTX={'commencement_date':'2027-02-15','unsw_term':'1'}
REAL=pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')

def osr(retake='2025-03-02', day='2025-01-01', centre='official_centre'):
    return {'degree_level':'bachelor','language_certificates':[{'certificate':'IELTS Academic One Skill Retake','score':7,'listening':7,'reading':7,'writing':7,'speaking':7,'test_date':day,'retake_date':retake,'test_centre':centre}]}

@pytest.fixture
def capture(monkeypatch):
    calls=[]
    def fake(rules,facts,resolver,sources):
        for i,r in enumerate(rules): _compile_rule(r,facts,resolver,sources,{},f'r_{i}')
        calls.append((rules,deepcopy(facts),sources.copy()))
        return s._empty_component()
    monkeypatch.setattr(s,'evaluate_verified_tree',fake)
    return calls

def test_osr_same_report_bounds_and_source(capture):
    p=osr(); original=deepcopy(p)
    s.evaluate_academic_readiness(UNSW,p,'unsw_cs',CTX)
    rules,facts,refs=next(c for c in capture if 'language_report_1_retake_date' in c[1])
    assert facts['language_report_1_date']==20250101
    assert facts['language_report_1_retake_date']==20250302
    assert facts['language_report_1_official_centre'] is True
    assert s.OSR_SOURCE[0] in refs
    assert [r['expected'] for r in rules[0]['rules'][0]['rules'] if r['field']=='language_report_1_retake_date']==[20250101,20250302,20270215]
    assert p==original

def test_osr_missing_provider_source(capture,monkeypatch):
    sources=[x for x in s.get_verified_sources() if x['id']!=s.OSR_SOURCE[0]]
    monkeypatch.setattr(s,'get_verified_sources',lambda:sources)
    s.evaluate_academic_readiness(UNSW,osr(),'unsw_cs',CTX)
    assert not any('language_report_1_retake_date' in f for _,f,_ in capture)

@REAL
@pytest.mark.parametrize('retake,day,centre,status',[
    ('2025-03-02','2025-01-01','official_centre','satisfied'),
    ('2025-03-03','2025-01-01','official_centre','violated'),
    (None,'2025-01-01','official_centre','unknown'),
    ('2025-01-01','2024-12-31','official_centre','violated'),
    ('2025-03-02','2025-01-01','home_or_online','violated'),
    ('2025-03-02','2025-01-01',None,'unknown'),
])
def test_real_unsw_osr(retake,day,centre,status):
    out=s.evaluate_academic_readiness(UNSW,osr(retake,day,centre),'unsw_cs',CTX)
    assert out['standard_dated_score_component']['status']==status
    assert out['overall_admission_eligibility']=='unknown'
    assert out['applicant_document_verification_required'] is False

def test_monash_prior_english_same_record(capture):
    p={'degree_level':'bachelor','academic_history':[{'degree_level':'high_school','status':'completed','secondary_qualification':'ib_diploma','ib_english_subject':'b_sl','ib_english_grade':4,'completion_date':'2026-06-01'}]}
    s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001',{'commencement_date':'2027-03-01'})
    _,facts,_=next(c for c in capture if 'monash_prior_1_ib_english_grade' in c[1])
    assert facts['monash_prior_1_ib_english_grade']==4 and facts['monash_prior_1_completed_date']==20260601
    assert s._report_policy({'certificate':'Cambridge C1 Advanced'},'monash')[1]==(176,169,169,169,169)

def test_unsw_whed_scope_and_anchor(capture):
    p={'degree_level':'bachelor','academic_history':[{'degree_level':'bachelor','status':'completed','whed_sole_english':'yes','completion_date':'2022-02-15'}]}
    s.evaluate_academic_readiness(UNSW,p,'unsw_cs',CTX)
    rules,facts,_=next(c for c in capture if 'unsw_prior_1_whed_sole_english' in c[1])
    assert facts['unsw_prior_1_whed_sole_english'] is True
    assert facts['unsw_prior_1_completed_date']==20220215
    assert rules[0]['rules'][0]['rules'][1]['expected']==20220215
    assert s._standard_window('unsw_cs',{'commencement_date':'2028-02-15','unsw_term':'1'})==(None,None)

@REAL
def test_real_prior_english_without_document():
    p={'degree_level':'bachelor','academic_history':[{'degree_level':'high_school','status':'completed','secondary_qualification':'ib_diploma','ib_english_subject':'b_sl','ib_english_grade':4,'completion_date':'2026-06-01'}]}
    out=s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001',{'commencement_date':'2027-03-01'})
    assert out['reviewed_english_pathways']['status']=='satisfied'
    assert out['overall_admission_eligibility']=='unknown'
    assert out['applicant_document_verification_required'] is False

def master(**changes):
    r={'degree_level':'master','status':'completed','institution':'Griffith University','gpa':'5.5','gpa_scale':'7','thesis_grade':'6','thesis_grade_scale':'7','research_component_cp':'40','examined_independent_research':'yes'}
    return {'degree_level':'phd','academic_history':[{**r,**changes}]}

def test_research_standard_paths_not_cross_record(capture):
    p=master(); p['academic_history'].append({**p['academic_history'][0],'gpa':'6','research_component_cp':'20','examined_independent_research':'no'})
    s._griffith_standard_research_paths(p,first_class=True)
    rules,facts,_=capture[-1]
    assert facts['griffith_standard_1_gpa']==5.5 and facts['griffith_standard_2_gpa']==6
    assert facts['griffith_standard_1_research_component_cp']==40
    assert facts['griffith_standard_2_examined_independent_research'] is False
    assert len(rules[0]['rules'])==2

@REAL
@pytest.mark.parametrize('first,changes,status',[(False,{},'satisfied'),(True,{},'violated'),(False,{'research_component_cp':None},'unknown'),(False,{'research_component_cp':None,'research_component_fte_semesters':1},'satisfied')])
def test_real_research_standard(first,changes,status):
    assert s._griffith_standard_research_paths(master(**changes),first_class=first)['status']==status

@REAL
def test_real_australian_honours_class():
    p={'academic_history':[{'degree_level':'bachelor','status':'completed','award_country':'Australia','australian_aqf8_honours':'yes','honours_classification':'Class IIA'}]}
    assert s._griffith_standard_research_paths(p)['status']=='satisfied'
    assert s._griffith_standard_research_paths(p,first_class=True)['status']=='violated'
