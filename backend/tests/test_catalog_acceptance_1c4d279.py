import shutil
import pytest
from backend.app import verified_catalog
from scripts.demo_mvp_prolog_1c4d235 import (
    catalog_acceptance_cases, run_catalog_acceptance, explanation_leaves,
)


def test_catalog_acceptance_covers_existing_released_policies():
    released = {a['id'] for a in verified_catalog.get_verified_scholarships()
                if a['verification']['eligibility_automation_ready']}
    cases = catalog_acceptance_cases()
    assert {sid for sid, _, _, _ in cases} == released
    assert len({(sid, label) for sid, label, _, _ in cases}) == len(cases)
    for sid in released:
        assert {'unknown', 'violated', 'satisfied'} <= {expected for key, _, _, expected in cases if key == sid}


def test_explanation_leaves_preserve_nested_evidence():
    leaf = {'field': 'degree_level', 'source_ids': ['official']}
    assert list(explanation_leaves([{'field': 'rule_group', 'children': [leaf]}])) == [leaf]


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_live_catalog_acceptance():
    released = {a['id'] for a in verified_catalog.get_verified_scholarships()
                if a['verification']['eligibility_automation_ready']}
    rows = run_catalog_acceptance(released)
    assert len(rows) == len(catalog_acceptance_cases()) == 56
    assert {r['scholarship_id'] for r in rows} == released


def test_final_target_distinct_from_integrity_audit():
    from scripts.audit_mvp_release_1c4d235 import audit
    result = audit()
    assert result['valid'] is True
    assert result['final_catalog_target'] == {'bachelor': 4, 'coursework': 4, 'research': 2}
    assert result['final_catalog_released_by_group'] == {'bachelor': 4, 'coursework': 4, 'research': 2}
    assert result['final_catalog_remaining_by_group'] == {'bachelor': 0, 'coursework': 0, 'research': 0}
    assert result['final_catalog_target_met'] is True
    assert result['final_submission_count'] == 10
    assert set(result['final_submission_ids']) == {r['id'] for r in result['rows'] if r['catalog_initial_released']}
    assert result['mvp_count'] == 15
