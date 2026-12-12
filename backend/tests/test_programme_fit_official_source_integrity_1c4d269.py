"""Batch 269: only reviewed, programme-bound evidence may feed SWI-Prolog fit."""
from copy import deepcopy

import pytest

from backend.app import programme_field_fit as service
from backend.app.verified_catalog import get_verified_programs, get_verified_sources


def _catalog():
    programs = deepcopy(get_verified_programs())
    sources = {r['id']: deepcopy(r) for r in get_verified_sources()}
    return programs, sources


def test_all_nine_verified_programmes_keep_their_field_evidence():
    programmes, sources = _catalog()
    assert len(programmes) == 9
    assert all(service._verified_source_ids(p, sources) == {p['verification']['source_id']}
               for p in programmes)


@pytest.mark.parametrize('field,value', [
    ('source_type', 'community_forum'), ('status', 'unreviewed'),
    ('status', 'archived_unverified'), ('country', 'Unrelated'),
    ('url', 'http://unverified.invalid/programme'),
    ('program_id', 'wrong_programme'),
])
def test_untrusted_or_unrelated_primary_source_fails_closed(monkeypatch, field, value):
    programmes, sources = _catalog()
    p = programmes[0]
    source_id = p['verification']['source_id']
    sources[source_id][field] = value
    monkeypatch.setattr(service, 'get_verified_programs', lambda: programmes)
    monkeypatch.setattr(service, 'get_verified_sources', lambda: list(sources.values()))
    assessment = service.assess_programme_field_fit(p['id'], p['field'])
    assert assessment['programme_fit'] == 'unknown'
    assert assessment['field_source_ids'] == []
    assert assessment['reasoning_engine'] == 'unavailable'
    assert assessment['admission_eligibility'] == 'not_evaluated'


def test_borrowing_another_programme_source_cannot_authorize_field_match(monkeypatch):
    programmes, sources = _catalog()
    target = programmes[0]
    unrelated = programmes[1]['verification']['source_id']
    target['verification']['source_id'] = unrelated
    monkeypatch.setattr(service, 'get_verified_programs', lambda: programmes)
    monkeypatch.setattr(service, 'get_verified_sources', lambda: list(sources.values()))
    result = service.assess_programme_field_fit(target['id'], target['field'])
    assert result['programme_fit'] == 'unknown'


def test_borrowed_interdisciplinary_review_does_not_invent_ai_match(monkeypatch):
    programmes, sources = _catalog()
    target = programmes[0]
    unrelated = programmes[1]['verification']['source_id']
    target['verified_interdisciplinary_fields'] = [
        {'field': 'artificial_intelligence', 'source_id': unrelated,
         'programme_id': target['id'], 'reviewed_for_programme_cycle': True,
         'source_url': sources[unrelated]['url'],
         'evidence_excerpt': 'Research in artificial intelligence'},
    ]
    monkeypatch.setattr(service, 'get_verified_programs', lambda: programmes)
    monkeypatch.setattr(service, 'get_verified_sources', lambda: list(sources.values()))
    result = service.assess_programme_field_fit(target['id'], 'artificial_intelligence')
    assert result['interdisciplinary_field_source_reviewed'] is False
    assert result['programme_fit'] == 'unknown'


def test_absent_cross_field_excerpt_is_not_eligible_as_evidence():
    programmes, sources = _catalog()
    target = programmes[0]
    source_id = target['verification']['source_id']
    target['verified_interdisciplinary_fields'] = [{
        'field': 'artificial_intelligence', 'source_id': source_id,
        'programme_id': target['id'], 'reviewed_for_programme_cycle': True,
        'source_url': sources[source_id]['url'], 'evidence_excerpt': '  ',
    }]
    assert service._verified_interdisciplinary_fields(target, sources, {source_id}) == []


def test_shortlist_never_removes_programmes_when_field_evidence_downgraded(monkeypatch):
    programmes, sources = _catalog()
    sources[programmes[0]['verification']['source_id']]['status'] = 'unreviewed'
    monkeypatch.setattr(service, 'get_verified_programs', lambda: programmes)
    monkeypatch.setattr(service, 'get_verified_sources', lambda: list(sources.values()))
    result = service.assess_programme_field_matches('machine_learning')
    assert result['total'] == len(programmes)
    item = next(x for x in result['programmes'] if x['programme_id'] == programmes[0]['id'])
    assert item['programme_fit'] == 'unknown'
    assert item['funding_pathways']['self_funded']['discovery_available'] is True
