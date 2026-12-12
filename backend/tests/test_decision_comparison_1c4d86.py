import copy

import pytest
from fastapi.testclient import TestClient

from backend.app.decision_comparison import DecisionComparisonError, compare_decision_options
from backend.app.main import app


def payload():
    return {'currency': 'USD', 'personal_budget': '2000', 'weights': {'academic': 0.5},
            'options': [
                {'id': 'A', 'costs': {'tuition': 10000}, 'academic_fit': 90},
                {'id': 'B', 'costs': {'tuition': 5000}, 'academic_fit': 60},
            ]}


def test_preset_rankings_finance_vs_academics():
    out = compare_decision_options(payload())
    assert out['rankings_current_awards']['financial'][0]['id'] == 'B'
    assert out['rankings_current_awards']['academic'][0]['id'] == 'A'
    assert out['rankings_current_awards']['balanced'][0]['id'] == 'A'
    assert out['sensitivity_winner_changes'] is True
    assert len(out['sensitivity_current_awards']) == 11
    assert out['eligible_or_awarded_by_scholarpath'] is False


def test_hypothetical_separate_from_current():
    p = payload()
    p['options'][0]['funding'] = [{'id': 'grant', 'amount': 10000, 'component': 'tuition', 'status': 'prospective'}]
    out = compare_decision_options(p)
    assert out['rankings_current_awards']['financial'][0]['id'] == 'B'
    assert out['rankings_hypothetical_prospective']['financial'][0]['id'] == 'A'
    assert out['alternatives'][0]['current']['remaining_gap'] == '8000.00'
    assert out['alternatives'][0]['hypothetical']['remaining_gap'] == '0.00'


def test_duplicate_cost_scope_and_weight_validation():
    bad_cases = [
        lambda p: p['options'][1].update(id='A'),
        lambda p: p.update(weights={'academic': 2}),
        lambda p: p.update(weights={'academic': True}),
        lambda p: p['options'][0].update(academic_fit=None),
        lambda p: p['options'][0].update(academic_fit=101),
        lambda p: p.update(currency='US'),
        lambda p: p['options'][1].update(costs={'tuition': 'NaN'}),
        lambda p: p['options'][1].update(costs={'tuition': 0}),
        lambda p: p.update(options=p['options'][:1]),
        lambda p: p.update(options=p['options'] * 11),
    ]
    for mutate in bad_cases:
        p = copy.deepcopy(payload())
        mutate(p)
        with pytest.raises((DecisionComparisonError, ValueError)):
            compare_decision_options(p)


def test_tied_results_stable_id_sort_and_exposes_tie():
    p = payload()
    p['options'] = [
        {'id': 'B', 'costs': {'tuition': 5000}, 'academic_fit': 50},
        {'id': 'A', 'costs': {'tuition': 5000}, 'academic_fit': 50},
    ]
    out = compare_decision_options(p)
    assert [r['id'] for r in out['rankings_current_awards']['balanced']] == ['A', 'B']
    assert out['sensitivity_current_awards'][0]['winner_ids'] == ['A', 'B']


def test_prolog_eligibility_not_called_and_catalog_unchanged(monkeypatch):
    from backend.app.verified_catalog import get_verified_scholarships
    before = get_verified_scholarships()
    out = compare_decision_options(payload())
    assert out['scope'] == 'EXPLORATORY_USER_ENTERED_MCDM_NOT_PROLOG_ELIGIBILITY'
    assert get_verified_scholarships() == before
    assert len(before) == 54


def test_endpoint_roundtrip_and_validation():
    client = TestClient(app)
    result = client.post('/api/verified/decision-comparison', json=payload())
    assert result.status_code == 200
    assert result.json()['rankings_current_awards']['academic'][0]['id'] == 'A'
    assert client.post('/api/verified/decision-comparison', json={}).status_code == 422


def test_currency_and_user_budget_same_across_alternatives():
    out = compare_decision_options(payload())
    assert out['currency'] == 'USD'
    assert out['alternatives'][0]['current']['personal_budget_used'] == '2000.00'
    assert out['alternatives'][1]['current']['personal_budget_used'] == '2000.00'


def test_pareto_dominance_and_tradeoffs():
    out = compare_decision_options(payload())
    # A has higher academic fit; B has smaller financial gap: both non-dominated.
    assert out['pareto_current_awards'] == ['A', 'B']
    p = payload()
    p['options'][0]['academic_fit'] = 50
    # B is now both cheaper and academically better.
    assert compare_decision_options(p)['pareto_current_awards'] == ['B']


def test_pareto_tied_alternatives_both_retained():
    p = payload()
    p['options'][0]['costs'] = {'tuition': 5000}
    p['options'][0]['academic_fit'] = 60
    assert compare_decision_options(p)['pareto_current_awards'] == ['A', 'B']
