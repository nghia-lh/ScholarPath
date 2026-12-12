import pytest
from fastapi.testclient import TestClient

from backend.app.financial_feasibility import FinancialPlanError, evaluate_financial_plan
from backend.app.main import app


def request(**updates):
    result = dict(currency='USD', costs={'tuition': 10000, 'living': 5000},
                  personal_budget=2000, funding=[])
    result.update(updates)
    return result


def test_self_funded_no_award():
    out = evaluate_financial_plan(request())
    assert out['current_awards_user_reported']['remaining_gap'] == '13000.00'
    assert out['hypothetical_including_prospective_awards']['remaining_gap'] == '13000.00'
    assert out['eligible_or_awarded_by_scholarpath'] is False


def test_prospective_never_counts_as_current_award():
    out = evaluate_financial_plan(request(funding=[dict(id='grant', amount=10000, status='prospective', component='tuition')]))
    assert out['current_awards_user_reported']['remaining_gap'] == '13000.00'
    assert out['hypothetical_including_prospective_awards']['remaining_gap'] == '3000.00'


def test_tuition_only_award_cannot_pay_living():
    out = evaluate_financial_plan(request(funding=[dict(id='tuition-waiver', amount=20000, status='awarded', component='tuition')]))
    assert out['current_awards_user_reported']['remaining_gap'] == '3000.00'
    assert out['current_awards_user_reported']['awards'][0]['unused'] == '10000.00'


def test_unknown_stacking_uses_only_one_award():
    grants = [dict(id=x, status='awarded', amount=6000, component='tuition') for x in ('a', 'b')]
    out = evaluate_financial_plan(request(funding=grants))
    assert out['current_awards_user_reported']['remaining_gap'] == '7000.00'
    assert out['stacking_not_verified'] is True


def test_assumed_stacking_caps_components_and_explains_assumption():
    grants = [dict(id=x, status='awarded', amount=7000, component='tuition') for x in ('a', 'b')]
    out = evaluate_financial_plan(request(funding=grants, stacking_assumption='assume_permitted'))
    assert out['current_awards_user_reported']['remaining_gap'] == '3000.00'
    assert sum(float(o['applied']) for o in out['current_awards_user_reported']['awards']) == 10000
    assert 'USER ASSUMPTION' in out['warnings'][2]


def test_restricted_before_unrestricted_no_double_count():
    grants = [dict(id='z', status='awarded', amount=10000, component='tuition'),
              dict(id='a', status='awarded', amount=5000, component='all')]
    out = evaluate_financial_plan(request(funding=grants, stacking_assumption='assume_permitted'))
    assert out['current_awards_user_reported']['remaining_gap'] == '0.00'
    assert out['current_awards_user_reported']['personal_budget_unused'] == '2000.00'


@pytest.mark.parametrize('change', [
    {'currency': 'US'}, {'costs': {'unknown': 100}}, {'costs': {'tuition': -1}},
    {'costs': {'tuition': 'NaN'}}, {'costs': {'tuition': 'Infinity'}},
    {'costs': {'tuition': 0}}, {'personal_budget': -2},
    {'funding': [{'id': 'x', 'amount': 100, 'status': 'promised'}]},
    {'funding': [{'id': 'x', 'amount': 100, 'status': 'awarded', 'component': 'housing'}]},
    {'funding': [{'id': 'x', 'amount': 2, 'status': 'awarded'},
                 {'id': 'x', 'amount': 1, 'status': 'awarded'}]},
    {'stacking_assumption': 'verified'},
    {'costs': {'tuition': True}},
    {'costs': {'tuition': '0.001'}},
])
def test_invalid_money_or_policy_is_rejected(change):
    with pytest.raises(FinancialPlanError):
        evaluate_financial_plan(request(**change))


def test_api_roundtrip_without_swipl():
    response = TestClient(app).post('/api/verified/financial-feasibility', json=request())
    assert response.status_code == 200
    assert response.json()['current_awards_user_reported']['remaining_gap'] == '13000.00'
    assert TestClient(app).post('/api/verified/financial-feasibility', json=request(currency='US')).status_code == 422


def test_catalog_is_unmodified_and_eligibility_unasserted():
    from backend.app.verified_catalog import get_verified_scholarships
    before = get_verified_scholarships()
    evaluate_financial_plan(request(funding=[dict(id='made-up', amount=2000, status='prospective')]))
    assert before == get_verified_scholarships()
    assert len(before) == 54
