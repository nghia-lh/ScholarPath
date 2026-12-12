"""2027 what-if based on Monash's *published* international R3 schedule.

The official page explicitly identifies 2027 for Round 1 only; do not invent
an explicit 2027-specific announcement for Round 3. Timings are application
information, not a scholarship academic eligibility or award verdict.
"""
import shutil
from unittest.mock import patch

import pytest

from backend.app.monash_2027_international_deadline import (
    evaluate_monash_2027_international_round_deadline as evaluate,
    evaluate_monash_2027_round1_deadline,
    PUBLISHED_ROUND_3_DEADLINE, SOURCE_ID,
)


def _profile(**kw):
    return {'research_entry_cycle': '2027',
            'monash_scholarship_round': 'international_round_3', **kw}


def test_round3_published_schedule_cannot_be_a_2027_verdict():
    assert PUBLISHED_ROUND_3_DEADLINE.isoformat() == '2027-08-31'  # legacy comparison reference, not official
    with patch('backend.app.monash_2027_international_deadline.evaluate_verified_tree',
               side_effect=AssertionError('Unverified 2027 Round 3 must not execute as a date rule')):
        result = evaluate(_profile(monash_application_submitted_date='2027-09-01'))
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['official_deadline_date'] is None
    assert result['published_deadline_day_month'] == '08-31'
    assert result['reason'] == 'published_round3_year_not_verified'
    assert result['published_round_is_explicitly_2027_specific'] is False
    assert result['scholarship_eligibility'] == 'unknown'
    assert result['award_selection'] == 'not_evaluated'
    assert '2027-specific' in result['note']


@pytest.mark.parametrize('bad', ['2027-02-29', '2027-8-31', 'not a date', 42])
def test_invalid_date_cannot_produce_positive_or_negative_verdict(bad):
    result = evaluate(_profile(monash_application_submitted_date=bad))
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'


def test_no_other_round_is_assumed_as_international():
    for round_id in ('domestic_round_2', 'domestic_round_4', 'arbitrary'):
        result = evaluate(_profile(monash_scholarship_round=round_id))
        assert result['status'] == 'unknown'
        assert result['reasoning_engine'] == 'not_evaluated'


def test_legacy_round1_api_remains_round1_only():
    result = evaluate_monash_2027_round1_deadline(_profile())
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'


@pytest.mark.parametrize('date_value', [
    '2027-08-30', '2027-08-31', '2027-09-01', None,
])
def test_round3_no_false_positive_or_negative_even_with_prolog_available(date_value):
    with patch('backend.app.monash_2027_international_deadline.evaluate_verified_tree',
               side_effect=AssertionError('No official 2027 R3 deadline exists')):
        result = evaluate(_profile(monash_application_submitted_date=date_value))
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['scholarship_eligibility'] == 'unknown'
    assert result['published_round_is_explicitly_2027_specific'] is False
