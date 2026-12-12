"""Profile-first programme discovery preserves verified evidence and admission boundaries."""
from copy import deepcopy

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import programme_field_fit as service


def test_no_target_field_returns_catalog_without_inference(monkeypatch):
    def must_not_infer(*args, **kwargs):
        raise AssertionError('No target field means no field-fit inference')
    monkeypatch.setattr(service, 'assess_programme_field_fit', must_not_infer)
    result = service.assess_programme_field_matches(degree_level='phd')
    assert result['target_field'] is None and result['reasoning_engine'] == 'not_evaluated'
    assert result['total'] > 0
    for row in result['programmes']:
        assert row['degree_level'] == 'phd'
        assert row['programme_fit'] == 'unknown' and row['field_source_ids'] == []
        assert row['reasoning_engine'] == 'not_evaluated'
        assert row['admission_eligibility'] == 'not_evaluated'
        assert row['scholarship_eligibility'] == 'not_evaluated'
        assert row['funding_pathways']['self_funded']['discovery_available'] is True
        assert row['official_programme_url'].startswith('https://')
    assert service.assess_programme_field_matches(only_matches=True)['total'] == 0


def test_programme_link_fails_closed_for_reassigned_source(monkeypatch):
    programmes = deepcopy(service.get_verified_programs())
    sources = deepcopy(service.get_verified_sources())
    programme = programmes[0]
    sid = programme['verification']['source_id']
    next(source for source in sources if source['id'] == sid)['program_id'] = 'different_programme'
    monkeypatch.setattr(service, 'get_verified_programs', lambda: programmes)
    monkeypatch.setattr(service, 'get_verified_sources', lambda: sources)
    rows = service.assess_programme_field_matches()['programmes']
    result = next(row for row in rows if row['programme_id'] == programme['id'])
    assert result['official_programme_url'] is None
    assert result['official_programme_source_id'] is None
    assert result['programme_fit'] == 'unknown'
    assert result['funding_pathways']['self_funded']['discovery_available'] is True


def test_api_optional_field_and_real_source_bindings():
    client = TestClient(app)
    response = client.get('/api/verified/programme-field-matches', params={'degree_level':'research_master'})
    assert response.status_code == 200
    data = response.json()
    assert data['total'] == 2
    sources = {r['id']:r['url'] for r in service.get_verified_sources()}
    for row in data['programmes']:
        assert row['official_programme_url'] == sources[row['official_programme_source_id']]
        assert row['programme_fit'] == 'unknown'
        assert row['candidate_scholarship_links']
        assert all(link['guaranteed'] is False for link in row['candidate_scholarship_links'])
    assert client.get('/api/verified/programme-field-matches', params={'target_field':'made_up'}).status_code == 422
