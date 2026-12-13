import shutil
from copy import deepcopy
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.academic_background import reuse_degree_context
from backend.app.verified_catalog import final_submission_ids
from backend.app.main import app
from fastapi.testclient import TestClient
from scripts.audit_final_traceability_304 import audit


def test_registry_released_scope_and_deakin_bachelor():
    rows=TestClient(app).get('/api/verified/released-programme-routes').json()
    assert rows['scholarship_ids']==final_submission_ids()
    assert set().union(*(set(r['scholarship_ids']) for r in rows['routes']))==set(final_submission_ids())
    assert all(r['funding_guaranteed'] is False and r['scope']=='candidate_only' for r in rows['routes'])
    cs=next(r for r in rows['routes'] if r['code']=='deakin_cs')
    assert cs['degree']=='bachelor' and cs['tuition_reference']['currency']=='AUD'
    assert s._report_policy({'certificate':'IELTS Academic'},'deakin_bachelor')[1]==(6,)*5
    assert s._report_policy({'certificate':'TOEFL iBT','test_date':'2025-01-01'},'deakin_bachelor')[1]==(69,17,17,21,18)
    assert s._report_policy({'certificate':'PTE Academic'},'deakin_bachelor')[1]==(52,)*5
    assert s._report_policy({'certificate':'Cambridge C1 Advanced'},'deakin_bachelor')[1]==(169,)*5


def test_unsw_version_not_inferred_and_cambridge():
    assert s._report_policy({'certificate':'TOEFL iBT','test_date':'2026-09-01'},'unsw') is None
    assert s._report_policy({'certificate':'TOEFL iBT','toefl_variant':'global'},'unsw') is None
    assert s._report_policy({'certificate':'TOEFL iBT','toefl_variant':'australia_120'},'unsw')[1]==(90,22,22,23,22)
    assert s._report_policy({'certificate':'Cambridge C2 Proficiency'},'unsw')[1]==(180,)*5


def test_degree_reuse_and_conflict():
    p={'academic_history':[{'degree_level':'bachelor','status':'completed','field_of_study':'Computer Science','award_country':'Australia','completion_date':'2024-10-01','english_medium_full_time_years':'3','taught_examined_english':'yes'}]}
    old=deepcopy(p)
    a,c=reuse_degree_context(p,'bristol_cs_conversion',{})
    assert a['prior_degree_cs_related'] is True and a['moi_award_year']==2024 and a['moi_full_time_years']==3 and not c
    a,c=reuse_degree_context(p,'bristol_cs_conversion',{'prior_degree_cs_related':False,'moi_award_year':2025})
    assert set(c)=={'prior_degree_cs_related','moi_award_year'} and a['prior_degree_cs_related'] is None and a['moi_degree_kind'] is None
    a,c=reuse_degree_context(p,'deakin_mit',{'bachelor_award_country':'Canada'})
    assert a['bachelor_award_country'] is None and c==['bachelor_award_country'] and p==old


def test_qualification_comparable_grade_operands(monkeypatch):
    captured=[]
    def mock(rules,facts,resolver,sources):
        captured.append((rules,facts,sources)); return {'reasoning_engine':'not_evaluated','status':'unknown','conditions':[]}
    monkeypatch.setattr(s,'evaluate_verified_tree',mock)
    p={'degree_level':'phd','academic_history':[{'degree_level':'master','status':'completed','institution':'Griffith University','gpa':'5.5','gpa_scale':'7','thesis_grade':'6','thesis_grade_scale':'7'}]}
    result=s.evaluate_academic_readiness('griffith_guiprs',p)
    assert result['research_qualification_component']['status']=='unknown'
    rules,facts,refs=captured[-1]
    assert [r['expected'] for r in rules[0]['rules'][0]['rules']]==[5.5,6]
    assert facts=={'griffith_master_1_gpa':5.5,'griffith_master_1_thesis_grade':6}
    p['academic_history'][0]['gpa_scale']='4'
    s.evaluate_academic_readiness('griffith_guiprs',p)
    assert captured[-1][1]['griffith_master_1_gpa'] is None


def test_whatif_reuses_exact_programme_context(monkeypatch):
    calls=[]
    def fake(sid,p,code,context=None):
        calls.append((code,context)); return {'language_score_component':s._empty_component(),'standard_dated_score_component':s._empty_component()}
    monkeypatch.setattr(s,'evaluate_academic_readiness',fake)
    a={'degree_level':'bachelor','programme_contexts':{'deakin_cs':{'commencement_date':'2027-03-01'}}}
    b={**a,'programme_contexts':{'deakin_cs':{'commencement_date':'2028-03-01'}}}
    rows=s.compare_programme_language(a,b)
    assert ('deakin_cs',{'commencement_date':'2027-03-01'}) in calls and ('deakin_cs',{'commencement_date':'2028-03-01'}) in calls
    assert ('monash_c2001',None) in calls and all(r['scholarship_verdict_changed'] is False for r in rows)


def test_traceability_report_not_false_certification():
    r=audit()
    assert len(r['rows'])==10 and not r['structural_errors']
    assert r['full_coverage_certified'] is False and r['source_content_live_revalidated'] is False
    assert all(row['initial_rule_leaves'] and row['candidate_routes'] and row['gaps'] for row in r['rows'])


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires actual SWI-Prolog')
def test_deakin_actual_prolog_6_not_65():
    p={'degree_level':'bachelor','language_certificates':[{'certificate':'IELTS Academic','score':6,'listening':6,'reading':6,'writing':6,'speaking':6,'test_date':'2026-01-01'}]}
    out=s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_cs',{'commencement_date':'2027-03-01'})
    assert out['language_score_component']['status']=='satisfied' and out['standard_dated_score_component']['status']=='satisfied'
    assert out['overall_admission_eligibility']=='unknown' and out['scholarship_verdict_changed'] is False
    p['language_certificates'][0]['writing']=5.5
    assert s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_cs')['language_score_component']['status']=='violated'
