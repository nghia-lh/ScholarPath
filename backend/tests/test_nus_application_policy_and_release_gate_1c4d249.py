"""Official-NUS application requirements + genuine (non-faked) release gate."""
import copy
import pytest

from backend.app import verified_catalog
from backend.app.nus_bounded_initial_release import (
    POLICIES, bounded_nus_scope_info, nus_official_application_context,
)
from scripts.audit_mvp_release_1c4d235 import audit


@pytest.mark.parametrize('sid', list(POLICIES))
def test_nus_four_compulsory_and_three_optional_without_fake_eligibility(sid):
    facts = nus_official_application_context(sid)
    assert len(facts['compulsory_application_components']) == 4
    assert len(facts['optional_competitive_evidence']) == 3
    assert facts['requires_document_upload'] is False
    assert facts['prolog_eligibility_unchanged'] is True
    assert facts['status'] == 'not_evaluated'
    assert facts['source_id'] == POLICIES[sid]['source_id']
    assert facts['official_source_url'] == POLICIES[sid]['url']
    scope = bounded_nus_scope_info(sid)
    assert scope['official_application_context'] == facts
    assert scope['catalog_wide_release'] is False


def test_release_audit_recognises_actual_10_plus_5_and_not_fifteen_full():
    report = audit()
    assert report['valid'], report['errors']
    assert report['catalog_wide_released'] == 10
    assert report['bounded_release_count'] == 5
    assert report['complete_15_scholarship_policy_release'] is False


def test_changing_catalog_release_flag_without_human_review_fails_closed(monkeypatch):
    records = copy.deepcopy(verified_catalog.get_verified_scholarships())
    row = next(x for x in records if x['id'] == 'nus_research_scholarship')
    row['verification']['eligibility_automation_ready'] = True
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', lambda: records)
    assert audit()['valid'] is False
