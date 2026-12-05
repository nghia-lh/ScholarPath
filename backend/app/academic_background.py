
"""Normalize self-reported academic history for verified scholarship rules.

This module performs data extraction and comparability checks only.
It does not decide admission or scholarship eligibility, authenticate
transcripts, or infer degree/credit equivalence.
"""

from __future__ import annotations

import math
from typing import Any


ACADEMIC_FIELDS = frozenset({
    "has_completed_degree",
    "completed_subject_credits",
})


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def resolve_completed_degree(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> bool | None:
    """Return True for an explicitly completed matching degree; else unknown.

    academic_history is a list of {degree_level, status, field?, ...}.
    The rule must specify the EXACT degree_level. In-progress records
    are not proof of completion. Missing matches are not proof of absence.
    """

    required = rule.get("degree_level")
    history = profile.get("academic_history")

    if not _nonempty(required) or not isinstance(history, list):
        return None

    for item in history:
        if not isinstance(item, dict):
            return None

        if (
            not _nonempty(item.get("degree_level"))
            or not _nonempty(item.get("status"))
        ):
            return None

    return True if any(
        item["degree_level"] == required
        and item["status"] == "completed"
        for item in history
    ) else None


def resolve_subject_credits(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> float | None:
    """Sum completed credits for an exact subject code and credit system.

    Expected coursework items: {course_id, subject_code, credits,
    credit_system, status}. Distinct course_id avoids double counting.
    coursework_complete=True attests the list is exhaustive; only then
    may an absence of matching courses be treated as zero.
    No ECTS/US/other conversion is attempted.
    """

    subject = rule.get("subject_code")
    system = rule.get("credit_system")
    records = profile.get("coursework")

    if (
        not _nonempty(subject)
        or not _nonempty(system)
        or not isinstance(records, list)
    ):
        return None

    seen: set[str] = set()
    total = 0.0
    matched = False

    for record in records:
        if not isinstance(record, dict):
            return None

        course_id = record.get("course_id")

        if not _nonempty(course_id) or course_id in seen:
            return None

        seen.add(course_id)

        if (
            not _nonempty(record.get("subject_code"))
            or not _nonempty(record.get("status"))
        ):
            return None

        if record["subject_code"] != subject:
            continue

        if record.get("credit_system") != system:
            return None

        if record["status"] != "completed":
            return None

        credits = record.get("credits")

        if (
            isinstance(credits, bool)
            or not isinstance(credits, (int, float))
            or not math.isfinite(credits)
            or credits < 0
        ):
            return None

        total += float(credits)
        matched = True

    if matched:
        return total

    return (
        0.0
        if profile.get("coursework_complete") is True
        else None
    )


def resolve_academic_value(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> bool | float | None:
    """Dispatch structured academic values without evaluating the rule."""

    field = rule.get("field")

    if field == "has_completed_degree":
        return resolve_completed_degree(profile, rule)

    if field == "completed_subject_credits":
        return resolve_subject_credits(profile, rule)

    raise ValueError(
        f"Unsupported academic profile field: {field}"
    )
