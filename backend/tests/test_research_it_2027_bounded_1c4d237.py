"""Batch 237: genuine SWI-Prolog 2027 bounded IT research prerequisites."""
from __future__ import annotations

import copy
import shutil

import pytest

from backend.app import verified_catalog
from backend.app.research_it_2027_initial_release import (
    MONASH, MELBOURNE, POLICIES, MASTER_ROUTES, bounded_research_it_scope_info,
    evaluate_research_it_bounded_initial,
)
from scripts.audit_mvp_release_1c4d235 import audit


def _profile(sid):
    return {
        'nationality': 'Vietnam', 'is_international_student': True,
        'degree_level': 'phd',
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': POLICIES[sid]['programme_id'],
        'research_study_mode': 'full_time',
        'research_campus': POLICIES[sid]['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
    }


@pytest.mark.parametrize('sid', [MONASH, MELBOURNE])
def test_signed_bounded_scope_and_release_separation(sid):
    info = bounded_research_it_scope_info(sid)
    assert info['released_for_reviewed_routes'] is True
    assert info['catalog_wide_release'] is False
    assert info['entry_cycle'] == '2027'
    assert info['historical_2026_cycle_released'] is False
    assert info['reviewed_requirement_count'] == 3
    assert info['bounded_prolog_condition_count'] == 6
    assert info['competitive_award_selection'] == 'not_evaluated'
    assert info['admission_eligibility'] == 'not_evaluated'
    assert info['funding_entitlement'] == 'not_determined'
    assert info['approved_programme_ids'] == [POLICIES[sid]['programme_id'], MASTER_ROUTES[sid]['programme_id']]


@pytest.mark.parametrize('sid', [MONASH, MELBOURNE])
@pytest.mark.parametrize('change', [
    {'research_entry_cycle':'2026'},
    {'selected_verified_programme_id':'made_up_phd'},
    {'degree_level':'master_coursework'},
    {'target_degree_level':'research_master'},
    {'is_international_student':False},  # domestic is outside this bounded scope
    {'research_study_mode':'part_time'},
    {'research_campus':'online'},
    {'is_currently_enrolled_research': True},
    {'is_deferred_research': True},
])
def test_outside_reviewed_scope_is_unknown_not_ineligible(sid, change):
    profile = {**_profile(sid), **change}
    actual = evaluate_research_it_bounded_initial(sid, profile)
    assert actual['status'] == 'unknown'
    assert actual['evaluation_performed'] is False
    assert actual['overall_catalog_scholarship_eligibility'] == 'unknown'


def test_specific_exceptions_are_not_silently_extended():
    monash = evaluate_research_it_bounded_initial(MONASH, {
        **_profile(MONASH), 'is_monash_mgs_joint_research_with_monash_home_institution':True,
    })
    assert monash['evaluation_performed'] is False
    melbourne = evaluate_research_it_bounded_initial(MELBOURNE, {
        **_profile(MELBOURNE), 'is_currently_enrolled_melbourne_graduate_research':True,
    })
    assert melbourne['evaluation_performed'] is False


def test_release_audit_five_scopes_but_catalog_wide_ten():
    report = audit()
    assert report['valid'] is True, report['errors']
    assert report['group_counts'] == {'bachelor':4,'coursework':4,'research':7}
    assert report['catalog_wide_released'] == 10
    assert report['bounded_release_count'] == 5
    assert report['released_policy_scopes'] == 15
    assert report['unreleased_research'] == []
    assert report['funding_terms_exhaustively_verified'] is False


def test_catalog_release_mutation_fails_closed(monkeypatch):
    old = verified_catalog.get_verified_scholarships
    changed = copy.deepcopy(old())
    next(row for row in changed if row['id'] == MONASH)['verification']['eligibility_automation_ready'] = True
    monkeypatch.setattr(verified_catalog,'get_verified_scholarships',lambda:changed)
    with pytest.raises(RuntimeError):
        bounded_research_it_scope_info(MONASH)
    assert audit()['valid'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog on Mac')
@pytest.mark.parametrize('sid,field', [
    (MONASH,'meets_monash_mgs_english_proficiency'),
    (MELBOURNE,'has_applied_for_melbourne_research_degree'),
])
def test_prolog_only_satisfied_violated_unknown(sid, field):
    profile = _profile(sid)
    if sid == MELBOURNE:
        profile['meets_melbourne_research_course_entry_requirements'] = True
    for input_value, expected in [(True,'eligible'),(False,'ineligible'),(None,'unknown')]:
        candidate = {**profile, field:input_value}
        actual = evaluate_research_it_bounded_initial(sid,candidate)
        assert actual['status'] == expected
        assert actual['reasoning_engine'] == 'swi_prolog'
        assert actual['evaluation_performed'] is True
        assert actual['checked_requirement_count'] == 6
        assert len(actual['conditions']) == 6
        assert actual['overall_catalog_scholarship_eligibility'] == 'unknown'
        assert actual['award_received'] == 'not_determined'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog on Mac')
def test_mvp_all_fifteen_integrated_no_unreviewed_catalog_release():
    from backend.app.all_scholarships_service import screen_focused_mvp
    for sid in (MONASH,MELBOURNE):
        profile = _profile(sid)
        profile['meets_monash_mgs_english_proficiency'] = True
        profile['has_applied_for_melbourne_research_degree'] = True
        profile['meets_melbourne_research_course_entry_requirements'] = True
        result = screen_focused_mvp(profile)
        assert result['screened_count'] == 15
        assert result['released_catalog_wide_initial_policies_count'] == 10
        assert result['released_bounded_initial_policies_count'] == 5
        assert result['released_initial_policy_scopes_count'] == 15
        row = next(row for row in result['results'] if row['target_id'] == sid)
        assert row['status'] == 'unknown'
        assert row['evaluation_performed'] is False
        assert row['bounded_initial_scheme_eligibility']['status'] == 'eligible'
        assert row['bounded_initial_scheme_eligibility']['reasoning_engine'] == 'swi_prolog'
