"""Source-gated application calendar, NEVER a scholarship eligibility decision.

The catalog's historical eligibility simulations are independent of availability.
A closing date alone can establish CLOSED after expiry, but cannot establish
OPEN or UPCOMING without a verified opening date. Only independently identified
cycle-specific deadlines are eligible for a calendar conclusion.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from typing import Any

from .monash_2027_international_deadline import (
    DEADLINE as MONASH_2027_R1_CLOSE,
    SCHOLARSHIP_ID as MONASH_ID,
    SOURCE_ID as MONASH_SOURCE,
    SOURCE_URL as MONASH_URL,
)

STATUSES = frozenset({'open', 'closed', 'upcoming', 'unknown'})


def _parse_day(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        result = date.fromisoformat(value)
    except ValueError:
        return None
    return result if result.isoformat() == value else None


def application_calendar_status(
    scholarship: dict[str, Any], sources: dict[str, dict[str, Any]], *,
    as_of: date | None = None,
) -> dict[str, Any]:
    """Produce a display-only status with exact cycle and evidence provenance.

    No user submitted date and no academic profile is involved. Missing or
    ambiguous cycles remain UNKNOWN, never silently interpreted as CLOSED.
    """
    sid = scholarship.get('id')
    # Monash publishes its calendar in Australia. Use the institutional
    # calendar date, not UTC (which may still be yesterday in Melbourne).
    # This affects DISPLAY-ONLY application timing, never Prolog eligibility.
    reference_timezone = (ZoneInfo('Australia/Melbourne')
                          if sid == MONASH_ID else timezone.utc)
    when = as_of if as_of is not None else datetime.now(reference_timezone).date()
    if not isinstance(when, date) or isinstance(when, datetime):
        raise ValueError('as_of must be a date')
    base = {
        'status': 'unknown', 'as_of_date': when.isoformat(),
        'calendar_timezone': ('Australia/Melbourne' if sid == MONASH_ID else 'UTC'),
        'cycle': None, 'opens_on': None, 'closes_on': None,
        'source_id': None, 'source_url': None,
        'reason': 'no_verified_cycle_specific_application_window',
        'separate_from_eligibility': True,
        'verified_round': None, 'verified_round_status': None,
        'published_other_round': None,
    }
    # Existing verified evidence: Monash expressly moved INTERNATIONAL Round 1
    # closing date for 2027 to February 28. Round 3 is NOT 2027-specific.
    if sid == MONASH_ID:
        if (scholarship.get('official_scholarship_source_id') != MONASH_SOURCE
                or scholarship.get('official_scholarship_url') != MONASH_URL
                or sources.get(MONASH_SOURCE, {}).get('url') != MONASH_URL
                or MONASH_SOURCE not in scholarship.get('source_ids', [])):
            return {**base, 'reason': 'official_calendar_evidence_mismatch'}
        close_date = MONASH_2027_R1_CLOSE
        # A known closing date proves CLOSED afterwards, but not whether
        # applications were already open beforehand. No fabricated start date.
        # R1 closure does not imply that the whole MGS scholarship is closed:
        # Monash also publishes an international Round 3.
        return {
            **base, 'status': 'unknown',
            'verified_round': 'international_round_1',
            'verified_round_status': 'closed' if when > close_date else 'unknown',
            'cycle': '2027', 'closes_on': close_date.isoformat(),
            'source_id': MONASH_SOURCE, 'source_url': MONASH_URL,
            'reason': ('round1_closed_other_rounds_not_verified'
                       if when > close_date else 'opening_date_not_verified'),
            'round': 'international_round_1',
            'published_other_round': {
                'round': 'international_round_3',
                'published_deadline_day_month': '08-31',
                'cycle_year_verified': False, 'status': 'unknown',
                'source_id': MONASH_SOURCE, 'source_url': MONASH_URL,
            },
            'note': ('Round 1 closed' if when > close_date else 'Round 1 opening unverified')
                    + '; other international rounds are not cycle-verified.',
        }
    # An unreviewed deadline field or a caller-controlled verification flag
    # cannot authorize an availability claim. Add further scholarship cycles
    # only after verifying their dates against an owned official source.
    return base
