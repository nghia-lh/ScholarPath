"""Prolog authority and all-15 release acceptance boundary regression."""
import copy
import shutil

import pytest

from scripts.audit_mvp_release_1c4d235 import audit
from backend.app import verified_catalog
from backend.app.all_scholarships_service import screen_focused_mvp


def test_all_15_mvp_policy_release_integrity():
    result = audit()
    assert result['valid'] is True, result['errors']
    assert result['catalog_count'] == 54
    assert result['group_counts'] == {'bachelor': 4, 'coursework': 4, 'research': 7}
    assert (result['catalog_wide_released'], result['bounded_release_count']) == (10, 5)
    assert result['released_policy_scopes'] == 15
    assert len(result['unreleased_research']) == 0
    assert result['funding_terms_exhaustively_verified'] is False
    assert result['eligibility_evaluated_by_this_audit'] is False
    assert all(row['official_scholarship_url'] for row in result['rows'])


def test_catalog_release_flip_is_not_silent(monkeypatch):
    original = verified_catalog.get_verified_scholarships
    changed = copy.deepcopy(original())
    next(row for row in changed if row['id'] == 'nus_research_scholarship')['verification']['eligibility_automation_ready'] = True
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', lambda: changed)
    assert audit()['valid'] is False


def test_mvp_duplicate_ids_fails_closed(monkeypatch):
    original = verified_catalog.get_mvp_scope
    changed = copy.deepcopy(original())
    changed['completion_target_15']['ids'][-1] = changed['completion_target_15']['ids'][0]
    monkeypatch.setattr(verified_catalog, 'get_mvp_scope', lambda: changed)
    assert audit()['valid'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_real_mvp_15_unknown_without_profile_no_python_eligibility():
    result = screen_focused_mvp({})
    assert result['screened_count'] == 15
    assert len(result['bounded_releases']) == 5
    for row in result['results']:
        if row['evaluation_performed']:
            assert row['reasoning_engine'] == 'swi_prolog'
        bounded = row.get('bounded_initial_scheme_eligibility')
        if bounded and bounded['evaluation_performed']:
            assert bounded['reasoning_engine'] == 'swi_prolog'
            assert row['status'] == 'unknown'
            assert row['evaluation_performed'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_nus_bounded_prolog_eligible_ineligible_unknown_end_to_end():
    profile = {'nationality':'Vietnam', 'degree_level':'phd', 'nus_entry_cycle':'2026/27',
               'selected_verified_programme_id':'nus_computing_phd_computer_science_2026_27'}
    fields = {'nus_research_scholarship':'has_nus_research_upper_honours_or_equivalent',
              'nus_asean_research_scholarship':'has_nus_asean_official_upper_honours_or_equivalent'}
    for sid, field in fields.items():
        for value, expected in [(True,'eligible'), (False,'ineligible'), (None,'unknown')]:
            row = next(r for r in screen_focused_mvp({**profile, field:value})['results']
                       if r['target_id'] == sid)
            bounded = row['bounded_initial_scheme_eligibility']
            assert bounded['status'] == expected
            assert bounded['reasoning_engine'] == 'swi_prolog'
            assert row['status'] == 'unknown' and row['evaluation_performed'] is False
