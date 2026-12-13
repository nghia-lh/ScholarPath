"""Programme evidence and partial-report consistency; no policy threshold changes."""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.academic_background import reuse_degree_context
from backend.app.qualification_dates import consistent_report_date
from backend.app.verified_tree_bridge import _compile_rule

REAL = pytest.mark.skipif(not shutil.which('swipl'), reason='Real SWI-Prolog required')

@pytest.fixture
def capture(monkeypatch):
    calls = []
    def fake(rules, facts, resolver, sources):
        for i, rule in enumerate(rules):
            _compile_rule(rule, facts, resolver, sources, {}, f'r{i}')
        calls.append((deepcopy(rules), deepcopy(facts), set(sources)))
        return s._empty_component()
    monkeypatch.setattr(s, 'evaluate_verified_tree', fake)
    return calls

def report(kind, overall, bands):
    return {'certificate': kind, 'score': overall, 'test_date':'2025-09-01', **dict(zip(s.FIELDS[1:], bands))}

def profile(*records):
    return {'degree_level':'phd', 'language_certificates':list(records)}

@pytest.mark.parametrize('kind,overall,bands,conflict',[
    ('IELTS Academic',9,[6,None,None,None],True),
    ('IELTS Academic',8.5,[6,None,None,None],False),
    ('IELTS Academic',1,[9,None,None,None],True),
    ('IELTS Academic',None,[6,None,None,None],False),
    ('IELTS Academic',7,[6.5,None,6,6],False),
    ('TOEFL iBT',120,[20,None,None,None],True),
    ('TOEFL iBT',110,[20,None,None,None],False),
    ('TOEFL iBT',10,[20,None,None,None],True),
    ('TOEFL iBT',None,[20,None,None,None],False),
])
def test_partial_consistency(capture,kind,overall,bands,conflict):
    p=profile(report(kind,overall,bands)); old=deepcopy(p)
    out=s.evaluate_academic_readiness('griffith_guiprs',p,'6001')
    facts=capture[0][1]
    assert bool(out.get('language_report_conflicts')) is conflict
    assert facts['language_report_1_score']==(None if conflict else overall)
    assert facts['language_report_1_listening']==(None if conflict else bands[0])
    assert not out.get('derived_language_facts')
    assert p==old and out['overall_admission_eligibility']=='unknown'


def test_report_provenance_and_independence(capture):
    p=profile(report('IELTS Academic',9,[6,None,None,None]),report('TOEFL iBT',100,[25,25,25,25]))
    out=s.evaluate_academic_readiness('griffith_guiprs',p,'6001')
    rules,facts,sources=capture[0]
    first,second=rules[0]['rules']
    assert s.IELTS_SCORING_SOURCE[0] in first['rules'][0]['source_ids']
    assert s.IELTS_SCORING_SOURCE[0] not in second['rules'][0]['source_ids']
    assert facts['language_report_2_score']==100
    assert [r['report_index'] for r in out['language_report_conflicts']]==[1]


@pytest.mark.parametrize('year,ok',[(2025,True),('2025',True),(None,True),(2025.0,False),(True,False),('2024',False)])
def test_shared_strict_report_date(year,ok):
    r={'test_date':'2025-09-01','test_year':year}
    assert bool(consistent_report_date(r)) is ok
    assert bool(s._report_policy({**r,'certificate':'TOEFL iBT'},'griffith')) is ok
    assert bool(s._report_policy({**r,'certificate':'PTE Academic'},'griffith')) is ok


def school():
    return {'degree_level':'bachelor','academic_history':[{'degree_level':'high_school','status':'completed','completion_date':'2026-06-01'}]}

@pytest.mark.parametrize('total,sections,expected',[(None,[650,650],1300),(1500,[650,650],None),(1500,[600,None],None),(1240,[600,None],1240),(1240,[None,None],1240),(None,[600,None],None)])
def test_unsw_sat_same_report(capture,total,sections,expected):
    p=school(); p['academic_tests']=[{'exam':'SAT','test_date':'2026-05-01','score':total,'sat_reading_writing':sections[0],'sat_math':sections[1]}]
    s._secondary_entry_component('unsw_cs',p,{'commencement_date':'2027-03-01','secondary_entry_route':'sat'})
    assert capture[-1][1]['secondary_entry_score']==expected


def bristol(day='2026-06-01'):
    return {'degree_level':'master_coursework','academic_history':[{'degree_level':'bachelor','status':'completed','completion_date':day}]}

def moi(**kwargs):
    return {'commencement_date':'2027-09-01','moi_degree_kind':'bachelor','moi_award_year':2026,'moi_full_time_years':2,'moi_taught_examined_english':True,**kwargs}


def test_bristol_reuses_identity_without_duplicate_english_facts(capture):
    p=bristol(); context=moi(moi_award_year=None)
    old=deepcopy((p,context))
    out=s.evaluate_academic_readiness(s.BRISTOL,p,'bristol_cs_conversion',context)
    facts=next(f for _,f,_ in capture if 'moi_award_year' in f)
    assert facts['moi_award_year']==2026 and facts['moi_completion_date']==20260601
    assert not out['profile_context_conflicts'] and (p,context)==old


def test_bristol_conflicting_degree_identity(capture):
    out=s.evaluate_academic_readiness(s.BRISTOL,bristol(),'bristol_cs_conversion',moi(moi_degree_kind='master'))
    facts=next(f for _,f,_ in capture if 'moi_award_year' in f)
    assert 'moi_degree_kind' in out['profile_context_conflicts']
    assert facts['moi_award_year'] is None and facts['moi_taught_examined_english'] is None


def test_bristol_no_injected_completion_date():
    context,_=reuse_degree_context(bristol(),'bristol_cs_conversion',moi(moi_completion_date='2020-01-01'))
    assert context['moi_completion_date']=='2026-06-01'
    context,_=reuse_degree_context({},'bristol_cs_conversion',moi(moi_completion_date='2020-01-01'))
    assert 'moi_completion_date' not in context


@REAL
@pytest.mark.parametrize('day,status',[('2027-08-01','satisfied'),('2027-10-01','violated')])
def test_real_bristol_awarded_before_commencement(day,status):
    out=s.evaluate_academic_readiness(s.BRISTOL,bristol(day),'bristol_cs_conversion',moi(moi_award_year=2027))
    assert out['alternative_english_component']['reasoning_engine']=='swi_prolog'
    assert out['alternative_english_component']['status']==status
    assert out['overall_admission_eligibility']=='unknown'


@REAL
def test_real_partial_impossible_report_cannot_override_other_valid_report():
    bad=report('IELTS Academic',9,[6,None,None,None])
    good=report('IELTS Academic',7,[7,7,7,7])
    a=s.evaluate_academic_readiness('griffith_guiprs',profile(bad),'6001')
    b=s.evaluate_academic_readiness('griffith_guiprs',profile(bad,good),'6001')
    assert a['language_score_component']['status']=='unknown'
    assert b['language_score_component']['status']=='satisfied'
