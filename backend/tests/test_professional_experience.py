
"""Tests for applicant-reported professional experience.

These tests verify data normalization, not eligibility.
"""

import pytest

from backend.app.professional_experience import (
    resolve_post_bachelor_professional_years as resolve,
)


def profile(records):
    return {
        "bachelor_completion_date": "2022-06-30",
        "application_reference_date": "2026-01-01",
        "professional_experiences": records,
    }


def job(start, end, **extra):
    return {
        "start_date": start,
        "end_date": end,
        "employment_type": "professional",
        "relevant_to_target": True,
        **extra,
    }


def test_two_years_post_bachelor():
    years = resolve(
        profile([
            job("2022-07-01", "2024-06-30")
        ])
    )

    assert years is not None
    assert years >= 2


def test_pre_graduation_work_excluded():
    years = resolve(
        profile([
            job("2021-01-01", "2023-06-30")
        ])
    )

    assert years is not None
    assert 0.99 < years < 1.01


def test_overlapping_jobs_not_double_counted():
    years = resolve(
        profile([
            job("2022-07-01", "2023-12-31"),
            job("2023-01-01", "2024-06-30"),
        ])
    )

    assert years is not None
    assert 2 <= years < 2.01


def test_missing_graduation_date_unknown():
    item = profile([
        job("2022-07-01", "2024-06-30")
    ])

    item["bachelor_completion_date"] = None

    assert resolve(item) is None


def test_missing_relevance_unknown():
    item = profile([
        {
            "start_date": "2022-07-01",
            "end_date": "2024-06-30",
            "employment_type": "professional",
        }
    ])

    assert resolve(item) is None


def test_research_experience_not_automatically_work():
    item = profile([])

    item["research_experiences"] = [
        {"start_date": "2022-07-01"}
    ]

    assert resolve(item) is None


def test_ongoing_job_uses_reference_date():
    item = profile([
        {
            "start_date": "2024-01-01",
            "ongoing": True,
            "employment_type": "professional",
            "relevant_to_target": True,
        }
    ])

    years = resolve(item)

    assert years is not None
    assert 2 <= years < 2.01


@pytest.mark.parametrize(
    "invalid",
    [
        "2024-13-10",
        "2024-01",
        5,
    ],
)
def test_invalid_dates_unknown(invalid):
    item = profile([
        job(invalid, "2025-01-01")
    ])

    assert resolve(item) is None


def test_irrelevant_work_is_zero():
    item = profile([
        {
            "relevant_to_target": False,
        }
    ])

    assert resolve(item) == 0.0


def test_unsubstantiated_years_not_used():
    item = profile([])

    item["research_years"] = 10
    item["professional_experience_years"] = 10

    assert resolve(item) is None
