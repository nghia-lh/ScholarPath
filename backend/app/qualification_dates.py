
"""Test-date comparability helpers; no eligibility decisions.

The official rule may prescribe an explicit accepted test-date window.
Without such a window, no expiry is assumed. When a window is present,
only an exact ISO test_date can establish a comparable score.
"""

from __future__ import annotations

from datetime import date
from typing import Any


DATE_KEYS = ("test_date_not_before", "test_date_not_after")


def parse_iso_date(value: Any) -> date | None:
    """Strict YYYY-MM-DD, rejecting partial and malformed dates."""
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def validate_test_date_window(rule: dict[str, Any]) -> None:
    """Validate an explicitly sourced date window; no default expiry."""
    bounds = []
    for key in DATE_KEYS:
        raw = rule.get(key)
        if raw is None:
            bounds.append(None)
            continue
        parsed = parse_iso_date(raw)
        if parsed is None:
            raise ValueError(f"{key} must be an ISO date (YYYY-MM-DD)")
        bounds.append(parsed)
    start, end = bounds
    if start is not None and end is not None and start > end:
        raise ValueError("Test date lower bound exceeds upper bound")


def test_date_comparable(record: dict[str, Any], rule: dict[str, Any]) -> bool:
    """Whether the dated result can be compared against this rule.

    A False result means missing/non-comparable evidence (unknown),
    not that the applicant failed an eligibility condition.
    """
    start_raw = rule.get("test_date_not_before")
    end_raw = rule.get("test_date_not_after")
    if start_raw is None and end_raw is None:
        return True

    test_date = parse_iso_date(record.get("test_date"))
    if test_date is None:
        return False
    start = parse_iso_date(start_raw) if start_raw is not None else None
    end = parse_iso_date(end_raw) if end_raw is not None else None
    return ((start is None or test_date >= start)
            and (end is None or test_date <= end))
