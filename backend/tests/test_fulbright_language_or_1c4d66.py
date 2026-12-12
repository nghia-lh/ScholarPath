from __future__ import annotations

import json
import shutil
from copy import deepcopy
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'fulbright_vietnamese_student_program'
SOURCE = 'src_fulbright_us_mission_2027_2028_announcement'


def artifacts():
    catalog = json.loads((ROOT/'data/verified/scholarships.json').read_text(encoding='utf-8'))
    sources = json.loads((ROOT/'data/verified/sources.json').read_text(encoding='utf-8'))
    reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text(encoding='utf-8'))
    return next(x for x in catalog if x['id'] == SID), sources, reviews[SID]


def applicant():
    return {
        'nationality': 'Vietnam', 'degree_level': 'master',
        'bachelor_completion_date': '2022-06-30',
        'academic_history': [{'degree_level': 'bachelor', 'status': 'completed'}],
        'professional_experiences': [{
            'start_date': '2023-01-01', 'end_date': '2025-12-31',
            'employment_type': 'professional', 'relevant_to_target': False,
        }],
        'language_certificates': [],
    }


def test_rule_is_exactly_four_way_or_with_source_and_date_bounds():
    scholarship, sources, review = artifacts()
    normalized = normalize_review(scholarship, review, sources)
    assert normalized['status'] == 'incomplete_review'
    assert normalized['evidence_gate_status'] == 'ready'
    assert normalized['eligibility_automation_activated'] is False
    assert len(normalized['source_trace']) == 20
    bachelor = review['requirements'][3]
    assert bachelor['field'] == 'has_completed_degree'
    assert bachelor['degree_level'] == 'bachelor'
    assert bachelor['expected'] is True
    group = review['requirements'][4]
    assert group['operator'] == 'any'
    assert [r['certificate'] for r in group['rules']] == [
        'TOEFL iBT', 'IELTS', 'Duolingo', 'TOEFL Essentials'
    ]
    assert [r['expected'] for r in group['rules']] == [80, 6.5, 110, 8.5]
    for branch in group['rules']:
        assert branch['source_ids'] == [SOURCE]
        assert branch['evidence_reviewed'] is True and branch['evidence_excerpt']
        assert branch['test_date_not_before'] == '2024-04-16'
        assert branch['test_date_not_after'] == '2026-04-15'
    assert scholarship['verification']['eligibility_automation_ready'] is False
    assert review['automated_eligibility_allowed'] is False


def test_degree_completion_is_not_assumed_from_target_degree():
    _, _, review = artifacts()
    rule = review['requirements'][3]
    profile = applicant()
    assert get_actual_value(profile, rule) is True
    profile['academic_history'] = [{'degree_level':'bachelor','status':'in_progress'}]
    assert get_actual_value(profile, rule) is None
    del profile['academic_history']
    assert get_actual_value(profile, rule) is None


@pytest.mark.parametrize('certificate,score', [
    ('TOEFL iBT', 80), ('IELTS', 6.5),
    ('Duolingo', 110), ('TOEFL Essentials', 8.5),
])
def test_alternative_scores_are_independent(certificate, score):
    _, _, review = artifacts()
    branches = review['requirements'][4]['rules']
    profile = applicant()
    profile['language_certificates'] = [
        {'certificate': certificate, 'score': score, 'test_date': '2025-05-01'}
    ]
    assert sum(get_actual_value(profile, r) is not None for r in branches) == 1
    assert next(get_actual_value(profile, r) for r in branches if r['certificate'] == certificate) == score


def test_out_of_cycle_or_undated_score_is_not_treated_as_comparable():
    _, _, review = artifacts()
    rule = next(r for r in review['requirements'][4]['rules'] if r['certificate']=='IELTS')
    profile=applicant()
    for date in ('2024-04-15', '2020-02-01', '2026-04-16', None, 'not-a-date'):
        profile['language_certificates']=[{'certificate':'IELTS','score':9,'test_date':date}]
        assert get_actual_value(profile, rule) is None
    profile['language_certificates']=[{'certificate':'IELTS','score':6.5,'test_date':'2024-04-16'}]
    assert get_actual_value(profile, rule) == 6.5


def test_incomplete_fulbright_remains_unknown_even_when_staged_passes(monkeypatch):
    from backend.app import verified_partial_preview as svc
    scholarship, sources, review = artifacts()
    def prolog_stub(rules, profile, resolver, trusted_sources):
        assert rules[4]['operator'] == 'any'
        assert resolver(profile,rules[3]) is True
        assert resolver(profile,rules[4]['rules'][1]) == 7.0
        return {'reasoning_engine':'swi_prolog','status':'satisfied','conditions':[]}
    monkeypatch.setattr(svc, 'evaluate_verified_tree', prolog_stub)
    profile=applicant()
    profile['language_certificates']=[{'certificate':'IELTS','score':7.0,'test_date':'2025-06-30'}]
    result=preview_staged_requirements([scholarship],sources,{SID:review},SID,profile)
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='requires actual SWI-Prolog')
@pytest.mark.parametrize('scores,expected', [
    ([('IELTS',7.0,'2025-04-20')], 'satisfied'),
    ([('IELTS',6.0,'2025-04-20'),('TOEFL iBT',79,'2025-04-20'),('Duolingo',109,'2025-04-20'),('TOEFL Essentials',8.0,'2025-04-20')], 'violated'),
    ([], 'unknown'),
    ([('IELTS',7.0,'2024-04-15')], 'unknown'),
])
def test_actual_swi_prolog_language_or(scores, expected):
    scholarship, sources, review = artifacts()
    profile=applicant()
    profile['language_certificates']=[{'certificate':a,'score':b,'test_date':c} for a,b,c in scores]
    result=preview_staged_requirements([scholarship],sources,{SID:review},SID,profile)
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    group=result['staged_requirements_result']['conditions'][4]
    assert group['operator']=='any'
    assert group['status']==expected
    assert len(group['children'])==4
    assert result['overall_scholarship_eligibility']=='unknown'
