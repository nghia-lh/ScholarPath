"""Bristol 2027/28 released initial scholarship eligibility is SWI-Prolog only.

These tests check the public API routing and release provenance. They do not
assert independent university admission or award selection.
"""
import copy
import json
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.requirement_normalizer import normalize_review
from backend.app.source_evidence import audit_target_evidence
from backend.app.verified_evaluation_service import evaluate_documented_target
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'bristol_think_big_scholarship'


def _data():
    award = next(row for row in json.loads((ROOT/'data/verified/scholarships.json').read_text()) if row['id'] == SID)
    source = json.loads((ROOT/'data/verified/sources.json').read_text())
    review = json.loads((ROOT/'reports/requirement_reviews.json').read_text())[SID]
    return award, source, review


def _profile():
    return {
        'degree_level': 'master_coursework', 'is_full_time_study': True,
        'has_applied_to_eligible_programme': True,
        'institutional_claims': {'bristol': {
            'is_international_fee_paying': True,
            'meets_programme_entry_requirements': True,
            'is_bristol_in_person_programme': True,
            'has_bristol_offer_by_2027_04_08': True,
            'is_bristol_september_2027_entry': True,
            'has_bristol_external_full_tuition_funding': False,
            'has_multiple_bristol_study_offers': False,
        }}
    }


def test_release_is_exact_reviewed_tree_not_manually_written_rules():
    award, sources, review = _data()
    normalized = normalize_review(award, review, sources)
    assert normalized['status'] == 'ready_for_human_release_review'
    assert normalized['evidence_gate_status'] == 'ready'
    assert normalized['eligibility_blocking_finding_count'] == 0
    assert normalized['missing_attestations'] == []
    assert normalized['unresolved_mandatory_requirements'] == []
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True
    assert award['eligibility_rules'] == normalized['proposed_eligibility_rules']
    assert len(award['eligibility_rules']) == 12
    assert award['verification']['award_selection_guaranteed'] is False
    assert audit_target_evidence(award, sources)['evidence_status'] == 'ready'


@pytest.mark.parametrize('status', ['satisfied', 'violated', 'unknown'])
def test_verified_evaluation_route_uses_only_prolog(status):
    award, sources, review = _data()
    with patch('backend.app.profile_evaluator.evaluate_verified_tree', return_value={
        'reasoning_engine': 'swi_prolog', 'status': status, 'conditions': [{'status': status}]
    }) as prolog:
        result = evaluate_documented_target(award, _profile(), 'scholarship', sources=sources)
    assert result['evaluation_performed'] is True
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == status
    assert prolog.call_count == 1
    assert result['availability_checked'] is False
    assert 'award' in result['disclaimer'].lower()
    # No dual interpretation through staged preview for a released tree.
    full_catalog = json.loads((ROOT/'data/verified/scholarships.json').read_text())
    all_reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    staged = preview_staged_requirements(full_catalog, sources, all_reviews, SID, _profile())
    assert staged['status'] == 'released_use_verified_eligibility_api'
    assert staged['eligibility_automation_activated'] is False


def test_invalid_evidence_still_prevents_auto_evaluation():
    award, sources, _ = _data()
    broken = copy.deepcopy(award)
    broken['eligibility_rules'][0]['rules'][0]['evidence_excerpt'] = ''
    with patch('backend.app.profile_evaluator.evaluate_verified_tree') as prolog:
        result = evaluate_documented_target(broken, _profile(), 'scholarship', sources=sources)
    prolog.assert_not_called()
    assert result['evaluation_performed'] is False
    assert result['status'] == 'unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog on Mac required')
@pytest.mark.parametrize('change,expected', [
    ({}, 'satisfied'),
    ({'meets_programme_entry_requirements': None}, 'unknown'),
    ({'has_bristol_offer_by_2027_04_08': False}, 'violated'),
    ({'has_multiple_bristol_study_offers': True}, 'unknown'),
])
def test_live_released_service_truth_table(change, expected):
    award, sources, _ = _data()
    profile = _profile()
    profile['institutional_claims']['bristol'].update(change)
    result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert result['evaluation_performed'] is True
