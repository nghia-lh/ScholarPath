"""NUS programme/citizenship exclusions, official-source scoped, for 54 scholarships.

These are staged subset checks only. Never release overall eligibility without
all programme routes, cycle terms, and conditions verified.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import (
    normalize_all, normalize_review, reconcile_research_findings,
)
from backend.app.scholarship_followup_service import SPECIALIZED_FIELDS
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
DVM_AWARDS = {'nus_international_undergraduate', 'nus_asean_undergraduate'}
SNT = 'nus_science_technology_undergraduate'
FIELD = 'is_nus_melbourne_dvm_concurrent_route'


def records():
    def read(name):
        return json.loads((ROOT / name).read_text(encoding='utf-8'))
    return (read('data/verified/scholarships.json'),
            read('data/verified/sources.json'),
            read('reports/requirement_reviews.json'))


def _exclusion(review, field):
    matches = [rule for rule in review['requirements']
               if rule.get('operator') == 'not'
               and isinstance(rule.get('rule'), dict)
               and rule['rule'].get('field') == field]
    assert len(matches) == 1
    return matches[0]['rule']


def test_all_54_catalog_scopes_and_exhaustive_releases_remain_closed():
    awards, sources, reviews = records()
    assert len(awards) == len(reviews) == 54
    assert {a['id'] for a in awards} == set(reviews)
    for award in awards:
        sid = award['id']
        reqs = reviews[sid]['requirements']
        dvm_rules = [r for r in reqs if r.get('operator') == 'not'
                     and isinstance(r.get('rule'), dict)
                     and r['rule'].get('field') == FIELD]
        assert len(dvm_rules) == int(sid in DVM_AWARDS), sid
        if sid in DVM_AWARDS:
            leaf = dvm_rules[0]['rule']
            assert leaf['source_ids'] == ['src_' + sid]
            assert leaf['expected'] is True and leaf['operator'] == 'equals'
            assert leaf['family'] == 'eligible_programme_or_route'
            assert leaf['evidence_reviewed'] is True and leaf['evidence_excerpt']
            validate_rule({**leaf, 'verified': True})
        singapore_exclusions = [r for r in reqs if r.get('operator') == 'not'
                                and r.get('rule', {}).get('field') == 'nationality'
                                and r['rule'].get('expected') == ['Singapore']]
        assert len(singapore_exclusions) == int(sid in {SNT, 'nus_international_undergraduate'})
        if sid == SNT:
            leaf = singapore_exclusions[0]['rule']
            assert leaf['source_ids'] == ['src_' + sid]
            assert leaf['family'] == 'nationality_or_residency'
            assert leaf['evidence_reviewed'] is True and leaf['evidence_excerpt']
        assert award.get('verification', {}).get('eligibility_automation_ready') is (award['id'] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    normalized = normalize_all(awards, sources, reviews)
    assert normalized['catalog_count'] == 54
    assert all(x['eligibility_automation_activated'] is False for x in normalized['scholarships'])
    assert inventory()['human_release_candidates'] == 10


def test_source_reviewed_nus_policies_remain_partial_and_do_not_invent_asia_membership():
    awards, sources, reviews = records()
    by_id = {x['id']: x for x in awards}
    for sid in (*sorted(DVM_AWARDS), SNT):
        staged = normalize_review(by_id[sid], reviews[sid], sources)
        assert staged['status'] == 'incomplete_review'
        assert staged['eligibility_automation_activated'] is False
    snt = reviews[SNT]
    # NOT Singapore is necessary but not sufficient to establish Asian-country
    # citizenship. Never convert it into a global all-non-Singapore passport rule.
    assert any('Asian' in str(x) for x in snt['research_findings'])
    assert snt['mandatory_requirements_exhaustive'] is False
    assert not any(r.get('field') == 'nationality' and r.get('operator') == 'one_of'
                   for r in snt['requirements'])



def test_five_exact_source_review_links_reduce_pending_without_auto_releasing():
    _, _, reviews = records()
    expected = {
        'nus_international_undergraduate': {
            'nus_international_undergraduate_no_transfer_20261209',
        },
        'nus_asean_undergraduate': {
            'nus_asean_ug_20261208_citizenship',
            'nus_asean_undergraduate_no_transfer_20261209',
            'nus_asean_undergraduate_exclude_nus_melbourne_dvm_20261209',
        },
        SNT: {'nus_science_technology_undergraduate_no_transfer_20261209'},
    }
    for sid, rule_ids in expected.items():
        def atomic(node):
            if node.get('operator') == 'not':
                return [node['rule']]
            if node.get('operator') in ('any', 'all', 'at_least'):
                return [leaf for child in node['rules'] for leaf in atomic(child)]
            return [node]
        claims = [leaf for root in reviews[sid]['requirements'] for leaf in atomic(root)]
        links = reconcile_research_findings(reviews[sid], claims)
        for finding, link in zip(reviews[sid]['research_findings'], links):
            if finding.get('requirement_id') in rule_ids:
                assert finding['mapping_status'] == 'mapped_to_reviewed_rule'
                assert link['link_verified'] is True
                assert link['pending_human_review'] is False
            elif finding.get('kind') in ('mandatory', 'exception', 'condition'):
                assert link['pending_human_review'] is True
        assert not reviews[sid]['mandatory_requirements_exhaustive']


def test_dvm_boolean_is_dynamic_followup_not_inferred_from_degree_or_discipline():
    leaf = {'field': FIELD, 'operator': 'equals', 'expected': True,
            'source_ids': ['src_nus_international_undergraduate'], 'verified': True}
    validate_rule(leaf)
    assert FIELD in SPECIALIZED_FIELDS
    for profile in ({}, {'degree_level': 'bachelor'},
                    {'field': 'Computer Science'}, {FIELD: 'false'}, {FIELD: 0}):
        assert get_actual_value(profile, leaf) is None
    assert get_actual_value({FIELD: False}, leaf) is False
    assert get_actual_value({FIELD: True}, leaf) is True
    for bad in ({'operator': 'minimum', 'expected': 1},
                {'operator': 'equals', 'expected': 'true'}):
        with pytest.raises(ValueError, match='boolean equals'):
            validate_rule({**leaf, **bad})


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid', sorted(DVM_AWARDS))
@pytest.mark.parametrize('dvm,expected', [(False, 'satisfied'), (True, 'violated'),
                                         (None, 'unknown'), ('false', 'unknown')])
def test_prolog_nus_dvm_exclusion_on_full_staged_tree(sid, dvm, expected):
    awards, sources, reviews = records()
    profile = {'nationality': 'Vietnam', 'degree_level': 'bachelor',
               'is_transfer_applicant': False, 'is_full_time_study': True, 'is_applying_to_nus_undergraduate_admission': True}
    if dvm is not None:
        profile[FIELD] = dvm
    out = preview_staged_requirements(awards, sources, reviews, sid, profile)
    assert out['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert out['staged_requirements_result']['status'] == expected
    assert out['overall_scholarship_eligibility'] == 'unknown'
    assert out['eligibility_automation_activated'] is False
    if dvm is None:
        assert any(x['field'] == FIELD for x in out['unresolved_staged_inputs'])


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('nationality,expected', [('Vietnam', 'satisfied'),
                                                   ('Singapore', 'violated'),
                                                   (None, 'unknown')])
def test_prolog_nus_scitech_not_singapore_is_necessary_only(nationality, expected):
    awards, sources, reviews = records()
    profile = {'degree_level': 'bachelor', 'is_transfer_applicant': False,
               'is_full_time_study': True, 'is_applying_to_nus_undergraduate_admission': True}
    profile.update({"nus_undergraduate_school": "Computing",
                    "is_nus_scitech_asian_citizen": True,
                    "is_nus_scitech_excluded_programme": False})
    if nationality is not None:
        profile['nationality'] = nationality
    out = preview_staged_requirements(awards, sources, reviews, SNT, profile)
    assert out['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert out['staged_requirements_result']['status'] == expected
    assert out['overall_scholarship_eligibility'] == 'unknown'
