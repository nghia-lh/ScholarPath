"""Batch 234: two narrowly bounded NUS scholarship academic policy releases."""
from __future__ import annotations

import copy
import json
import pytest

from backend.app.nus_bounded_initial_release import (
    POLICIES, SIGNOFF, bounded_nus_scope_info, evaluate_nus_bounded_initial,
)
from backend.app.all_scholarships_service import screen_focused_mvp


@pytest.mark.parametrize('sid', list(POLICIES))
def test_reviewed_source_scope_is_explicit_and_narrow(sid):
    info = bounded_nus_scope_info(sid)
    assert info['catalog_wide_release'] is False
    assert info['entry_cycle'] == '2026/27'
    assert len(info['approved_programme_ids']) == 2
    assert info['competitive_award_selection'] == 'not_evaluated'
    assert info['admission_eligibility'] == 'not_evaluated'


@pytest.mark.parametrize('sid', list(POLICIES))
@pytest.mark.parametrize('profile', [
    {}, {'nationality':'Singapore','degree_level':'phd','nus_entry_cycle':'2026/27'},
    {'nationality':'Vietnam','degree_level':'research_master','nus_entry_cycle':'2026/27'},
    {'nationality':'Vietnam','degree_level':'phd','nus_entry_cycle':'2027/28'},
    {'nationality':'Vietnam','degree_level':'phd','nus_entry_cycle':'2026/27',
     'selected_verified_programme_id':'fabricated'},
])
def test_outside_scope_never_publishes_eligibility(sid, profile):
    result = evaluate_nus_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'


@pytest.mark.parametrize('sid', list(POLICIES))
def test_unverified_honours_remains_prolog_unknown_when_selected(sid):
    pytest.importorskip('shutil')
    import shutil
    if not shutil.which('swipl'):
        pytest.skip('SWI-Prolog must run on Mac')
    profile = {
        'nationality':'Vietnam','degree_level':'phd','nus_entry_cycle':'2026/27',
        'selected_verified_programme_id':'nus_computing_phd_computer_science_2026_27',
    }
    result = evaluate_nus_bounded_initial(sid, profile)
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is True
    assert result['checked_requirement_count'] == len(POLICIES[sid]['ids']) + 2


@pytest.mark.parametrize('sid,honours', [
    ('nus_research_scholarship', 'has_nus_research_upper_honours_or_equivalent'),
    ('nus_asean_research_scholarship', 'has_nus_asean_official_upper_honours_or_equivalent'),
])
def test_prolog_honours_satisfied_violated_and_unknown(sid, honours):
    import shutil
    if not shutil.which('swipl'):
        pytest.skip('SWI-Prolog must run on Mac')
    profile = {
        'nationality':'Vietnam','degree_level':'phd','nus_entry_cycle':'2026/27',
        'selected_verified_programme_id':'nus_computing_phd_information_systems_2026_27',
    }
    for input_value, expected in [(True,'eligible'),(False,'ineligible'),(None,'unknown')]:
        candidate = {**profile, honours: input_value}
        result = evaluate_nus_bounded_initial(sid,candidate)
        assert result['reasoning_engine'] == 'swi_prolog'
        assert result['status'] == expected
        assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
        assert result['award_received'] == 'not_determined'


def test_focused_mvp_count_separates_catalog_and_bounded():
    import shutil
    if not shutil.which('swipl'):
        pytest.skip('SWI-Prolog must run on Mac')
    result = screen_focused_mvp({})
    assert result['released_catalog_wide_initial_policies_count'] == 10
    assert result['released_bounded_initial_policies_count'] == 5
    assert result['released_initial_policy_scopes_count'] == 15
    assert len(result['bounded_releases']) == 5
    for sid in POLICIES:
        row = next(item for item in result['results'] if item['target_id']==sid)
        assert row['status'] == 'unknown'
        assert row['bounded_initial_scheme_eligibility']['status'] == 'unknown'


def test_signoff_mutation_fails_closed(monkeypatch):
    from pathlib import Path
    from backend.app import nus_bounded_initial_release as mod
    original = mod.Path
    class FakePath:
        pass
    # A bad reviewed requirement count must never gain release simply because
    # its Prolog result happens to say satisfied.
    from backend.app import verified_catalog
    prev = verified_catalog.get_verified_scholarships
    def tampered():
        rows=copy.deepcopy(prev())
        target=next(row for row in rows if row['id']=='nus_research_scholarship')
        target['verification']['eligibility_automation_ready']=True
        return rows
    monkeypatch.setattr(verified_catalog,'get_verified_scholarships',tampered)
    with pytest.raises(RuntimeError):
        bounded_nus_scope_info('nus_research_scholarship')


def test_read_only_source_and_release_audit():
    from scripts.audit_nus_two_bounded_release_1c4d234 import audit
    outcome = audit()
    assert outcome['valid'] is True
    assert outcome['scope_count'] == 2
    assert outcome['award_or_admission_inferred'] is False
    assert outcome['catalogue_wide_release_changed'] is False


def test_policy_rule_mutation_rejected(monkeypatch, tmp_path):
    # Digest pins reviewed atomic rule definitions: changing a hard threshold
    # or source while leaving the published signoff is never trusted.
    from backend.app import nus_bounded_initial_release as mod
    original_path = mod.Path
    target = tmp_path / 'reports' / 'requirement_reviews.json'
    target.parent.mkdir()
    canonical = original_path(mod.__file__).resolve().parents[2] / 'reports/requirement_reviews.json'
    data = json.loads(canonical.read_text(encoding='utf-8'))
    data['nus_asean_research_scholarship']['requirements'][0]['expected'] = 'master_coursework'
    target.write_text(json.dumps(data), encoding='utf-8')
    class ProxyPath:
        def __new__(cls, path):
            if str(path) == str(mod.__file__):
                return tmp_path / 'backend' / 'app' / 'nus_bounded_initial_release.py'
            return original_path(path)
    monkeypatch.setattr(mod, 'Path', ProxyPath)
    with pytest.raises((RuntimeError, FileNotFoundError)):
        mod.bounded_nus_scope_info('nus_asean_research_scholarship')
