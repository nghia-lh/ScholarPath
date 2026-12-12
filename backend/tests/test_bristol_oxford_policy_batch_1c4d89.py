"""Official Bristol 2027/28 and Oxford Clarendon source-scope regression tests."""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements
from backend.app.verified_evaluation_service import evaluate_documented_target
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
BRISTOL = 'bristol_think_big_scholarship'
OXFORD = 'oxford_clarendon_scholarship'
B_SRC = 'src_bristol_think_big_2027_terms'
O_SRC = 'src_oxford_clarendon_scholarship'


def fixture():
    def load(p):
        return json.loads((ROOT / p).read_text(encoding='utf-8'))
    return load('data/verified/scholarships.json'), load('data/verified/sources.json'), load('reports/requirement_reviews.json')


def leaves(tree):
    op = tree['operator']
    if op == 'not':
        yield from leaves(tree['rule'])
    elif op == 'conditional':
        yield from leaves(tree['condition'])
        yield from leaves(tree['rule'])
    elif op in {'all', 'any', 'at_least'}:
        for child in tree['rules']:
            yield from leaves(child)
    else:
        yield tree


def test_new_requirements_only_for_correct_two_awards_and_still_partial():
    awards, sources, reviews = fixture()
    assert len(awards) == len(reviews) == 54
    new_ids = {
        'bristol_think_big_2027_full_time',
        'bristol_think_big_2027_overseas_fee',
        'bristol_think_big_2027_applied_to_programme',
        'bristol_think_big_2027_entry_requirements',
        'clarendon_no_deferred_graduate_offer',
        'clarendon_not_continuing_same_degree',
    }
    found = set()
    for award in awards:
        sid = award['id']
        for tree in reviews[sid]['requirements']:
            for item in leaves(tree):
                if item['id'] not in new_ids:
                    continue
                assert item['id'] not in found
                found.add(item['id'])
                assert sid in {BRISTOL, OXFORD}
                assert item['source_ids'] == [B_SRC if sid == BRISTOL else O_SRC]
                assert item['evidence_reviewed'] is True
                assert item['evidence_locator'] and item['evidence_excerpt']
                validate_rule({**item, 'verified': True})
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert found == new_ids
    for sid in (BRISTOL, OXFORD):
        award = next(x for x in awards if x['id'] == sid)
        assert normalize_review(award, reviews[sid], sources)['status'] == ('ready_for_human_release_review' if sid == 'bristol_think_big_scholarship' else 'incomplete_review')
    audit = inventory()
    assert audit['staged_atomic_leaf_count'] >= 119
    assert audit['criteria_compatibility_summary']['staged_backend_contract_blocked'] == 0
    assert audit['human_release_candidates'] == 10


def test_bristol_institutional_facts_fail_closed_and_never_leak_from_griffith():
    _, _, reviews = fixture()
    rule_fee = next(x for x in reviews[BRISTOL]['requirements'] if x.get('field') == 'is_international_fee_paying')
    rule_entry = next(x for x in reviews[BRISTOL]['requirements'] if x.get('field') == 'meets_programme_entry_requirements')
    griffith_rule = {**rule_fee, 'source_ids': ['src_griffith_vice_chancellor_international']}
    for rule in (rule_fee, rule_entry):
        for profile in ({}, {rule['field']: True}, {'institutional_claims': {'bristol': {rule['field']: 'false'}}},
                        {'institutional_claims': {'bristol': {rule['field']: 1}}}):
            assert get_actual_value(profile, rule) is None
        assert get_actual_value({'institutional_claims': {'bristol': {rule['field']: True}}}, rule) is True
        assert get_actual_value({'institutional_claims': {'bristol': {rule['field']: False}}}, rule) is False
    assert get_actual_value({'is_international_fee_paying': False,
                             'institutional_claims': {'bristol': {'is_international_fee_paying': True}}},
                            rule_fee) is True
    assert get_actual_value({'is_international_fee_paying': False,
                             'institutional_claims': {'bristol': {'is_international_fee_paying': True}}},
                            griffith_rule) is False


