"""Batch 223: real NUS research routes and Prolog-only shortlist."""
import shutil
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.verified_catalog import get_verified_programs, get_verified_sources
from backend.app.programme_field_fit import assess_programme_field_fit, assess_programme_field_matches

C = TestClient(app)
IDS = ('nus_computing_phd_computer_science_2026_27', 'nus_computing_phd_information_systems_2026_27')
AU_IDS = ('monash_it_phd_0190_2027', 'melbourne_engineering_it_phd_2027')

@pytest.mark.parametrize('pid,target', [
    (IDS[0], 'computer_science'),
    (IDS[1], 'information_technology'),
])
def test_real_nus_it_route_has_official_source_but_not_released(pid, target):
    p = next(x for x in get_verified_programs() if x['id'] == pid)
    source = next(x for x in get_verified_sources() if x['id'] == p['verification']['source_id'])
    assert source['url'].startswith('https://www.comp.nus.edu.sg/')
    assert p['degree_level'] == 'phd'
    assert p['eligibility_rules'] == []
    assert p['verification']['eligibility_automation_ready'] is False
    assert p['funding']['scholarship_award_confirmed'] is False
    result = assess_programme_field_fit(pid, target)
    assert result['programme_fit'] == ('direct_match' if shutil.which('swipl') else 'unknown')
    assert result['scholarship_eligibility'] == 'not_evaluated'


def test_bulk_shortlist_includes_real_nus_research_routes():
    output = assess_programme_field_matches('computer_science', degree_level='phd')
    assert {x['programme_id'] for x in output['programmes']} == set(IDS) | set(AU_IDS)
    assert all(x['scholarship_eligibility'] == 'not_evaluated' for x in output['programmes'])
    assert all(x['funding_award'] == 'not_evaluated' for x in output['programmes'])
    assert output['total'] == 4


def test_bulk_shortlist_unknown_does_not_vanish_by_default():
    output = assess_programme_field_matches('artificial_intelligence', degree_level='phd')
    assert output['total'] == 4
    assert all(x['programme_fit'] == 'unknown' for x in output['programmes'])
    assert assess_programme_field_matches('artificial_intelligence', degree_level='phd', only_matches=True)['total'] == 0


def test_api_shortlist_works_with_five_programmes_and_invalid_fields_rejected():
    r = C.get('/api/verified/programme-field-matches?target_field=computer_science&degree_level=phd')
    assert r.status_code == 200
    assert r.json()['total'] == 4
    assert C.get('/api/verified/programme-field-matches?target_field=medical_ai').status_code == 422
    assert C.get('/api/verified/programme-field-matches?target_field=computer_science&degree_level=invalid').status_code == 422


def test_scholarship_cross_link_is_not_a_verdict():
    out = assess_programme_field_matches('computer_science', degree_level='phd')
    for r in out['programmes']:
        assert r['candidate_scholarship_links'][0]['scholarship_id'] == (
            'nus_research_scholarship' if r['programme_id'] in IDS
            else 'monash_graduate_scholarship' if r['programme_id'] == AU_IDS[0]
            else 'melbourne_graduate_research_2026_review')
        assert r['candidate_scholarship_links'][0]['guaranteed'] is False
        assert r['admission_eligibility'] == 'not_evaluated'


def test_no_python_inference_if_prolog_absent(monkeypatch):
    monkeypatch.setattr('backend.app.programme_field_fit.shutil.which', lambda _: None)
    out = assess_programme_field_matches('computer_science', degree_level='phd')
    assert all(x['programme_fit'] == 'unknown' for x in out['programmes'])
