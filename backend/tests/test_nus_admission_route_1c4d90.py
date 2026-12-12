"""NUS freshmen application route: official evidence, source scope, Prolog only.

The MOE Tuition Grant is a separate *award-receipt* obligation and must not
become a prerequisite to exploring scholarships or a fake applicant fact.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_all, normalize_review
from backend.app.scholarship_followup_service import SPECIALIZED_FIELDS
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
FIELD = 'is_applying_to_nus_undergraduate_admission'
NUS = frozenset({'nus_asean_undergraduate', 'nus_international_undergraduate',
                 'nus_science_technology_undergraduate'})


def fixtures():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding='utf8'))
    return (read('data/verified/scholarships.json'),
            read('data/verified/sources.json'),
            read('reports/requirement_reviews.json'))


def test_all_54_have_exact_three_source_scoped_application_rules_and_gate_stays_closed():
    awards, sources, reviews = fixtures()
    assert len(awards) == len(reviews) == 54
    assert {x['id'] for x in awards} == set(reviews)
    for award in awards:
        sid = award['id']
        rules = [x for x in reviews[sid]['requirements'] if x.get('field') == FIELD]
        assert len(rules) == int(sid in NUS), sid
        for rule in rules:
            assert rule['source_ids'] == ['src_' + sid]
            assert rule['operator'] == 'equals' and rule['expected'] is True
            assert rule['family'] == 'eligible_programme_or_route'
            assert rule['evidence_reviewed'] is True
            assert rule['evidence_locator'] and rule['evidence_excerpt']
            validate_rule({**rule, 'verified': True})
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        assert award['verification']['eligibility_automation_ready'] is (award['id'] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    result = normalize_all(awards, sources, reviews)
    assert result['catalog_count'] == 54
    assert all(not x['eligibility_automation_activated'] for x in result['scholarships'])
    report = inventory()
    assert report['staged_atomic_leaf_count'] >= 119
    assert report['criteria_compatibility_summary']['staged_backend_contract_blocked'] == 0
    assert report['human_release_candidates'] == 10


def test_source_scoped_input_is_three_valued_never_inferred():
    assert FIELD in SPECIALIZED_FIELDS
    for sid in NUS:
        rule = {'field': FIELD, 'operator': 'equals', 'expected': True,
                'source_ids': ['src_' + sid], 'verified': True}
        validate_rule(rule)
        for profile in ({}, {'degree_level': 'bachelor'},
                        {'is_transfer_applicant': False},
                        {FIELD: None}, {FIELD: 1}, {FIELD: 'true'}):
            assert get_actual_value(profile, rule) is None
        assert get_actual_value({FIELD: True}, rule) is True
        assert get_actual_value({FIELD: False}, rule) is False
        with pytest.raises(ValueError, match='NUS freshmen application'):
            validate_rule({**rule, 'source_ids': ['src_oxford_clarendon_scholarship']})
        with pytest.raises(ValueError, match='boolean equals'):
            validate_rule({**rule, 'expected': 'yes'})
        with pytest.raises(ValueError):
            validate_rule({**rule, 'operator': 'minimum', 'expected': 1})
        assert get_actual_value({FIELD: True}, {**rule, 'source_ids': ['src_bristol_think_big_2027_terms']}) is None


def test_moe_tuition_grant_not_preaward_hard_eligibility_rule():
    _, _, reviews = fixtures()
    for sid in NUS:
        assert not any('moe' in str(x.get('field', '')).lower()
                       or 'tuition_grant' in str(x.get('field', '')).lower()
                       for x in reviews[sid]['requirements'])
        assert reviews[sid]['mandatory_requirements_exhaustive'] is False


def test_ui_prompts_optional_and_does_not_translate_missing_to_false():
    app = (ROOT / 'frontend/src/App.tsx').read_text(encoding='utf8')
    assert 'nus_undergraduate_application: ""' in app
    assert 'profile.nus_undergraduate_application === ""' in app
    assert '? null : profile.nus_undergraduate_application === "yes"' in app
    assert 'Applying is not an admission offer' in app


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid', sorted(NUS))
@pytest.mark.parametrize('applying,expected', [(True, 'satisfied'), (False, 'violated'),
                                               (None, 'unknown'), ('false', 'unknown')])
def test_real_prolog_nus_application_is_one_necessary_rule_not_final_eligibility(sid, applying, expected):
    awards, sources, reviews = fixtures()
    profile = {'degree_level': 'bachelor', 'nationality': 'Vietnam',
               'is_transfer_applicant': False, 'is_full_time_study': True,
               'is_nus_melbourne_dvm_concurrent_route': False,
               'nus_scitech_programme_name': 'Computer Science',
               'is_nus_scitech_asian_citizen': True}
    if applying is not None:
        profile[FIELD] = applying
    result = preview_staged_requirements(awards, sources, reviews, sid, profile)
    assert result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert result['staged_requirements_result']['status'] == expected
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False


def test_full_review_normalization_is_still_incomplete():
    awards, sources, reviews = fixtures()
    for row in awards:
        if row['id'] in NUS:
            normalized = normalize_review(row, reviews[row['id']], sources)
            assert normalized['status'] == 'incomplete_review'
            assert not normalized['eligibility_automation_activated']
            assert any(x['id'] == row['id'] + '_applying_to_nus_undergraduate_20261209'
                       for x in normalized['source_trace'])
