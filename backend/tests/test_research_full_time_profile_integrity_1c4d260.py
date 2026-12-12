"""Batch 260: no malformed applicant full-time statement may be silently overridden.

Tests do not invent scholarship decisions; they assert that untrusted route
claims never enter the authoritative SWI-Prolog bridge. Missing facts still
remain eligible for the existing source-backed, bounded programme evaluation.
"""
from unittest.mock import patch

import pytest

from backend.app import nus_bounded_initial_release as nus
from backend.app import oxford_bounded_initial_release as oxford
from backend.app import research_it_2027_initial_release as australia


def nus_profile():
    return {
        'nus_entry_cycle': '2026/27',
        'selected_verified_programme_id': 'nus_computing_phd_computer_science_2026_27',
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'nationality': 'Vietnam',
    }


def australia_profile(sid):
    policy = australia.POLICIES[sid]
    return {
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': policy['programme_id'],
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'research_campus': policy['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'is_international_student': True,
    }


INVALID_FACTS = ('true', 'false', 0, 1, [], {})


@pytest.mark.parametrize('sid', list(nus.POLICIES))
@pytest.mark.parametrize('invalid', INVALID_FACTS)
def test_nus_invalid_full_time_never_reaches_prolog(sid, invalid):
    profile = {**nus_profile(), 'is_full_time_study': invalid}
    with patch.object(nus, 'evaluate_verified_tree', side_effect=AssertionError('must not evaluate')):
        result = nus.evaluate_nus_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['reason'] == 'invalid_full_time_study_fact'
    assert result['catalog_wide_release'] is False
    assert result['official_application_context']['requires_document_upload'] is False


@pytest.mark.parametrize('sid', [australia.MONASH, australia.MELBOURNE])
@pytest.mark.parametrize('invalid', INVALID_FACTS)
def test_australian_invalid_full_time_never_reaches_prolog(sid, invalid):
    profile = {**australia_profile(sid), 'is_full_time_study': invalid}
    with patch.object(australia, 'evaluate_verified_tree', side_effect=AssertionError('must not evaluate')):
        result = australia.evaluate_research_it_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['reason'] == 'invalid_full_time_study_fact'
    assert result['official_scholarship_url'] == australia.POLICIES[sid]['scholarship_url']


@pytest.mark.parametrize('invalid', INVALID_FACTS)
def test_oxford_invalid_full_time_never_reaches_prolog(invalid):
    profile = {
        'oxford_entry_cycle': '2027/28', 'preferred_course_code': 'RD_CN1',
        'research_study_mode': 'full_time', 'is_full_time_study': invalid,
    }
    with patch.object(oxford, 'assess_selected_oxford_course', side_effect=AssertionError('must not evaluate')):
        result = oxford.evaluate_oxford_bounded_initial(profile)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['reason'] == 'invalid_full_time_study_fact'
    assert result['catalog_wide_release'] is False


@pytest.mark.parametrize('sid', list(nus.POLICIES))
def test_nus_explicit_false_stays_scope_conflict(sid):
    profile = {**nus_profile(), 'is_full_time_study': False}
    with patch.object(nus, 'evaluate_verified_tree', side_effect=AssertionError('must not evaluate')):
        result = nus.evaluate_nus_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['reason'] == 'conflicting_full_time_programme_claim'


@pytest.mark.parametrize('sid', [australia.MONASH, australia.MELBOURNE])
def test_australian_explicit_false_stays_scope_conflict(sid):
    profile = {**australia_profile(sid), 'is_full_time_study': False}
    with patch.object(australia, 'evaluate_verified_tree', side_effect=AssertionError('must not evaluate')):
        result = australia.evaluate_research_it_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['reason'] == 'outside_reviewed_2027_new_international_IT_PhD_scope'


@pytest.mark.parametrize('sid', [australia.MONASH, australia.MELBOURNE])
@pytest.mark.parametrize('invalid', INVALID_FACTS)
def test_australian_invalid_international_flag_never_claims_a_route(sid, invalid):
    profile = {**australia_profile(sid), 'is_international_student': invalid}
    with patch.object(australia, 'evaluate_verified_tree', side_effect=AssertionError('must not evaluate')):
        result = australia.evaluate_research_it_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reason'] == 'invalid_international_student_fact'
