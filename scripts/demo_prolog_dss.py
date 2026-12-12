"""Run a *complete demonstrable* ScholarPath DSS case using existing engines.

This is an academic what-if example, not an application or scholarship award.
Monash has released published initial eligibility; award selection remains separate.
Eligibility status and explanations come ONLY from SWI-Prolog.  All financial
figures and academic-fit weights are explicitly fictional comparison inputs.
Run from the repository root: python3 -m scripts.demo_prolog_dss [--json]
"""
from __future__ import annotations

import argparse
import json
import shutil
from typing import Any

from backend.app.decision_comparison import compare_decision_options
from backend.app.profile_evaluator import MONASH_MERIT_FIELDS
from backend.app.staged_what_if import compare_verified_what_if
from backend.app.verified_partial_preview import _unresolved_staged_inputs
from backend.app.verified_catalog import get_verified_scholarships, get_verified_sources
from backend.app.verified_evaluation_service import evaluate_documented_target
from scripts.report_mvp_readiness import summarize

MONASH_ID = 'monash_international_merit_undergraduate'
NEGATIVE_MONASH_FIELDS = frozenset({
    'is_monash_merit_current_student',
    'is_monash_merit_australian_year12_student',
    'is_monash_merit_md_commencing',
    'is_monash_merit_pathway_programme',
    'is_monash_merit_transfer_applicant',
    'is_monash_merit_full_time_long_term_staff',
})


def example_profile(**changes: bool | None) -> dict[str, Any]:
    """Fictional, fully declared Monash inputs; NOT genuine applicant evidence."""
    claims = {field: field not in NEGATIVE_MONASH_FIELDS for field in MONASH_MERIT_FIELDS}
    if not set(changes).issubset(MONASH_MERIT_FIELDS):
        raise ValueError('Only existing source-scoped Monash claims are permitted')
    claims.update(changes)
    return {'degree_level': 'bachelor', 'is_full_time_study': True,
            'institutional_claims': {'monash_merit': claims}}


def _prolog_case(profile: dict[str, Any], expected: str) -> dict:
    award = next(a for a in get_verified_scholarships() if a['id'] == MONASH_ID)
    result = evaluate_documented_target(award, profile, 'scholarship', sources=get_verified_sources())
    assert result.get('evidence_audit', {}).get('evidence_status') == 'ready'
    assert result.get('reasoning_engine') == 'swi_prolog', 'SWI-Prolog required; never Python eligibility'
    assert result.get('evaluation_performed') is True
    assert result.get('status') == expected
    assert len(result.get('conditions') or []) == 11
    assert result.get('availability_checked') is False
    assert award['verification']['review_scope'].startswith('initial_substantive_eligibility')
    return result


def financial_example() -> dict:
    """Fictional *one-year* AUD comparison; award figures are prospective only."""
    response = compare_decision_options({
        'currency': 'AUD',
        'personal_budget': '10000',
        'weights': {'academic': 0.5},
        'options': [
            {'id': MONASH_ID, 'academic_fit': 90,
             'costs': {'tuition': '45000', 'living': '18000'},
             'funding': [{'id': 'monash-demo-prospective', 'amount': '15000',
                          'component': 'all', 'status': 'prospective'}]},
            {'id': 'griffith_vice_chancellor_international', 'academic_fit': 72,
             'costs': {'tuition': '36000', 'living': '18000'},
             'funding': [{'id': 'griffith_vice_chancellor_international',
                          'amount': '18000', 'component': 'tuition',
                          'status': 'prospective'}]},
        ],
    })
    assert response['eligible_or_awarded_by_scholarpath'] is False
    assert response['scope'] == 'EXPLORATORY_USER_ENTERED_MCDM_NOT_PROLOG_ELIGIBILITY'
    assert all(not row['current']['awards'] for row in response['alternatives'])
    assert response['rankings_current_awards']['financial'][0]['id'] == 'griffith_vice_chancellor_international'
    assert response['rankings_current_awards']['academic'][0]['id'] == MONASH_ID
    assert response['sensitivity_winner_changes'] is True
    return response


