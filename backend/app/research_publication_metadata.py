"""Validate *self-reported* publication ranking metadata without inference.

A ranking is contextual metadata, never an eligibility predicate. It is not
verified by this function and must not be converted to Prolog facts asserting
scholarship requirements. No rank conversion between conferences/journals.
"""
from __future__ import annotations

from typing import Any

RANKS_BY_SYSTEM = {
    'core': frozenset({'A*', 'A', 'B', 'C'}),
    'jcr': frozenset({'Q1', 'Q2', 'Q3', 'Q4'}),
    'scimago': frozenset({'Q1', 'Q2', 'Q3', 'Q4'}),
}


def parse_publication_rank(paper: dict[str, Any]) -> dict[str, Any]:
    """Return safe rank metadata or an explicitly unresolved value.

    This is input validation only, not verification with CORE/ICORE, JCR or SJR.
    Unknown, missing and mismatched rankings must not become a positive fact.
    """
    unknown = {'status': 'unknown', 'verified': False, 'value': None}
    if not isinstance(paper, dict):
        return unknown
    system = paper.get('ranking_system')
    rank = paper.get('ranking')
    if not isinstance(system, str) or not isinstance(rank, str):
        return unknown
    system = system.strip().lower()
    rank = rank.strip().upper()
    if system not in RANKS_BY_SYSTEM or rank not in RANKS_BY_SYSTEM[system]:
        return unknown
    venue = paper.get('type', paper.get('venue_type'))
    if isinstance(venue, str) and venue.strip():
        venue = venue.strip().lower()
        # Never claim a CORE conference rank for a journal or a JCR/SJR
        # quartile for a conference. Missing venue is unresolved context,
        # not evidence that the guessed venue is correct.
        if venue in {'journal', 'conference'} and (
            (system == 'core' and venue != 'conference') or
            (system in {'jcr', 'scimago'} and venue != 'journal')
        ):
            return unknown
        if venue not in {'journal', 'conference'}:
            return unknown
    else:
        return unknown
    year = paper.get('ranking_year')
    if isinstance(year, str) and year.isdecimal() and len(year) == 4:
        year = int(year)
    if isinstance(year, bool) or not isinstance(year, int) or not 1990 <= year <= 2100:
        return unknown
    source_url = paper.get('ranking_source_url')
    if not isinstance(source_url, str) or not source_url.startswith(('https://', 'http://')):
        return unknown
    return {
        'status': 'self_reported', 'verified': False,
        'value': rank, 'system': system, 'venue_type': venue,
        'ranking_year': year, 'ranking_source_url': source_url,
    }
