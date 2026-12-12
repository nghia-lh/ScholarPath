"""Cycle 2027–2028 ineligibility and conditional undergraduate field matching.

These are still staged *partial* rules. Only SWI-Prolog decides truth.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = 'fulbright_vietnamese_student_program'
EXCLUSIONS = [
    'currently_living_or_studying_abroad',
    'us_bachelor_or_master_degree_within_three_years',
    'us_mission_employee_or_dependent_in_restricted_period',
    'fully_funded_overseas_postgraduate_scholarship_within_five_years',
]


def fixture():
    review = json.loads((ROOT/'reports/requirement_reviews.json').read_text())[SID]
    scholarships = json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT/'data/verified/sources.json').read_text())
    return next(s for s in scholarships if s['id']==SID), sources, review


def test_four_exclusions_and_stem_scope_are_reviewed_but_not_released():
    scholarship, sources, review = fixture()
    proposal = normalize_review(scholarship, review, sources)
    assert proposal['status'] == 'incomplete_review'
    assert proposal['evidence_gate_status'] == 'ready'
    assert proposal['eligibility_automation_activated'] is False
    assert scholarship['verification']['eligibility_automation_ready'] is False
    assert len(proposal['source_trace']) == 20
    for field, node in zip(EXCLUSIONS, review['requirements'][9:13]):
        assert node['operator'] == 'not'
        leaf = node['rule']
        assert leaf['field'] == field
        assert leaf['expected'] is True
        assert leaf['evidence_reviewed'] is True
        assert leaf['evidence_excerpt'] and leaf['evidence_locator']
    conditional = review['requirements'][13]
    assert conditional['operator'] == 'conditional'
    assert conditional['condition']['field'] == 'target_is_engineering_or_physical_sciences'
    assert conditional['rule']['field'] == 'undergraduate_field_related_to_proposed_master'
    assert review['mandatory_requirements_exhaustive'] is False
    assert len(review['unresolved_mandatory_requirements']) > 0


@pytest.mark.parametrize('field', EXCLUSIONS + [
    'target_is_engineering_or_physical_sciences',
    'undergraduate_field_related_to_proposed_master'
])
def test_ambiguous_or_missing_booleans_are_never_assumed(field):
    _, _, review = fixture()
    atoms = [node['rule'] for node in review['requirements'][9:13]]
    atoms += [review['requirements'][13]['condition'], review['requirements'][13]['rule']]
    atom = next(node for node in atoms if node['field'] == field)
    assert get_actual_value({}, atom) is None
    assert get_actual_value({field: 'false'}, atom) is None
    assert get_actual_value({field: 0}, atom) is None
    assert get_actual_value({field: False}, atom) is False
    assert get_actual_value({field: True}, atom) is True
    with pytest.raises(ValueError, match='boolean equals'):
        validate_rule({**atom, 'verified': True, 'expected': 'yes'})


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires SWI-Prolog')
@pytest.mark.parametrize('input_field,expected', [(None,'satisfied')] + [(field,'violated') for field in EXCLUSIONS])
def test_real_prolog_not_composition(input_field,expected):
    scholarship, sources, review = fixture()
    rules = normalize_review(scholarship, review, sources)['proposed_eligibility_rules'][9:13]
    profile = {field:False for field in EXCLUSIONS}
    if input_field:
        profile[input_field] = True
    result = evaluate_verified_tree([{'operator':'all','rules':rules}], profile, get_actual_value,
                                    set(scholarship['source_ids']))
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires SWI-Prolog')
@pytest.mark.parametrize('scope,related,expected', [
    (False,None,'satisfied'),       # non STEM route: no course-match obligation
    (True,True,'satisfied'),
    (True,False,'violated'),
    (True,None,'unknown'),
    (None,True,'unknown'),        # cannot assume not-STEM from missing field
])
def test_real_prolog_conditional_stem(scope,related,expected):
    scholarship, sources, review = fixture()
    rule = normalize_review(scholarship, review, sources)['proposed_eligibility_rules'][13]
    profile = {'target_is_engineering_or_physical_sciences':scope,
               'undergraduate_field_related_to_proposed_master':related}
    result = evaluate_verified_tree([rule],profile,get_actual_value,set(scholarship['source_ids']))
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert result['conditions'][0]['operator'] == 'conditional'
