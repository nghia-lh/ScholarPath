"""JASSO general scheme rules are partial, cycle-aware and Prolog-authoritative."""
import json
import shutil
from pathlib import Path

import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'src_jasso_honors_conditions_2026'
SID = 'jasso_honors'
BOOLS = {
    'is_jasso_privately_financed',
    'has_jasso_student_residence_status',
    'is_jasso_eligible_enrollment_route',
    'has_no_jasso_incompatible_scholarship',
    'has_no_jasso_exchange_support',
    'jasso_japan_supporter_income_compliant_or_absent',
}
AMOUNT = 'jasso_non_tuition_monthly_allowance_jpy'


def fixture():
    read = lambda p: json.loads((ROOT / p).read_text())
    catalog = read('data/verified/scholarships.json')
    reviews = read('reports/requirement_reviews.json')
    sources = read('data/verified/sources.json')
    award = next(x for x in catalog if x['id'] == SID)
    return catalog, reviews, sources, award


def test_54_scope_new_jasso_policy_no_premature_release():
    catalog, reviews, sources, award = fixture()
    assert len(catalog) == len(reviews) == 54
    known = BOOLS | {AMOUNT}
    for sid, review in reviews.items():
        for rule in review['requirements']:
            if rule.get('field') in known:
                assert sid == SID
                assert rule['source_ids'] == [SOURCE]
                assert rule['evidence_locator'] and rule['evidence_excerpt']
                assert rule['evidence_reviewed'] is True
                validate_rule({**rule, 'verified': True})
        assert review['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    fields = {rule['field'] for rule in reviews[SID]['requirements'] if 'field' in rule}
    assert known.issubset(fields)
    norm = normalize_review(award, reviews[SID], sources)
    assert norm['status'] == 'incomplete_review'
    assert len(norm['proposed_eligibility_rules']) >= len(known)
    audit = inventory()
    assert audit['scholarships'] == 54
    assert audit['staged_atomic_leaf_count'] >= 136
    assert audit['criteria_compatibility_summary']['staged_backend_contract_blocked'] == 0
    assert audit['human_release_candidates'] == 10


@pytest.mark.parametrize('field', sorted(BOOLS))
def test_jasso_source_scoped_declarations_are_not_coerced(field):
    _, reviews, _, _ = fixture()
    rule = next(x for x in reviews[SID]['requirements'] if x['field'] == field)
    for raw in (None, 'yes', 'true', 'false', 1, 0, [], {}, ''):
        assert get_actual_value({'institutional_claims': {'jasso': {field: raw}}}, rule) is None
    assert get_actual_value({'institutional_claims': {'jasso': {field: True}}}, rule) is True
    assert get_actual_value({'institutional_claims': {'jasso': {field: False}}}, rule) is False
    assert get_actual_value({field: True}, rule) is None
    assert get_actual_value({'institutional_claims': {'nus': {field: True}}}, rule) is None
    bad = {**rule, 'verified': True, 'source_ids': ['src_unsw_international_student_award']}
    with pytest.raises(ValueError): validate_rule(bad)
    bad = {**rule, 'verified': True, 'expected': False}
    with pytest.raises(ValueError): validate_rule(bad)


def test_jasso_non_tuition_yen_limit_is_exact_and_not_truthy():
    _, reviews, _, _ = fixture()
    rule = next(x for x in reviews[SID]['requirements'] if x['field'] == AMOUNT)
    assert rule['operator'] == 'maximum' and rule['expected'] == 90000
    for value in (None, True, False, -1, 1.1, '', '90000', 10**20):
        assert get_actual_value({'institutional_claims': {'jasso': {AMOUNT: value}}}, rule) is None
    for value in (0, 89999, 90000, 90001):
        assert get_actual_value({'institutional_claims': {'jasso': {AMOUNT: value}}}, rule) == value
    for wrong in ({'expected': 90001}, {'operator': 'minimum'}):
        with pytest.raises(ValueError): validate_rule({**rule, **wrong, 'verified': True})


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('field', sorted(BOOLS))
def test_jasso_trivalent_boolean_is_decided_by_prolog(field):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    _, reviews, sources, award = fixture()
    rules = normalize_review(award, reviews[SID], sources)['proposed_eligibility_rules']
    rule = next(x for x in rules if x.get('field') == field)
    for value, expected in ((True, 'satisfied'), (False, 'violated'), (None, 'unknown')):
        result = evaluate_verified_tree([rule], {'institutional_claims': {'jasso': {field: value}}},
                                        get_actual_value, set(award['source_ids']))
        assert result['status'] == expected
        assert result['reasoning_engine'] == 'swi_prolog'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_jasso_monthly_allowance_cutoff_is_prolog_only():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    _, reviews, sources, award = fixture()
    rule = next(x for x in normalize_review(award, reviews[SID], sources)['proposed_eligibility_rules']
                if x.get('field') == AMOUNT)
    for amount, expected in ((0, 'satisfied'), (90000, 'satisfied'),
                             (90001, 'violated'), (None, 'unknown')):
        result = evaluate_verified_tree([rule], {'institutional_claims': {'jasso': {AMOUNT: amount}}},
                                        get_actual_value, set(award['source_ids']))
        assert result['status'] == expected
        assert result['reasoning_engine'] == 'swi_prolog'


def test_frontend_jasso_questions_are_optional_and_source_scoped():
    code = (ROOT / 'frontend/src/App.tsx').read_text()
    assert 'scholarship.id === "jasso_honors"' in code
    assert 'jasso: {' in code
    for field in BOOLS:
        assert f'{field}: profile.{field} === "" ? null' in code
        assert f'<select value={{profile.{field}}}' in code
    assert 'jasso_non_tuition_monthly_allowance_jpy' in code
    assert 'Not specified' in code
    assert 'General conditions' not in code or 'general conditions' in code


def test_jasso_funding_is_monthly_stipend_not_tuition_waiver():
    _, _, _, award = fixture()
    d = award['funding_details']
    assert d['stipend']['currency'] == 'JPY'
    assert d['stipend']['frequency'] == 'monthly'
    assert {x['amount'] for x in d['stipend']['rates']} == {48000, 30000}
    assert d['award_duration']['months_options'] == [6, 12]
    assert d['review_status'] != 'all_terms_verified'
