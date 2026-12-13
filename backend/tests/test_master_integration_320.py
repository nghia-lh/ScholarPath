"""Regression for fact integrity and engine failure semantics; real SWI tests separate."""
import copy
import shutil
import subprocess
from types import SimpleNamespace
import pytest
from backend.app import scholarship_academic_readiness as ar, prolog_bridge, scholarship_prolog_bridge, programme_field_fit, profile_evaluator


def report(score='', **kw):
    return {'certificate':'IELTS Academic','score':score,'listening':6.5,'reading':6.5,'writing':6,'speaking':6, **kw}


def profile(*certs):
    return {'degree_level':'phd','language_certificates':list(certs)}


@pytest.fixture
def capture(monkeypatch):
    calls=[]
    def evaluate(rules, facts, resolver, sources):
        calls.append((rules,facts,sources))
        return {'status':'unknown','reasoning_engine':'swi_prolog','conditions':[]}
    monkeypatch.setattr(ar,'evaluate_verified_tree',evaluate)
    return calls


@pytest.mark.parametrize('bands,expected',[([6.5,6.5,6,6],6.5),([7,7,6.5,6.5],7),([6,6,6,6],6),([6,6,6,None],None)])
def test_rounding(bands,expected):
    assert ar.ielts_overall_from_bands(bands)==expected


def test_derived_and_conflicting_reports_are_independent(capture):
    p=profile(report(),report(8),report(7,listening=None))
    before=copy.deepcopy(p)
    out=ar.evaluate_academic_readiness('griffith_guprs',p,'6001')
    facts=capture[0][1]
    assert facts['language_report_1_score']==6.5
    assert all(facts[f'language_report_2_{f}'] is None for f in ar.FIELDS)
    assert facts['language_report_3_score']==7 and facts['language_report_3_listening'] is None
    assert out['derived_language_facts'][0]['report_index']==1
    assert out['language_report_conflicts'][0]['report_index']==2
    assert p==before and out['overall_admission_eligibility']=='unknown'


def test_no_derivation_if_provider_evidence_missing(capture,monkeypatch):
    sources=ar.get_verified_sources()
    monkeypatch.setattr(ar,'get_verified_sources',lambda:[s for s in sources if s['id']!=ar.IELTS_SCORING_SOURCE[0]])
    out=ar.evaluate_academic_readiness('griffith_guprs',profile(report()),'6001')
    assert capture[0][1]['language_report_1_score'] is None
    assert not out.get('derived_language_facts')


def test_what_if_propagates_conflict_and_derivation(capture):
    a,b=profile(report(8)),profile(report())
    rows=ar.compare_programme_language(a,b)
    r=next(r for r in rows if r['course_code']=='6001')
    assert r['baseline_language_report_conflicts'][0]['reason']=='IELTS_overall_band_mismatch'
    assert r['scenario_derived_language_facts'][0]['value']==6.5
    assert not r['scholarship_verdict_changed']


@pytest.mark.parametrize('facts,expected',[({'study_mode':'full_time'},True),({'study_mode':'part_time'},False),({'study_mode':'part_time','is_full_time_study':True},None),({'study_mode':'full_time','is_full_time_study':1},None),({'is_full_time_study':False},False),({'research_study_mode':'full_time'},None),({'study_mode':'invalid'},None),({},None)])
def test_study_mode_reuses_declared_fact_only(facts,expected):
    assert profile_evaluator.get_actual_value(facts,{'field':'is_full_time_study'}) is expected


@pytest.mark.parametrize('failure',[subprocess.TimeoutExpired('swipl',8),OSError('failed to launch')])
def test_engine_runtime_failure_not_eligibility(monkeypatch,failure):
    monkeypatch.setattr(shutil,'which',lambda _: '/fake/swipl')
    def fail(*a,**kw): raise failure
    monkeypatch.setattr(subprocess,'run',fail)
    with pytest.raises(RuntimeError): prolog_bridge.evaluate_requirements([], {})
    with pytest.raises(RuntimeError): scholarship_prolog_bridge.run_prolog('true')
    with pytest.raises(RuntimeError): programme_field_fit._prolog_fit('cs',[],[],False)


@pytest.mark.parametrize('stdout',['not json','[]'])
def test_invalid_engine_response_is_service_error(monkeypatch,stdout):
    monkeypatch.setattr(shutil,'which',lambda _: '/fake/swipl')
    monkeypatch.setattr(subprocess,'run',lambda *a,**kw:SimpleNamespace(returncode=0,stdout=stdout,stderr=''))
    with pytest.raises(RuntimeError): prolog_bridge.evaluate_requirements([],{})


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
def test_real_engine_accepts_derived_and_keeps_conflict_unknown():
    good=ar.evaluate_academic_readiness('griffith_guprs',profile(report()),'6001')['language_score_component']
    bad=ar.evaluate_academic_readiness('griffith_guprs',profile(report(8)),'6001')['language_score_component']
    assert good['reasoning_engine']==bad['reasoning_engine']=='swi_prolog'
    assert good['status']=='satisfied' and bad['status']=='unknown'
