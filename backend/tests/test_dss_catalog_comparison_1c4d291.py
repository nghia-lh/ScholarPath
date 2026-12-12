"""Regression coverage for scenario-specific decision support (not eligibility)."""
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.decision_comparison import compare_decision_options
from backend.app.financial_feasibility import evaluate_financial_plan, FinancialPlanError


def scenario():
    return {'currency': 'AUD', 'personal_budget': 2000, 'options': [
        {'id': 'A', 'academic_fit': 90, 'costs': {'tuition': 10000, 'living': 5000},
         'funding': [{'id': 'monash_graduate_scholarship', 'amount': 5000,
                      'component': 'living', 'status': 'prospective'}]},
        {'id': 'B', 'academic_fit': 60, 'costs': {'tuition': 5000, 'living': 5000}},
    ]}


def test_sensitivity_tracks_each_funding_scenario():
    result = compare_decision_options(scenario())
    assert result['sensitivity_current_awards'][0]['winner_ids'] == ['B']
    assert result['sensitivity_hypothetical_prospective'][0]['winner_ids'] == ['A']
    for name, key in [('current_awards', 'sensitivity_current_awards'),
                      ('hypothetical_prospective', 'sensitivity_hypothetical_prospective')]:
        sweep = result[key]
        assert len(sweep) == 11
        assert sweep[0]['ranking'] == [r['id'] for r in result['rankings_' + name]['financial']]
        assert sweep[5]['ranking'] == [r['id'] for r in result['rankings_' + name]['balanced']]
        assert sweep[-1]['ranking'] == [r['id'] for r in result['rankings_' + name]['academic']]
    assert result['sensitivity_winner_changes'] is True
    assert result['sensitivity_hypothetical_winner_changes'] is False
    assert result['eligible_or_awarded_by_scholarpath'] is False


def test_awarded_user_reported_is_counted_in_both_scenarios_api():
    payload = scenario()
    payload['options'][0]['funding'][0]['status'] = 'awarded'
    result = TestClient(app).post('/api/verified/decision-comparison', json=payload)
    assert result.status_code == 200
    data = result.json()
    assert data['alternatives'][0]['current']['remaining_gap'] == '8000.00'
    assert data['rankings_current_awards'] == data['rankings_hypothetical_prospective']
    assert data['sensitivity_current_awards'] == data['sensitivity_hypothetical_prospective']


def test_cost_scope_distinguishes_partial_matching_and_mismatching_costs():
    payload = scenario()
    result = compare_decision_options(payload)
    assert result['same_declared_cost_scope'] is True
    assert result['complete_declared_cost_scope'] is False
    payload['options'][1]['costs']['travel'] = 0
    result = compare_decision_options(payload)
    assert result['same_declared_cost_scope'] is False
    assert any('not like-for-like' in text for text in result['warnings'])
    for option in payload['options']:
        option['costs'].update(travel=0, insurance=0, other=0)
    result = compare_decision_options(payload)
    assert result['same_declared_cost_scope'] is True
    assert result['complete_declared_cost_scope'] is True


@pytest.mark.parametrize('component', ['all', 'living', 'travel', 'insurance', 'other'])
def test_mits_cannot_be_used_as_cash_or_living_support(component):
    with pytest.raises(FinancialPlanError, match='MITS'):
        evaluate_financial_plan({'currency': 'AUD', 'costs': {'tuition': 1000, 'living': 1000},
            'funding': [{'id': 'monash_international_tuition_scholarship', 'amount': 1000,
                         'component': component, 'status': 'prospective'}]})


def test_mits_tuition_does_not_spill_into_living_and_is_not_guaranteed():
    result = evaluate_financial_plan({'currency': 'AUD', 'costs': {'tuition': 1000, 'living': 1000},
        'funding': [{'id': 'monash_international_tuition_scholarship', 'amount': 1500,
                     'component': 'tuition', 'status': 'prospective'}]})
    assert result['current_awards_user_reported']['remaining_gap'] == '2000.00'
    hypothetical = result['hypothetical_including_prospective_awards']
    assert hypothetical['remaining_gap'] == '1000.00'
    assert hypothetical['awards'][0]['unused'] == '500.00'
    assert result['eligible_or_awarded_by_scholarpath'] is False
