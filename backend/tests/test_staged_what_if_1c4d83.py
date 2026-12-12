"""End-to-end contract for SWI-Prolog-only staged what-if (not eligibility)."""
import shutil

import pytest
from fastapi.testclient import TestClient

from backend.app import staged_what_if as mod
from backend.app.main import app
from backend.app.verified_partial_preview import PartialPreviewError


def mock_compare(profile, scholarship_id):
    status = 'satisfied' if profile.get('gpa') == 3.5 else 'unknown'
    return {
        'scope': 'staged_subset_only_NOT_overall_eligibility',
        'catalog_count': 54, 'selected_count': 1,
        'overall_scholarship_eligibility': 'unknown',
        'eligibility_automation_activated': False,
        'results': [{
            'scholarship_id': 'test', 'status': 'partial_prolog_preview',
            'staged_requirement_count': 1,
            'staged_requirements_result': {'reasoning_engine': 'swi_prolog', 'status': status},
            'unresolved_staged_inputs': [] if status == 'satisfied' else [{'field': 'gpa'}],
            'overall_scholarship_eligibility': 'unknown',
            'eligibility_automation_activated': False,
        }],
    }


def test_what_if_scenario_changes_staged_result_but_not_eligibility(monkeypatch):
    monkeypatch.setattr(mod, 'compare_student_to_staged_catalog', mock_compare)
    result = mod.compare_staged_what_if({'gpa': None}, {'gpa': 3.5}, 'test')
    assert result['changed_profile_fields'] == ['gpa']
    assert result['changed_staged_status_count'] == 1
    assert result['results'][0]['baseline_staged_status'] == 'unknown'
    assert result['results'][0]['scenario_staged_status'] == 'satisfied'
    assert result['results'][0]['scenario_unresolved_inputs'] == []
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False


def test_reject_no_changes_before_prolog(monkeypatch):
    monkeypatch.setattr(mod, 'compare_student_to_staged_catalog', lambda *a: pytest.fail('No evaluation'))
    with pytest.raises(PartialPreviewError, match='modify'):
        mod.compare_staged_what_if({'gpa': 3.5}, {'gpa': 3.5})


def test_reject_fabricated_python_reasoning(monkeypatch):
    def fake(profile, scholarship_id):
        result = mock_compare(profile, scholarship_id)
        result['results'][0]['staged_requirements_result']['reasoning_engine'] = 'python'
        return result
    monkeypatch.setattr(mod, 'compare_student_to_staged_catalog', fake)
    with pytest.raises(PartialPreviewError, match='SWI-Prolog'):
        mod.compare_staged_what_if({'gpa': 3.2}, {'gpa': 3.5})


def test_reject_catalog_drift(monkeypatch):
    def fake(profile, scholarship_id):
        response = mock_compare(profile, scholarship_id)
        if profile.get('gpa') == 3.5:
            response['results'][0]['scholarship_id'] = 'another'
        return response
    monkeypatch.setattr(mod, 'compare_student_to_staged_catalog', fake)
    with pytest.raises(PartialPreviewError, match='catalog results differ'):
        mod.compare_staged_what_if({'gpa': 3.2}, {'gpa': 3.5})


def test_http_what_if_contract(monkeypatch):
    monkeypatch.setattr(mod, 'compare_student_to_staged_catalog', mock_compare)
    client = TestClient(app)
    response = client.post('/api/verified/staged-what-if', json={
        'baseline': {'gpa': 3.2}, 'scenario': {'gpa': 3.5}, 'scholarship_id': 'test'
    })
    assert response.status_code == 200
    assert response.json()['changed_staged_status_count'] == 1
    assert response.json()['overall_scholarship_eligibility'] == 'unknown'
    assert client.post('/api/verified/staged-what-if', json={'baseline': {}, 'scenario': {}}).status_code == 422


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_actual_prolog_what_if_for_54_scholarships():
    response = mod.compare_staged_what_if(
        {'nationality': 'Vietnam', 'degree_level': 'bachelor'},
        {'nationality': 'Vietnam', 'degree_level': 'bachelor', 'is_full_time_study': True},
    )
    assert response['catalog_count'] == response['selected_count'] == 54
    assert response['overall_scholarship_eligibility'] == 'unknown'
    assert {x['scholarship_id'] for x in response['results']}
    assert all(x['overall_scholarship_eligibility'] == 'unknown' for x in response['results'])


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_actual_nus_asean_full_time_what_if_does_not_unlock_overall_eligibility():
    baseline = {
        'nationality': 'Lao PDR', 'degree_level': 'bachelor',
        'is_transfer_applicant': False,
        'is_nus_melbourne_dvm_concurrent_route': False,
        'is_applying_to_nus_undergraduate_admission': True,
    }
    scenario = {**baseline, 'is_full_time_study': True}
    result = mod.compare_staged_what_if(baseline, scenario, 'nus_asean_undergraduate')
    assert result['selected_count'] == 1
    change = result['results'][0]
    assert change['baseline_staged_status'] == 'unknown'
    assert change['scenario_staged_status'] == 'satisfied'
    assert change['staged_status_changed'] is True
    assert change['overall_scholarship_eligibility'] == 'unknown'


def test_what_if_rejects_policy_source_drift_even_if_status_unchanged(monkeypatch):
    def fake(profile, scholarship_id):
        response = mock_compare(profile, scholarship_id)
        response['results'][0]['source_trace'] = [
            {'source_id': 'official_policy_a' if profile.get('gpa') == 3.2
             else 'unrelated_policy_b'}]
        return response
    monkeypatch.setattr(mod, 'compare_student_to_staged_catalog', fake)
    with pytest.raises(PartialPreviewError, match='policy scopes'):
        mod.compare_staged_what_if({'gpa': 3.2}, {'gpa': 3.5})


def test_what_if_catalog_54_rows_keep_unreleased_eligibility(monkeypatch):
    def fake(profile, scholarship_id):
        assert scholarship_id is None
        result = mock_compare(profile, scholarship_id)
        result['selected_count'] = 54
        result['results'] = [
            {**result['results'][0], 'scholarship_id': f'scholarship_{i}'}
            for i in range(54)
        ]
        return result
    monkeypatch.setattr(mod, 'compare_student_to_staged_catalog', fake)
    result = mod.compare_staged_what_if({'gpa': 3.2}, {'gpa': 3.5})
    assert result['selected_count'] == 54
    assert result['changed_staged_status_count'] == 54
    assert len({r['scholarship_id'] for r in result['results']}) == 54
    assert all(r['overall_scholarship_eligibility'] == 'unknown'
               and r['eligibility_automation_activated'] is False
               for r in result['results'])
