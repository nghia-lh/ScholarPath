"""Griffith Vice Chancellor: source-reviewed initial eligibility, never award selection.

The released policy is intentionally scoped to three rounds whose official
application schedules have been published. Evidence gating for an unreviewed
round is *not* Python eligibility inference: it returns UNKNOWN before Prolog.
"""
import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app import profile_evaluator, verified_catalog
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_evaluation_service import evaluate_documented_target

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_vice_chancellor_international'
VERIFIED_ROUNDS = ['2026-T3', '2027-T1', '2027-T2']


def source_data():
    award = next(x for x in verified_catalog.get_verified_scholarships() if x['id'] == SID)
    sources = verified_catalog.get_verified_sources()
    review = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())[SID]
    return award, sources, review


def profile(**overrides):
    base = {
        'nationality': 'Vietnam', 'degree_level': 'bachelor',
        'gpa': 6.5, 'gpa_scale': '7.0',
        'is_full_time_study': True,
        'is_international_fee_paying': True,
        'meets_programme_entry_requirements': True,
        'is_griffith_excluded_programme': False,
        'has_programme_offer_by_deadline': True,
        'griffith_commencement_intake': '2027-T1',
        'is_new_commencing_student': True,
        'institutional_claims': {'griffith': {'has_griffith_vc_au_nz_citizenship': False}},
    }
    base.update(overrides)
    return base


def test_source_review_and_release_are_exact_same_eleven_rules():
    award, sources, review = source_data()
    decision = normalize_review(award, review, sources)
    assert decision['status'] == 'ready_for_human_release_review'
    assert decision['evidence_gate_status'] == 'ready'
    assert not decision['missing_attestations']
    assert not decision['eligibility_blocking_finding_count']
    assert len(decision['source_trace']) == 11
    assert award['eligibility_rules'] == decision['proposed_eligibility_rules']
    assert award['verification']['eligibility_automation_ready'] is True
    assert award['verification']['reviewed_application_rounds'] == VERIFIED_ROUNDS
    assert review['policy_family_reviews']['official_cycle_schedule']['unverified_intakes'] == ['2026-T1', '2026-T2', '2027-T3']
    assert all(claim['evidence_excerpt_present'] for claim in decision['source_trace'])
    assert award['verification']['award_selection_guaranteed'] is False
    assert '50%' in review['policy_family_reviews']['award_and_renewal']['funding']


@pytest.mark.parametrize('round_', ['2026-T1', '2026-T2', '2027-T3', '2028-T1', '2025-T3', ''])
def test_unreviewed_round_never_reaches_prolog_even_with_perfect_gpa(monkeypatch, round_):
    award, sources, _ = source_data()

    def forbidden(*args, **kwargs):
        pytest.fail('Unverified round passed the Evidence Gate and entered Prolog')

    monkeypatch.setattr(profile_evaluator, 'evaluate_target', forbidden)
    result = evaluate_documented_target(award, profile(griffith_commencement_intake=round_), 'scholarship', sources=sources)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['evidence_audit']['evidence_status'] == 'out_of_reviewed_application_cycle_scope'
    assert result['evidence_audit']['verified_application_rounds'] == VERIFIED_ROUNDS
    assert result['availability_checked'] is False


def test_bad_evidence_blocks_verified_round_before_prolog(monkeypatch):
    award, sources, _ = source_data()
    target = copy.deepcopy(award)
    target['eligibility_rules'][0].pop('evidence_excerpt', None)
    monkeypatch.setattr(profile_evaluator, 'evaluate_target', lambda *a, **k: pytest.fail('Evidence incomplete'))
    result = evaluate_documented_target(target, profile(), 'scholarship', sources=sources)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['evidence_audit']['evidence_status'] == 'needs_review'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog needed for real eligibility')
@pytest.mark.parametrize('changes,status', [
    ({}, 'satisfied'),
    ({'nationality': 'Australia'}, 'violated'),
    ({'gpa': 5.5}, 'violated'),
    ({'has_programme_offer_by_deadline': None}, 'unknown'),
    ({'is_new_commencing_student': False}, 'violated'),
    ({'griffith_commencement_intake': '2027-T2'}, 'satisfied'),
    ({'griffith_commencement_intake': '2026-T3'}, 'satisfied'),
])
def test_real_swi_prolog_initial_eligibility_only(changes, status):
    award, sources, _ = source_data()
    result = evaluate_documented_target(award, profile(**changes), 'scholarship', sources=sources)
    assert result['evaluation_performed'] is True
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == status
    assert len(result['conditions']) == 11
    assert result['availability_checked'] is False
    assert award['verification']['award_selection_guaranteed'] is False
