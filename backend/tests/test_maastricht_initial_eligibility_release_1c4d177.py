"""Release verification for UM NL-High Potential 2027/28 initial eligibility.

Official scholarship rule-tree only. University admission, application submission,
award selection, and funding payment are not certified by this evaluation.
SWI-Prolog remains the sole authoritative applicant eligibility engine.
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
SID = 'maastricht_nl_high_potential_scholarship'


def data():
    load = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
    awards, sources, reviews = load('data/verified/scholarships.json'), load('data/verified/sources.json'), load('reports/requirement_reviews.json')
    return next(a for a in awards if a['id'] == SID), sources, reviews[SID], awards, reviews


def applicant():
    return {
        'degree_level': 'master_coursework', 'gpa': 3.5, 'gpa_scale': '4.0',
        'institutional_claims': {'maastricht_2027': {
            'is_maastricht_2027_non_excluded_nationality': True,
            'has_maastricht_2027_no_excluded_dual_citizenship': True,
            'is_maastricht_2027_participating_full_time_master': True,
            'has_maastricht_2027_no_dutch_degree_enrolment': True,
            'is_maastricht_2027_35_or_younger_on_sept_1': True,
            'maastricht_2027_programme': 'LLM European Law School: spec. Law & AI',
            'has_maastricht_2027_met_specific_programme_admission_requirements': True,
            'has_maastricht_2027_ambassador_commitment': True,
        }}
    }


def test_release_tree_exactly_matches_verified_evidence_gated_normalizer():
    award, sources, review, awards, reviews = data()
    normalized = normalize_review(award, review, sources)
    assert normalized['status'] == 'ready_for_human_release_review'
    assert normalized['evidence_gate_status'] == 'ready'
    assert normalized['eligibility_blocking_finding_count'] == 0
    assert normalized['missing_attestations'] == []
    assert normalized['unresolved_mandatory_requirements'] == []
    assert len(award['eligibility_rules']) == len(normalized['proposed_eligibility_rules']) == 10
    assert award['eligibility_rules'] == normalized['proposed_eligibility_rules']
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True
    assert award['verification']['award_selection_guaranteed'] is False
    assert audit_target_evidence(award, sources)['evidence_status'] == 'ready'
    # Historical policy caveats remain visible, but are not falsely classified
    # as missing scholarship eligibility rules or automatically satisfied facts.
    assert len(review['nonblocking_review_notes']) == 6
    assert any('UNKNOWN' in note for note in review['nonblocking_review_notes'])
    released = {a['id'] for a in awards if a.get('verification', {}).get('eligibility_automation_ready')}
    assert len(released) == 10 and SID in released
    assert {s for s, item in reviews.items() if item['automated_eligibility_allowed']} == released


@pytest.mark.parametrize('expected', ['satisfied', 'violated', 'unknown'])
def test_verified_api_routes_to_single_prolog_engine(expected):
    award, sources, _, awards, reviews = data()
    with patch('backend.app.profile_evaluator.evaluate_verified_tree', return_value={
        'reasoning_engine': 'swi_prolog', 'status': expected, 'conditions': [{'status': expected}],
    }) as prolog:
        result = evaluate_documented_target(award, applicant(), 'scholarship', sources=sources)
    assert prolog.call_count == 1
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert result['evaluation_performed'] is True
    assert result['availability_checked'] is False
    assert 'award' in result['disclaimer'].lower()
    # A released scholarship must not be evaluated twice via the staged path.
    staged = preview_staged_requirements(awards, sources, reviews, SID, applicant())
    assert staged['status'] == 'released_use_verified_eligibility_api'
    assert staged['staged_requirements_result'] is None


def test_corrupt_source_evidence_keeps_unknown_without_prolog():
    award, sources, _, _, _ = data()
    broken = copy.deepcopy(award)
    broken['eligibility_rules'][0]['evidence_excerpt'] = ''
    with patch('backend.app.profile_evaluator.evaluate_verified_tree') as prolog:
        result = evaluate_documented_target(broken, applicant(), 'scholarship', sources=sources)
    prolog.assert_not_called()
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog on Mac required')
@pytest.mark.parametrize('degree,field,value,expected', [
    ('master_coursework', None, None, 'satisfied'),
    ('research_master', None, None, 'satisfied'),
    ('bachelor', None, None, 'violated'),
    ('master_coursework', 'has_maastricht_2027_met_specific_programme_admission_requirements', None, 'unknown'),
    ('master_coursework', 'has_maastricht_2027_met_specific_programme_admission_requirements', False, 'violated'),
    ('master_coursework', 'maastricht_2027_programme', 'MSc Systems Biology and Bioinformatics', 'violated'),
    ('master_coursework', 'maastricht_2027_programme', None, 'unknown'),
    ('master_coursework', 'has_maastricht_2027_no_excluded_dual_citizenship', False, 'violated'),
    ('master_coursework', 'has_maastricht_2027_ambassador_commitment', None, 'unknown'),
])
def test_live_release_api_full_tree_prolog(degree, field, value, expected):
    award, sources, _, _, _ = data()
    profile = applicant()
    profile['degree_level'] = degree
    if field:
        profile['institutional_claims']['maastricht_2027'][field] = value
    result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
    assert result['evaluation_performed'] is True
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog on Mac required')
def test_no_cross_scholarship_admission_leak_in_released_api():
    award, sources, _, _, _ = data()
    profile = applicant()
    profile['institutional_claims']['maastricht_2027'].pop('has_maastricht_2027_met_specific_programme_admission_requirements')
    profile['institutional_claims']['bristol'] = {'has_maastricht_2027_met_specific_programme_admission_requirements': True}
    result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == 'unknown'
