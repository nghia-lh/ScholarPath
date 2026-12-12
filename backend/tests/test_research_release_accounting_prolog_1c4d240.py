"""Release accounting must not treat a bounded prerequisite as full policy release."""
from scripts.audit_mvp_release_1c4d235 import audit
from scripts.demo_mvp_prolog_1c4d235 import run_remaining_research_acceptance


def test_five_bounded_research_remain_unreleased_catalog_wide():
    report = audit()
    assert report['valid'] is True, report['errors']
    assert report['mvp_count'] == 15
    assert report['group_counts'] == {'bachelor': 4, 'coursework': 4, 'research': 7}
    assert report['fully_released_catalog_policies'] == 10
    assert report['not_catalog_released_mvp_count'] == 5
    assert report['research_bounded_only_count'] == 5
    assert len(report['not_catalog_released_research_ids']) == 5
    assert set(report['not_catalog_released_research_ids']) == {
        'oxford_clarendon_scholarship',
        'nus_research_scholarship',
        'nus_asean_research_scholarship',
        'monash_graduate_scholarship',
        'melbourne_graduate_research_2026_review',
    }
    assert report['complete_15_scholarship_policy_release'] is False
    assert report['released_policy_scopes'] == 15  # bounded + catalog, not full policies


def test_legacy_research_label_does_not_mask_unreleased_count():
    report = audit()
    assert report['unreleased_research'] == []  # legacy = no INITIAL scope
    assert len(report['not_catalog_released_research_ids']) == 5


def test_real_prolog_acceptance_has_fifteen_remaining_research_cases():
    import shutil
    import pytest
    if shutil.which('swipl') is None:
        pytest.skip('Real SWI-Prolog required')
    rows = run_remaining_research_acceptance()
    assert len(rows) == 15
    assert sum(r["degree_level"] == "research_master" for r in rows) == 6
    assert {r['scholarship_id'] for r in rows} == {
        'oxford_clarendon_scholarship',
        'monash_graduate_scholarship',
        'melbourne_graduate_research_2026_review',
    }
    assert {r['actual'] for r in rows} == {'eligible', 'ineligible', 'unknown'}
    assert all(r['reasoning_engine'] == 'swi_prolog' for r in rows)
