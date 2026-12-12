"""Batch 261: false/true route assertions must be actual JSON booleans.

These checks protect the evidence-bounded publication scope only; they never
replace Prolog scholarship-eligibility inference or release extra policies.
"""
from unittest.mock import patch
import pytest
from backend.app import nus_bounded_initial_release as nus
from backend.app import research_it_2027_initial_release as au

INVALID = (0, 1, 'false', 'true', [], {})

@pytest.mark.parametrize('sid', tuple(nus.POLICIES))
@pytest.mark.parametrize('claim', INVALID)
def test_nus_route_claim_must_be_boolean(sid, claim):
    policy = nus.POLICIES[sid]
    profile = {
        'nus_entry_cycle': '2026/27',
        'selected_verified_programme_id': 'nus_computing_phd_computer_science_2026_27',
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'nationality': 'Vietnam', policy['route_field']: claim,
    }
    with patch.object(nus, 'evaluate_verified_tree', side_effect=AssertionError('Prolog must not run')):
        answer = nus.evaluate_nus_bounded_initial(sid, profile)
    assert answer['status'] == 'unknown'
    assert answer['reason'] == 'invalid_research_programme_claim'
    assert answer['evaluation_performed'] is False
    assert answer['reasoning_engine'] == 'not_evaluated'

@pytest.mark.parametrize('sid', (au.MONASH, au.MELBOURNE))
@pytest.mark.parametrize('field', (
    'is_currently_enrolled_research',
    'is_deferred_research',
    'is_currently_enrolled_melbourne_graduate_research',
    'is_monash_mgs_research_at_australian_campus',
    'is_monash_mgs_joint_research_with_monash_home_institution',
))
@pytest.mark.parametrize('claim', INVALID)
def test_au_route_flags_must_be_booleans(sid, field, claim):
    policy = au.POLICIES[sid]
    profile = {
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': policy['programme_id'],
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'research_campus': policy['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'is_international_student': True,
        field: claim,
    }
    with patch.object(au, 'evaluate_verified_tree', side_effect=AssertionError('Prolog must not run')):
        answer = au.evaluate_research_it_bounded_initial(sid, profile)
    assert answer['status'] == 'unknown'
    assert answer['reason'] == 'invalid_research_route_boolean_fact'
    assert answer['invalid_field'] == field
    assert answer['evaluation_performed'] is False
    assert answer['reasoning_engine'] == 'not_evaluated'
