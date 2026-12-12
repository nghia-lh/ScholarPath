"""Official 2027 international-applicant bounded route, never an award verdict."""
from __future__ import annotations

import shutil
import pytest

from backend.app.research_it_2027_initial_release import (
    MONASH, MELBOURNE, POLICIES, _international_route_rule,
    evaluate_research_it_bounded_initial, bounded_research_it_scope_info,
)


def _profile(sid: str, nationality='Malaysia', international=True) -> dict:
    return {
        'nationality': nationality, 'is_international_student': international,
        'degree_level': 'phd', 'research_entry_cycle': '2027',
        'selected_verified_programme_id': POLICIES[sid]['programme_id'],
        'research_study_mode': 'full_time',
        'research_campus': POLICIES[sid]['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'meets_monash_mgs_english_proficiency': True,
        'has_applied_for_melbourne_research_degree': True,
        'meets_melbourne_research_course_entry_requirements': True,
    }


@pytest.mark.parametrize('sid', [MONASH, MELBOURNE])
def test_australian_scholarship_official_international_route_is_prolog_leaf(sid):
    rule = _international_route_rule(sid)
    assert rule['field'] == 'is_international_student'
    assert rule['operator'] == 'equals'
    assert rule['expected'] is True
    assert rule['source_ids'] == [POLICIES[sid]['source_id']]
    assert rule['verified'] is True
    assert rule['evidence_excerpt']
    info = bounded_research_it_scope_info(sid)
    assert info['bounded_prolog_condition_count'] == 6
    assert info['reviewed_requirement_count'] == 3
    assert info['catalog_wide_release'] is False


@pytest.mark.parametrize('sid', [MONASH, MELBOURNE])
def test_explicit_domestic_claim_remains_unknown_not_scholarship_ineligible(sid):
    result = evaluate_research_it_bounded_initial(sid, _profile(sid, 'Australia', False))
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reason'] == 'domestic_applicant_outside_international_bounded_review'
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'


@pytest.mark.parametrize('sid', [MONASH, MELBOURNE])
def test_invalid_international_fact_does_not_create_unverified_prolog_claim(sid):
    result = evaluate_research_it_bounded_initial(sid, _profile(sid, international='yes'))
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reason'] == 'invalid_international_student_fact'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires SWI-Prolog')
@pytest.mark.parametrize('sid', [MONASH, MELBOURNE])
def test_real_prolog_international_applicant_non_vietnam_versus_missing_fact(sid):
    for nationality in ('Malaysia', 'Indonesia', 'Singapore'):
        result = evaluate_research_it_bounded_initial(sid, _profile(sid, nationality))
        assert result['status'] == 'eligible'
        assert result['reasoning_engine'] == 'swi_prolog'
        assert result['checked_requirement_count'] == 6
        assert len(result['conditions']) == 6
        assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
        assert result['award_received'] == 'not_determined'
    missing = evaluate_research_it_bounded_initial(sid, _profile(sid, international=None))
    assert missing['status'] == 'unknown'
    assert missing['evaluation_performed'] is True
    assert missing['reasoning_engine'] == 'swi_prolog'
    assert len(missing['conditions']) == 6
