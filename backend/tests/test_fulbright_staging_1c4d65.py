"""Batch 65: cycle-scoped Fulbright partial rule staging; Prolog alone reasons.

Tests never make a full-scholarship eligibility assertion.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.professional_experience import resolve_post_bachelor_professional_years
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'fulbright_vietnamese_student_program'
SOURCE = 'src_fulbright_us_mission_2027_2028_announcement'


def fixture():
    cat = json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return next(x for x in cat if x['id']==SID), sources, reviews[SID]


def applicant():
    return {'nationality':'Vietnam', 'degree_level':'master',
            'bachelor_completion_date':'2022-06-30',
            'application_reference_date':'2026-04-15',
            'professional_experiences':[{'start_date':'2023-01-01','end_date':'2025-12-31',
                'employment_type':'professional','relevant_to_target':False}]}


def test_staged_fulbright_rules_trace_to_distinct_cycle_source():
    scholarship, sources, review = fixture()
    assert SOURCE in scholarship['source_ids']
    assert review['application_cycle'].startswith('Fulbright Vietnamese Student Program 2027')
    assert len(review['requirements']) == 16
    assert all(x['source_ids'] == [SOURCE] and x['evidence_excerpt']
               and x['evidence_reviewed'] is True for x in review['requirements'][:4])
    assert review['requirements'][1]['experience_relevance_required'] is False
    assert review['requirements'][1]['experience_as_of_date'] == '2026-04-15'
    normalized = normalize_review(scholarship, review, sources)
    assert len(normalized['source_trace']) == 20
    assert normalized['evidence_gate_status'] == 'ready'
    assert normalized['status'] == 'incomplete_review'
    assert normalized['eligibility_automation_activated'] is False
    assert review['automated_eligibility_allowed'] is False
    assert scholarship['verification']['eligibility_automation_ready'] is False


def test_fulbright_non_related_work_counts_when_source_does_not_require_relevance():
    p = applicant()
    assert resolve_post_bachelor_professional_years(p) == 0.0  # old strict default
    assert resolve_post_bachelor_professional_years(p, require_field_relevance=False) > 2
    _, _, review = fixture()
    assert get_actual_value(p, review['requirements'][1]) > 2


def test_historical_work_cutoff_cannot_be_shifted_by_profile():
    p = applicant()
    _, _, review = fixture()
    rule = review['requirements'][1]
    before = get_actual_value(p, rule)
    p['application_reference_date'] = '2032-01-01'
    assert get_actual_value(p, rule) == before
    assert p['application_reference_date'] == '2032-01-01'  # not mutated


def test_daad_default_relevance_is_not_weakened():
    p = applicant()
    rule = {'field':'professional_experience_years'}
    assert get_actual_value(p, rule) == 0.0


def test_missing_relevance_is_allowed_only_for_explicit_source_scoped_rule():
    p = applicant()
    del p['professional_experiences'][0]['relevant_to_target']
    _, _, review = fixture()
    assert get_actual_value(p, review['requirements'][1]) > 2
    assert resolve_post_bachelor_professional_years(p) is None


def test_bad_selector_is_not_accepted_as_rule():
    _, _, review = fixture()
    rule = dict(review['requirements'][1], verified=True)
    rule['experience_relevance_required'] = 'no'
    with pytest.raises(ValueError, match='experience_relevance_required'):
        validate_rule(rule)
    rule = dict(review['requirements'][0], verified=True)
    rule['experience_relevance_required'] = False
    with pytest.raises(ValueError, match='experience_relevance_required'):
        validate_rule(rule)


def test_bad_cutoff_is_not_accepted_as_rule():
    _, _, review = fixture()
    rule = dict(review['requirements'][1], verified=True)
    rule['experience_as_of_date'] = '2026-02-30'
    with pytest.raises(ValueError, match='experience_as_of_date'):
        validate_rule(rule)


def test_preview_never_converts_partial_claims_to_eligible(monkeypatch):
    scholarship, sources, review = fixture()
    calls = []
    def prolog_response(rules, profile, resolver, trusted_sources):
        calls.append((rules, resolver(profile, rules[1]), trusted_sources))
        return {'reasoning_engine':'swi_prolog','status':'satisfied','conditions':[]}
    from backend.app import verified_partial_preview as service
    monkeypatch.setattr(service, 'evaluate_verified_tree', prolog_response)
    result = preview_staged_requirements([scholarship],sources,{SID:review},SID,applicant())
    assert len(calls)==1 and calls[0][1] > 2
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False
    assert result['status']=='partial_prolog_preview'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required for integration')
def test_genuine_prolog_fulbright_partial_preview():
    scholarship,sources,review=fixture()
    result=preview_staged_requirements([scholarship],sources,{SID:review},SID,applicant())
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False
