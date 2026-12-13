
"""Academic profile extraction and evaluator integration tests."""

import pytest

from backend.app.academic_background import resolve_academic_value, CreditLowerBound
from backend.app.profile_evaluator import (
    get_actual_value,
    validate_rule,
)


def degree_rule(**extra):
    return {
        "field": "has_completed_degree",
        "degree_level": "bachelor",
        "operator": "equals",
        "expected": True,
        "verified": True,
        "source_ids": ["synthetic_test_source"],
        **extra,
    }


def credits_rule(**extra):
    return {
        "field": "completed_subject_credits",
        "subject_code": "mathematics",
        "credit_system": "ECTS",
        "operator": "minimum",
        "expected": 15,
        "verified": True,
        "source_ids": ["synthetic_test_source"],
        **extra,
    }


def course(course_id, credits=6, **extra):
    return {
        "course_id": course_id,
        "subject_code": "mathematics",
        "credit_system": "ECTS",
        "credits": credits,
        "status": "completed",
        **extra,
    }


def test_completed_bachelor_true():
    assert resolve_academic_value(
        {
            "academic_history": [
                {
                    "degree_level": "bachelor",
                    "status": "completed",
                }
            ]
        },
        degree_rule(),
    ) is True


def test_in_progress_degree_unknown():
    assert get_actual_value(
        {
            "academic_history": [
                {
                    "degree_level": "bachelor",
                    "status": "in_progress",
                }
            ]
        },
        degree_rule(),
    ) is None


def test_no_degree_history_unknown():
    assert get_actual_value({}, degree_rule()) is None


def test_other_degree_not_equivalent():
    assert get_actual_value(
        {
            "academic_history": [
                {
                    "degree_level": "master",
                    "status": "completed",
                }
            ]
        },
        degree_rule(),
    ) is None


def test_credits_exact_system_sum():
    assert get_actual_value(
        {
            "coursework": [
                course("A", 6),
                course("B", 9),
            ]
        },
        credits_rule(),
    ) == CreditLowerBound(15)


def test_no_transcript_unknown():
    assert get_actual_value({}, credits_rule()) is None


def test_no_matching_subject_unknown_if_incomplete():
    assert get_actual_value(
        {
            "coursework": [
                course("A", 6, subject_code="biology")
            ]
        },
        credits_rule(),
    ) is None


def test_no_matching_subject_zero_only_if_exhaustive():
    assert get_actual_value(
        {
            "coursework": [],
            "coursework_complete": True,
        },
        credits_rule(),
    ) == 0.0


def test_credit_system_mismatch_unknown():
    assert get_actual_value(
        {
            "coursework": [
                course("A", 12, credit_system="US")
            ]
        },
        credits_rule(),
    ) is None


def test_unfinished_course_unknown():
    assert get_actual_value(
        {
            "coursework": [
                course("A", 9, status="in_progress")
            ]
        },
        credits_rule(),
    ) is None


def test_duplicate_course_not_double_counted():
    assert get_actual_value(
        {
            "coursework": [
                course("A"),
                course("A"),
            ]
        },
        credits_rule(),
    ) is None


@pytest.mark.parametrize(
    "bad",
    [True, -1, float("nan"), "6"],
)
def test_invalid_credit_values_unknown(bad):
    assert get_actual_value(
        {
            "coursework": [
                course("A", bad)
            ]
        },
        credits_rule(),
    ) is None


def test_rule_validation_accepts_academic_fields():
    validate_rule(degree_rule())
    validate_rule(credits_rule())


def test_rule_validation_requires_metadata():
    with pytest.raises(ValueError):
        validate_rule({
            k: v
            for k, v in degree_rule().items()
            if k != "degree_level"
        })

    with pytest.raises(ValueError):
        validate_rule({
            k: v
            for k, v in credits_rule().items()
            if k != "credit_system"
        })
