"""Regressions for Research MVP: ranking != eligibility, incomplete != released."""
import pytest

from backend.app.research_publication_metadata import parse_publication_rank
from scripts.audit_research_mvp_1c4d144 import audit, TARGETS


def test_all_three_research_scholarships_remain_unreleased():
    report = audit()
    assert not report['all_still_blocked']  # two standard policies released; Oxford still staged
    assert {row['id'] for row in report['scholarships']} == set(TARGETS)
    for row in report['scholarships']:
        assert row['overall_eligibility'] == 'unknown'
        assert row['eligibility_release'] is (row['id'] != 'oxford_clarendon_scholarship')
        assert bool(row['release_blockers']) is (row['id'] == 'oxford_clarendon_scholarship')
        assert row['official_url'].startswith('https://')


@pytest.mark.parametrize('system,rank,kind', [
    ('core', 'A*', 'conference'), ('core', 'A', 'conference'),
    ('core', 'B', 'conference'), ('core', 'C', 'conference'),
    ('jcr', 'Q1', 'journal'), ('scimago', 'Q4', 'journal'),
])
def test_paper_ranking_is_self_reported_only(system, rank, kind):
    actual = parse_publication_rank({
        'ranking_system': system, 'ranking': rank, 'type': kind,
        'ranking_year': '2025', 'ranking_source_url': 'https://example.edu/ranking',
    })
    assert actual['status'] == 'self_reported'
    assert actual['value'] == rank
    assert actual['verified'] is False
    assert 'eligibility' not in actual


@pytest.mark.parametrize('system,rank,kind', [
    ('core', 'Q1', 'conference'), ('jcr', 'A*', 'journal'),
    ('core', 'A*', 'journal'), ('scimago', 'Q1', 'conference'),
    ('invalid', 'Q1', 'journal'),
])
def test_incompatible_rank_does_not_become_fact(system, rank, kind):
    actual = parse_publication_rank({
        'ranking_system': system, 'ranking': rank, 'type': kind,
        'ranking_year': '2025', 'ranking_source_url': 'https://example.edu/rank',
    })
    assert actual == {'status': 'unknown', 'verified': False, 'value': None}


def test_missing_ranking_year_or_source_never_inferred():
    assert parse_publication_rank({'ranking_system': 'core', 'ranking': 'A*',
                                   'type': 'conference'})['status'] == 'unknown'


def test_no_q1_to_a_star_conversion():
    a = parse_publication_rank({'ranking_system':'jcr','ranking':'Q1',
                                'type':'journal','ranking_year':2025,
                                'ranking_source_url':'https://example.edu'})
    assert a['value'] == 'Q1' and a['system'] == 'jcr'
