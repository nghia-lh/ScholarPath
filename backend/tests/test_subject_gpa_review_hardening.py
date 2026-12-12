"""Regression fixtures only: no real scholarship criteria are invented or activated."""
from copy import deepcopy
import shutil

import pytest

from backend.app.academic_background import resolve_subject_gpa
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree


SOURCE = 'synthetic_subject_gpa_source'
RULE = {
    'field': 'subject_gpa', 'subject_code': 'computer_science',
    'credit_system': 'ECTS', 'scale': '4.0',
    'calculation_method': 'credit_weighted_mean',
    'operator': 'minimum', 'expected': 3.3,
    'verified': True, 'source_ids': [SOURCE],
}


def course(cid, credits, grade, **updates):
    obj = {
        'course_id': cid, 'subject_code': 'computer_science',
        'credit_system': 'ECTS', 'status': 'completed',
        'grade_scale': '4.0', 'credits': credits, 'grade': grade,
    }
    obj.update(updates)
    return obj


def profile(*courses, complete=True):
    return {'coursework': list(courses), 'coursework_complete': complete}


def test_weighted_subject_gpa_is_arithmetic_not_eligibility():
    p = profile(course('A', 6, 4), course('B', 3, 2))
    assert get_actual_value(p, RULE) == pytest.approx(10 / 3)


@pytest.mark.parametrize('data', [
    profile(course('A', 6, 4), complete=False),
    profile(course('A', 6, 4, grade_scale='10.0')),
    profile(course('A', 6, 4, credit_system='US')),
    profile(course('A', 6, 4), course('A', 3, 2)),
    profile(course('A', 6, 4, status='in_progress')),
    profile(course('A', 6, 5)),
    profile(course('A', 6, True)),
    profile(course('A', 0, 4)),
    profile(),
])
def test_uncomparable_transcripts_are_unknown(data):
    assert resolve_subject_gpa(data, RULE) is None


def test_unrelated_subject_does_not_affect_subject_gpa():
    p = profile(course('A', 3, 3.5), course('B', 7, 1, subject_code='biology'))
    assert resolve_subject_gpa(p, RULE) == 3.5


def test_subject_gpa_rule_needs_explicit_metadata():
    validate_rule(RULE)
    for missing in ('subject_code', 'credit_system', 'scale', 'calculation_method'):
        variant = {k: v for k, v in RULE.items() if k != missing}
        with pytest.raises(ValueError):
            validate_rule(variant)


def test_normalizer_retains_programme_specific_metadata():
    claim = {
        **RULE, 'id': 'cs_major_gpa', 'family': 'academic_grade',
        'kind': 'mandatory', 'evidence_locator': 'Synthetic section',
        'evidence_reviewed': True,
    }
    review = {
        'application_cycle': 'synthetic-2026', 'requirements': [claim],
        'mandatory_requirements_exhaustive': False,
        'exceptions_reviewed': False, 'programme_routes_reviewed': False,
        'cycle_evidence_reviewed': False, 'reviewer_signoff': 'fixture-only',
        'unresolved_mandatory_requirements': ['programme-specific review pending'],
    }
    output = normalize_review(
        {'id': 'synthetic_award', 'source_ids': [SOURCE]},
        review, [{'id': SOURCE}],
    )
    compiled = output['proposed_eligibility_rules'][0]
    assert compiled['subject_code'] == 'computer_science'
    assert compiled['credit_system'] == 'ECTS'
    assert compiled['scale'] == '4.0'
    assert compiled['calculation_method'] == 'credit_weighted_mean'
    assert output['eligibility_automation_activated'] is False


@pytest.mark.parametrize('field,extras', [
    ('has_completed_degree', {'degree_level': 'bachelor', 'operator': 'equals', 'expected': True}),
    ('completed_subject_credits', {'subject_code': 'mathematics', 'credit_system': 'ECTS', 'operator': 'minimum', 'expected': 15}),
    ('academic_tests', {'certificate': 'GRE', 'test_date_not_before': '2024-01-01', 'operator': 'minimum', 'expected': 300}),
])
def test_normalizer_preserves_existing_specialized_metadata(field, extras):
    claim = {
        'id': 'synthetic_claim', 'kind': 'mandatory', 'family': 'other_mandatory',
        'field': field, 'source_ids': [SOURCE],
        'evidence_locator': 'Fixture', 'evidence_reviewed': True,
        **extras,
    }
    review = {
        'application_cycle': 'synthetic-cycle', 'requirements': [claim],
        'mandatory_requirements_exhaustive': False,
        'exceptions_reviewed': False, 'programme_routes_reviewed': False,
        'cycle_evidence_reviewed': False, 'reviewer_signoff': 'fixture',
        'unresolved_mandatory_requirements': ['unfinished'],
    }
    output = normalize_review({'id': 'test', 'source_ids': [SOURCE]}, review, [{'id': SOURCE}])
    for key, value in extras.items():
        assert output['proposed_eligibility_rules'][0][key] == value


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Real SWI-Prolog required')
def test_subject_gpa_prolog_authoritative_comparison():
    result = evaluate_verified_tree([RULE], profile(course('A', 6, 3.5)), get_actual_value, {SOURCE})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == 'satisfied'
    below = evaluate_verified_tree([RULE], profile(course('A', 6, 3.0)), get_actual_value, {SOURCE})
    assert below['status'] == 'violated'
    incomplete = evaluate_verified_tree([RULE], profile(course('A', 6, 4), complete=False), get_actual_value, {SOURCE})
    assert incomplete['status'] == 'unknown'
