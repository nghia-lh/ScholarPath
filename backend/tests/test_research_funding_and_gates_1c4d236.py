"""Regression: research funding cannot imply a different award package."""
import copy
import pytest

from backend.app.financial_feasibility import FinancialPlanError, evaluate_financial_plan
from scripts.audit_remaining_research_1c4d236 import TARGETS, audit
from backend.app import verified_catalog


def plan(sid, component, status='prospective'):
    return {'currency': 'AUD',
            'costs': {'tuition': 50000, 'living': 35000},
            'personal_budget': 0,
            'funding': [{'id': sid, 'status': status, 'component': component, 'amount': 20000}]}


@pytest.mark.parametrize('component', ['tuition', 'travel', 'insurance', 'other', 'all'])
def test_monash_stipend_never_pays_non_living(component):
    with pytest.raises(FinancialPlanError, match='living stipend'):
        evaluate_financial_plan(plan(TARGETS[0], component))


def test_monash_stipend_financial_only_not_award():
    output = evaluate_financial_plan(plan(TARGETS[0], 'living'))
    assert output['eligible_or_awarded_by_scholarpath'] is False
    assert output['current_awards_user_reported']['remaining_after_awards'] == '85000.00'
    hypothetical = output['hypothetical_including_prospective_awards']
    assert hypothetical['cost_remaining_by_component']['tuition'] == '50000.00'
    assert hypothetical['cost_remaining_by_component']['living'] == '15000.00'


@pytest.mark.parametrize('component', ['all', 'travel', 'insurance', 'other'])
def test_melbourne_alternative_package_is_not_unrestricted(component):
    with pytest.raises(FinancialPlanError, match='alternative fee-offset-only'):
        evaluate_financial_plan(plan(TARGETS[1], component))


@pytest.mark.parametrize('component', ['tuition', 'living'])
def test_melbourne_explicit_single_component_only(component):
    out = evaluate_financial_plan(plan(TARGETS[1], component))
    hypothetical = out['hypothetical_including_prospective_awards']
    other = 'tuition' if component == 'living' else 'living'
    assert hypothetical['cost_remaining_by_component'][other] == ('50000.00' if other == 'tuition' else '35000.00')
    assert out['eligible_or_awarded_by_scholarpath'] is False


def test_research_preflight_detects_real_open_gates():
    result = audit()
    assert result['valid'] is True
    assert [r['id'] for r in result['rows']] == list(TARGETS)
    assert all(not row['catalog_released'] for row in result['rows'])
    assert all(row['missing_release_gates'] for row in result['rows'])
    assert all(row['reviewed_leaf_count'] >= 3 for row in result['rows'])
    assert result['released_by_this_audit'] is False


def test_preflight_rejects_fake_unreviewed_activation():
    rows = copy.deepcopy(verified_catalog.get_verified_scholarships())
    next(x for x in rows if x['id'] == TARGETS[0])['verification']['eligibility_automation_ready'] = True
    result = audit(catalog=rows)
    assert not result['valid']
    assert any('inconsistent release flags' in e for e in result['errors'])


def test_preflight_rejects_lost_official_source():
    rows = copy.deepcopy(verified_catalog.get_verified_sources())
    next(x for x in rows if x['id'] == 'src_monash_graduate_scholarship')['url'] = 'https://example.com'
    result = audit(sources=rows)
    assert not result['valid']
    assert any('source reference mismatch' in e for e in result['errors'])
