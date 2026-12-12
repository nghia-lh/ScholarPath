"""Source-specific Griffith tuition-only and no double-discount assumptions."""
import pytest

from backend.app.financial_feasibility import FinancialPlanError, evaluate_financial_plan

MERIT = "griffith_international_academic_merit"
VC = "griffith_vice_chancellor_international"


def payload(funding, mode="unverified"):
    return {"currency": "AUD", "costs": {"tuition": "20000", "living": "12000"},
            "personal_budget": "0", "funding": funding, "stacking_assumption": mode}


def award(sid, amount, component="tuition", status="prospective"):
    return {"id": sid, "amount": amount, "component": component, "status": status}


@pytest.mark.parametrize('sid', [MERIT, VC])
def test_official_griffith_award_tuition_only(sid):
    for forbidden in ('all', 'living', 'travel', 'insurance', 'other'):
        with pytest.raises(FinancialPlanError, match='tuition-only'):
            evaluate_financial_plan(payload([award(sid, '1000', forbidden)]))
    result = evaluate_financial_plan(payload([award(sid, '1000')]))
    allocations = result['hypothetical_including_prospective_awards']['awards'][0]['component_allocation']
    assert allocations == {'tuition': '1000.00'}
    assert result['eligible_or_awarded_by_scholarpath'] is False


def test_griffith_two_awards_never_assumed_stackable():
    entries = [award(MERIT, '4000'), award(VC, '10000')]
    with pytest.raises(FinancialPlanError, match='cannot be stacked'):
        evaluate_financial_plan(payload(entries, 'assume_permitted'))
    result = evaluate_financial_plan(payload(entries, 'unverified'))
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '22000.00'
    assert len(result['hypothetical_including_prospective_awards']['awards']) == 1


def test_unrelated_awards_preserve_existing_scenario_behavior():
    entries = [award('user-entered-funding-a', '4000', 'tuition'),
               award('user-entered-funding-b', '2000', 'living')]
    result = evaluate_financial_plan(payload(entries, 'assume_permitted'))
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '26000.00'
    assert result['eligible_or_awarded_by_scholarpath'] is False
