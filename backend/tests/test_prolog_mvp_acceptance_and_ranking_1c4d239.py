"""Batch 239: Prolog provenance acceptance and exact MCDM winner checks."""
import shutil

import pytest

from scripts.demo_mvp_prolog_1c4d235 import (
    assert_mvp_prolog_provenance, run_nus_acceptance,
)
from backend.app.decision_comparison import compare_decision_options


def test_exact_sensitivity_winner_not_false_tie_after_rounding():
    report = compare_decision_options({
        'currency': 'USD', 'personal_budget': 0,
        'options': [
            {'id': 'A', 'costs': {'tuition': 1000}, 'academic_fit': 80.004},
            {'id': 'B', 'costs': {'tuition': 1000}, 'academic_fit': 80.003},
        ],
    })
    assert [x['score'] for x in report['rankings_current_awards']['academic']] == [80.0, 80.0]
    # Despite identical displayed scores the exact winner is A.
    assert report['sensitivity_current_awards'][-1]['winner_ids'] == ['A']
    assert report['sensitivity_current_awards'][0]['winner_ids'] == ['A', 'B']
    assert report['sensitivity_winner_changes'] is True


def test_acceptance_rejects_unproven_bounded_outcome():
    row = {'target_id': 'nus_research_scholarship', 'status': 'unknown',
           'evaluation_performed': False,
           'bounded_initial_scheme_eligibility': {
               'catalog_wide_release': False, 'status': 'eligible',
               'reasoning_engine': 'python', 'evaluation_performed': True,
               'conditions': [{'id': 'x'}]}}
    result = {'screened_count': 15,
              'released_catalog_wide_initial_policies_count': 10,
              'released_bounded_initial_policies_count': 5,
              'released_initial_policy_scopes_count': 15,
              'bounded_releases': [{'scholarship_id': 'nus_research_scholarship'}] + [{'scholarship_id': f'rest_{i}'} for i in range(4)],
              'results': [row] + [
                  ({'target_id': f'rest_{i}', 'status': 'unknown', 'evaluation_performed': False,
                    'bounded_initial_scheme_eligibility': {
                        'catalog_wide_release': False, 'status': 'unknown',
                        'evaluation_performed': False, 'reasoning_engine': 'not_evaluated'}}
                   if i < 4 else
                   {'target_id': f'rest_{i}', 'status': 'unknown', 'evaluation_performed': False})
                  for i in range(14)]}
    with pytest.raises(RuntimeError, match='Bounded Prolog'):
        assert_mvp_prolog_provenance(result)


def test_acceptance_rejects_non_evaluated_eligible():
    result = {'screened_count': 15,
              'released_catalog_wide_initial_policies_count': 10,
              'released_bounded_initial_policies_count': 5,
              'released_initial_policy_scopes_count': 15,
              'bounded_releases': [{'scholarship_id': f'scholarship_{i}'} for i in range(5)],
              'results': [
                  {'target_id': f'scholarship_{i}',
                   'status': 'eligible' if i == 0 else 'unknown',
                   'evaluation_performed': False} for i in range(15)]}
    with pytest.raises(RuntimeError, match='must remain UNKNOWN'):
        assert_mvp_prolog_provenance(result)


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_real_nus_three_valued_prolog_decisions_and_explanations():
    assert len(run_nus_acceptance()) == 6
