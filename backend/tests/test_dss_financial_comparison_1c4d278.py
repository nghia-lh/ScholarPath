from backend.app.decision_comparison import compare_decision_options
from backend.app.financial_feasibility import evaluate_financial_plan
from fastapi.testclient import TestClient
from backend.app.main import app


def test_declared_cost_scope_distinguishes_missing_from_zero():
    result = evaluate_financial_plan({'currency': 'USD', 'costs': {'tuition': 10000, 'living': 0}})
    assert result['cost_scope'] == 'partial_declared_costs'
    assert result['omitted_cost_components'] == ['travel', 'insurance', 'other']
    assert result['total_cost'] == '10000.00'
    complete = evaluate_financial_plan({'currency': 'USD', 'costs': dict(tuition=10000, living=0, travel=0, insurance=0, other=0)})
    assert complete['cost_scope'] == 'all_components_user_declared'
    assert not complete['omitted_cost_components']


def test_exact_ranking_agrees_with_sensitivity_when_display_scores_tie():
    out = compare_decision_options({'currency': 'USD', 'options': [
        {'id': 'A', 'academic_fit': '80.001', 'costs': {'tuition': 100}},
        {'id': 'Z', 'academic_fit': '80.002', 'costs': {'tuition': 100}},
    ]})
    ranking = out['rankings_current_awards']['academic']
    assert ranking[0]['score'] == ranking[1]['score']
    assert [r['id'] for r in ranking] == ['Z', 'A']
    assert out['sensitivity_current_awards'][-1]['winner_ids'] == ['Z']
    assert out['sensitivity_current_awards'][-1]['ranking'] == ['Z', 'A']


def test_api_comparison_preserves_restricted_prospective_funding_and_missing_costs():
    client = TestClient(app)
    payload = {'currency': 'AUD', 'personal_budget': 1000, 'options': [
        {'id': 'A', 'academic_fit': 80, 'costs': {'tuition': 10000, 'living': 5000},
         'funding': [{'id': 'griffith_guprs', 'amount': 9000, 'component': 'living', 'status': 'prospective'}]},
        {'id': 'B', 'academic_fit': 75, 'costs': {'tuition': 8000, 'living': 5000}},
    ]}
    response = client.post('/api/verified/decision-comparison', json=payload)
    assert response.status_code == 200
    row = response.json()['alternatives'][0]
    assert row['omitted_cost_components'] == ['travel', 'insurance', 'other']
    assert row['current']['remaining_gap'] == '14000.00'
    assert row['hypothetical']['remaining_gap'] == '9000.00'
    payload['options'][0]['funding'][0]['component'] = 'all'
    assert client.post('/api/verified/decision-comparison', json=payload).status_code == 422
