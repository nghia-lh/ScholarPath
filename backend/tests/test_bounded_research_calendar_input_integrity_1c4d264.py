"""Batch 264: safe programme ID parsing and correct source-local calendar date."""
from __future__ import annotations

from datetime import date, datetime

import pytest

from backend.app import scholarship_application_status as cal
from backend.app.nus_bounded_initial_release import evaluate_nus_bounded_initial


@pytest.mark.parametrize('sid', (
    'nus_research_scholarship', 'nus_asean_research_scholarship',
))
@pytest.mark.parametrize('malformed', ([], {}, ['nus_computing_phd_computer_science_2026_27'],
                                       {'id': 'nus_computing_phd_computer_science_2026_27'},
                                       0, True, None))
def test_untrusted_nus_programme_id_never_crashes_or_reaches_prolog(sid, malformed):
    result = evaluate_nus_bounded_initial(sid, {
        'nus_entry_cycle': '2026/27', 'degree_level': 'phd',
        'nationality': 'Vietnam', 'selected_verified_programme_id': malformed,
    })
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['award_received'] == 'not_determined'


def test_monash_calendar_defaults_to_institution_local_date(monkeypatch):
    class SpyDatetime:
        @staticmethod
        def now(tz):
            assert getattr(tz, 'key', None) == 'Australia/Melbourne'
            return datetime(2027, 3, 1, 0, 30, tzinfo=tz)
    monkeypatch.setattr(cal, 'datetime', SpyDatetime)
    source_row = {'id': cal.MONASH_ID,
                  'official_scholarship_source_id': cal.MONASH_SOURCE,
                  'official_scholarship_url': cal.MONASH_URL,
                  'source_ids': [cal.MONASH_SOURCE]}
    source_map = {cal.MONASH_SOURCE: {'id': cal.MONASH_SOURCE, 'url': cal.MONASH_URL,
                                       'status': 'official_source_reviewed',
                                       'source_type': 'official_provider_or_government_listing'}}
    result = cal.application_calendar_status(source_row, source_map)
    assert result['as_of_date'] == '2027-03-01'
    assert result['calendar_timezone'] == 'Australia/Melbourne'
    assert result['verified_round_status'] == 'closed'
    assert result['status'] == 'unknown'  # Whole scholarship has other rounds
    assert result['separate_from_eligibility'] is True


def test_explicit_calendar_date_is_reproducible_independent_of_local_clock():
    source_row = {'id': cal.MONASH_ID,
                  'official_scholarship_source_id': cal.MONASH_SOURCE,
                  'official_scholarship_url': cal.MONASH_URL,
                  'source_ids': [cal.MONASH_SOURCE]}
    source_map = {cal.MONASH_SOURCE: {'id': cal.MONASH_SOURCE, 'url': cal.MONASH_URL,
                                       'status': 'official_source_reviewed',
                                       'source_type': 'official_provider_or_government_listing'}}
    boundary = cal.application_calendar_status(source_row, source_map, as_of=date(2027, 2, 28))
    after = cal.application_calendar_status(source_row, source_map, as_of=date(2027, 3, 1))
    assert boundary['verified_round_status'] == 'unknown'  # no opening time
    assert after['verified_round_status'] == 'closed'
    assert boundary['status'] == after['status'] == 'unknown'
    assert boundary['cycle'] == after['cycle'] == '2027'
