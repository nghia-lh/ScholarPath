"""Batch 303: evidence scope and declared inputs; real engine tests are separate."""
from datetime import date
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.verified_tree_bridge import _compile_rule
from backend.app.verified_catalog import final_submission_ids


def profile(degree='master_coursework', day='2025-09-01', kind='IELTS Academic'):
    return {'degree_level': degree, 'language_certificates':[{'certificate':kind,'test_date':day,'score':6.5,'listening':6.5,'reading':6.5,'writing':6,'speaking':6}]}


def test_timing_anchors():
    assert s._standard_window('monash_c2001',{'commencement_date':'2028-02-29'})==(date(2025,2,28),date(2028,2,29))
    assert s._standard_window('bristol_cs_conversion',{'commencement_date':'2027-09-20'})==(date(2025,9,1),date(2027,9,20))
    assert s._standard_window('unsw_mit',{'commencement_date':'2027-06-01','unsw_term':'2'})==(date(2025,5,1),date(2027,6,1))
    assert s._standard_window('unsw_mit',{'commencement_date':'2027-06-01','unsw_term':'1'})==(None,None)
    assert s._standard_window('deakin_mit',{'commencement_date':'2027'})==(None,None)


def capture(monkeypatch):
    calls=[]
    def fake(rules, facts, resolver, sources):
        # Exercise real Python-to-Prolog compilation; no mock verdict.
        values={}
        for i,rule in enumerate(rules): _compile_rule(rule,facts,resolver,sources,values,f'v_{i}')
        calls.append((rules,facts.copy(),sources.copy()))
        return {'status':'unknown','reasoning_engine':'not_evaluated','conditions':[]}
    monkeypatch.setattr(s,'evaluate_verified_tree',fake)
    return calls


def test_bristol_date_and_moi_same_report_and_source(monkeypatch):
    calls=capture(monkeypatch)
    p=profile(); p['language_certificates'].append({**p['language_certificates'][0],'test_date':'2026-09-01','writing':5.5})
    out=s.evaluate_academic_readiness(s.BRISTOL,p,'bristol_cs_conversion',{'commencement_date':'2027-09-20','moi_award_year':2020,'moi_degree_kind':'bachelor','moi_full_time_years':2,'moi_taught_examined_english':True,'prior_degree_cs_related':True})
    assert out['standard_window']['earliest_test_date']=='2025-09-01'
    assert calls[1][1]['language_report_1_date']==20250901
    assert calls[1][1]['language_report_2_date']==20260901
    for i,branch in enumerate(calls[1][0][0]['rules'],1):
        assert all(r['field'].startswith(f'language_report_{i}_') for r in branch['rules'])
    assert any(f.get('moi_award_year')==2020 for _,f,_ in calls)
    assert any(f.get('bristol_prior_degree_cs_related') is True for _,f,_ in calls)
    assert out['overall_admission_eligibility']=='unknown' and out['scholarship_verdict_changed'] is False


def test_missing_date_and_alternative_never_invented(monkeypatch):
    calls=capture(monkeypatch)
    p=profile(day=None)
    out=s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_mit',{'commencement_date':'2027-09-01','bachelor_award_country':'Australia'})
    assert calls[1][1]['language_report_1_date'] is None
    assert calls[-1][1]['deakin_bachelor_award_country'] is None
    assert calls[-1][1]['deakin_bachelor_awarded'] is None
    assert calls[-1][0][0]['rules'][-1]['field']=='other_english_pathways_not_assessed'
    assert out['overall_admission_eligibility']=='unknown'


def test_deakin_country_requires_single_completed_bachelor(monkeypatch):
    calls=capture(monkeypatch)
    p=profile(); p['academic_history']=[{'degree_level':'bachelor','status':'completed'}]
    s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_mit',{'bachelor_award_country':'Australia'})
    assert calls[-1][1]['deakin_bachelor_award_country']=='Australia'
    p['academic_history']*=2
    s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_mit',{'bachelor_award_country':'Australia'})
    assert calls[-1][1]['deakin_bachelor_award_country'] is None
    assert len(s.DEAKIN_ENGLISH_COUNTRIES)==36 and 'Ghana' not in s.DEAKIN_ENGLISH_COUNTRIES


