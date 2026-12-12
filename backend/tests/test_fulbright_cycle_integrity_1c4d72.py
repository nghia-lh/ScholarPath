"""Fulbright 2027–28 eligibility: policy scoping and actual Prolog integration.

This test intentionally does NOT authorize the complete-scholarship decision.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import ALLOWED_FIELDS, get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = 'fulbright_vietnamese_student_program'


def _records():
    scholarship = next(s for s in json.loads((ROOT / 'data/verified/scholarships.json').read_text())
                       if s['id'] == SID)
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    review = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())[SID]
    return scholarship, sources, review


def _applicant():
    return {
        'nationality': 'Vietnam', 'degree_level': 'master',
        'academic_history': [{'degree_level':'bachelor', 'status':'completed'}],
        'bachelor_completion_date': '2022-06-30',
        'professional_experiences': [{
            'start_date': '2022-07-01', 'end_date': '2026-04-15',
            'employment_type':'professional', 'relevant_to_target':False,
        }],
        'language_certificates': [{'certificate':'IELTS','score':7.0,'test_date':'2025-05-01'}],
        'has_dual_citizenship': False,
        'resided_in_vietnam_throughout_selection': True,
        'intended_field_is_medicine_dentistry_or_nursing': False,
        'intended_field_is_pharmacy': False,
        'previous_fulbright_award': False,
        'currently_living_or_studying_abroad': False,
        'us_bachelor_or_master_degree_within_three_years': False,
        'us_mission_employee_or_dependent_in_restricted_period': False,
        'fully_funded_overseas_postgraduate_scholarship_within_five_years': False,
        'target_is_engineering_or_physical_sciences': False,
        'has_us_permanent_residency': False,
    }


def test_us_permanent_resident_is_distinct_from_dual_citizenship():
    scholarship, sources, review = _records()
    node = review['requirements'][-1]
    assert node['operator'] == 'not'
    rule = node['rule']
    assert rule['field'] == 'has_us_permanent_residency'
    assert rule['expected'] is True
    assert 'has_us_permanent_residency' in ALLOWED_FIELDS
    assert 'Preliminary Questions' in rule['evidence_locator']
    assert rule['source_ids'][0] in scholarship['source_ids']
    assert len(normalize_review(scholarship, review, sources)['source_trace']) == 20
    assert get_actual_value({'has_dual_citizenship':False},rule) is None
    assert get_actual_value({'has_us_permanent_residency':'false'},rule) is None
    assert get_actual_value({'has_us_permanent_residency':False},rule) is False
    assert get_actual_value({'has_us_permanent_residency':True},rule) is True
    with pytest.raises(ValueError,match='boolean equals'):
        validate_rule({**rule,'verified':True,'expected':'false'})


def test_policy_review_stays_unreleased_and_has_explicit_open_items():
    scholarship,sources,review=_records()
    proposal=normalize_review(scholarship,review,sources)
    assert proposal['status']=='incomplete_review'
    assert proposal['eligibility_automation_activated'] is False
    assert proposal['evidence_gate_status']=='ready'
    assert review['mandatory_requirements_exhaustive'] is False
    assert review['automated_eligibility_allowed'] is False
    assert len(review['unresolved_mandatory_requirements']) >= 4
    assert scholarship['verification']['eligibility_automation_ready'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('us_resident,expected', [
    (False,'satisfied'), (True,'violated'), (None,'unknown'), ('false','unknown'),
])
def test_real_prolog_us_residency_negation(us_resident,expected):
    scholarship,sources,review=_records()
    proposal=normalize_review(scholarship,review,sources)
    last=proposal['proposed_eligibility_rules'][-1]
    result=evaluate_verified_tree([last],{'has_us_permanent_residency':us_resident},
                                  get_actual_value,set(scholarship['source_ids']))
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected
    assert result['conditions'][0]['operator']=='not'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('override,staged_status', [
    ({},'satisfied'),
    ({'has_us_permanent_residency':True},'violated'),
    ({'has_us_permanent_residency':None},'unknown'),
    ({'target_is_engineering_or_physical_sciences':True,
      'undergraduate_field_related_to_proposed_master':None},'unknown'),
    ({'target_is_engineering_or_physical_sciences':True,
      'undergraduate_field_related_to_proposed_master':False},'violated'),
    ({'target_is_engineering_or_physical_sciences':True,
      'undergraduate_field_related_to_proposed_master':True},'satisfied'),
])
def test_real_prolog_whole_staged_tree_never_grants_overall_eligibility(override, staged_status):
    scholarship,sources,review=_records()
    profile={**_applicant(), **override}
    response=preview_staged_requirements([scholarship],sources,{SID:review},SID,profile)
    assert response['status']=='partial_prolog_preview'
    assert response['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert response['staged_requirements_result']['status']==staged_status
    assert response['overall_scholarship_eligibility']=='unknown'
    assert response['eligibility_automation_activated'] is False
    assert response['catalog_mutated'] is False
