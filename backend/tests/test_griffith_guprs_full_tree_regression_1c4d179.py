"""GUPRS 2027 real full-tree Prolog regression, no new award policy guessed.

Unlike GUIPRS tuition fee cover, GUPRS funds living costs. Its 2027
eligibility uses several OR/exception groups, which must never be collapsed
into a Python decision or an automatic funding/eligibility guarantee.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_guprs'


def prepared():
    rd = lambda path: json.loads((ROOT / path).read_text(encoding='utf-8'))
    award = next(a for a in rd('data/verified/scholarships.json') if a['id'] == SID)
    review = rd('reports/requirement_reviews.json')[SID]
    rules = normalize_review(award, review, rd('data/verified/sources.json'))['proposed_eligibility_rules']
    return award, review, rules


def base_profile(degree='phd'):
    return {'degree_level': degree, 'institutional_claims': {SID: {
        'has_guprs_2027_eligible_hdr_entry_or_enrolment': True,
        'has_guprs_2027_first_class_honours': True,
        'has_guprs_2027_significant_research_masters': False,
        'has_guprs_2027_dean_approved_equivalent_research': False,
        'has_guprs_2027_no_same_or_higher_degree_conflict': True,
        'has_guprs_2027_no_prior_candidature_credit_request': True,
        'has_guprs_2027_prior_candidature_within_limit': False,
        'has_guprs_2027_no_previous_equivalent_award': True,
        'has_guprs_2027_prior_award_terminated_within_six_months': False,
        'has_guprs_2027_prior_award_for_lower_degree': False,
        'has_guprs_2027_prior_award_transfer_application': False,
        'has_guprs_2027_no_recent_australia_award': True,
        'has_guprs_2027_dfat_approval': False,
        'has_guprs_2027_within_two_applications_five_years': True,
    }}}


def test_guprs_remains_unreleased_and_2027_exceptions_are_preserved():
    award, review, rules = prepared()
    assert len(rules) == 8
    assert review['exceptions_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['automated_eligibility_allowed'] is True
    assert award['eligibility_rules']
    assert all('src_griffith_guprs' in (row.get('source_ids') or []) for row in rules if row.get('operator') not in ('all','any','not','conditional'))
    assert award['funding_details']['tuition']['coverage'] == 'not_covered_by_this_award'
    assert award['funding_details']['stipend']['rates'][0]['amount'] == 38500


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('degree,updates,expected', [
    ('phd', {}, 'satisfied'),
    ('research_master', {'has_guprs_2027_no_same_or_higher_degree_conflict': False}, 'satisfied'),
    ('phd', {'has_guprs_2027_no_same_or_higher_degree_conflict': False}, 'violated'),
    ('phd', {'has_guprs_2027_no_previous_equivalent_award': False,
             'has_guprs_2027_prior_award_transfer_application': True}, 'satisfied'),
    ('phd', {'has_guprs_2027_no_previous_equivalent_award': False}, 'violated'),
    ('phd', {'has_guprs_2027_no_recent_australia_award': False,
             'has_guprs_2027_dfat_approval': True}, 'satisfied'),
    ('phd', {'has_guprs_2027_no_recent_australia_award': False}, 'violated'),
    ('phd', {'has_guprs_2027_no_prior_candidature_credit_request': False,
             'has_guprs_2027_prior_candidature_within_limit': True}, 'satisfied'),
    ('phd', {'has_guprs_2027_no_prior_candidature_credit_request': False}, 'violated'),
    ('phd', {'has_guprs_2027_no_prior_candidature_credit_request': None,
             'has_guprs_2027_prior_candidature_within_limit': False}, 'unknown'),
    ('phd', {'has_guprs_2027_first_class_honours': False,
             'has_guprs_2027_significant_research_masters': True}, 'satisfied'),
    ('phd', {'has_guprs_2027_first_class_honours': False,
             'has_guprs_2027_dean_approved_equivalent_research': None}, 'unknown'),
    ('phd', {'has_guprs_2027_within_two_applications_five_years': False}, 'violated'),
])
def test_guprs_all_exception_branches_full_tree_prolog(degree, updates, expected):
    award, _, rules = prepared()
    profile = base_profile(degree)
    profile['institutional_claims'][SID].update(updates)
    outcome = evaluate_verified_tree(rules, profile, get_actual_value, set(award['source_ids']))
    assert outcome['reasoning_engine'] == 'swi_prolog'
    assert outcome['status'] == expected