def test_bristol_and_oxford_3_new_fields_require_strict_boolean_and_source():
    _, _, reviews = fixture()
    for sid, field in ((BRISTOL, 'has_applied_to_eligible_programme'),
                       (OXFORD, 'has_deferred_graduate_offer'),
                       (OXFORD, 'is_continuing_same_degree')):
        leaf = next(x for tree in reviews[sid]['requirements'] for x in leaves(tree) if x['field'] == field)
        assert get_actual_value({field: True}, leaf) is True
        assert get_actual_value({field: False}, leaf) is False
        for bad in (None, 'true', 'false', 1, 0, '', [], {}):
            assert get_actual_value({field: bad}, leaf) is None
        with pytest.raises(ValueError):
            validate_rule({**leaf, 'verified': True, 'source_ids': ['src_griffith_vice_chancellor_international']})
        with pytest.raises(ValueError):
            validate_rule({**leaf, 'verified': True, 'expected': False})


def test_bristol_and_oxford_frontend_declarations_are_not_defaulted():
    src = (ROOT / 'frontend/src/App.tsx').read_text(encoding='utf-8')
    for name in ('bristol_has_applied_to_eligible_programme', 'bristol_overseas_fee',
                 'bristol_meets_entry', 'oxford_has_deferred_graduate_offer',
                 'oxford_is_continuing_same_degree'):
        assert f'{name}: "",' in src
    assert 'institutional_claims:' in src
    assert 'bristol: {' in src
    assert 'has_deferred_graduate_offer:' in src
    assert 'is_continuing_same_degree:' in src


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid,updates,expected', [
    (BRISTOL, {}, 'satisfied'),
    (BRISTOL, {'is_full_time_study': False}, 'violated'),
    (BRISTOL, {'institutional_claims': {'bristol': {'is_international_fee_paying': False,
                                                'meets_programme_entry_requirements': True}}}, 'violated'),
    (BRISTOL, {'has_applied_to_eligible_programme': None}, 'unknown'),
    (OXFORD, {}, 'satisfied'),
    (OXFORD, {'has_deferred_graduate_offer': True}, 'violated'),
    (OXFORD, {'is_continuing_same_degree': True}, 'violated'),
    (OXFORD, {'has_deferred_graduate_offer': None}, 'unknown'),
])
def test_prolog_preview_not_final_eligibility(sid, updates, expected):
    awards, sources, reviews = fixture()
    profile = {
        'degree_level': 'master_coursework', 'is_full_time_study': True,
        'has_applied_to_eligible_programme': True,
        'has_deferred_graduate_offer': False,
        'is_continuing_same_degree': False,
        'institutional_claims': {'bristol': {
            'is_international_fee_paying': True,
            'meets_programme_entry_requirements': True,
            'has_bristol_offer_by_2027_04_08': True,
            'has_multiple_bristol_study_offers': False,
            'is_bristol_september_2027_entry': True,
            'is_bristol_firm_ucas_choice': True,
            'is_bristol_in_person_programme': True,
            'has_bristol_external_full_tuition_funding': False,
        }, 'oxford': {
            'has_applied_to_oxford_new_degree_by_course_funding_deadline': True,
        }},
    }
    profile.update(updates)
    if sid == BRISTOL:
        # Released Bristol is evaluated by the verified service, never staged preview.
        award = next(item for item in awards if item['id'] == sid)
        result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
        assert result['evaluation_performed'] is True
        assert result['reasoning_engine'] == 'swi_prolog'
        assert result['status'] == expected
    else:
        result = preview_staged_requirements(awards, sources, reviews, sid, profile)
        assert result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert result['staged_requirements_result']['status'] == expected
        assert result['overall_scholarship_eligibility'] == 'unknown'
        assert result['eligibility_automation_activated'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_bristol_new_policy_gates_missing_remain_unknown():
    """Regression: missing new policy inputs must never become satisfied."""
    awards, sources, reviews = fixture()
    profile = {
        'degree_level': 'master_coursework',
        'is_full_time_study': True,
        'has_applied_to_eligible_programme': True,
        'institutional_claims': {'bristol': {
            'is_international_fee_paying': True,
            'meets_programme_entry_requirements': True,
            'has_bristol_offer_by_2027_04_08': True,
            'is_bristol_september_2027_entry': True,
            'is_bristol_firm_ucas_choice': True,
        }},
    }
    award = next(item for item in awards if item['id'] == BRISTOL)
    result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['evaluation_performed'] is True
    assert result['status'] == 'unknown'
