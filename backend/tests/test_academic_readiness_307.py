"""Regression for the programme-to-DSS integration and reviewed subject facts."""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.verified_tree_bridge import _compile_rule

@pytest.fixture
def capture(monkeypatch):
    calls=[]
    def fake(rules,facts,resolver,sources):
        for i,rule in enumerate(rules):
            _compile_rule(rule,facts,resolver,sources,{},f'r_{i}')
        calls.append((rules,deepcopy(facts),sources.copy()))
        return s._empty_component()
    monkeypatch.setattr(s,'evaluate_verified_tree',fake)
    return calls


def ib_profile(kind='aa_sl', grade=4):
    return {'degree_level':'bachelor','academic_history':[{'degree_level':'high_school','status':'completed','completion_date':'2026-06-01','secondary_qualification':'ib_diploma','ib_diploma_points':32,'ib_math_subject':kind,'ib_math_grade':grade}]}

CTX={'secondary_entry_route':'ib','commencement_date':'2027-03-01'}


def test_monash_ib_math_is_independent_from_total(capture):
    p=ib_profile(grade=3); old=deepcopy(p)
    out=s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001',CTX)
    tree,facts,refs=capture[-2] if 'ib_math_subject' in capture[-2][1] else next(c for c in capture if 'ib_math_subject' in c[1])
    assert facts=={'ib_math_subject':'aa_sl','ib_math_grade':3}
    assert [r['rules'][1]['expected'] for r in tree[0]['rules']]==[4,3,3]
    assert 'subject_prerequisite_component' in out and out['overall_admission_eligibility']=='unknown'
    assert p==old


def test_monash_math_wrong_cycle_and_missing_qualification(capture):
    p=ib_profile(); assert s._monash_ib_math_component(p,{**CTX,'commencement_date':'2028-03-01'})['reasoning_engine']=='not_evaluated'
    assert not capture
    p['academic_history']*=2
    s._monash_ib_math_component(p,CTX)
    assert capture[-1][1]=={'ib_math_subject':None,'ib_math_grade':None}


def test_griffith_uses_completed_degree_without_panel_context(capture):
    p={'degree_level':'master_coursework','academic_history':[{'degree_level':'bachelor','status':'completed'}]}
    out=s.evaluate_academic_readiness('griffith_international_academic_merit',p,'5612')
    assert out['academic_entry_source_url']==s.GRIFFITH_MIT_DEGREE[1]
    assert any(f.get('completed_bachelor') is True for _,f,_ in capture)
    assert out['overall_admission_eligibility']=='unknown'


def test_research_whatif_preserves_two_different_award_thresholds(capture):
    p={'degree_level':'phd','academic_history':[{'degree_level':'master','status':'completed','institution':'Griffith University','gpa':'5.5','gpa_scale':'7','thesis_grade':'6','thesis_grade_scale':'7'}]}
    q=deepcopy(p);q['academic_history'][0]['gpa']='6'
    out=s.compare_programme_language(p,q)
    row=next(r for r in out if r['course_code']=='6001')
    assert {'research_qualification_griffith_guprs','research_qualification_griffith_guiprs'} <= row['reviewed_component_comparisons'].keys()
    thresholds={r[0]['rules'][0]['rules'][0]['expected'] for r,f,_ in capture if 'griffith_master_1_gpa' in f}
    assert thresholds=={5.5,6} and p['academic_history'][0]['gpa']=='5.5'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
@pytest.mark.parametrize('subject,grade,status',[('aa_sl',4,'satisfied'),('aa_sl',3,'violated'),('ai_hl',3,'satisfied'),('ai_sl',7,'violated'),('aa_hl',None,'unknown')])
def test_real_monash_math(subject,grade,status):
    assert s._monash_ib_math_component(ib_profile(subject,grade),CTX)['status']==status


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
def test_real_research_comparison_separate_awards():
    p={'degree_level':'phd','academic_history':[{'degree_level':'master','status':'completed','institution':'Griffith University','gpa':'5.5','gpa_scale':'7','thesis_grade':'6','thesis_grade_scale':'7'}]}
    q=deepcopy(p);q['academic_history'][0]['gpa']='6'
    row=next(r for r in s.compare_programme_language(p,q) if r['course_code']=='6001')['reviewed_component_comparisons']
    assert row['research_qualification_griffith_guprs']['baseline']['status']=='violated'
    assert row['research_qualification_griffith_guprs']['scenario']['status']=='satisfied'
    assert row['research_qualification_griffith_guiprs']['baseline']['status']=='satisfied'
