"""Bristol 2027/28 Think Big tuition discounts: finance arithmetic, not award decisions."""
import pytest
from backend.app.financial_feasibility import FinancialPlanError, evaluate_financial_plan

B = 'bristol_think_big_scholarship'
R = 'bristol_think_big_research_masters'

def calc(funding, mode='unverified'):
    return evaluate_financial_plan({
        'currency': 'GBP', 'costs': {'tuition': '18000', 'living': '12000'},
        'personal_budget': '2000', 'funding': funding, 'stacking_assumption': mode,
    })


def test_bristol_cannot_subsidize_living_with_tuition_award():
    with pytest.raises(FinancialPlanError, match='tuition-only'):
        calc([{'id': B, 'amount': 8000, 'component': 'all', 'status': 'prospective'}])
    with pytest.raises(FinancialPlanError, match='tuition-only'):
        calc([{'id': R, 'amount': 8000, 'component': 'living', 'status': 'awarded'}])


def test_bristol_prospective_not_awarded_and_tuition_cap():
    out = calc([{'id': B, 'amount': 25000, 'component': 'tuition', 'status': 'prospective'}])
    assert out['current_awards_user_reported']['remaining_gap'] == '28000.00'
    assert out['hypothetical_including_prospective_awards']['remaining_gap'] == '10000.00'
    assert out['hypothetical_including_prospective_awards']['awards'][0]['unused'] == '7000.00'
    assert out['eligible_or_awarded_by_scholarpath'] is False


def test_two_bristol_funding_ids_never_assumed_stackable():
    entries = [{'id': sid, 'amount': amount, 'component': 'tuition', 'status': 'prospective'}
               for sid, amount in ((B, 5000), (R, 7500))]
    with pytest.raises(FinancialPlanError, match='cannot be combined'):
        calc(entries, 'assume_permitted')
    res = calc(entries)
    applied = [x for x in res['hypothetical_including_prospective_awards']['awards'] if x['applied'] != '0.00']
    assert len(applied) <= 1
    assert res['stacking_not_verified'] is True


def test_bristol_nonstacking_does_not_reject_unrelated_independent_awards():
    rows = [{'id': B, 'amount': 5000, 'component': 'tuition', 'status': 'prospective'},
            {'id': 'independent-living-award', 'amount': 2500, 'component': 'living', 'status': 'prospective'}]
    assert calc(rows, 'assume_permitted')['hypothetical_including_prospective_awards']['remaining_gap'] == '20500.00'


def test_bristol_other_university_fee_discount_is_not_stackable():
    entries = [
        {'id': B, 'amount': 6500, 'component': 'tuition', 'status': 'prospective'},
        {'id': 'uob_other_tuition_discount', 'amount': 5000, 'component': 'tuition',
         'status': 'prospective', 'provider': 'university_of_bristol',
         'award_kind': 'tuition_discount'},
    ]
    with pytest.raises(FinancialPlanError, match='cannot be combined'):
        calc(entries, 'assume_permitted')
    # Unknown stacking defaults to safe best-single hypothetical.
    out = calc(entries)
    assert len(out['hypothetical_including_prospective_awards']['awards']) == 1


def test_bristol_alumni_discount_exception_is_hypothetical_not_a_guarantee():
    entries = [
        {'id': B, 'amount': 6500, 'component': 'tuition', 'status': 'prospective'},
        {'id': 'bristol_alumni_discount', 'amount': 1000, 'component': 'tuition',
         'status': 'prospective', 'provider': 'university_of_bristol',
         'award_kind': 'tuition_discount'},
    ]
    out = calc(entries, 'assume_permitted')
    assert out['hypothetical_including_prospective_awards']['remaining_gap'] == '20500.00'
    assert out['eligible_or_awarded_by_scholarpath'] is False
    assert out['stacking_not_verified'] is True
    with pytest.raises(FinancialPlanError, match='Alumni Discount'):
        calc([entries[0], {**entries[1], 'provider': 'external'}], 'assume_permitted')


def test_bristol_external_tuition_and_living_stipend_not_falsely_prohibited():
    entries = [
        {'id': B, 'amount': 6500, 'component': 'tuition', 'status': 'prospective'},
        {'id': 'external-partial-fee', 'amount': 1500, 'component': 'tuition',
         'status': 'prospective', 'provider': 'external', 'award_kind': 'tuition_discount'},
        {'id': 'uob-living-stipend', 'amount': 2000, 'component': 'living',
         'status': 'prospective', 'provider': 'university_of_bristol', 'award_kind': 'living_stipend'},
    ]
    out = calc(entries, 'assume_permitted')
    assert out['hypothetical_including_prospective_awards']['remaining_gap'] == '18000.00'
    assert out['eligible_or_awarded_by_scholarpath'] is False


def test_bristol_finance_rejects_unrecognized_policy_metadata():
    with pytest.raises(FinancialPlanError, match='provider'):
        calc([{'id': B, 'amount': 1000, 'component': 'tuition', 'status': 'prospective',
               'provider': 'bristol_maybe'}])
