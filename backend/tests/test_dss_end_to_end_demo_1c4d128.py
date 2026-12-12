"""One end-to-end DSS demonstration; no bypass of SWI-Prolog or source gates."""
import shutil

import pytest

from scripts import demo_prolog_dss as demo


def test_example_profiles_use_only_existing_monash_claims():
    baseline = demo.example_profile()
    assert baseline['degree_level'] == 'bachelor'
    assert len(baseline['institutional_claims']['monash_merit']) == 9
    with pytest.raises(ValueError, match='source-scoped'):
        demo.example_profile(nonexistent_unverified_rule=True)


def test_exploratory_financial_sensitivity_is_not_eligibility():
    result = demo.financial_example()
    assert result['eligible_or_awarded_by_scholarpath'] is False
    assert result['currency'] == 'AUD'
    assert result['sensitivity_winner_changes'] is True
    assert result['rankings_current_awards']['financial'][0]['id'] != result['rankings_current_awards']['academic'][0]['id']
    assert result['alternatives'][0]['current']['remaining_gap'] != result['alternatives'][0]['hypothetical']['remaining_gap']


def test_no_python_prolog_fallback(monkeypatch):
    monkeypatch.setattr(demo.shutil, 'which', lambda _: None)
    with pytest.raises(RuntimeError, match='SWI-Prolog'):
        demo.run_demo()


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog is required')
def test_complete_real_swi_prolog_dss_demo():
    result = demo.run_demo()
    assert result['prolog_engine'] == 'swi_prolog'
    assert list(result['prolog_scenarios'].values()) == ['satisfied', 'violated', 'unknown']
    assert result['source_reviewed_conditions_checked'] == 11
    assert 'has_monash_merit_unconditional_offer' in result['followup_unresolved_fields']
    assert result['what_if_status_transition'] == ['satisfied', 'violated']
    assert result['one_year_financial_scenario']['sensitivity_winner_changes'] is True
    assert result['overall_scholarship_eligibility'] == 'satisfied'
    assert result['scholarship_award_status'] == 'unknown_not_awarded_or_verified'
    # Compare against the current verified release inventory, not a frozen batch count.
    # The demo itself also asserts that the first three reviewed MVP policies remain released.
    from scripts.report_mvp_readiness import summarize
    readiness = summarize()
    targeted = set(readiness['completion_target_15'])
    expected = sum(
        not row['remaining_release_gates'] and not row['findings']
        for row in readiness['groups']['primary']['per_scholarship']
        if row['id'] in targeted
    )
    assert expected >= 3
    assert result['fully_released_scholarships'] == expected
