"""Evidence-gated release of the *published STANDARD* 2027 Griffith award terms.

Strategic, project-specific or packaged variants have additional possible terms
and must never inherit the initial standard-policy outcome. Only SWI-Prolog
returns scholarship eligibility statuses for the reviewed general conditions.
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
from backend.tests.test_griffith_guprs_full_tree_regression_1c4d179 import base_profile

ROOT = Path(__file__).resolve().parents[2]
SIDS = ('griffith_guiprs', 'griffith_guprs')


def data():
    load = lambda f: json.loads((ROOT / f).read_text(encoding='utf-8'))
    return ({a['id']: a for a in load('data/verified/scholarships.json')},
            load('reports/requirement_reviews.json'), load('data/verified/sources.json'))


def guiprs_profile():
    return {'degree_level': 'research_master', 'institutional_claims': {'griffith_guiprs': {
        'is_guiprs_2027_non_domestic_student': True,
        'has_guiprs_2027_eligible_hdr_enrolment': True,
        'has_guiprs_2027_honours_2a_or_equivalent': True,
        'has_guiprs_2027_within_two_applications_five_years': True,
    }}}


def profile_for(sid):
    return guiprs_profile() if sid == 'griffith_guiprs' else base_profile()


@pytest.mark.parametrize('sid,expected_count', [('griffith_guiprs', 5), ('griffith_guprs', 8)])
def test_published_standard_only_is_evidence_gated_and_source_exact(sid, expected_count):
    awards, reviews, sources = data()
    target, review = awards[sid], reviews[sid]
    result = normalize_review(target, review, sources)
    assert result['status'] == 'ready_for_human_release_review'
    assert result['evidence_gate_status'] == 'ready'
    assert not result['missing_attestations']
    assert not result['unresolved_mandatory_requirements']
    assert not result['eligibility_blocking_finding_count']
    assert target['eligibility_rules'] == result['proposed_eligibility_rules']
    assert len(target['eligibility_rules']) == expected_count
    assert audit_target_evidence(target, sources)['evidence_status'] == 'ready'
    assert target['verification']['eligibility_automation_ready'] is True
    assert target['verification']['award_selection_guaranteed'] is False
    assert 'published_standard_2027' in target['verification']['policy_scope']['id']
    assert any('strategic' in note.lower() for note in review['nonblocking_review_notes'])
    assert review['policy_family_reviews']['griffith_2027_standard_policy_exhaustiveness_1c4d182']['strategic_allocation_policy_not_certified'] is True
    assert len([a for a in awards.values() if a['verification']['eligibility_automation_ready']]) == 10


@pytest.mark.parametrize('sid', SIDS)
@pytest.mark.parametrize('variant', ['strategic_allocation', 'project_specific', 'packaged_guiprs', 'unknown', '', 123])
def test_unverified_variant_is_unknown_without_any_prolog_decision(sid, variant):
    awards, _, sources = data()
    profile = profile_for(sid)
    profile['scholarship_policy_variant'] = variant
    with patch('backend.app.profile_evaluator.evaluate_target') as prolog:
        result = evaluate_documented_target(awards[sid], profile, 'scholarship', sources=sources)
    prolog.assert_not_called()
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'
    assert result['evaluation_performed'] is False
    assert result['evidence_audit']['evidence_status'] == 'out_of_reviewed_scholarship_policy_scope'


@pytest.mark.parametrize('sid', SIDS)
def test_standard_policy_flows_to_only_prolog_and_staged_preview_closed(sid):
    awards, reviews, sources = data()
    target = awards[sid]
    with patch('backend.app.profile_evaluator.evaluate_target', return_value={
        'status': 'satisfied', 'reasoning_engine': 'swi_prolog',
        'evaluation_performed': True, 'conditions': [{'status': 'satisfied'}],
        'target_id': sid, 'target_type': 'scholarship',
    }) as evaluator:
        outcome = evaluate_documented_target(target, profile_for(sid), 'scholarship', sources=sources)
    evaluator.assert_called_once()
    assert outcome['reasoning_engine'] == 'swi_prolog'
    assert outcome['status'] == 'satisfied'
    assert outcome['policy_scope'] == 'griffith_published_standard_2027'
    assert 'NOT' in outcome['policy_scope_note']
    preview = preview_staged_requirements(list(awards.values()), sources, reviews, sid, profile_for(sid))
    assert preview['status'] == 'released_use_verified_eligibility_api'
    assert preview['staged_requirements_result'] is None


@pytest.mark.parametrize('sid', SIDS)
def test_deleting_standard_policy_scope_fails_closed(sid):
    awards, _, sources = data()
    target = copy.deepcopy(awards[sid])
    del target['verification']['policy_scope']
    with patch('backend.app.profile_evaluator.evaluate_target') as prolog:
        result = evaluate_documented_target(target, profile_for(sid), 'scholarship', sources=sources)
    prolog.assert_not_called()
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['evidence_audit']['evidence_status'] == 'missing_required_policy_scope'


@pytest.mark.parametrize('sid', SIDS)
def test_bad_evidence_does_not_reach_prolog(sid):
    awards, _, sources = data()
    target = copy.deepcopy(awards[sid])
    # Corrupt an official excerpt from the released rule tree.
    def find_leaf(nodes):
        for n in nodes:
            if n.get('operator') in ('all', 'any', 'at_least'):
                yield from find_leaf(n['rules'])
            elif n.get('operator') == 'conditional':
                yield from find_leaf([n['condition'], n['rule']])
            elif n.get('operator') == 'not':
                yield from find_leaf([n['rule']])
            else:
                yield n
    next(find_leaf(target['eligibility_rules']))['evidence_excerpt'] = ''
    with patch('backend.app.profile_evaluator.evaluate_target') as prolog:
        result = evaluate_documented_target(target, profile_for(sid), 'scholarship', sources=sources)
    prolog.assert_not_called()
    assert result['status'] == 'unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog on Mac required')
@pytest.mark.parametrize('sid', SIDS)
@pytest.mark.parametrize('variation,expected', [
    ('valid', 'satisfied'), ('not_hdr', 'violated'), ('unknown_hdr', 'unknown'),
])
def test_real_prolog_through_released_service(sid, variation, expected):
    awards, _, sources = data()
    profile = profile_for(sid)
    claims = profile['institutional_claims'][sid]
    field = ('has_guiprs_2027_eligible_hdr_enrolment' if sid == 'griffith_guiprs'
             else 'has_guprs_2027_eligible_hdr_entry_or_enrolment')
    if variation == 'not_hdr':
        claims[field] = False
    elif variation == 'unknown_hdr':
        claims[field] = None
    result = evaluate_documented_target(awards[sid], profile, 'scholarship', sources=sources)
    assert result['status'] == expected
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['evaluation_performed'] is True
    assert result['policy_scope'] == 'griffith_published_standard_2027'
