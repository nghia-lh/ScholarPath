"""Batch 302: programme scope, source gates and real Prolog scenario changes."""
import copy
import shutil
import pytest
from fastapi.testclient import TestClient
from backend.app import scholarship_academic_readiness as service
from backend.app import staged_what_if
from backend.app.main import app
from backend.app.verified_catalog import final_submission_ids


def profile(degree='bachelor', score=6.5, writing=6.0):
    return {'degree_level':degree, 'language_certificates':[{'certificate':'IELTS Academic','score':score,'listening':6.5,'reading':6.5,'writing':writing,'speaking':6.5}]}


def test_all_final_awards_have_explicit_readiness_scope():
    assert service.AWARDS == set(final_submission_ids())
    assert set(service.COURSE_NAMES) == set(service.COURSES)
    assert len(set().union(*(set(row[1]) for row in service.COURSES.values()))) == 9
    c=TestClient(app)
    for sid in final_submission_ids():
        out=c.post('/api/verified/scholarship-academic-readiness',json={'scholarship_id':sid,'profile':profile()})
        assert out.status_code == 200
        data=out.json()
        assert data['language_score_component']['status']=='unknown'
        assert data['scholarship_verdict_changed'] is False
        assert all(sid in service.COURSES[r['code']][1] and service.COURSES[r['code']][0]=='bachelor' for r in data['available_courses'])
    assert service.evaluate_academic_readiness(service.MAASTRICHT, profile('master_coursework'))['available_courses']==[]


@pytest.mark.parametrize('day,expected', [('2026-01-20',(79,12,13,21,18)),('2026-01-21',(4,3,3.5,4.5,3.5))])
def test_monash_toefl_operands_in_field_order(day,expected):
    assert service._report_policy({'certificate':'TOEFL iBT','test_date':day},'monash')[1]==expected
    assert service._report_policy({'certificate':'TOEFL iBT','test_date':day},'unsw') is None
    assert service._report_policy({'certificate':'PTE Academic'},'monash')[1]==(58,50,50,50,50)


def test_unsw_missing_course_source_fails_closed(monkeypatch):
    sources=[s for s in service.get_verified_sources() if s['id']!='src_unsw_cs_elp_20261213']
    monkeypatch.setattr(service,'get_verified_sources',lambda:sources)
    out=service.evaluate_academic_readiness('unsw_international_student_award',profile(),'unsw_cs')
    assert out['language_score_component']['reasoning_engine']=='not_evaluated'
    assert out['language_score_component']['status']=='unknown'


def test_comparison_uses_same_route_twice_without_mutating_profiles(monkeypatch):
    a,b=profile(writing=5.5),profile(writing=6.0)
    originals=copy.deepcopy((a,b)); calls=[]
    def fake(sid,p,code):
        calls.append((sid,p,code)); return {'language_score_component':{'status':'unknown','reasoning_engine':'not_evaluated','conditions':[]}}
    monkeypatch.setattr(service,'evaluate_academic_readiness',fake)
    rows=service.compare_programme_language(a,b)
    assert {r['course_code'] for r in rows}=={'1534','monash_c2001','unsw_cs','deakin_cs'}
    assert len(calls)==2*len(rows)
    assert all(r['scholarship_verdict_changed'] is False for r in rows)
    assert (a,b)==originals
    assert service.compare_programme_language(a,{**a,'gpa':3.8})==[]
    # A target-degree change must preserve both old and new candidate routes.
    rows = service.compare_programme_language(a,{**b,'degree_level':'phd'})
    assert {r['course_code'] for r in rows} == {'1534','monash_c2001','unsw_cs','deakin_cs','6001'}
    assert all(r['scholarship_verdict_changed'] is False for r in rows)


def test_final_whatif_includes_programme_results_without_changing_award_counters(monkeypatch):
    def compare(a,b,sid):
        return {'scope':'released_published_initial_eligibility_NOT_award_selection','scholarship_id':sid,'reasoning_engine':'swi_prolog','baseline_prolog_status':'satisfied','scenario_prolog_status':'satisfied','baseline_conditions':[{'status':'satisfied'}],'scenario_conditions':[{'status':'satisfied'}],'eligibility_changed':False,'award_selection_guaranteed':False,'availability_checked':False}
    monkeypatch.setattr(staged_what_if,'compare_verified_what_if',compare)
    monkeypatch.setattr(service,'compare_programme_language',lambda a,b:[{'course_code':'monash_c2001','scope':'hypothetical_programme_score_only'}])
    out=staged_what_if.compare_final_mvp_what_if(profile(writing=5.5),profile(writing=6))
    assert out['changed_count']==0 and len(out['results'])==10
    assert out['programme_language_comparisons'][0]['course_code']=='monash_c2001'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('degree', ['bachelor','master_coursework','phd','research_master'])
def test_real_programme_language_whatif(degree):
    a,b=profile(degree,writing=5.5),profile(degree,writing=6)
    rows=service.compare_programme_language(a,b)
    assert rows
    for r in rows:
        assert r['baseline']['reasoning_engine']==r['scenario']['reasoning_engine']=='swi_prolog'
        assert r['baseline']['status']=='violated' and r['scenario']['status']=='satisfied'
        assert r['baseline']['conditions'] and r['scenario']['conditions']
