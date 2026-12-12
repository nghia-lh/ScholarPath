"""NUS scholarship funding scenarios must not invent permission to combine awards."""
from __future__ import annotations

import pytest
from backend.app.financial_feasibility import (
    FinancialPlanError, evaluate_financial_plan, NUS_FRESHMEN_SCHOLARSHIPS,
)

NUS = sorted(NUS_FRESHMEN_SCHOLARSHIPS)


def plan(offers, assumption='unverified'):
    return evaluate_financial_plan({
        'currency':'SGD', 'costs':{'tuition':'30000', 'living':'15000'},
        'personal_budget':'1000', 'funding':offers,
        'stacking_assumption':assumption,
    })


def offer(name, amount='8000', status='prospective', component='tuition'):
    return {'id':name, 'amount':amount, 'status':status, 'component':component}


@pytest.mark.parametrize('nus_id', NUS)
def test_known_nus_concurrent_funding_is_not_approved_by_hypothetical_toggle(nus_id):
    with pytest.raises(FinancialPlanError, match='NUS freshmen scholarship stacking'):
        plan([offer(nus_id), offer('unverified_external_fellowship')], 'assume_permitted')
    with pytest.raises(FinancialPlanError, match='NUS freshmen scholarship stacking'):
        plan([offer(nus_id, status='awarded'), offer('other', status='awarded')], 'assume_permitted')


def test_nus_asean_and_international_are_not_automatically_stacked():
    with pytest.raises(FinancialPlanError, match='NUS freshmen'):
        plan([offer('nus_asean_undergraduate'), offer('nus_international_undergraduate')], 'assume_permitted')


def test_unverified_mode_uses_only_best_single_award_even_with_nus():
    result = plan([offer('nus_science_technology_undergraduate', '10000'),
                   offer('some_external_award', '9000')], 'unverified')
    assert result['stacking_assumption'] == 'unverified'
    assert result['eligible_or_awarded_by_scholarpath'] is False
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '34000.00'
    assert result['prospective_award_count'] == 2


def test_nus_awarded_vs_prospective_remain_separate():
    result = plan([offer('nus_international_undergraduate', '5000')])
    assert result['current_awards_user_reported']['remaining_gap'] == '44000.00'
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '39000.00'
    assert result['eligible_or_awarded_by_scholarpath'] is False


def test_unrelated_scenarios_are_not_newly_blocked():
    result = plan([offer('external_a','1000'), offer('external_b','2000')], 'assume_permitted')
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '41000.00'
