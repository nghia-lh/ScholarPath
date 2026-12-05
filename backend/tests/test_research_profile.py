
"""Research Profile regression tests."""

import pytest

from backend.app.research_profile import (
    publication_counts,
    resolve_research_count,
)

from backend.app.profile_evaluator import (
    get_actual_value,
    validate_rule,
)


def paper(title, status, **extra):
    return {
        "title": title,
        "status": status,
        **extra,
    }


def test_missing_papers_are_unknown():
    assert publication_counts({}) is None

    assert resolve_research_count(
        {},
        "research_papers_published_count",
    ) is None


def test_explicit_zero_papers():
    assert publication_counts({
        "research_papers": []
    }) == {
        "research_papers_declared_count": 0,
        "research_papers_accepted_count": 0,
        "research_papers_published_count": 0,
    }


def test_publication_statuses_are_not_interchanged():
    profile = {
        "research_papers": [
            paper("A", "submitted"),
            paper("B", "under_review"),
            paper("C", "preprint"),
            paper("D", "accepted"),
            paper("E", "published"),
        ]
    }

    assert publication_counts(profile) == {
        "research_papers_declared_count": 5,
        "research_papers_accepted_count": 2,
        "research_papers_published_count": 1,
    }


@pytest.mark.parametrize(
    "bad",
    [
        {"status": "published"},
        {"title": "A", "status": ""},
        {"title": "A", "status": "q1"},
        None,
        "paper",
    ],
)
def test_incomplete_paper_returns_unknown(bad):
    assert publication_counts({
        "research_papers": [bad]
    }) is None


def test_duplicate_doi_returns_unknown():
    profile = {
        "research_papers": [
            paper(
                "A",
                "published",
                doi="10.1000/example",
            ),
            paper(
                "A copy",
                "published",
                doi="10.1000/EXAMPLE",
            ),
        ]
    }

    assert publication_counts(profile) is None


def test_no_indexing_or_ranking_inference():
    profile = {
        "research_papers": [
            paper(
                "A",
                "published",
                ranking="Q1",
                indexing="scopus",
            )
        ]
    }

    counts = publication_counts(profile)

    assert counts["research_papers_published_count"] == 1
    assert "q1_count" not in counts


def test_profile_evaluator_resolves_research_count():
    profile = {
        "research_papers": [
            paper("A", "published")
        ]
    }

    assert get_actual_value(
        profile,
        {
            "field": "research_papers_published_count"
        },
    ) == 1


def test_research_fields_are_validatable():
    validate_rule({
        "field": "research_papers_published_count",
        "operator": "minimum",
        "expected": 1,
        "verified": True,
        "source_ids": ["synthetic_test_source"],
    })


def test_submitted_paper_is_not_published():
    profile = {
        "research_papers": [
            paper(
                "A",
                "submitted",
                ranking="Q1",
                doi="10.1000/a",
            )
        ]
    }

    assert get_actual_value(
        profile,
        {
            "field": "research_papers_published_count"
        },
    ) == 0
