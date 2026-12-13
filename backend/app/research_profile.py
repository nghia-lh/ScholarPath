
"""Normalize self-reported research papers for ScholarPath.

This module does not determine eligibility or authenticate
publication status, indexing, ranking, or authorship.
SWI-Prolog remains the eligibility reasoning engine.
"""

from __future__ import annotations

from typing import Any
import math
import re
from urllib.parse import urlsplit, unquote
from .research_publication_metadata import parse_publication_rank


KNOWN_STATUSES = frozenset({
    "submitted",
    "under_review",
    "accepted",
    "published",
    "preprint",
})

RESEARCH_COUNT_FIELDS = frozenset({
    "research_papers_declared_count",
    "research_papers_accepted_count",
    "research_papers_published_count",
})


def _doi_identity(value: str) -> str | None:
    """Normalize DOI spellings for identity only; do not authenticate a DOI."""
    value = value.strip()
    if value.casefold().startswith("doi:"):
        value = value[4:].strip()
    elif value.casefold().startswith(("https://", "http://")):
        try:
            parsed = urlsplit(value)
        except ValueError:
            return None
        if parsed.hostname not in {"doi.org", "dx.doi.org"}:
            return None
        value = unquote(parsed.path.lstrip("/"))
    if not re.fullmatch(r"10\.\d{4,9}/\S+", value, re.IGNORECASE):
        return None
    return value.casefold()


def publication_counts(
    profile: dict[str, Any],
) -> dict[str, int] | None:
    """Count applicant-reported research papers.

    A missing research_papers list is unknown.
    An explicit empty list means zero reported papers.

    Incomplete records or duplicate paper identities
    produce unknown instead of an unreliable count.
    """

    if not isinstance(profile, dict):
        return None

    records = profile.get("research_papers")

    if not isinstance(records, list):
        return None

    accepted = 0
    published = 0
    seen: set[str] = set()

    for record in records:
        if not isinstance(record, dict):
            return None

        title = record.get("title")
        status = record.get("status")

        if not isinstance(title, str) or not title.strip():
            return None

        if (
            not isinstance(status, str)
            or status not in KNOWN_STATUSES
        ):
            return None

        doi = record.get("doi")
        url = record.get("paper_url")

        if doi is not None and not isinstance(doi, str):
            return None

        if url is not None and not isinstance(url, str):
            return None

        # Check all available identities to prevent
        # counting the same publication more than once.
        keys = {
            f"title:{' '.join(title.split()).casefold()}"
        }

        if doi and doi.strip():
            keys.add(
                f"doi:{_doi_identity(doi) or doi.strip().casefold()}"
            )

        if url and url.strip():
            keys.add(f"url:{url.strip()}")
            url_doi = _doi_identity(url)
            if url_doi is not None:
                keys.add(f"doi:{url_doi}")
                declared_doi = _doi_identity(doi) if doi else None
                if declared_doi is not None and declared_doi != url_doi:
                    return None

        if not keys.isdisjoint(seen):
            return None

        seen.update(keys)

        if status in {"accepted", "published"}:
            accepted += 1

        if status == "published":
            published += 1

    return {
        "research_papers_declared_count": len(records),
        "research_papers_accepted_count": accepted,
        "research_papers_published_count": published,
    }


def resolve_research_count(
    profile: dict[str, Any],
    field: str,
) -> int | None:
    """Resolve an applicant count without evaluating a rule."""

    if field not in RESEARCH_COUNT_FIELDS:
        raise ValueError(
            f"Unsupported research field: {field}"
        )

    counts = publication_counts(profile)

    if counts is None:
        return None

    return counts[field]


def research_inventory(profile: dict) -> dict:
    """Descriptive self-reported evidence only; never a competitive score."""
    def scalar(v):
        return isinstance(v, (str, int, float, bool)) and (not isinstance(v, float) or math.isfinite(v))

    def records(key, fields):
        raw = profile.get(key)
        if not isinstance(raw, list) or any(not isinstance(r, dict) for r in raw):
            return None
        return [{k: r[k] for k in fields if k in r and scalar(r[k])} for r in raw]

    papers = records('research_papers', ('title','status','research_area','author_position','total_authors',
        'is_co_first_author','is_corresponding_author','venue_name','venue_type','publication_year',
        'acceptance_date','doi','paper_url','indexing','ranking_system','ranking','ranking_year','ranking_source_url'))
    if papers is not None:
        for paper in papers:
            if any(paper.get(k) not in (None, '') for k in ('ranking_system','ranking','ranking_year','ranking_source_url')):
                # Rank context is optional, not an award requirement. Never
                # assert an independently verified rank or convert systems.
                rank = parse_publication_rank(paper)
                paper['ranking_metadata_status'] = ('self-reported; not verified' if rank['status'] == 'self_reported'
                    else 'self-reported; incomplete or incompatible')
    proposal = profile.get('research_proposal')
    return {'papers': papers,
            'experience': records('research_experiences', ('title','role','organization','institution','research_field','description','start_date','end_date','is_ongoing')),
            'proposal': {k:v for k,v in proposal.items() if k in ('title','status','research_field','objectives','methodology') and isinstance(v,str)} if isinstance(proposal,dict) else None,
            'scope':'self_reported_selection_context_not_scored'}
