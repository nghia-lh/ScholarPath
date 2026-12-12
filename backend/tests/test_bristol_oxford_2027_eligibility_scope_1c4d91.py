"""Source-scoped 2027/28 offer/intake/conditional UCAS and Oxford course-deadline checks.

Verified facts are staged, never a full scholarship eligibility decision.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
BRISTOL = 'bristol_think_big_scholarship'
OXFORD = 'oxford_clarendon_scholarship'
B_SRC = 'src_bristol_think_big_2027_terms'
O_SRC = 'src_oxford_clarendon_scholarship'


def files():
    def load(f):
        return json.loads((ROOT / f).read_text(encoding='utf-8'))
    return load('data/verified/scholarships.json'), load('data/verified/sources.json'), load('reports/requirement_reviews.json')


def leaves(t):
    if t['operator'] == 'conditional':
        yield from leaves(t['condition']); yield from leaves(t['rule'])
    elif t['operator'] == 'not':
        yield from leaves(t['rule'])
    elif t['operator'] in {'all', 'any', 'at_least'}:
        for child in t['rules']:
            yield from leaves(child)
    else:
        yield t


def test_54_catalog_source_scope_and_no_release():
    catalog, sources, reviews = files()
    assert len(catalog) == len(reviews) == 54
    required = {
        'bristol_2027_offer_received_before_8_april': (BRISTOL, B_SRC),
        'bristol_2027_september_entry_only': (BRISTOL, B_SRC),
        'bristol_2027_ucas_undergraduate_scope': (BRISTOL, B_SRC),
        'bristol_2027_ucas_firm_choice': (BRISTOL, B_SRC),
        'oxford_clarendon_new_degree_course_funding_deadline': (OXFORD, O_SRC),
    }
    seen = set()
    for award in catalog:
        sid = award['id']
        for t in reviews[sid]['requirements']:
            for x in leaves(t):
                if x['id'] in required:
                    assert x['id'] not in seen
                    seen.add(x['id'])
                    assert (sid, x['source_ids'][0]) == required[x['id']]
                    assert x['evidence_reviewed'] and x['evidence_excerpt'] and x['evidence_locator']
                    validate_rule({**x, 'verified': True})
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert seen == set(required)
    for sid in (BRISTOL, OXFORD):
        award = next(a for a in catalog if a['id'] == sid)
        assert normalize_review(award, reviews[sid], sources)['status'] == ('ready_for_human_release_review' if sid == 'bristol_think_big_scholarship' else 'incomplete_review')
    report = inventory()
    assert report['staged_atomic_leaf_count'] >= 119
    assert report['criteria_compatibility_summary']['staged_backend_contract_blocked'] == 0
    assert report['human_release_candidates'] == 10


def test_bristol_bachelor_only_ucas_conditional():
    _, _, reviews = files()
    group = next(t for t in reviews[BRISTOL]['requirements'] if t['operator'] == 'conditional'
                 and t['rule']['field'] == 'is_bristol_firm_ucas_choice')
    assert group['condition']['field'] == 'degree_level'
    assert group['condition']['expected'] == 'bachelor'
    assert group['rule']['expected'] is True
    assert group['rule']['source_ids'] == [B_SRC]


def test_institutional_data_fails_closed_and_does_not_leak():
    _, _, reviews = files()
    rules = list(leaves({'operator':'all','rules':reviews[BRISTOL]['requirements']}))
    rules += list(leaves({'operator':'all','rules':reviews[OXFORD]['requirements']}))
    fields = ['has_bristol_offer_by_2027_04_08', 'is_bristol_september_2027_entry',
              'is_bristol_firm_ucas_choice',
              'has_applied_to_oxford_new_degree_by_course_funding_deadline']
    for field in fields:
        rule = next(x for x in rules if x['field'] == field)
        inst = 'oxford' if field.startswith('has_applied_to_oxford') else 'bristol'
        for bad in (None, 'true', 'false', 0, 1, '', [], {}):
            assert get_actual_value({'institutional_claims': {inst: {field: bad}}}, rule) is None
        assert get_actual_value({field: True}, rule) is None
        assert get_actual_value({'institutional_claims': {inst: {field: True}}}, rule) is True
        assert get_actual_value({'institutional_claims': {inst: {field: False}}}, rule) is False
        wrong = 'bristol' if inst == 'oxford' else 'oxford'
        assert get_actual_value({'institutional_claims': {wrong: {field: True}}}, rule) is None
        with pytest.raises(ValueError):
            validate_rule({**rule, 'verified': True, 'source_ids': ['src_griffith_vice_chancellor_international']})
        with pytest.raises(ValueError):
            validate_rule({**rule, 'verified': True, 'expected': False})


def test_frontend_unknown_preservation():
    code = (ROOT / 'frontend/src/App.tsx').read_text(encoding='utf-8')
    for field in ['bristol_offer_by_2027_04_08', 'bristol_september_2027_entry',
                  'bristol_firm_ucas', 'oxford_new_degree_funding_deadline']:
        assert code.count(field + ': "",') == 2
        assert 'profile.' + field + ' === ""' in code
    assert 'oxford: {' in code and 'bristol: {' in code


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('degree,ucas,expected', [
    ('bachelor', True, 'satisfied'),
    ('bachelor', False, 'violated'),
    ('bachelor', None, 'unknown'),
    ('master_coursework', False, 'satisfied'),
    ('master_coursework', None, 'satisfied'),
])
def test_real_prolog_conditional_ucas(degree, ucas, expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    catalog, sources, reviews = files()
    # The bridge intentionally rejects raw review claims without verified=True.
    # Normalize the source-scoped review through the production validation gate.
    reviewed = normalize_review(next(s for s in catalog if s['id'] == BRISTOL),
                                reviews[BRISTOL], sources)
    group = next(t for t in reviewed['proposed_eligibility_rules']
                 if t['operator'] == 'conditional'
                 and t['rule']['field'] == 'is_bristol_firm_ucas_choice')
    value = {'institutional_claims': {'bristol': {'is_bristol_firm_ucas_choice': ucas}},
             'degree_level': degree}
    result = evaluate_verified_tree([group], value, get_actual_value, {B_SRC})
    assert result['status'] == expected


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid,field,inst', [
    (BRISTOL, 'has_bristol_offer_by_2027_04_08', 'bristol'),
    (BRISTOL, 'is_bristol_september_2027_entry', 'bristol'),
    (OXFORD, 'has_applied_to_oxford_new_degree_by_course_funding_deadline', 'oxford'),
])
def test_real_prolog_new_claims_are_trivalent(sid, field, inst):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    catalog, sources, reviews = files()
    reviewed = normalize_review(next(s for s in catalog if s['id'] == sid),
                                reviews[sid], sources)
    rule = next(r for r in reviewed['proposed_eligibility_rules']
                if r.get('field') == field)
    source = B_SRC if sid == BRISTOL else O_SRC
    for val, expected in ((True, 'satisfied'), (False, 'violated'), (None, 'unknown')):
        profile = {'institutional_claims': {inst: {field: val}}}
        assert evaluate_verified_tree([rule], profile, get_actual_value, {source})['status'] == expected
