"""Batch 272: NUS course evidence must be authoritative before any Prolog route fact.

Only programme identity/route evidence is checked here; scholarship eligibility
remains outside the bounded preview and only SWI-Prolog reasons over rules.
"""
import copy
import json
from pathlib import Path

import pytest

from backend.app.nus_research_computing_route import preview_nus_research_computing_route
from backend.app.nus_asean_programme_context import resolve_nus_asean_programme_fact

ROOT = Path(__file__).resolve().parents[2]
CS = 'nus_computing_phd_computer_science_2026_27'
SOURCE_ID = 'src_nus_computing_phd_cs_2026'
IDS = (SOURCE_ID, 'src_nus_research', 'src_nus_computing_phd_research_scholarship_2026')


def fixtures():
    read = lambda name: json.loads((ROOT / 'data/verified' / name).read_text())
    awards, programmes, sources = read('scholarships.json'), read('programs.json'), read('sources.json')
    award = next(a for a in awards if a['id'] == 'nus_research_scholarship')
    return copy.deepcopy(award), copy.deepcopy(programmes), copy.deepcopy(sources)


@pytest.mark.parametrize('field,value', [
    ('status', 'pending_review'),
    ('source_type', 'third_party_blog'),
    ('country', 'Australia'),
])
def test_nus_asean_does_not_inject_programme_fact_with_relabelled_source(field, value):
    _, programmes, sources = fixtures()
    next(s for s in sources if s['id'] == SOURCE_ID)[field] = value
    facts, ctx = resolve_nus_asean_programme_fact({
        'selected_verified_programme_id': CS,
        'is_nus_asean_research_degree_at_nus': True,
    }, programmes, sources)
    assert facts['is_nus_asean_research_degree_at_nus'] is None
    assert ctx['status'] == 'programme_source_unverified'
    assert ctx['study_at_nus_fact_supplied'] is False


@pytest.mark.parametrize('source_id', IDS)
@pytest.mark.parametrize('field,value', [
    ('status', 'pending_review'),
    ('source_type', 'third_party_blog'),
    ('country', 'Australia'),
])
def test_nus_research_does_not_infer_route_using_tampered_official_source(source_id, field, value):
    award, programmes, sources = fixtures()
    next(s for s in sources if s['id'] == source_id)[field] = value
    result = preview_nus_research_computing_route(
        award, {'selected_verified_programme_id': CS}, programmes, sources)
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] is None
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['reason'] == 'source_or_programme_scope_untrusted'


@pytest.mark.parametrize('value', [1, 0, 'true', 'false', [], {}])
def test_nus_research_rejects_non_boolean_explicit_route_claim(value):
    award, programmes, sources = fixtures()
    result = preview_nus_research_computing_route(award, {
        'selected_verified_programme_id': CS,
        'is_nus_computing_full_time_phd': value,
    }, programmes, sources)
    assert result['status'] == 'unknown'
    assert result['reason'] == 'conflicting_programme_claim'
    assert result['reasoning_engine'] is None


@pytest.mark.parametrize('value', [[], {}, 123, True])
def test_nus_research_unhashable_or_invalid_programme_id_fails_closed(value):
    award, programmes, sources = fixtures()
    result = preview_nus_research_computing_route(award, {
        'selected_verified_programme_id': value,
    }, programmes, sources)
    assert result['status'] == 'unknown'
    assert result['reason'] == 'unreviewed_programme'
    assert result['reasoning_engine'] is None
