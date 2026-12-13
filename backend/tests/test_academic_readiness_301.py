"""Test reviewed operands independently of SWI; real verdict tests require SWI."""
import copy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as service
from backend.app.verified_catalog import final_submission_ids, get_verified_scholarships
from backend.app.main import app
from fastapi.testclient import TestClient


def profile(*certs, degree='phd', **extra):
    return {'degree_level': degree, 'language_certificates': list(certs), **extra}


def ielts(score=7, **fields):
    return {'certificate': 'IELTS Academic', 'score': score, 'listening': score, 'reading': score, 'writing': score, 'speaking': score, **fields}


def toefl(date='2026-01-21', score=4, **fields):
    return {'certificate': 'TOEFL iBT', 'test_date': date, 'score': score, 'listening': 4, 'reading': 4, 'writing': 4, 'speaking': 3.5, **fields}


@pytest.fixture
def capture(monkeypatch):
    calls = []
    def mock(rules, facts, resolver, sources):
        calls.append((rules, facts, sources))
        return {'status': 'unknown', 'reasoning_engine': 'swi_prolog', 'conditions': []}
    monkeypatch.setattr(service, 'evaluate_verified_tree', mock)
    return calls


def test_scope_and_original_catalog_preserved():
    assert set(service.AWARDS) <= set(final_submission_ids())
    assert len(final_submission_ids()) == 10
    assert set(service.AWARDS) == set(final_submission_ids())
    assert len(get_verified_scholarships()) == 54


@pytest.mark.parametrize('code', service.COURSES)
def test_each_route_has_reviewed_sources_and_prolog_operands(code, capture):
    degree, awards, sid, _, _ = service.COURSES[code]
    for award in awards:
        p = profile(ielts(), degree=degree)
        before = copy.deepcopy(p)
        first = len(capture)
        out = service.evaluate_academic_readiness(award, p, code)
        rules, facts, sources = capture[first]
        assert sid in sources and out['programme_code'] == code
        assert rules[0]['operator'] == 'any'
        children = rules[0]['rules'][0]['rules']
        assert [x['expected'] for x in children] == ([6,6,6,6,6] if code=="deakin_cs" else [6.5, 6, 6, 6, 6])
        assert [facts[x['field']] for x in children] == [7, 7, 7, 7, 7]
        assert out['scholarship_verdict_changed'] is False and out['overall_admission_eligibility'] == 'unknown'
        assert p == before


def test_missing_report_and_invalid_score_do_not_invent_facts(capture):
    out = service.evaluate_academic_readiness('griffith_guprs', profile(), '6001')
    assert capture[-1][1] == {'language_comparable_report': None}
    assert out['english_evidence_readiness'] == 'unknown'
    service.evaluate_academic_readiness('griffith_guprs', profile(ielts(10, writing=6.3, speaking=True)), '6001')
    facts = capture[-1][1]
    assert facts['language_report_1_score'] is None and facts['language_report_1_writing'] is None and facts['language_report_1_speaking'] is None


def test_different_reports_are_not_merged(capture):
    service.evaluate_academic_readiness('griffith_guprs', profile(ielts(7, writing=5,listening=8,reading=8), ielts(5, writing=7,listening=4,reading=4)), '6001')
    rules, _, _ = capture[-1]
    branches = rules[0]['rules']
    assert len(branches) == 2 and all(b['operator'] == 'all' for b in branches)
    assert all(x['field'].startswith('language_report_1_') for x in branches[0]['rules'])
    assert all(x['field'].startswith('language_report_2_') for x in branches[1]['rules'])


@pytest.mark.parametrize('code,award,degree,day,thresholds', [
    ('6001','griffith_guprs','phd','2026-01-20',[79,19,19,19,19]),
    ('6001','griffith_guprs','phd','2026-01-21',[4,4,4,4,3.5]),
    ('bristol_cs_conversion','bristol_think_big_scholarship','master_coursework','2026-01-20',[88,19,20,22,22]),
    ('bristol_cs_conversion','bristol_think_big_scholarship','master_coursework','2026-01-21',[4.5]*5),
])
def test_toefl_date_specific_operands(code, award, degree, day, thresholds, capture):
    service.evaluate_academic_readiness(award, profile(toefl(day), degree=degree), code)
    assert [r['expected'] for r in capture[0][0][0]['rules'][0]['rules']] == thresholds


def test_missing_toefl_date_scope_and_source_fail_closed(capture, monkeypatch):
    service.evaluate_academic_readiness('griffith_guprs', profile(toefl(None)), '6001')
    assert capture[-1][1] == {'language_comparable_report': None}
    n = len(capture)
    assert service.evaluate_academic_readiness('griffith_guprs', profile(degree='research_master'), '6001')['language_score_component']['reasoning_engine'] == 'not_evaluated'
    with pytest.raises(ValueError):
        service.evaluate_academic_readiness('griffith_guprs', profile(), 'bristol_cs_conversion')
    monkeypatch.setattr(service, 'get_verified_sources', lambda: [])
    out = service.evaluate_academic_readiness('griffith_guprs', profile(), '6001')
    assert out['language_score_component']['status'] == 'unknown' and len(capture) == n


def test_research_counts_are_not_eligibility_thresholds(capture):
    p = profile(research_papers=[{'title':'A','status':'published'},{'title':'B','status':'under_review'}])
    out = service.evaluate_academic_readiness('griffith_guiprs', p)
    assert out['research_counts'] == {'research_papers_declared_count':2,'research_papers_accepted_count':1,'research_papers_published_count':1}
    assert out['english_evidence_required_at_application'] is True
    assert not capture and out['scholarship_verdict_changed'] is False
    p['research_papers'].append({'title':'A','status':'published'})
    assert service.evaluate_academic_readiness('griffith_guiprs', p)['research_counts'] is None


def test_endpoint_rejects_unknown_scope_and_returns_readiness():
    with TestClient(app) as client:
        for payload in ({'scholarship_id':'unknown','profile':{}},{'scholarship_id':'griffith_guprs','profile':[]},{'scholarship_id':'griffith_guprs','profile':{},'course_code':'5612'}):
            assert client.post('/api/verified/scholarship-academic-readiness',json=payload).status_code == 422
        res=client.post('/api/verified/scholarship-academic-readiness',json={'scholarship_id':'griffith_guprs','profile':{'research_papers':[]}})
        assert res.status_code==200 and res.json()['research_counts']['research_papers_declared_count']==0


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('certs,expected', [
    ([], 'unknown'), ([ielts(7)], 'satisfied'), ([ielts(7,writing=5.5,listening=7.5,reading=7.5)], 'violated'),
    ([ielts(7,writing=None)], 'unknown'), ([ielts(7,writing=5,listening=8,reading=8),ielts(5,writing=7,listening=4,reading=4)], 'violated'),
    ([toefl()], 'satisfied'), ([toefl(score=3.5)], 'violated'), ([toefl(None)], 'unknown'),
])
def test_real_prolog_scores(certs, expected):
    out=service.evaluate_academic_readiness('griffith_guprs', profile(*certs), '6001')
    score=out['language_score_component']
    assert score['reasoning_engine']=='swi_prolog' and score['status']==expected and score['conditions']
    assert out['overall_admission_eligibility']=='unknown' and out['scholarship_verdict_changed'] is False