def run_demo() -> dict:
    if shutil.which('swipl') is None:
        raise RuntimeError('SWI-Prolog (swipl) is required; this demo never substitutes Python reasoning')
    readiness = summarize()
    assert len(readiness['completion_target_15']) == 15
    targeted = set(readiness['completion_target_15'])
    release_count = sum(
        not row['remaining_release_gates'] and not row['findings']
        for row in readiness['groups']['primary']['per_scholarship']
        if row['id'] in targeted
    )
    assert release_count >= 3, 'The three published initial eligibility releases must remain active'
    baseline = example_profile()
    excluded = example_profile(is_monash_merit_current_student=True)
    incomplete = example_profile(has_monash_merit_unconditional_offer=None)
    before = _prolog_case(baseline, 'satisfied')
    blocked = _prolog_case(excluded, 'violated')
    unknown = _prolog_case(incomplete, 'unknown')
    award = next(a for a in get_verified_scholarships() if a['id'] == MONASH_ID)
    missing = _unresolved_staged_inputs(award['eligibility_rules'], unknown['conditions'], incomplete)
    assert any(item.get('field') == 'has_monash_merit_unconditional_offer' for item in missing)
    what_if = compare_verified_what_if(baseline, excluded, MONASH_ID)
    assert what_if['eligibility_changed'] is True
    assert what_if['baseline_prolog_status'] == 'satisfied'
    assert what_if['scenario_prolog_status'] == 'violated'
    assert what_if['reasoning_engine'] == 'swi_prolog'
    ranking = financial_example()
    return {
        'demo': 'ScholarPath SWI-Prolog DSS integrated scenario — released initial eligibility',
        'verified_mvp_target_count': 15,
        'fully_released_scholarships': release_count,
        'source_reviewed_example': MONASH_ID,
        'prolog_engine': before['reasoning_engine'],
        'published_initial_scope': award['verification']['review_scope'],
        'prolog_scenarios': {
            'all_reviewed_requirements': before['status'],
            'excluded_current_student': blocked['status'],
            'unknown_offer': unknown['status'],
        },
        'source_reviewed_conditions_checked': len(before['conditions']),
        'followup_unresolved_fields': [x['field'] for x in missing],
        'what_if_changed_fields': what_if['changed_profile_fields'],
        'what_if_status_transition': [what_if['baseline_prolog_status'], what_if['scenario_prolog_status']],
        'one_year_financial_scenario': {
            'currency': ranking['currency'],
            'all_costs_and_academic_fit': 'fictional_user_entered_demo_values',
            'award_status': 'prospective_hypothetical_not_awarded',
            'rank_financial_first': ranking['rankings_current_awards']['financial'][0]['id'],
            'rank_academic_first': ranking['rankings_current_awards']['academic'][0]['id'],
            'sensitivity_winner_changes': ranking['sensitivity_winner_changes'],
            'hypothetical_funding_gaps': {row['id']: row['hypothetical']['remaining_gap']
                                          for row in ranking['alternatives']},
        },
        'overall_scholarship_eligibility': before['status'],
        'eligibility_automation_activated': True,
        'scholarship_award_status': 'unknown_not_awarded_or_verified',
        'warning': ('All applicant inputs and financial costs are synthetic. '
                    'A satisfied SWI-Prolog eligibility result means eligible for consideration '
                    'under published initial conditions, NOT a scholarship award. '
                    'Ranking is an independent user-assumption MCDM exercise.'),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='Print machine-readable audit of the demo')
    args = parser.parse_args()
    result = run_demo()
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print('SCHOLARPATH PROLOG DSS END-TO-END DEMO — PASS')
        print('Prolog: 11 published inputs -> satisfied / violated / unknown: PASS')
        print('Explanation/follow-up: missing offer identified from Prolog: PASS')
        print('What-if: satisfied -> violated after profile change: PASS')
        print('Financial scenario: prospective funding separate from awards: PASS')
        print('Ranking/sensitivity: financial and academic leaders differ: PASS')
        print(f"Published initial eligibility released for {result['fully_released_scholarships']}/15 scholarships; award selection remains UNKNOWN.")
        print('Use --json for complete checks and clearly identified synthetic figures.')


if __name__ == '__main__':
    main()
