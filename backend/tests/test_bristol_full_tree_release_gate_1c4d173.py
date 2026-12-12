"""Bristol Think Big 2027/28 full-tree release acceptance matrix.

SWI-Prolog alone computes verdicts; normalized source-linked rules only.
This does NOT open the release gate or certify applicant-declared facts.
"""
import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = 'bristol_think_big_scholarship'
SOURCE = 'src_bristol_think_big_2027_terms'


def _reviewed():
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    awards = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    award = next(row for row in awards if row['id'] == SID)
    review = reviews[SID]
    normalized = normalize_review(award, review, sources)
    assert normalized['evidence_gate_status'] == 'ready'
    assert normalized['eligibility_blocking_finding_count'] == 0
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True
    return normalized['proposed_eligibility_rules']


def _profile(level):
    claims = {
        'is_international_fee_paying': True,
        'meets_programme_entry_requirements': True,
        'is_bristol_in_person_programme': True,
        'has_bristol_offer_by_2027_04_08': True,
        'is_bristol_september_2027_entry': True,
        'is_bristol_firm_ucas_choice': True,
        'has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31': True,
        'has_bristol_external_full_tuition_funding': False,
        'has_multiple_bristol_study_offers': False,
        'has_selected_one_bristol_offer_for_scholarship': None,
    }
    return {
        'degree_level': level, 'is_full_time_study': True,
        'has_applied_to_eligible_programme': True,
        'institutional_claims': {'bristol': claims},
    }


@pytest.mark.parametrize('degree', ['bachelor', 'master_coursework', 'research_master'])
def test_full_tree_all_inputs_are_source_bound(degree):
    rules = _reviewed()
    profile = _profile(degree)
    assert len(rules) == 12
    assert all(isinstance(rule, dict) for rule in rules)
    assert not any('course_duration_years' in str(rule) for rule in rules)
    # A declaration about admission remains unverified; the service may
    # consume it as a candidate fact but cannot infer an institution's offer.
    scoped = next(rule for rule in rules if rule.get('field') == 'meets_programme_entry_requirements')
    assert get_actual_value(profile, scoped) is True
    profile['institutional_claims']['bristol'].pop('meets_programme_entry_requirements')
    assert get_actual_value(profile, scoped) is None


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('degree,edit,expected', [
    ('bachelor', {}, 'satisfied'),
    ('master_coursework', {}, 'satisfied'),
    ('research_master', {}, 'satisfied'),
    ('bachelor', {'has_bristol_offer_by_2027_04_08': False}, 'violated'),
    ('master_coursework', {'meets_programme_entry_requirements': False}, 'violated'),
    ('bachelor', {'has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31': None}, 'unknown'),
    ('bachelor', {'is_bristol_firm_ucas_choice': None}, 'unknown'),
    ('master_coursework', {'is_bristol_firm_ucas_choice': False}, 'satisfied'),
    ('master_coursework', {'has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31': False}, 'satisfied'),
    ('bachelor', {'has_bristol_external_full_tuition_funding': True}, 'violated'),
    ('master_coursework', {'has_multiple_bristol_study_offers': True, 'has_selected_one_bristol_offer_for_scholarship': None}, 'unknown'),
    ('master_coursework', {'has_multiple_bristol_study_offers': True, 'has_selected_one_bristol_offer_for_scholarship': False}, 'violated'),
    ('master_coursework', {'has_multiple_bristol_study_offers': True, 'has_selected_one_bristol_offer_for_scholarship': True}, 'satisfied'),
    ('bachelor', {'meets_programme_entry_requirements': None}, 'unknown'),
])
def test_full_tree_prolog_truth_table(degree, edit, expected):
    profile = _profile(degree)
    profile['institutional_claims']['bristol'].update(edit)
    result = evaluate_verified_tree(_reviewed(), profile, get_actual_value, {SOURCE})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert isinstance(result.get('conditions'), list)


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_no_cross_scholarship_offer_or_admission_leak():
    profile = _profile('master_coursework')
    profile['institutional_claims']['bristol'].pop('has_bristol_offer_by_2027_04_08')
    profile['institutional_claims']['griffith'] = {'has_bristol_offer_by_2027_04_08': True}
    result = evaluate_verified_tree(_reviewed(), profile, get_actual_value, {SOURCE})
    assert result['status'] == 'unknown'


def test_release_remains_closed_until_mac_truth_table_passes():
    rules = _reviewed()
    assert rules
    # No separate Python eligibility calculation or mutation of official KB.
    live = next(row for row in json.loads((ROOT / 'data/verified/scholarships.json').read_text()) if row['id'] == SID)
    assert live['eligibility_rules'] == rules
