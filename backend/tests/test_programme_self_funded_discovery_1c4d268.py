"""Batch 268: absence of a scholarship must not hide self-funded study routes."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.programme_field_fit import (
    ProgrammeFitInputError, assess_programme_field_matches,
    reviewed_programme_study_mode,
)
from backend.app.verified_catalog import get_verified_programs, get_verified_sources


def test_all_verified_programmes_preserve_self_funded_discovery():
    result = assess_programme_field_matches('information_technology')
    assert result['total'] == len(get_verified_programs())
    for row in result['programmes']:
        pathway = row['funding_pathways']
        assert pathway['self_funded']['discovery_available'] is True
        assert pathway['self_funded']['financially_feasible'] == 'not_evaluated'
        assert pathway['self_funded']['admission_eligibility'] == 'not_evaluated'
        assert pathway['scholarship_award_confirmed'] is False
        assert pathway['scholarship_link_count'] == len(row['candidate_scholarship_links'])
        assert row['scholarship_eligibility'] == 'not_evaluated'
        assert row['funding_award'] == 'not_evaluated'


def test_self_funded_option_is_independent_of_scholarship_links(monkeypatch):
    from backend.app import programme_field_fit as service
    items = deepcopy(get_verified_programs())
    for item in items:
        item['verified_scholarship_links'] = []
    monkeypatch.setattr(service, 'get_verified_programs', lambda: items)
    result = service.assess_programme_field_matches('information_technology', study_mode='part_time')
    assert result['total'] == len(items)
    for row in result['programmes']:
        assert row['candidate_scholarship_links'] == []
        assert row['funding_pathways']['scholarship_link_count'] == 0
        assert row['funding_pathways']['self_funded']['discovery_available'] is True


def test_self_funded_is_still_visible_with_unknown_field_fit(monkeypatch):
    monkeypatch.setattr('backend.app.programme_field_fit.shutil.which', lambda _: None)
    result = assess_programme_field_matches('artificial_intelligence', study_mode='part_time')
    assert result['total'] > 0
    assert all(x['programme_fit'] == 'unknown' for x in result['programmes'])
    assert all(x['funding_pathways']['self_funded']['discovery_available'] for x in result['programmes'])


def test_api_exposes_self_funded_but_never_award_prediction():
    response = TestClient(app).get('/api/verified/programme-field-matches', params={
        'target_field': 'information_technology', 'degree_level': 'phd', 'study_mode': 'part_time',
    })
    assert response.status_code == 200
    for item in response.json()['programmes']:
        assert item['funding_pathways']['self_funded']['financially_feasible'] == 'not_evaluated'
        assert item['funding_pathways']['scholarship_award_confirmed'] is False
        assert item['funding_award'] == 'not_evaluated'


@pytest.mark.parametrize('value', [[], {}, ['part_time'], True, 0, 1])
def test_malformed_direct_study_mode_input_returns_validation_error(value):
    programme = get_verified_programs()[0]
    sources = {row['id']: row for row in get_verified_sources()}
    with pytest.raises(ProgrammeFitInputError):
        reviewed_programme_study_mode(programme, value, sources)
