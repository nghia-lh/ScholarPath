
"""Normalize self-reported research papers for ScholarPath.

This module does not determine eligibility or authenticate
publication status, indexing, ranking, or authorship.
SWI-Prolog remains the eligibility reasoning engine.
"""

from __future__ import annotations

from typing import Any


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
            f"title:{title.strip().casefold()}"
        }

        if doi and doi.strip():
            keys.add(
                f"doi:{doi.strip().casefold()}"
            )

        if url and url.strip():
            keys.add(
                f"url:{url.strip()}"
            )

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
    def records(key, fields):
        raw = profile.get(key)
        if not isinstance(raw, list):
            return None
        return [{k: r[k] for k in fields if k in r and isinstance(r[k], (str,int,float,bool))} for r in raw if isinstance(r,dict)]
    proposal = profile.get('research_proposal')
    return {'papers': records('research_papers', ('title','status','research_area','author_position','total_authors','is_co_first_author','is_corresponding_author','venue_name','venue_type','publication_year','doi')),
            'experience': records('research_experiences', ('title','role','organization','institution','research_field','description','start_date','end_date','is_ongoing')),
            'proposal': {k:v for k,v in proposal.items() if k in ('title','status','research_field','objectives','methodology') and isinstance(v,str)} if isinstance(proposal,dict) else None,
            'scope':'self_reported_selection_context_not_scored'}
