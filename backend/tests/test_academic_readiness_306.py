from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.verified_tree_bridge import _compile_rule


def profile(**kwargs):
    r={'degree_level':'high_school','status':'completed','completion_date':'2025-06-01','award_country':'Vietnam','secondary_qualification':'vietnam_diploma','vn_grade12_all_average':'8.28','vn_deakin_diploma_score':'7.5','vn_griffith_four_subject_average':'7.5','gpa':10,'gpa_scale':10,**kwargs}
    return {'degree_level':'bachelor','academic_history':[r]}

@pytest.fixture
def capture(monkeypatch):
    calls=[]
    def fake(rules,facts,resolver,sources):
        for i,rule in enumerate(rules): _compile_rule(rule,facts,resolver,sources,{},f'r_{i}')
        calls.append((rules,deepcopy(facts),sources.copy()))
        return s._empty_component()
    monkeypatch.setattr(s,'evaluate_verified_tree',fake)
    return calls

@pytest.mark.parametrize('code,year,threshold',[('monash_c2001',2027,8.28),('deakin_cs',2027,7.5),('1534',2026,7.5)])
def test_exact_secondary_route(code,year,threshold,capture):
    p=profile(); old=deepcopy(p)
    s._secondary_entry_component(code,p,{'commencement_date':f'{year}-03-01','secondary_entry_route':'vietnam'})
    rules,facts,refs=capture[-1]
    assert rules[-1]['expected']==threshold==facts['secondary_entry_score'] and p==old
    assert refs=={s.SECONDARY_ENTRY[code][1]}
    s._secondary_entry_component(code,p,{'commencement_date':f'{year+1}-03-01','secondary_entry_route':'vietnam'})
    assert capture[-1][1]=={}

@pytest.mark.parametrize('code,year,points',[('monash_c2001',2027,28),('deakin_cs',2027,25),('unsw_cs',2027,34),('1534',2026,26)])
def test_ib_points_are_distinct_from_gpa(code,year,points,capture):
    p=profile(secondary_qualification='ib_diploma',ib_diploma_points=points)
    s._secondary_entry_component(code,p,{'commencement_date':f'{year}-03-01','secondary_entry_route':'ib'})
    assert capture[-1][1]['secondary_entry_score']==points==capture[-1][0][-1]['expected']

@pytest.mark.parametrize('patch',[{'vn_grade12_all_average':None},{'vn_grade12_all_average':11},{'award_country':'Australia'},{'secondary_qualification':'ib_diploma'}])
def test_no_generic_gpa_or_cross_country_fallback(patch,capture):
    s._secondary_entry_component('monash_c2001',profile(**patch),{'commencement_date':'2027-03-01','secondary_entry_route':'vietnam'})
    assert capture[-1][1]['secondary_entry_score'] is None


def test_ambiguous_school_records(capture):
    p=profile();p['academic_history']*=2
    s._secondary_entry_component('monash_c2001',p,{'commencement_date':'2027-03-01','secondary_entry_route':'vietnam'})
    assert capture[-1][1]['secondary_entry_score'] is None


def test_sat_monash_documented_superscore_not_unsw(capture):
    p=profile();p['academic_tests']=[{'exam':'SAT','test_date':'2025-09-01','sat_reading_writing':650,'sat_math':500,'score':1150},{'exam':'SAT','test_date':'2026-01-01','sat_reading_writing':500,'sat_math':650,'score':1150}]
    ctx={'commencement_date':'2027-03-01','secondary_entry_route':'sat'}
    s._secondary_entry_component('monash_c2001',p,ctx);assert capture[-1][1]['secondary_entry_score']==1300
    s._secondary_entry_component('unsw_cs',p,ctx);assert capture[-1][1]['secondary_entry_score'] is None
    p['academic_tests'][0]['score']=1500
    s._secondary_entry_component('monash_c2001',p,ctx);assert capture[-1][1]['secondary_entry_score'] is None


def test_act_monash_excludes_science_and_uses_best_three(capture):
    p=profile();p['academic_tests']=[{'exam':'ACT','test_date':'2025-09-01','act_math':24,'act_english':18,'act_reading':23,'score':20},{'exam':'ACT','test_date':'2026-01-01','act_math':20,'act_english':25,'act_reading':24,'score':22}]
    s._secondary_entry_component('monash_c2001',p,{'commencement_date':'2027-03-01','secondary_entry_route':'act'})
    assert capture[-1][1]['secondary_entry_score']==24


def test_source_registry_gate_and_whatif(capture,monkeypatch):
    p=profile();p['programme_contexts']={'monash_c2001':{'commencement_date':'2027-03-01','secondary_entry_route':'vietnam'}}
    q=deepcopy(p);q['academic_history'][0]['vn_grade12_all_average']=8.5
    rows=s.compare_programme_language(p,q)
    r=next(x for x in rows if x['course_code']=='monash_c2001')
    assert 'academic_entry_component' in r['reviewed_component_comparisons'] and r['academic_entry_source_url'] and not r['scholarship_verdict_changed']
    assert any(c[1].get('secondary_entry_score')==8.5 for c in capture)
    sid=s.SECONDARY_ENTRY['monash_c2001'][1]; sources=[x for x in s.get_verified_sources() if x['id']!=sid]
    monkeypatch.setattr(s,'get_verified_sources',lambda:sources)
    out=s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001',p['programme_contexts']['monash_c2001'])
    assert out['academic_entry_component']['reasoning_engine']=='not_evaluated'
    assert out['overall_admission_eligibility']=='unknown'

@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
@pytest.mark.parametrize('score,expected',[(8.28,'satisfied'),(8.27,'violated'),(None,'unknown')])
def test_real_monash_threshold(score,expected):
    out=s.evaluate_academic_readiness(s.MONASH,profile(vn_grade12_all_average=score),'monash_c2001',{'commencement_date':'2027-03-01','secondary_entry_route':'vietnam'})
    assert out['academic_entry_component']['status']==expected
    assert out['overall_admission_eligibility']=='unknown' and not out['scholarship_verdict_changed']
