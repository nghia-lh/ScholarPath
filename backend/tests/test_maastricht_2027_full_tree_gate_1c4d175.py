"""Maastricht 2027/28 complete staged SWI-Prolog truth table, fail closed.

This tests release readiness without releasing the scholarship. Programme
admission, citizenship and ambassador agreement are source-scoped applicant
facts, NOT claims that UM has independently admitted the student.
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
SID = 'maastricht_nl_high_potential_scholarship'
MAIN = 'src_maastricht_nl_high_potential_scholarship'
ROUTES = 'src_maastricht_hhp_participating_programmes_2027_28'


def reviewed():
    load = lambda path: json.loads((ROOT / path).read_text(encoding='utf-8'))
    award = next(x for x in load('data/verified/scholarships.json') if x['id'] == SID)
    review = load('reports/requirement_reviews.json')[SID]
    normalized = normalize_review(award, review, load('data/verified/sources.json'))
    assert normalized['status'] == 'ready_for_human_release_review'
    assert review['programme_routes_reviewed'] is True
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True
    assert len(normalized['proposed_eligibility_rules']) == 10
    return normalized['proposed_eligibility_rules']


def student():
    return {
        'degree_level': 'master_coursework',
        'gpa': 3.5, 'gpa_scale': '4.0',
        'institutional_claims': {'maastricht_2027': {
            'is_maastricht_2027_non_excluded_nationality': True,
            'has_maastricht_2027_no_excluded_dual_citizenship': True,
            'is_maastricht_2027_participating_full_time_master': True,
            'has_maastricht_2027_no_dutch_degree_enrolment': True,
            'is_maastricht_2027_35_or_younger_on_sept_1': True,
            'maastricht_2027_programme': 'LLM European Law School: spec. Law & AI',
            'has_maastricht_2027_met_specific_programme_admission_requirements': True,
            'has_maastricht_2027_ambassador_commitment': True,
        }},
    }


def test_staged_full_tree_remains_unreleased_and_source_bound():
    rules = reviewed()
    p = student()
    for rule in rules:
        if rule.get('field', '').startswith(('has_maastricht_', 'is_maastricht_')) or rule.get('field') == 'maastricht_2027_programme':
            assert get_actual_value(p, rule) is not None
    p['institutional_claims']['maastricht_2027'].pop('has_maastricht_2027_met_specific_programme_admission_requirements')
    rule = next(r for r in rules if r.get('field') == 'has_maastricht_2027_met_specific_programme_admission_requirements')
    assert get_actual_value(p, rule) is None


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('degree,field,value,expected', [
    ('master_coursework', None, None, 'satisfied'),
    ('research_master', None, None, 'satisfied'),
    ('bachelor', None, None, 'violated'),
    ('master_coursework', 'maastricht_2027_programme', 'MSc Systems Biology and Bioinformatics', 'violated'),
    ('master_coursework', 'maastricht_2027_programme', None, 'unknown'),
    ('master_coursework', 'has_maastricht_2027_met_specific_programme_admission_requirements', False, 'violated'),
    ('master_coursework', 'has_maastricht_2027_met_specific_programme_admission_requirements', None, 'unknown'),
    ('master_coursework', 'has_maastricht_2027_no_excluded_dual_citizenship', False, 'violated'),
    ('master_coursework', 'has_maastricht_2027_no_dutch_degree_enrolment', False, 'violated'),
    ('master_coursework', 'has_maastricht_2027_ambassador_commitment', None, 'unknown'),
    ('master_coursework', 'is_maastricht_2027_35_or_younger_on_sept_1', None, 'unknown'),
    ('master_coursework', 'is_maastricht_2027_participating_full_time_master', False, 'violated'),
])
def test_complete_tree_truth_table(degree, field, value, expected):
    profile = student()
    profile['degree_level'] = degree
    if field:
        profile['institutional_claims']['maastricht_2027'][field] = value
    result = evaluate_verified_tree(reviewed(), profile, get_actual_value, {MAIN, ROUTES})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert isinstance(result.get('conditions'), list)


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('scale,score,expected', [
    ('4.0', 3.0, 'satisfied'), ('4.0', 2.9, 'violated'),
    ('10.0', 7.5, 'satisfied'), ('10.0', 7.4, 'violated'),
    ('100', 75, 'satisfied'), ('100', 74, 'violated'),
    ('5.0', 4.0, 'unknown'),
])
def test_full_tree_official_gpa_equivalences(scale, score, expected):
    profile = student()
    profile.update(gpa_scale=scale, gpa=score)
    result = evaluate_verified_tree(reviewed(), profile, get_actual_value, {MAIN, ROUTES})
    assert result['status'] == expected


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_another_scholarship_cannot_satisfy_maastricht_admission():
    profile = student()
    profile['institutional_claims']['maastricht_2027'].pop('has_maastricht_2027_met_specific_programme_admission_requirements')
    profile['institutional_claims']['bristol'] = {'has_maastricht_2027_met_specific_programme_admission_requirements': True}
    result = evaluate_verified_tree(reviewed(), profile, get_actual_value, {MAIN, ROUTES})
    assert result['status'] == 'unknown'
