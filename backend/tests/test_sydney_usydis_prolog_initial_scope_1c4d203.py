"""USYDIS candidate: AND/OR/date must be decided in SWI-Prolog, not Python."""
import copy
import shutil
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import sydney_usydis_initial_scope as module

BASE = {
    "sydney_award_variant": "USYDIS_Stipend", "sydney_policy_cycle": "2027",
    "sydney_research_period": "RP3-RP4 2027",
    "international_student_status": True, "degree_level": "phd",
    "applied_for_sydney_HDR_admission": True,
    "sydney_hdr_admission_submitted_at": "2026-12-18",
    "submitted_USYDIS_scholarship_form": True,
    "currently_enrolled_in_sydney_HDR": False,
    "sydney_scholarship_application_submitted_at": "2026-12-18",
}


def test_candidate_source_and_both_rounds_are_exact():
    dates = module._source_scope(module._candidate())
    assert len(dates) == 2
    assert module._date_ordinal('2026-12-18') == dates['RP3-RP4 2027']
    assert module._date_ordinal('2026-09-11') == dates['RP1-RP2 2027']
    assert module._date_ordinal('2026-09-11T00:00:00Z') is None


def test_unverified_award_cycle_round_and_mutated_source_fail_closed():
    for changes in (
        {'sydney_award_variant': 'RTP_Stipend'},
        {'sydney_policy_cycle': '2028'},
        {'sydney_research_period': 'RP1-RP2 2028'},
        {'sydney_research_period': []},
        {'sydney_research_period': None},
    ):
        out = module.preview_sydney_usydis_2027({**BASE, **changes})
        assert out['status'] == 'unknown'
        assert out['overall_scholarship_eligibility'] == 'unknown'
        assert out['eligibility_automation_activated'] is False
        assert out['reasoning_engine'] is None
    fake = copy.deepcopy(module._candidate())
    fake['verified_2027_rounded_facts']['submission_deadlines_by_research_period'][1]['submission_deadline'] = '2026-12-19'
    assert module._source_scope(fake) is None
    fake2 = copy.deepcopy(module._candidate())
    fake2['source_url'] = 'https://example.invalid/altered'
    assert module._source_scope(fake2) is None


def test_source_expression_passes_three_valued_operands_into_prolog(monkeypatch):
    def fake(rules, profile, resolver, sources):
        assert len(rules) == 4
        assert [r.get('operator') for r in rules] == ['equals', 'one_of', 'any', 'maximum']
        assert len(rules[2]['rules']) == 2
        assert len(rules[2]['rules'][0]['rules']) == 3
        assert [r['operator'] for r in rules[2]['rules']] == ['all', 'all']
        assert rules[3]['expected'] == module._date_ordinal('2026-12-18')
        assert profile['sydney_scholarship_application_submitted_at'] is None
        assert sources == {module.SOURCE_ID}
        return {'reasoning_engine':'swi_prolog', 'status':'unknown', 'conditions': []}
    monkeypatch.setattr(module, 'evaluate_verified_tree', fake)
    out = module.preview_sydney_usydis_2027({**BASE, 'sydney_scholarship_application_submitted_at': 'invalid'})
    assert out['status'] == 'unknown' and out['catalog_publication'] is False


def test_missing_prolog_503_not_python_fallback():
    with patch.object(module, 'evaluate_verified_tree', side_effect=RuntimeError('no swipl')):
        result=TestClient(app).post('/api/verified/sydney-usydis-2027-source-scope', json={'profile':BASE})
    assert result.status_code == 503


def test_invalid_request_422():
    assert TestClient(app).post('/api/verified/sydney-usydis-2027-source-scope', json={'profile':[]}).status_code == 422


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('changes,expected', [
    ({}, 'satisfied'),
    ({'international_student_status':False},'violated'),
    ({'international_student_status':None},'unknown'),
    ({'degree_level':'master_coursework'}, 'violated'),
    ({'degree_level':None}, 'unknown'),
    ({'applied_for_sydney_HDR_admission':False, 'currently_enrolled_in_sydney_HDR':True}, 'satisfied'),
    ({'applied_for_sydney_HDR_admission':False, 'currently_enrolled_in_sydney_HDR':False}, 'violated'),
    ({'submitted_USYDIS_scholarship_form':None}, 'unknown'),
    ({'sydney_hdr_admission_submitted_at':'2026-12-19'}, 'violated'),
    ({'sydney_hdr_admission_submitted_at':None}, 'unknown'),
    ({'sydney_scholarship_application_submitted_at':'2026-12-19'}, 'violated'),
    ({'sydney_scholarship_application_submitted_at':None}, 'unknown'),
    ({'sydney_scholarship_application_submitted_at':'2026-12-18T00:00:00Z'}, 'unknown'),
    ({'sydney_research_period':'RP1-RP2 2027', 'sydney_hdr_admission_submitted_at':'2026-09-11', 'sydney_scholarship_application_submitted_at':'2026-09-11'}, 'satisfied'),
    ({'sydney_research_period':'RP1-RP2 2027', 'sydney_hdr_admission_submitted_at':'2026-09-11', 'sydney_scholarship_application_submitted_at':'2026-09-12'}, 'violated'),
])
def test_real_prolog_truth_table(changes, expected):
    out=module.preview_sydney_usydis_2027({**BASE,**changes})
    assert out['reasoning_engine']=='swi_prolog'
    assert out['status']==expected
    assert out['overall_scholarship_eligibility']=='unknown'
    assert out['eligibility_automation_activated'] is False
    assert out['award_selection']=='not_evaluated'
    assert out['catalog_publication'] is False
    assert len(out['conditions']) == 4


def test_audit_maintains_candidate_release_gates():
    from scripts.audit_sydney_usydis_source_scope_1c4d203 import audit
    out = audit()
    assert out['source_scope_integrity'] is True
    assert out['source_observation_count'] == 4
    assert len(out['research_periods']) == 2
    assert out['full_scholarship_eligibility'] == 'unknown'
    assert out['catalog_eligibility_automation_activated'] is False
    assert len(out['missing_release_evidence']) == 4
