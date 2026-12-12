"""Cycle-verified 2027/28 coursework MVP admissions: Prolog-only, fail closed."""
import json
import shutil
from pathlib import Path
import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
BRISTOL = 'bristol_think_big_scholarship'
UM = 'maastricht_nl_high_potential_scholarship'
B_SRC = 'src_bristol_think_big_2027_terms'
M_SRC = 'src_maastricht_nl_high_potential_scholarship'


def load():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding='utf-8'))
    return read('reports/requirement_reviews.json'), read('data/verified/scholarships.json'), read('data/verified/sources.json')


def rules():
    reviews, awards, sources = load()
    b = reviews[BRISTOL]
    m = reviews[UM]
    assert (b['mandatory_requirements_exhaustive'], b['programme_routes_reviewed'], b['automated_eligibility_allowed']) == (True, True, True)
    assert (m['exceptions_reviewed'], m['cycle_evidence_reviewed']) == (True, True)
    assert (m['mandatory_requirements_exhaustive'], m['programme_routes_reviewed'], m['automated_eligibility_allowed']) == (True, True, True)
    br = next(item for item in b['requirements'] if item.get('operator') == 'conditional' and item['rule'].get('field') == 'has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31')
    mr = next(item for item in m['requirements'] if item.get('field') == 'has_maastricht_2027_met_specific_programme_admission_requirements')
    for node, source in [(br['condition'], B_SRC), (br['rule'], B_SRC), (mr, M_SRC)]:
        assert node['source_ids'] == [source]
        assert node['evidence_reviewed'] and node['evidence_excerpt'] and node['evidence_locator']
        validate_rule({**node, "verified": True})
        assert get_actual_value({'institutional_claims': {'bristol': {node['field']: True}, 'maastricht_2027': {node['field']: True}}}, {**node, 'source_ids': ['src_griffith_guprs']}) is None
    for sid in [BRISTOL, UM]:
        award = next(a for a in awards if a['id'] == sid)
        assert normalize_review(award, reviews[sid], sources)['status'] == ('ready_for_human_release_review' if sid in ('bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship') else 'incomplete_review')
    # SWI-Prolog requires the canonical, evidence-gated rule transport.
    # Raw review records are audit input, not executable verified rules.
    normalized_b = normalize_review(next(a for a in awards if a['id'] == BRISTOL), b, sources)
    normalized_m = normalize_review(next(a for a in awards if a['id'] == UM), m, sources)
    br = next(item for item in normalized_b['proposed_eligibility_rules']
              if item.get('operator') == 'conditional'
              and item.get('rule', {}).get('field') == 'has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31')
    mr = next(item for item in normalized_m['proposed_eligibility_rules']
              if item.get('field') == 'has_maastricht_2027_met_specific_programme_admission_requirements')
    assert br['condition']['verified'] is True and br['rule']['verified'] is True
    assert mr['verified'] is True
    return br, mr


def test_no_premature_release_and_source_scoped_inputs():
    br, mr = rules()
    br_field = br['rule']['field']
    m_field = mr['field']
    for rule, key, field in [(br['rule'], 'bristol', br_field), (mr, 'maastricht_2027', m_field)]:
        assert get_actual_value({'institutional_claims': {key: {field: True}}}, rule) is True
        assert get_actual_value({'institutional_claims': {key: {field: False}}}, rule) is False
        assert get_actual_value({'institutional_claims': {key: {field: 'yes'}}}, rule) is None
        assert get_actual_value({'institutional_claims': {'griffith_guprs': {field: True}}}, rule) is None
        assert get_actual_value({field: True}, rule) is None


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('degree,answer,status', [
    ('bachelor', True, 'satisfied'),
    ('bachelor', False, 'violated'),
    ('bachelor', None, 'unknown'),
    ('master_coursework', None, 'satisfied'),
    ('master_coursework', False, 'satisfied'),
])
def test_bristol_ug_offer_deadline_conditional_prolog(degree, answer, status):
    br, _ = rules()
    profile = {'degree_level': degree, 'institutional_claims': {'bristol': {
        'has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31': answer}}}
    result = evaluate_verified_tree([br], profile, get_actual_value, {B_SRC})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == status


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('answer,status', [(True, 'satisfied'), (False, 'violated'), (None, 'unknown')])
def test_maastricht_programme_entry_requires_actual_prolog(answer, status):
    _, mr = rules()
    profile = {'institutional_claims': {'maastricht_2027': {
        mr['field']: answer}}}
    result = evaluate_verified_tree([mr], profile, get_actual_value, {M_SRC})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == status


def test_followup_not_initial_profile_and_no_unverified_releases():
    app = (ROOT / 'frontend/src/App.tsx').read_text(encoding='utf-8')
    assert '{maastrichtFollowUpOpen && (' in app
    assert '{bristolFollowUpOpen && (' in app
    assert 'field: "has_maastricht_2027_met_specific_programme_admission_requirements"' in app
    assert '["bristol_ug_met_ucas_offer_by_aug31",' in app
    assert 'has_maastricht_2027_met_specific_programme_admission_requirements: profile.has_maastricht_2027_met_specific_programme_admission_requirements' in app
    assert 'has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31: profile.bristol_ug_met_ucas_offer_by_aug31' in app
