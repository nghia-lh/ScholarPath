"""Batch 267: published course modes inform discovery, never eligibility."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.programme_field_fit import (
    ProgrammeFitInputError, assess_programme_field_matches,
    reviewed_programme_study_mode,
)
from backend.app.verified_catalog import get_verified_programs, get_verified_sources

MONASH = 'monash_it_phd_0190_2027'
MELBOURNE = 'melbourne_engineering_it_phd_2027'


def test_both_verified_part_time_options_appear_in_unfiltered_shortlist():
    result = assess_programme_field_matches('information_technology', degree_level='phd', study_mode='part_time')
    rows = {row['programme_id']: row for row in result['programmes']}
    for programme_id in (MONASH, MELBOURNE):
        assert rows[programme_id]['study_mode_discovery'] == 'published_option'
        assert rows[programme_id]['requested_study_mode'] == 'part_time'
        assert rows[programme_id]['study_mode_source_url'].startswith('https://')
        assert rows[programme_id]['admission_eligibility'] == 'not_evaluated'
        assert rows[programme_id]['scholarship_eligibility'] == 'not_evaluated'
    assert result['total'] >= 2


def test_missing_mode_evidence_keeps_programme_discoverable():
    result = assess_programme_field_matches('information_technology', study_mode='part_time')
    assert result['total'] == len(get_verified_programs())
    assert any(row['study_mode_discovery'] == 'unknown' for row in result['programmes'])


@pytest.mark.parametrize('study_mode', ['full_time', 'part_time'])
def test_mode_shortlist_api_without_application_or_award_decision(study_mode):
    response = TestClient(app).get('/api/verified/programme-field-matches', params={
        'target_field': 'information_technology', 'degree_level': 'phd', 'study_mode': study_mode,
    })
    assert response.status_code == 200
    rows = {row['programme_id']: row for row in response.json()['programmes']}
    assert rows[MONASH]['study_mode_discovery'] == 'published_option'
    assert rows[MELBOURNE]['study_mode_discovery'] == 'published_option'
    assert response.json()['requested_study_mode'] == study_mode


@pytest.mark.parametrize('bad', ['', 'Full time', 'hybrid', 'unknown', 'true'])
def test_unknown_study_modes_are_rejected_not_guessed(bad):
    with pytest.raises(ProgrammeFitInputError):
        assess_programme_field_matches('information_technology', study_mode=bad)
    response = TestClient(app).get('/api/verified/programme-field-matches', params={
        'target_field': 'information_technology', 'study_mode': bad,
    })
    assert response.status_code == 422


def test_tampered_official_evidence_is_not_published_option():
    programme = next(p for p in get_verified_programs() if p['id'] == MONASH)
    sources = {s['id']: s for s in get_verified_sources()}
    for mutation in ('url', 'source', 'excerpt', 'review', 'mode'):
        candidate = deepcopy(programme)
        if mutation == 'url':
            candidate['study_mode_evidence']['source_url'] = 'https://example.org'
        elif mutation == 'source':
            candidate['study_mode_evidence']['source_id'] = 'unverified'
        elif mutation == 'excerpt':
            candidate['study_mode_evidence']['evidence_excerpt'] = ''
        elif mutation == 'review':
            candidate['verification']['status'] = 'unreviewed'
        else:
            candidate['study_mode_options'] = ['part_time', 'fake_mode']
        result = reviewed_programme_study_mode(candidate, 'part_time', sources)
        assert result['study_mode_discovery'] == 'unknown'
        assert result['study_mode_source_url'] is None


def test_unlisted_mode_is_not_ineligible_or_unavailable():
    programme = next(p for p in get_verified_programs() if p['id'] == MONASH)
    sources = {s['id']: s for s in get_verified_sources()}
    candidate = deepcopy(programme)
    candidate['study_mode_options'] = ['full_time']
    result = reviewed_programme_study_mode(candidate, 'part_time', sources)
    assert result['study_mode_discovery'] == 'not_documented_on_reviewed_page'
    assert 'eligibility' not in result


def test_previous_unparameterized_shortlist_is_compatible():
    result = assess_programme_field_matches('information_technology')
    assert result['requested_study_mode'] is None
    assert all(row['study_mode_discovery'] == 'not_requested' for row in result['programmes'])
