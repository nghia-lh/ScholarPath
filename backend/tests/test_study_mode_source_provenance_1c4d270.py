"""Batch 270: course study modes require programme-owned source provenance.

Discovery is not admission/scholarship eligibility. Tampering a source must
produce unknown while keeping the programme discoverable.
"""
from copy import deepcopy

import pytest

from backend.app.programme_field_fit import reviewed_programme_study_mode, assess_programme_field_matches
from backend.app.verified_catalog import get_verified_programs, get_verified_sources

PROGRAMMES = ('monash_it_phd_0190_2027', 'melbourne_engineering_it_phd_2027')


def source_fixture(programme_id):
    programme = deepcopy(next(p for p in get_verified_programs() if p['id'] == programme_id))
    sources = {s['id']: deepcopy(s) for s in get_verified_sources()}
    return programme, sources


@pytest.mark.parametrize('programme_id', PROGRAMMES)
@pytest.mark.parametrize('mutation', (
    'wrong_country', 'wrong_programme', 'unreviewed', 'non_https', 'missing_primary', 'different_type',
))
def test_tampered_provenance_cannot_publish_study_mode(programme_id, mutation):
    programme, sources = source_fixture(programme_id)
    sid = programme['study_mode_evidence']['source_id']
    source = sources[sid]
    if mutation == 'wrong_country':
        source['country'] = 'Canada'
    elif mutation == 'wrong_programme':
        source['program_id'] = 'different_phd'
    elif mutation == 'unreviewed':
        source['status'] = 'unreviewed'
    elif mutation == 'non_https':
        source['url'] = 'http://example.org/changed'
        programme['study_mode_evidence']['source_url'] = source['url']
    elif mutation == 'missing_primary':
        programme['verification']['source_id'] = 'other_source'
    else:
        source['source_type'] = 'scholarship_page'
    result = reviewed_programme_study_mode(programme, 'part_time', sources)
    assert result['study_mode_discovery'] == 'unknown'
    assert result['study_mode_source_url'] is None


@pytest.mark.parametrize('programme_id', PROGRAMMES)
def test_valid_programme_owned_sources_still_publish_both_modes(programme_id):
    programme, sources = source_fixture(programme_id)
    for study_mode in ('full_time', 'part_time'):
        result = reviewed_programme_study_mode(programme, study_mode, sources)
        assert result['study_mode_discovery'] == 'published_option'
        assert result['study_mode_source_url'].startswith('https://')
        assert 'eligibility' not in result


def test_tampering_do_not_remove_opportunities(monkeypatch):
    from backend.app import programme_field_fit as service
    programmes = deepcopy(get_verified_programs())
    sources = deepcopy(get_verified_sources())
    for source in sources:
        if source['id'] == 'src_monash_it_phd_0190_2027':
            source['country'] = 'Canada'
    monkeypatch.setattr(service, 'get_verified_sources', lambda: sources)
    rows = assess_programme_field_matches('information_technology', study_mode='part_time')['programmes']
    monash = next(row for row in rows if row['programme_id'] == PROGRAMMES[0])
    assert monash['study_mode_discovery'] == 'unknown'
    assert monash['funding_pathways']['self_funded']['discovery_available'] is True
    assert monash['scholarship_eligibility'] == 'not_evaluated'
