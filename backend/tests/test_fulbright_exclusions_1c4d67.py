"""Cycle-specific Fulbright exclusions: only Prolog makes truth decisions."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = "fulbright_vietnamese_student_program"


def _fixture():
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text(encoding='utf-8'))
    scholarships = json.loads((ROOT / 'data/verified/scholarships.json').read_text(encoding='utf-8'))
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text(encoding='utf-8'))
    scholarship = next(s for s in scholarships if s['id'] == SID)
    return scholarship, sources, reviews[SID]


def test_four_source_scoped_exclusions_stay_partial():
    scholarship, sources, review = _fixture()
    proposal = normalize_review(scholarship, review, sources)
    assert proposal['status'] == 'incomplete_review'
    assert proposal['evidence_gate_status'] == 'ready'
    assert len(proposal['source_trace']) == 20
    assert proposal['eligibility_automation_activated'] is False
    assert scholarship['verification']['eligibility_automation_ready'] is False
    rules = review['requirements'][5:9]
    assert [r['operator'] for r in rules] == ['not', 'equals', 'not', 'not']
    assert [r['rule']['field'] if r['operator'] == 'not' else r['field'] for r in rules] == [
        'has_dual_citizenship', 'resided_in_vietnam_throughout_selection',
        'intended_field_is_medicine_dentistry_or_nursing', 'previous_fulbright_award']
    assert all(source['source_ids'] and source['evidence_excerpt']
               for source in (r.get('rule', r) for r in rules))
    assert len(review['unresolved_mandatory_requirements']) > 0


@pytest.mark.parametrize('field', [
    'has_dual_citizenship', 'resided_in_vietnam_throughout_selection',
    'previous_fulbright_award',
])
def test_missing_and_text_boolean_are_not_silently_false(field):
    _, _, review = _fixture()
    rule = next((r.get('rule', r) for r in review['requirements'][5:9]
                 if r.get('rule', r)['field'] == field))
    assert get_actual_value({}, rule) is None
    assert get_actual_value({field: 'false'}, rule) is None
    assert get_actual_value({field: False}, rule) is False
    with pytest.raises(ValueError, match='boolean equals'):
        validate_rule({**rule, 'verified': True, 'expected': 'false'})


def test_ambiguous_field_names_are_not_guessed():
    _, _, review = _fixture()
    rule = review['requirements'][7]['rule']
    assert get_actual_value({'field': 'Computer Science'}, rule) is False
    assert get_actual_value({'field': 'Clinical AI'}, rule) is None
    assert get_actual_value({'intended_field_is_medicine_dentistry_or_nursing':'false'}, rule) is None
    assert get_actual_value({'intended_field_is_medicine_dentistry_or_nursing':True}, rule) is True
    assert get_actual_value({'intended_field_is_medicine_dentistry_or_nursing':False}, rule) is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='needs SWI-Prolog')
@pytest.mark.parametrize('profile,expected', [
    ({'has_dual_citizenship':False,'resided_in_vietnam_throughout_selection':True,
      'intended_field_is_medicine_dentistry_or_nursing':False,'previous_fulbright_award':False},'satisfied'),
    ({'has_dual_citizenship':True,'resided_in_vietnam_throughout_selection':True,
      'intended_field_is_medicine_dentistry_or_nursing':False,'previous_fulbright_award':False},'violated'),
    ({'has_dual_citizenship':False,'resided_in_vietnam_throughout_selection':True,
      'intended_field_is_medicine_dentistry_or_nursing':True,'previous_fulbright_award':False},'violated'),
    ({'has_dual_citizenship':False,'resided_in_vietnam_throughout_selection':True,
      'intended_field_is_medicine_dentistry_or_nursing':False,'previous_fulbright_award':True},'violated'),
    ({'has_dual_citizenship':False,'resided_in_vietnam_throughout_selection':True,
      'intended_field_is_medicine_dentistry_or_nursing':False},'unknown'),
    ({'has_dual_citizenship':False,'resided_in_vietnam_throughout_selection':True,
      'intended_field_is_medicine_dentistry_or_nursing':False,'previous_fulbright_award':'false'},'unknown'),
])
def test_actual_swi_prolog_exclusion_composition(profile, expected):
    scholarship,sources,review=_fixture()
    proposal=normalize_review(scholarship,review,sources)
    rules=proposal['proposed_eligibility_rules'][5:9]
    result=evaluate_verified_tree([{'operator':'all','rules':rules}], profile,
                                   get_actual_value, set(scholarship['source_ids']))
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected
    assert len(result['conditions'])==1
    assert result['conditions'][0]['operator']=='all'
    assert len(result['conditions'][0]['children'])==4
