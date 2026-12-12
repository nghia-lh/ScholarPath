"""Real Monash round-1 source; date inference belongs only to SWI-Prolog."""
from __future__ import annotations

import shutil
from unittest.mock import patch

import pytest

from backend.app.monash_2027_international_deadline import (
    evaluate_monash_2027_round1_deadline, DEADLINE, SOURCE_ID, OPENING, WINDOW_SOURCE_ID,
)


def _p(**updates):
    return {'research_entry_cycle': '2027',
            'monash_scholarship_round': 'international_round_1', **updates}


def test_official_date_is_exactly_2027_february_28():
    assert DEADLINE.isoformat() == '2027-02-28'


@pytest.mark.parametrize('payload', [
    {'research_entry_cycle': '2026'},
    {'monash_scholarship_round': 'domestic_round_2'},
])
def test_unverified_cycle_or_round_never_infers_eligibility(payload):
    result = evaluate_monash_2027_round1_deadline(_p(**payload))
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['scholarship_eligibility'] == 'unknown'


@pytest.mark.parametrize('submitted', ['2027-02-29', 'tomorrow', '2027-2-1', 123])
def test_invalid_dates_do_not_become_application_verdicts(submitted):
    result = evaluate_monash_2027_round1_deadline(
        _p(monash_application_submitted_date=submitted))
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'


def test_hard_date_cutoff_is_sent_to_prolog_not_checked_in_python():
    # The mock intentionally replies UNKNOWN to a date after deadline. If
    # Python were comparing the dates and overriding the verdict, this fails.
    def mocked(rules, facts, resolver, allowed_sources):
        assert len(rules) == 2
        assert rules[0]['operator'] == 'minimum'
        assert rules[0]['expected'] == OPENING.toordinal()
        assert rules[0]['source_ids'] == [WINDOW_SOURCE_ID]
        assert rules[1]['operator'] == 'maximum'
        assert rules[1]['expected'] == DEADLINE.toordinal()
        assert rules[1]['source_ids'] == [SOURCE_ID]
        assert facts['monash_application_submitted_date'] > DEADLINE.toordinal()
        assert allowed_sources == {SOURCE_ID, WINDOW_SOURCE_ID}
        return {'status': 'unknown', 'reasoning_engine': 'swi_prolog',
                'conditions': [{'status': 'unknown'}, {'status': 'unknown'}]}
    with patch('backend.app.monash_2027_international_deadline.evaluate_verified_tree', mocked):
        response = evaluate_monash_2027_round1_deadline(
            _p(monash_application_submitted_date='2027-03-01'))
    assert response['status'] == 'unknown'
    assert response['scholarship_eligibility'] == 'unknown'
    assert response['award_selection'] == 'not_evaluated'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires SWI-Prolog')
@pytest.mark.parametrize('date_string,expected', [
    ('2026-08-31', 'violated'), ('2026-09-01', 'satisfied'),
    ('2027-02-27', 'satisfied'), ('2027-02-28', 'satisfied'),
    ('2027-03-01', 'violated'), (None, 'unknown'),
])
def test_real_swipl_date_comparison_is_independent_of_current_day(date_string, expected):
    response = evaluate_monash_2027_round1_deadline(
        _p(monash_application_submitted_date=date_string))
    assert response['status'] == expected
    assert response['reasoning_engine'] == 'swi_prolog'
    assert response['scholarship_eligibility'] == 'unknown'
    assert len(response['conditions']) == 2
