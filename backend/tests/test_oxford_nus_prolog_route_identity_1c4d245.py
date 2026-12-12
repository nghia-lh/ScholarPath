"""2027/28 Oxford and 2026/27 NUS source-bound route identity in Prolog.

This test verifies rule operands and provenance. It never uses mock Prolog to
claim a scholarship applicant is eligible; genuine verdicts remain for Mac.
"""
from __future__ import annotations

from unittest.mock import patch
import pytest

from backend.app import verified_catalog
from backend.app import nus_bounded_initial_release as nus
from backend.app.oxford_clarendon_route_preview import (
    AUDIT_KEY, preview_oxford_verified_course_initial_scope,
)
from backend.app.requirement_normalizer import normalize_review
import json
from pathlib import Path

SID = 'oxford_clarendon_scholarship'
REVIEW_FILE = Path(__file__).resolve().parents[2] / 'reports/requirement_reviews.json'


def _oxford_review():
    return json.loads(REVIEW_FILE.read_text(encoding='utf-8'))[SID]


@pytest.mark.parametrize('route', _oxford_review()['policy_family_reviews'][AUDIT_KEY]['routes'],
                         ids=lambda r: r['course_code'])
def test_all_four_official_oxford_routes_require_identity_and_mode_in_prolog(route):
    scholarship = next(x for x in verified_catalog.get_verified_scholarships() if x['id'] == SID)
    sources = verified_catalog.get_verified_sources()
    review = _oxford_review()
    rules = normalize_review(scholarship, review, sources)['proposed_eligibility_rules']
    profile = {
        'preferred_course_code': route['course_code'], 'oxford_entry_cycle': '2027/28',
        'degree_level': route['degree_level'], 'is_full_time_study': True,
    }
    def prolog_input_check(tree, facts, resolver, permitted):
        if len(tree) == 1:  # Independent course-deadline Prolog call.
            return {'reasoning_engine': 'swi_prolog', 'status': 'unknown',
                    'conditions': [{'status': 'unknown'}]}
        assert len(tree) == 7
        assert [r['field'] for r in tree[-3:]] == [
            'degree_level', 'preferred_course_code', 'is_full_time_study']
        assert tree[-2]['expected'] == route['course_code']
        assert tree[-1]['expected'] is True
        assert all(r['source_ids'] == [route['source_id']] for r in tree[-3:])
        assert facts['is_full_time_study'] is True
        assert route['source_id'] in permitted
        return {'reasoning_engine': 'swi_prolog', 'status': 'unknown',
                'conditions': [{'status': 'unknown'} for _ in tree]}

    with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree',
               side_effect=prolog_input_check) as engine:
        outcome = preview_oxford_verified_course_initial_scope(
            scholarship, sources, review, profile, rules)
    assert engine.call_count == 2
    # Mock explanation is not valid human-facing evidence; must fail closed.
    assert outcome['status'] == 'unknown'
    assert outcome['overall_scholarship_eligibility'] == 'unknown'


@pytest.mark.parametrize('sid', list(nus.POLICIES))
@pytest.mark.parametrize('programme_id', list(nus.VERIFIED_NUS_PHD_PROGRAMMES))
def test_nus_course_identity_leaf_is_independent_and_source_traced(sid, programme_id):
    source = nus.VERIFIED_NUS_PHD_PROGRAMMES[programme_id][0]
    rule = nus._verified_programme_identity_rule(programme_id,
                                                verified_catalog.get_verified_sources())
    assert rule['field'] == 'selected_verified_programme_id'
    assert rule['expected'] == programme_id
    assert rule['source_ids'] == [source]
    assert rule['operator'] == 'equals'
    assert rule['family'] == 'verified_programme_route_identity'
    assert nus.bounded_nus_scope_info(sid)['catalog_wide_release'] is False
