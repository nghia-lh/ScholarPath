"""Research funding packages must not be transformed into unrestricted cash.

Test inputs are explicitly hypothetical; these are NOT reported scholarship
rates, recipient amounts or official offers. Eligibility remains SWI-Prolog.
"""
import pytest
from backend.app.financial_feasibility import FinancialPlanError, evaluate_financial_plan


def plan(award, costs=None):
    return evaluate_financial_plan({
        'currency': 'SGD', 'costs': costs or {'tuition': 11000, 'living': 8000, 'travel': 900},
        'personal_budget': 0, 'funding': [award],
    })


def composite(name, amounts, **extras):
    return {'id': name, 'status': 'prospective', 'component_amounts': amounts, **extras}


@pytest.mark.parametrize('award_id', [
    'nus_research_scholarship', 'nus_asean_research_scholarship',
    'oxford_clarendon_scholarship'])
def test_verified_tuition_and_stipend_have_separate_allocation(award_id):
    result = plan(composite(award_id, {'tuition': 12000, 'living': 10000}))
    actual = result['hypothetical_including_prospective_awards']
    assert actual['awards'][0]['component_allocation'] == {'tuition': '11000.00', 'living': '8000.00'}
    assert actual['awards'][0]['unused'] == '3000.00'
    assert actual['remaining_gap'] == '900.00'  # travel is not covered
    assert result['current_awards_user_reported']['remaining_gap'] == '19900.00'
    assert result['eligible_or_awarded_by_scholarpath'] is False


def test_melbourne_composite_requires_named_stipend_package():
    award = composite('melbourne_graduate_research_2026_review',
                      {'tuition': 11000, 'living': 8000}, package_option='stipend_and_fee_offset')
    result = plan(award)
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '900.00'
    for bad in ({}, {'package_option': 'fee_offset_only'}):
        with pytest.raises(FinancialPlanError):
            plan(composite('melbourne_graduate_research_2026_review',
                           {'tuition': 11000, 'living': 8000}, **bad))
    with pytest.raises(FinancialPlanError):
        plan(composite('melbourne_graduate_research_2026_review',
                       {'tuition': 11000}, package_option='stipend_and_fee_offset'))


def test_composite_cannot_be_used_as_fictitious_unrestricted_funding():
    with pytest.raises(FinancialPlanError):
        plan(composite('unreviewed_scholarship', {'tuition': 12000, 'living': 8000}))
    with pytest.raises(FinancialPlanError):
        plan(composite('monash_graduate_scholarship', {'tuition': 12000, 'living': 8000}))
    with pytest.raises(FinancialPlanError):
        plan(composite('nus_research_scholarship', {'tuition': 12000, 'living': 8000}, amount=20000))
    with pytest.raises(FinancialPlanError):
        plan(composite('nus_research_scholarship', {'tuition': 12000, 'living': 8000}, component='all'))


@pytest.mark.parametrize('bad', [float('nan'), -2, 1.235, 'NaN', None, True])
def test_composite_amounts_must_be_valid_user_amounts(bad):
    with pytest.raises(FinancialPlanError):
        plan(composite('nus_research_scholarship', {'tuition': bad, 'living': 3000}))


def test_research_stacking_policy_still_blocks_unverified_combination():
    with pytest.raises(FinancialPlanError, match='NUS research scholarships'):
        evaluate_financial_plan({
            'currency': 'SGD', 'costs': {'tuition': 10000, 'living': 10000},
            'personal_budget': 0, 'stacking_assumption': 'assume_permitted',
            'funding': [
                composite('nus_research_scholarship', {'tuition': 10000, 'living': 3000}),
                {'id': 'external_award', 'status': 'prospective', 'component': 'living', 'amount': 1000},
            ],
        })


def test_api_composite_roundtrip_without_award_inference():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    client = TestClient(app)
    payload = {'currency': 'SGD', 'costs': {'tuition': 11000, 'living': 8000, 'travel': 900},
               'personal_budget': 0,
               'funding': [composite('nus_research_scholarship',
                                     {'tuition': 11000, 'living': 8000})]}
    res = client.post('/api/verified/financial-feasibility', json=payload)
    assert res.status_code == 200
    body = res.json()
    assert body['hypothetical_including_prospective_awards']['remaining_gap'] == '900.00'
    assert body['current_awards_user_reported']['remaining_gap'] == '19900.00'
    assert body['eligible_or_awarded_by_scholarpath'] is False
    payload['funding'][0]['component_amounts'] = {'tuition': -1, 'living': 8000}
    assert client.post('/api/verified/financial-feasibility', json=payload).status_code == 422


def test_composite_fails_closed_if_verified_funding_package_disappears(monkeypatch):
    from backend.app import verified_catalog
    from copy import deepcopy
    real_get = verified_catalog.get_verified_scholarships
    def modified():
        records = deepcopy(real_get())
        row = next(r for r in records if r['id'] == 'nus_research_scholarship')
        row['funding_details']['stipend'] = None
        return records
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', modified)
    with pytest.raises(FinancialPlanError, match='not verified'):
        plan(composite('nus_research_scholarship', {'tuition': 11000, 'living': 8000}))


def test_alternative_melbourne_package_cannot_silently_become_stipend(monkeypatch):
    from backend.app import verified_catalog
    from copy import deepcopy
    real_get = verified_catalog.get_verified_scholarships
    def modified():
        records = deepcopy(real_get())
        row = next(r for r in records if r['id'] == 'melbourne_graduate_research_2026_review')
        row['funding_details']['award_options'] = [
            o for o in row['funding_details']['award_options']
            if o['option_id'] != 'stipend_and_fee_offset'
        ]
        return records
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', modified)
    with pytest.raises(FinancialPlanError, match='not verified'):
        plan(composite('melbourne_graduate_research_2026_review',
                       {'tuition': 11000, 'living': 8000},
                       package_option='stipend_and_fee_offset'))
