"""Course identity must be source-owned and reasoned by SWI-Prolog, not Python.

The genuine Australian university PhD pages are only verified for programme
identity, not full admission/award eligibility. No false scholarship release.
"""
from __future__ import annotations
import copy
import shutil

import pytest

from backend.app import verified_catalog
from backend.app.research_it_2027_initial_release import (
    MONASH, MELBOURNE, POLICIES, _verified_programme_route_rule,
    bounded_research_it_scope_info, evaluate_research_it_bounded_initial,
)


def _profile(sid: str) -> dict:
    p = POLICIES[sid]
    return {
        'nationality': 'Vietnam', 'is_international_student': True, 'degree_level': 'phd',
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': p['programme_id'],
        'research_study_mode': 'full_time',
        'research_campus': p['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'meets_monash_mgs_english_proficiency': True,
        'has_applied_for_melbourne_research_degree': True,
        'meets_melbourne_research_course_entry_requirements': True,
    }


@pytest.mark.parametrize('sid', (MONASH, MELBOURNE))
def test_real_course_is_independently_catalogued_and_source_owned(sid):
    p = POLICIES[sid]
    programme = next(x for x in verified_catalog.get_verified_programs()
                     if x['id'] == p['programme_id'])
    rule = _verified_programme_route_rule(sid)
    assert programme['verification']['requirements_complete'] is False
    assert programme['verification']['eligibility_automation_ready'] is False
    assert programme['eligibility_rules'] == []
    assert rule['field'] == 'selected_verified_programme_id'
    assert rule['operator'] == 'equals'
    assert rule['expected'] == p['programme_id']
    assert rule['source_ids'] == [p['programme_source_id']]
    info = bounded_research_it_scope_info(sid)
    assert info['catalog_wide_release'] is False
    assert info['reviewed_requirement_count'] == 3
    assert info['bounded_prolog_condition_count'] == 6


@pytest.mark.parametrize('sid', (MONASH, MELBOURNE))
def test_source_url_tampering_fails_closed(sid, monkeypatch):
    sources = copy.deepcopy(verified_catalog.get_verified_sources())
    next(x for x in sources if x['id'] == POLICIES[sid]['programme_source_id'])['url'] = 'https://example.org/forged'
    monkeypatch.setattr(verified_catalog, 'get_verified_sources', lambda: sources)
    with pytest.raises(RuntimeError, match='provenance mismatch'):
        bounded_research_it_scope_info(sid)


@pytest.mark.parametrize('sid', (MONASH, MELBOURNE))
def test_unreviewed_route_never_publishes_eligibility(sid):
    result = evaluate_research_it_bounded_initial(
        sid, {**_profile(sid), 'selected_verified_programme_id': 'unverified_course'})
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Needs real SWI-Prolog')
@pytest.mark.parametrize('sid', (MONASH, MELBOURNE))
def test_real_prolog_reports_sourced_fourth_route_leaf(sid):
    result = evaluate_research_it_bounded_initial(sid, _profile(sid))
    assert result['evaluation_performed'] is True
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == 'eligible'
    assert result['checked_requirement_count'] == 6
    assert len(result['conditions']) == 6
    assert result['programme_condition_source_id'] == POLICIES[sid]['programme_source_id']
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert result['award_received'] == 'not_determined'
