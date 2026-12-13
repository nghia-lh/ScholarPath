"""2027 Griffith Research finance: prevent source-inconsistent cross-component spending."""
import pytest
from fastapi.testclient import TestClient

from backend.app.decision_comparison import compare_decision_options
from backend.app.financial_feasibility import FinancialPlanError, evaluate_financial_plan
from backend.app.main import app

GUPRS = 'griffith_guprs'
GUIPRS = 'griffith_guiprs'


def _offer(sid, component, amount='38500', status='prospective'):
    return {'id': sid, 'component': component, 'amount': amount, 'status': status}


def _plan(funding, mode='unverified'):
    return {
        'currency': 'AUD', 'costs': {'tuition': '40000', 'living': '40000'},
        'personal_budget': '0', 'funding': funding, 'stacking_assumption': mode,
    }


@pytest.mark.parametrize('sid,allowed', [(GUPRS, 'living'), (GUIPRS, 'tuition')])
@pytest.mark.parametrize('component', ['all', 'tuition', 'living', 'travel', 'insurance', 'other'])
def test_official_research_awards_must_be_component_scoped(sid, allowed, component):
    if component != allowed:
        with pytest.raises(FinancialPlanError, match=('living-cost stipend' if sid == GUPRS else 'tuition fee offset')):
            evaluate_financial_plan(_plan([_offer(sid, component)]))
    else:
        result = evaluate_financial_plan(_plan([_offer(sid, component)]))
        alloc = result['hypothetical_including_prospective_awards']['awards'][0]['component_allocation']
        assert alloc == {allowed: '38500.00'}
        assert result['current_awards_user_reported']['remaining_gap'] == '80000.00'
        assert result['eligible_or_awarded_by_scholarpath'] is False


def test_guprs_cannot_erase_tuition_and_guiprs_cannot_erase_living():
    result = evaluate_financial_plan(_plan([_offer(GUPRS, 'living', '50000')]))
    hypot = result['hypothetical_including_prospective_awards']
    assert hypot['cost_remaining_by_component']['tuition'] == '40000.00'
    assert hypot['cost_remaining_by_component']['living'] == '0.00'
    assert hypot['awards'][0]['unused'] == '10000.00'
    result = evaluate_financial_plan(_plan([_offer(GUIPRS, 'tuition', '50000')]))
    hypot = result['hypothetical_including_prospective_awards']
    assert hypot['cost_remaining_by_component']['tuition'] == '0.00'
    assert hypot['cost_remaining_by_component']['living'] == '40000.00'


def test_guprs_guiprs_pairing_is_only_user_assumed_not_verified():
    offers = [_offer(GUPRS, 'living'), _offer(GUIPRS, 'tuition', '40000')]
    base = evaluate_financial_plan(_plan(offers))
    assert len(base['hypothetical_including_prospective_awards']['awards']) == 1
    assert base['hypothetical_including_prospective_awards']['remaining_gap'] == '40000.00'
    assumed = evaluate_financial_plan(_plan(offers, mode='assume_permitted'))
    assert assumed['hypothetical_including_prospective_awards']['remaining_gap'] == '1500.00'
    assert 'USER ASSUMPTION' in assumed['warnings'][2]
    assert assumed['stacking_not_verified'] is True


def test_decision_comparison_and_api_share_financial_component_validation():
    bad = _plan([_offer(GUPRS, 'all')])
    response = TestClient(app).post('/api/verified/financial-feasibility', json=bad)
    assert response.status_code == 422
    with pytest.raises(FinancialPlanError, match='living-cost stipend'):
        compare_decision_options({
            'currency': 'AUD', 'personal_budget': '0',
            'options': [
                {'id': 'a', 'academic_fit': 75, 'costs': bad['costs'], 'funding': bad['funding']},
                {'id': 'b', 'academic_fit': 85, 'costs': bad['costs'], 'funding': []},
            ],
        })


def test_no_change_to_unrelated_hypothetical_grants():
    result = evaluate_financial_plan(_plan([_offer('private-grant', 'all', '50000')]))
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '30000.00'


def test_financial_planner_uses_same_official_id_scope_as_backend():
    from pathlib import Path
    ui = (Path(__file__).resolve().parents[2] /
          'frontend/src/components/scholarships/FinancialPlanner.tsx').read_text()
    assert 'griffith_guprs: "living"' in ui
    assert 'griffith_guiprs: "tuition"' in ui
    assert 'component: defaultComponent(scholarshipId)' in ui
    assert 'officialComponent(id.trim()) ?? "all"' in ui
    assert 'disabled={officialComponent(offer.id) !== null}' in ui
    assert 'component: defaultComponent(e.target.value)' in ui
    assert 'GUPRS is a living-cost stipend' in ui
