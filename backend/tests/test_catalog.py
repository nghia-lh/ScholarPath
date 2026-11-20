from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.catalog_service import validate_catalog
import pytest

client = TestClient(app)


def test_discover_all_synthetic():
    resp = client.get('/api/opportunities')
    assert resp.status_code == 200
    assert resp.json()['total'] == 6
    assert all(i['verification_status'] == 'synthetic_demo' for i in resp.json()['items'])


def test_country_filter_returns_program_and_scholarship():
    result = client.get('/api/opportunities', params={'country': 'Germany'}).json()
    assert result['total'] == 2
    assert {i['type'] for i in result['items']} == {'program', 'scholarship'}


def test_type_and_field_filters():
    resp = client.get('/api/opportunities', params={'opportunity_type': 'scholarship', 'field': 'data_science'})
    assert resp.status_code == 200
    assert len(resp.json()['items']) == 1


def test_program_details_include_requirements():
    resp = client.get('/api/opportunities/program/demo_ai_msc')
    assert resp.status_code == 200
    assert len(resp.json()['requirements']) == 4


def test_missing_record_404():
    assert client.get('/api/opportunities/program/no_such_program').status_code == 404


def test_invalid_type_422():
    assert client.get('/api/opportunities', params={'opportunity_type': 'university'}).status_code == 422


def test_summary():
    body = client.get('/api/opportunities/summary').json()
    assert body['program_count'] == 3
    assert body['scholarship_count'] == 3


def test_broken_reference_rejected():
    with pytest.raises(ValueError, match='Unknown program'):
        validate_catalog({'programs': [], 'scholarships': [{'id': 'a', 'applicable_programs': ['not_here']}]})
