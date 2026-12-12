"""Mac SWI-Prolog integration + evidence-scope contract for one real Oxford route."""
from unittest.mock import patch
import shutil
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.oxford_selected_course_assessment import (
    assess_selected_oxford_course, OxfordSelectedCourseError,
)

PROFILE = {
    'oxford_entry_cycle': '2027/28', 'preferred_course_code': 'RD_CN1',
    'degree_level': 'phd', 'has_deferred_graduate_offer': False,
    'is_continuing_same_degree': False,
    'oxford_application_submitted_at': '2026-12-01T10:00:00Z',
}


def test_missing_cycle_or_unreviewed_route_remains_unknown_not_ineligible():
    for updates in ({'oxford_entry_cycle': None}, {'oxford_entry_cycle': '2028/29'},
                    {'preferred_course_code': 'UNKNOWN_CODE'}, {'preferred_course_code': None}):
        response = assess_selected_oxford_course({**PROFILE, **updates})
        assert response['initial_conditions_status'] == 'unknown'
        assert response['overall_scholarship_eligibility'] == 'unknown'
        assert response['eligibility_automation_activated'] is False


def test_selected_course_endpoint_validates_profile():
    client = TestClient(app)
    assert client.post('/api/verified/oxford-selected-course-initial', json={}).status_code == 422
    result = client.post('/api/verified/oxford-selected-course-initial', json={
        'profile': {**PROFILE, 'oxford_entry_cycle': '2029/30'},
    })
    assert result.status_code == 200
    assert result.json()['initial_conditions_status'] == 'unknown'


def test_rejects_fabricated_prolog_result():
    fake = {
        'status': 'satisfied', 'reasoning_engine': 'python',
        'reason': 'verified_course_initial_rule_tree_evaluated_by_prolog',
        'overall_scholarship_eligibility': 'unknown',
        'eligibility_automation_activated': False,
    }
    with patch('backend.app.oxford_selected_course_assessment.preview_oxford_verified_course_initial_scope', return_value=fake):
        with pytest.raises(OxfordSelectedCourseError, match='SWI-Prolog'):
            assess_selected_oxford_course(PROFILE)


def test_rejects_fabricated_eligibility_release():
    fake = {'status': 'satisfied', 'reasoning_engine': 'swi_prolog',
            'overall_scholarship_eligibility': 'satisfied',
            'eligibility_automation_activated': True}
    with patch('backend.app.oxford_selected_course_assessment.preview_oxford_verified_course_initial_scope', return_value=fake):
        with pytest.raises(OxfordSelectedCourseError, match='unreleased'):
            assess_selected_oxford_course(PROFILE)


def test_source_id_mismatch_is_refused():
    fake = {
        'status': 'satisfied', 'reasoning_engine': 'swi_prolog',
        'reason': 'verified_course_initial_rule_tree_evaluated_by_prolog',
        'overall_scholarship_eligibility': 'unknown',
        'eligibility_automation_activated': False, 'source_ids': ['forged'],
    }
    with patch('backend.app.oxford_selected_course_assessment.preview_oxford_verified_course_initial_scope', return_value=fake):
        with pytest.raises(OxfordSelectedCourseError, match='provenance'):
            assess_selected_oxford_course(PROFILE)


def test_missing_prolog_is_http_503_never_falls_back():
    with patch('backend.app.oxford_selected_course_assessment.preview_oxford_verified_course_initial_scope', side_effect=RuntimeError('swipl unavailable')):
        result = TestClient(app).post('/api/verified/oxford-selected-course-initial', json={'profile': PROFILE})
    assert result.status_code == 503


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog needed')
@pytest.mark.parametrize('updates,expected', [
    ({}, 'satisfied'),
    ({'degree_level': 'master_coursework'}, 'violated'),
    ({'has_deferred_graduate_offer': True}, 'violated'),
    ({'is_continuing_same_degree': True}, 'violated'),
    ({'oxford_application_submitted_at': '2026-12-04T10:00:00Z'}, 'violated'),
    ({'oxford_application_submitted_at': None}, 'unknown'),
])
def test_real_swi_prolog_selected_course(updates, expected):
    result = assess_selected_oxford_course({**PROFILE, **updates})
    assert result['initial_conditions_status'] == expected
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['admission_eligibility'] == 'not_evaluated'
    assert result['award_selection'] == 'not_evaluated'
    assert result['eligibility_automation_activated'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog needed')
def test_msc_prolog_independent_from_phd_route():
    result = assess_selected_oxford_course({**PROFILE, 'preferred_course_code':'TM_MF1',
                                            'degree_level':'master_coursework'})
    assert result['initial_conditions_status'] == 'satisfied'
    assert result['course_degree_level'] == 'master_coursework'
