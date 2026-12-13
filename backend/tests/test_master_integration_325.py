"""Decision support arithmetic; eligibility remains independently evaluated in Prolog."""
from copy import deepcopy
from fractions import Fraction
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.decision_comparison import compare_decision_options, DecisionComparisonError
from backend.app.financial_feasibility import evaluate_financial_plan, FinancialPlanError


def option(sid, fit, award=0, status='awarded'):
    return {'id':sid, 'academic_fit':fit, 'costs':{'tuition':100}, 'funding':[
        {'id':'external', 'component':'tuition', 'status':status, 'amount':award}]}


def narrow():
    return {'currency':'AUD', 'options':[option('A',0,100), option('B','5.5',96), option('C','12.5',90)]}


def test_exact_envelope_finds_winner_missed_by_grid():
    p=narrow(); before=deepcopy(p)
    result=compare_decision_options(p)
    assert p==before
    assert all('B' not in r['winner_ids'] for r in result['sensitivity_current_awards'])
    c=result['continuous_sensitivity_current_awards']
    assert [r['academic_weight_exact'] for r in c['events']]==['0','8/19','6/13','1']
    assert [r['winner_ids'] for r in c['events']]==[['A'],['A','B'],['B','C'],['C']]
    assert [r['winner_ids'] for r in c['open_intervals']]==[['A'],['B'],['C']]
    assert c['winner_changes'] and c==result['continuous_sensitivity_hypothetical_prospective']
    assert result['eligible_or_awarded_by_scholarpath'] is False


def test_equal_lines_and_boundary_only_tie():
    p={'currency':'AUD','options':[option('A',100,100),option('B',100,100),option('C',100,0)]}
    result=compare_decision_options(p)
    c=result['continuous_sensitivity_current_awards']
    assert c['open_intervals'][0]['winner_ids']==['A','B']
    assert c['events'][-1]['winner_ids']==['A','B','C']
    ranks=result['rankings_current_awards']['balanced']
    assert [(r['rank'],r['tied']) for r in ranks]==[(1,True),(1,True),(3,False)]
    assert c['winner_changes']


def test_exact_precision_not_lost_to_float():
    p={'currency':'AUD','options':[option('A','80.000000000000000001'),option('Z','80.000000000000000002')]}
    result=compare_decision_options(p)
    ranks=result['rankings_current_awards']['academic']
    assert ranks[0]['score']==ranks[1]['score']==80
    assert [r['id'] for r in ranks]==['Z','A']
    assert not ranks[0]['tied']
    assert result['pareto_current_awards']==['Z']
    assert result['continuous_sensitivity_current_awards']['events'][0]['winner_ids']==['A','Z']


def test_current_and_prospective_envelopes_are_independent():
    p=narrow(); p['options'][1]['funding'][0]['status']='prospective'
    result=compare_decision_options(p)
    assert all('B' not in r['winner_ids'] for r in result['continuous_sensitivity_current_awards']['open_intervals'])
    assert any('B' in r['winner_ids'] for r in result['continuous_sensitivity_hypothetical_prospective']['open_intervals'])


def test_financial_only_does_not_create_academic_sensitivity():
    p=narrow(); p['ranking_mode']='financial_only'; p['options'][0]['academic_fit']=None
    r=compare_decision_options(p)
    assert r['continuous_sensitivity_current_awards'] is None
    assert r['continuous_sensitivity_hypothetical_prospective'] is None
    assert r['rankings_current_awards']['financial'][0]['academic_score'] is None


@pytest.mark.parametrize('bad',['ＡＵＤ','AÜD','AU1',' AUD'])
def test_currency_format(bad):
    with pytest.raises(FinancialPlanError): evaluate_financial_plan({'currency':bad,'costs':{'tuition':100}})
    with pytest.raises(DecisionComparisonError): compare_decision_options({**narrow(),'currency':bad})


def test_no_mixed_currency_or_padded_funding_ids():
    p=narrow(); p['options'][0]['currency']='USD'
    with pytest.raises(DecisionComparisonError): compare_decision_options(p)
    p=narrow(); p['options'][0]['funding'][0]['currency']='USD'
    assert TestClient(app).post('/api/verified/decision-comparison',json=p).status_code==422
    p=narrow(); p['options'][0]['currency']='aud'; p['options'][0]['funding'][0]['currency']='aud'
    assert compare_decision_options(p)['currency']=='AUD'
    with pytest.raises(FinancialPlanError): evaluate_financial_plan({'currency':'AUD','costs':{'tuition':100},'funding':[{'id':'griffith_guprs ','component':'tuition','status':'awarded','amount':100}]})


def test_precision_bound_and_zero_normalization():
    p=narrow(); p['options'][0]['academic_fit']='1e-1000000'
    with pytest.raises(DecisionComparisonError): compare_decision_options(p)
    p['options'][0]['academic_fit']='0e+1000000'
    assert compare_decision_options(p)['alternatives'][0]['academic_fit_exact']=='0'


def test_envelope_agrees_with_rational_sample_points():
    p=narrow(); result=compare_decision_options(p)['continuous_sensitivity_current_awards']
    for r in result['open_intervals']:
        l,h=Fraction(r['from_weight_exact']),Fraction(r['to_weight_exact'])
        for w in [(2*l+h)/3,(l+2*h)/3]:
            scores={o['id']:w*Fraction(str(o['academic_fit']))+(1-w)*o['funding'][0]['amount'] for o in p['options']}
            assert sorted(k for k,v in scores.items() if v==max(scores.values()))==r['winner_ids']