def test_pte_sources_and_maastricht_scope(monkeypatch):
    calls=capture(monkeypatch)
    p=profile(kind='PTE Academic'); p['language_certificates'][0].update(score=60,listening=52,reading=52,writing=52,speaking=52)
    s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_mit',{'commencement_date':'2027-09-01'})
    assert calls[0][0][0]['rules'][0]['rules'][0]['expected']==60
    assert calls[1][1]['language_report_1_date']==20250901
    sources=[x for x in s.get_verified_sources() if x['id']!=s.DEAKIN_TIMING[0]]
    monkeypatch.setattr(s,'get_verified_sources',lambda:sources)
    calls.clear(); s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_mit',{})
    assert calls[0][1]=={'language_comparable_report':None}
    out=s.evaluate_academic_readiness(s.MAASTRICHT,profile())
    assert 'Health and Digital Transformation' in out['programme_guidance']['name']
    assert out['available_courses']==[] and out['language_score_component']['status']=='unknown'
    assert s.AWARDS==set(final_submission_ids())


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('day,expected',[('2025-08-31','violated'),('2025-09-01','satisfied'),(None,'unknown')])
def test_real_bristol_standard_timing(day,expected):
    out=s.evaluate_academic_readiness(s.BRISTOL,profile(day=day),'bristol_cs_conversion',{'commencement_date':'2027-09-20','prior_degree_cs_related':True})
    assert out['standard_dated_score_component']['status']==expected
    assert out['academic_entry_component']['status']=='violated'
    assert out['reviewed_english_pathways']['status']==('satisfied' if expected=='satisfied' else 'unknown')


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
def test_real_deakin_alternative_without_ielts():
    p={'degree_level':'master_coursework','academic_history':[{'degree_level':'bachelor','status':'completed'}]}
    out=s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_mit',{'bachelor_award_country':'Australia'})
    assert out['language_score_component']['status']=='unknown'
    assert out['alternative_english_component']['status']=='satisfied'
    assert out['reviewed_english_pathways']['status']=='satisfied'
    assert out['overall_admission_eligibility']=='unknown'


def test_maastricht_gre_scoped_to_selected_programme_and_single_report(monkeypatch):
    calls=capture(monkeypatch)
    p=profile(); p.update(maastricht_2027_programme='MSc Health and Digital Transformation',academic_tests=[{'exam':'GRE General','score':300,'verbal':143,'quantitative':146,'analytical_writing':3.5},{'exam':'GRE General','verbal':150,'quantitative':143,'analytical_writing':3}])
    out=s.evaluate_academic_readiness(s.MAASTRICHT,p)
    assert out['maastricht_gre_score_component']['status']=='unknown'
    assert [[r['expected'] for r in b['rules']] for b in calls[0][0][0]['rules']]==[[144,144,3],[144,144,3]]
    assert calls[0][1]['gre_report_1_verbal']==143 and calls[0][1]['gre_report_2_quantitative']==143
    assert out['overall_admission_eligibility']=='unknown'
    assert 'maastricht_gre_score_component' not in s.evaluate_academic_readiness(s.MAASTRICHT,{**p,'maastricht_2027_programme':'MSc Artificial Intelligence'})


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('writing,expected',[(3,'satisfied'),(2.5,'violated'),(None,'unknown')])
def test_real_maastricht_gre(writing,expected):
    p={'degree_level':'master_coursework','maastricht_2027_programme':'MSc Health and Digital Transformation','academic_tests':[{'exam':'GRE General','verbal':144,'quantitative':144,'analytical_writing':writing}]}
    out=s.evaluate_academic_readiness(s.MAASTRICHT,p)
    assert out['maastricht_gre_score_component']['status']==expected
    assert out['overall_admission_eligibility']=='unknown' and not out['scholarship_verdict_changed']
