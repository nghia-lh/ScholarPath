"""Focused evidence and funding guards for five existing Research MVP policies.

Only official observation metadata is added; no synthetic eligibility
requirements, automatic release or change to the SWI-Prolog rule engine.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.financial_feasibility import FinancialPlanError, evaluate_financial_plan
from backend.app import verified_catalog

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = (
    'oxford_clarendon_scholarship', 'nus_research_scholarship',
    'nus_asean_research_scholarship', 'monash_graduate_scholarship',
    'melbourne_graduate_research_2026_review',
)


def _plan(ids, mode='assume_permitted'):
    return {
        'currency': 'SGD',
        'costs': {'tuition': 30000, 'living': 40000},
        'personal_budget': 0,
        'funding': [
            {'id': sid, 'status': 'prospective', 'component': 'living', 'amount': 10000}
            for sid in ids
        ],
        'stacking_assumption': mode,
    }


@pytest.mark.parametrize('sid', ['nus_research_scholarship', 'nus_asean_research_scholarship'])
def test_nus_research_scholarship_stacking_needs_real_approval(sid):
    with pytest.raises(FinancialPlanError, match='prior university approval'):
        evaluate_financial_plan(_plan([sid, 'another_living_award']))


@pytest.mark.parametrize('sid', ['nus_research_scholarship', 'nus_asean_research_scholarship'])
def test_nus_single_award_financial_scenario_is_not_eligibility(sid):
    result = evaluate_financial_plan(_plan([sid]))
    assert result['eligible_or_awarded_by_scholarpath'] is False
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '60000.00'


def test_unverified_combinations_use_conservative_single_award_assumption():
    result = evaluate_financial_plan(_plan(['nus_research_scholarship', 'another_award'], 'unverified'))
    assert result['stacking_not_verified'] is True
    assert result['hypothetical_including_prospective_awards']['remaining_gap'] == '60000.00'


def test_source_reverification_never_opens_release_or_modifies_rules():
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    catalog = {s['id']: s for s in verified_catalog.get_verified_scholarships()}
    for sid in RESEARCH:
        assert reviews[sid]['automated_eligibility_allowed'] is False
        assert catalog[sid]['verification']['eligibility_automation_ready'] is False
        assert catalog[sid].get('eligibility_rules') in (None, [])
        item = reviews[sid]['policy_family_reviews']['official_reverification_1c4d241']
        assert item['catalog_wide_release'] is False
        assert item['not_an_eligibility_rule_tree'] is True
        assert item['eligibility_remains_exclusively_prolog'] is True
        assert item['verified_source_url'] == catalog[sid]['official_scholarship_url']
        assert item['remaining_for_catalog_release']


def test_nus_funding_term_year_and_renewal_grounded():
    catalog = {s['id']: s for s in verified_catalog.get_verified_scholarships()}
    for sid in ('nus_research_scholarship', 'nus_asean_research_scholarship'):
        terms = catalog[sid]['funding_details']
        assert terms['stipend']['effective_from'] == '2026-01-01'
        assert terms['award_duration']['initial_tenure_months'] == 12
        assert terms['award_duration']['renewal_interval'] == 'semester_subject_to_progress_and_discretion'
        assert terms['application_availability'] == 'faculty_specific_deadlines_not_checked'
