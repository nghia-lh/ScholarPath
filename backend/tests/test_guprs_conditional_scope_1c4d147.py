"""GUPRS 2027 conditional rule semantics: Prolog-only AND/OR reasoning.

Source: https://www.griffith.edu.au/research-study/scholarships/guprs
2027 Conditions of Award, 1. Eligibility Requirements (2)(1)-(2).
"""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_guprs'
SOURCE = 'src_griffith_guprs'

def staged():
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    scholarships = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    award = next(s for s in scholarships if s['id'] == SID)
    return normalize_review(award, reviews[SID], sources)['proposed_eligibility_rules']

def group(fields):
    for r in staged():
        if r.get('operator') == 'any' and {v['field'] for v in r['rules']} == set(fields):
            return r
    raise AssertionError(f'Missing source-backed Prolog OR group for {fields}')

def test_conditional_groups_are_source_scoped_and_no_release():
    groups = [
        group({'degree_level', 'has_guprs_2027_no_same_or_higher_degree_conflict'}),
        group({'has_guprs_2027_no_prior_candidature_credit_request', 'has_guprs_2027_prior_candidature_within_limit'})
    ]
    for g in groups:
        assert all(v['source_ids'] == [SOURCE] and v['evidence_reviewed'] is True for v in g['rules'])
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    assert reviews[SID]['automated_eligibility_allowed'] is True
    assert reviews[SID]['mandatory_requirements_exhaustive'] is True

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required for authoritative evaluation')
@pytest.mark.parametrize('degree,no_conflict,expected', [
    ('research_master', False, 'satisfied'),
    ('phd', True, 'satisfied'),
    ('phd', False, 'violated'),
    ('phd', None, 'unknown'),
    (None, False, 'unknown'),
])
def test_doctoral_only_exclusion_in_real_prolog(degree,no_conflict,expected):
    g = group({'degree_level', 'has_guprs_2027_no_same_or_higher_degree_conflict'})
    profile = {'degree_level': degree, 'institutional_claims': {SID: {
        'has_guprs_2027_no_same_or_higher_degree_conflict': no_conflict}}}
    result = evaluate_verified_tree([g], profile, get_actual_value, {SOURCE})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required for authoritative evaluation')
@pytest.mark.parametrize('no_credit,within_limit,expected', [
    (True, False, 'satisfied'),
    (False, True, 'satisfied'),
    (False, False, 'violated'),
    (False, None, 'unknown'),
    (None, False, 'unknown'),
])
def test_prior_candidature_credit_condition_in_real_prolog(no_credit,within_limit,expected):
    g = group({'has_guprs_2027_no_prior_candidature_credit_request','has_guprs_2027_prior_candidature_within_limit'})
    profile = {'institutional_claims': {SID: {
        'has_guprs_2027_no_prior_candidature_credit_request': no_credit,
        'has_guprs_2027_prior_candidature_within_limit': within_limit}}}
    result = evaluate_verified_tree([g], profile, get_actual_value, {SOURCE})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected


def test_ui_requests_explicit_claim_without_auto_true():
    frontend = (ROOT / 'frontend/src/App.tsx').read_text()
    field = 'has_guprs_2027_no_prior_candidature_credit_request'
    assert f'{field}: "",' in frontend
    assert f'{field}: profile.{field} === "" ? null : profile.{field} === "yes"' in frontend
    assert f'field: "{field}"' in frontend
