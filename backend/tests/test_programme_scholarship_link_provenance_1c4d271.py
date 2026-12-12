"""Batch 271: scholarship discovery links cannot become unsourced award claims."""
from copy import deepcopy

import pytest
from backend.app import programme_field_fit as fit
from backend.app.verified_catalog import get_verified_programs, get_verified_sources, get_verified_scholarships


def fixture_rows():
    programmes = deepcopy(get_verified_programs())
    sources = {r['id']: deepcopy(r) for r in get_verified_sources()}
    scholarships = {r['id'] for r in get_verified_scholarships()}
    linked = next(p for p in programmes if p.get('verified_scholarship_links'))
    return linked, sources, scholarships


def test_all_existing_verified_links_survive_and_never_claim_award():
    programmes = get_verified_programs()
    sources = {r['id']: r for r in get_verified_sources()}
    ids = {r['id'] for r in get_verified_scholarships()}
    for p in programmes:
        links = fit._reviewed_candidate_scholarship_links(p, sources, ids)
        assert links == (p.get('verified_scholarship_links') or [])
        assert all(link['guaranteed'] is False and link['stage'] == 'potential_consideration_only' for link in links)


@pytest.mark.parametrize('change', ['unknown_scholarship', 'missing_source', 'wrong_country',
                                    'unreviewed', 'unsafe_url', 'wrong_programme',
                                    'wrong_scholarship', 'award_claim', 'bad_stage'])
def test_tampered_link_or_source_is_not_advertised(change):
    p, sources, scholarships = fixture_rows()
    link = p['verified_scholarship_links'][0]
    source = sources[link['source_id']]
    if change == 'unknown_scholarship':
        link['scholarship_id'] = 'invented_scholarship'
    elif change == 'missing_source':
        link['source_id'] = 'missing_source'
    elif change == 'wrong_country':
        source['country'] = 'Unrelated'
    elif change == 'unreviewed':
        source['status'] = 'unverified'
    elif change == 'unsafe_url':
        source['url'] = 'http://unverified.invalid'
    elif change == 'wrong_programme':
        source['program_id'] = 'other_programme'
    elif change == 'wrong_scholarship':
        source['scholarship_id'] = 'other_scholarship'
    elif change == 'award_claim':
        link['guaranteed'] = True
    else:
        link['stage'] = 'approved'
    assert fit._reviewed_candidate_scholarship_links(p, sources, scholarships) == []


def test_duplicate_and_malformed_links_do_not_inflate_count():
    p, sources, scholarships = fixture_rows()
    p['verified_scholarship_links'] += [deepcopy(p['verified_scholarship_links'][0]),
                                        'bad', {'scholarship_id': 'bogus'}]
    links = fit._reviewed_candidate_scholarship_links(p, sources, scholarships)
    assert len(links) == 1
    p['verified_scholarship_links'] = 'wrong_type'
    assert fit._reviewed_candidate_scholarship_links(p, sources, scholarships) == []


def test_shortlist_uses_filtered_links_but_keeps_self_funded(monkeypatch):
    programmes = deepcopy(get_verified_programs())
    linked = next(p for p in programmes if p.get('verified_scholarship_links'))
    linked['verified_scholarship_links'][0]['scholarship_id'] = 'not_in_catalog'
    monkeypatch.setattr(fit, 'get_verified_programs', lambda: programmes)
    result = fit.assess_programme_field_matches('information_technology')
    row = next(r for r in result['programmes'] if r['programme_id'] == linked['id'])
    assert row['candidate_scholarship_links'] == []
    assert row['funding_pathways']['scholarship_link_count'] == 0
    assert row['funding_pathways']['self_funded']['discovery_available'] is True
    assert row['scholarship_eligibility'] == 'not_evaluated'
    assert row['funding_award'] == 'not_evaluated'
