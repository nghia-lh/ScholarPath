"""Two Griffith 2026/27 awards: source-scoped claims, tri-state facts, no automatic eligibility."""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_all
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
AWARDS = {
    'griffith_international_academic_merit': 'src_griffith_international_academic_merit',
    'griffith_vice_chancellor_international': 'src_griffith_vice_chancellor_international',
}
FIELDS = {'is_international_fee_paying', 'meets_programme_entry_requirements',
          'is_griffith_excluded_programme', 'has_programme_offer_by_deadline'}


def data():
    def load(path):
        return json.loads((ROOT / path).read_text(encoding='utf-8'))
    return load('data/verified/scholarships.json'), load('data/verified/sources.json'), load('reports/requirement_reviews.json')


def leaves(node):
    if node.get('operator') == 'not':
        yield from leaves(node['rule'])
    elif node.get('operator') in {'all', 'any', 'at_least'}:
        for child in node['rules']:
            yield from leaves(child)
    elif node.get('operator') == 'conditional':
        yield from leaves(node['condition'])
        yield from leaves(node['rule'])
    else:
        yield node


def test_whole_54_catalog_source_and_release_safety():
    awards, sources, reviews = data()
    assert len(awards) == len(reviews) == 54
    for award in awards:
        sid = award['id']
        rules = [leaf for node in reviews[sid]['requirements'] for leaf in leaves(node)]
        selected = [r for r in rules if r.get('field') in FIELDS and r.get('source_ids') in ([v] for v in AWARDS.values())]
        expected = (4 if sid == 'griffith_vice_chancellor_international'
                    else 3 if sid == 'griffith_international_academic_merit' else 0)
        assert len(selected) == expected, sid
        for r in selected:
            assert r['source_ids'] == [AWARDS[sid]]
            assert r['evidence_reviewed'] and r['evidence_locator'] and r['evidence_excerpt']
            assert r['operator'] == 'equals' and type(r['expected']) is bool
            validate_rule({**r, 'verified': True})
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    normalized = normalize_all(awards, sources, reviews)
    assert all(not r['eligibility_automation_activated'] for r in normalized['scholarships'])
    inv = inventory()
    assert inv['staged_atomic_leaf_count'] >= 119
    assert inv['human_release_candidates'] == 10
    assert inv['criteria_compatibility_summary']['staged_backend_contract_blocked'] == 0


@pytest.mark.parametrize('field', sorted(FIELDS))
def test_strict_boolean_missing_and_invalid_remain_unknown(field):
    rule = {'field': field, 'operator': 'equals', 'expected': True,
            'source_ids': ['src_griffith_vice_chancellor_international'], 'verified': True}
    for profile in ({}, {field: None}, {field: 'false'}, {field: 'true'},
                    {field: 1}, {field: 0}, {field: ''}):
        assert get_actual_value(profile, rule) is None
    assert get_actual_value({field: False}, rule) is False
    assert get_actual_value({field: True}, rule) is True


def test_programme_exclusion_cannot_be_reused_for_other_sources():
    base = {'field': 'is_griffith_excluded_programme', 'operator': 'equals',
            'expected': True, 'verified': True}
    for src in AWARDS.values():
        validate_rule({**base, 'source_ids': [src]})
    with pytest.raises(ValueError):
        validate_rule({**base, 'source_ids': ['src_nus_asean_undergraduate']})
    with pytest.raises(ValueError):
        validate_rule({**base, 'source_ids': ['src_griffith_vice_chancellor_international'], 'expected': False})


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid,mutations,status', [
    ('griffith_international_academic_merit', {}, 'satisfied'),
    ('griffith_international_academic_merit', {'is_full_time_study': None}, 'unknown'),
    ('griffith_international_academic_merit', {'is_international_fee_paying': False}, 'violated'),
    ('griffith_international_academic_merit', {'is_griffith_excluded_programme': True}, 'violated'),
    ('griffith_international_academic_merit', {'is_griffith_excluded_programme': None}, 'unknown'),
    ('griffith_vice_chancellor_international', {}, 'satisfied'),
    ('griffith_vice_chancellor_international', {'has_programme_offer_by_deadline': None}, 'unknown'),
    ('griffith_vice_chancellor_international', {'meets_programme_entry_requirements': False}, 'violated'),
])
def test_actual_prolog_2026_27_staged_only(sid, mutations, status):
    awards, sources, reviews = data()
    profile = {'nationality': 'Vietnam', 'degree_level': 'bachelor',
               'gpa': 6.5, 'gpa_scale': '7.0', 'is_full_time_study': True,
               'is_international_fee_paying': True,
               'meets_programme_entry_requirements': True,
               'is_griffith_excluded_programme': False,
               'has_programme_offer_by_deadline': True,
               'griffith_commencement_intake': '2027-T1',
               'is_new_commencing_student': True,
               'institutional_claims': {'griffith': {'has_griffith_vc_au_nz_citizenship': False}}}
    profile.update(mutations)
    if sid in {'griffith_vice_chancellor_international', 'griffith_international_academic_merit'}:
        from backend.app.verified_evaluation_service import evaluate_documented_target
        award = next(a for a in awards if a['id'] == sid)
        output = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
        assert output['reasoning_engine'] == 'swi_prolog'
        assert output['status'] == status
        assert output['evaluation_performed'] is True
    else:
        output = preview_staged_requirements(awards, sources, reviews, sid, profile)
        assert output['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert output['staged_requirements_result']['status'] == status
        assert output['overall_scholarship_eligibility'] == 'unknown'
        assert output['eligibility_automation_activated'] is False
