
"""Prepare post-Bachelor professional experience for ScholarPath.

This module normalizes applicant-reported work history.
It does NOT determine scholarship eligibility.

All eligibility comparisons remain in SWI-Prolog.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any


DAYS_PER_YEAR = 365.2425


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None

    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None

    return parsed if parsed.isoformat() == value else None


def resolve_post_bachelor_professional_years(
    profile: dict[str, Any],
    *,
    require_field_relevance: bool = True,
) -> float | None:
    """Return professional experience years or None (unknown).

    Expected profile fields:
        bachelor_completion_date
        application_reference_date (optional)
        professional_experiences

    Each experience provides:
        start_date
        end_date (or ongoing=True)
        employment_type="professional"
        relevant_to_target=True/False

    require_field_relevance defaults to True to preserve the existing
    DAAD/relevance-aware behaviour. Set False only for a source-reviewed
    scholarship rule that does NOT require field-related employment.
    The returned value is self-reported, not independently
    verified employment evidence.
    """

    if not isinstance(profile, dict) or not isinstance(require_field_relevance, bool):
        return None

    graduation = _parse_date(
        profile.get("bachelor_completion_date")
    )

    raw_reference = profile.get(
        "application_reference_date"
    )

    reference = _parse_date(raw_reference)

    if raw_reference is not None and reference is None:
        return None

    # Experience is measured at the application's actual cutoff, including
    # historical cycles. Never count employment beyond an unspecified cutoff.
    # In particular, the current date is NOT a valid historical cycle default.
    if reference is None:
        return None

    records = profile.get("professional_experiences")

    if graduation is None or graduation > reference:
        return None

    if not isinstance(records, list) or not records:
        return None

    periods: list[tuple[date, date]] = []

    for record in records:
        if not isinstance(record, dict):
            return None

        relevance = record.get("relevant_to_target")

        if require_field_relevance:
            if relevance is False:
                continue
            if relevance is not True:
                return None

        if record.get("employment_type") != "professional":
            return None

        start = _parse_date(record.get("start_date"))
        end = _parse_date(record.get("end_date"))

        if end is None and record.get("ongoing") is True:
            end = reference

        if start is None or end is None:
            return None

        if start > end or end > reference:
            return None

        # Employment before Bachelor's completion is excluded.
        start = max(start, graduation)

        if start > end:
            continue

        periods.append((start, end))

    if not periods:
        if require_field_relevance and all(
            isinstance(record, dict)
            and record.get("relevant_to_target") is False
            for record in records
        ):
            return 0.0

        return None

    # Merge overlapping employment intervals.
    periods.sort()

    merged: list[tuple[date, date]] = []

    for start, end in periods:
        if (
            merged
            and start <= merged[-1][1] + timedelta(days=1)
        ):
            previous_start, previous_end = merged[-1]

            merged[-1] = (
                previous_start,
                max(previous_end, end),
            )
        else:
            merged.append((start, end))

    days = sum(
        (end - start).days + 1
        for start, end in merged
    )

    return days / DAYS_PER_YEAR
