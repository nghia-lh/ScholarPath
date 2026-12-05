
"""Tests for explicit, source-defined test-date comparability."""

import pytest

from backend.app.profile_evaluator import (
    get_actual_value,
    validate_rule,
)
from backend.app.qualification_dates import (
    parse_iso_date,
    validate_test_date_window,
)


def rule(**extras):
    return {
        "field": "language_certificates",
        "certificate": "IELTS Academic",
        "operator": "minimum",
        "expected": 7.0,
        "verified": True,
        "source_ids": ["synthetic_test_source"],
        **extras,
    }


def profile(*records):
    return {"language_certificates": list(records)}


def cert(score, **extras):
    return {"certificate": "IELTS Academic", "score": score, **extras}


def test_no_default_expiry_with_year_only():
    assert get_actual_value(profile(cert("7.5", test_year=2021)), rule()) == 7.5


def test_explicit_window_requires_exact_date():
    assert get_actual_value(
        profile(cert("8.0", test_year=2025)),
        rule(test_date_not_before="2025-01-01"),
    ) is None


def test_boundary_dates_inclusive():
    req = rule(test_date_not_before="2025-01-01", test_date_not_after="2025-12-31")
    assert get_actual_value(profile(cert("7.5", test_date="2025-01-01")), req) == 7.5
    assert get_actual_value(profile(cert("7.0", test_date="2025-12-31")), req) == 7.0


def test_outside_window_not_used_as_comparable_score():
    assert get_actual_value(
        profile(cert("9.0", test_date="2024-12-31")),
        rule(test_date_not_before="2025-01-01"),
    ) is None


def test_select_highest_comparable_not_highest_stale():
    actual = get_actual_value(
        profile(cert("9.0", test_date="2023-01-01"),
                cert("7.5", test_date="2025-07-20")),
        rule(test_date_not_before="2025-01-01"),
    )
    assert actual == 7.5


def test_academic_tests_support_explicit_dates():
    req = {
        "field": "academic_tests", "certificate": "GRE General",
        "operator": "minimum", "expected": 300,
        "verified": True, "source_ids": ["synthetic_test_source"],
        "test_date_not_before": "2024-01-01",
    }
    actual = get_actual_value({"academic_tests": [
        {"exam": "GRE General", "score": "325", "test_date": "2025-02-03"}
    ]}, req)
    assert actual == 325


@pytest.mark.parametrize("bad", ["2025-13-01", "2025-01", "2025-2-01", 2025, "", True])
def test_invalid_dates_not_accepted(bad):
    assert parse_iso_date(bad) is None


def test_invalid_rule_date_rejected():
    with pytest.raises(ValueError):
        validate_rule(rule(test_date_not_before="2025-99-01"))


def test_reverse_rule_bounds_rejected():
    with pytest.raises(ValueError):
        validate_rule(rule(test_date_not_before="2026-01-01", test_date_not_after="2025-01-01"))


def test_date_bounds_not_allowed_for_unrelated_fields():
    with pytest.raises(ValueError):
        validate_rule({
            "field": "nationality", "operator": "equals", "expected": "Vietnam",
            "verified": True, "source_ids": ["synthetic_test_source"],
            "test_date_not_before": "2025-01-01",
        })


def test_year_is_never_converted_to_exact_date():
    req = rule(test_date_not_after="2025-12-31")
    assert get_actual_value(profile(cert("8.0", test_year=2025)), req) is None
