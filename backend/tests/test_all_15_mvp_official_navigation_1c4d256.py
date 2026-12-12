"""Official destination for every priority scholarship must remain student-clickable.

These checks are metadata/integration checks, never eligibility decisions.
"""
from copy import deepcopy

import pytest

from backend.app import verified_catalog
from backend.app.knowledge_base_validator import collect_official_scholarship_link_errors
from backend.app.all_scholarships_service import screen_focused_mvp
from scripts.audit_mvp_release_1c4d235 import audit


def test_all_15_link_to_owned_official_https_source():
    ids = verified_catalog.get_mvp_scope()['completion_target_15']['ids']
    awards = {row['id']: row for row in verified_catalog.get_verified_scholarships()}
    sources = {row['id']: row for row in verified_catalog.get_verified_sources()}
    assert len(ids) == len(set(ids)) == 15
    for sid in ids:
        award = awards[sid]
        assert collect_official_scholarship_link_errors(award, sources, sid) == []
        assert award['official_scholarship_url'].startswith('https://')
        assert award['official_scholarship_url'] == sources[award['official_scholarship_source_id']]['url']
        assert award['official_link_scope'] in ('scholarship_page', 'official_scheme_or_programme_page')


def test_release_audit_reports_all_15_destinations():
    result = audit()
    assert result['valid'], result['errors']
    assert result['official_scholarship_links_checked'] == 15
    assert result['all_15_official_scholarship_links_valid'] is True
    assert all(row['official_scholarship_source_id'] and row['official_scholarship_url'] for row in result['rows'])


@pytest.mark.parametrize('corruption', ['bad_url', 'unowned_source', 'missing_scope'])
def test_release_audit_refuses_bad_student_link(monkeypatch, corruption):
    awards = deepcopy(verified_catalog.get_verified_scholarships())
    target = next(row for row in awards if row['id'] == 'nus_research_scholarship')
    if corruption == 'bad_url':
        target['official_scholarship_url'] = 'https://example.com/invented'
    elif corruption == 'unowned_source':
        target['official_scholarship_source_id'] = 'not-a-source'
    else:
        target['official_link_scope'] = None
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', lambda: awards)
    result = audit()
    assert result['valid'] is False
    assert any('official_link' in error for error in result['errors'])
    assert result['all_15_official_scholarship_links_valid'] is False


def test_focused_mvp_api_refuses_fake_link_before_prolog(monkeypatch):
    awards = deepcopy(verified_catalog.get_verified_scholarships())
    next(row for row in awards if row['id'] == 'oxford_clarendon_scholarship')['official_scholarship_url'] = 'javascript:alert(1)'
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', lambda: awards)
    with pytest.raises(RuntimeError, match='Invalid MVP official scholarship link'):
        screen_focused_mvp({})
