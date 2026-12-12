"""2026/27 UNSW ISA published-degree scope is Prolog-only and fail-closed.

Official landing page admits Diploma; April 2026 terms describe coursework
DEGREES. A diploma input must not be falsely declared ineligible.
"""
import copy
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_partial_preview import preview_staged_requirements
from backend.app.requirement_normalizer import normalize_review

ROOT=Path(__file__).resolve().parents[2]
SID='unsw_international_student_award'

def fixture():
    catalog=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return catalog,sources,reviews


def test_diploma_does_not_become_false_negative():
    _,_,reviews=fixture()
    degree_rule=next(c for c in reviews[SID]['requirements'] if c.get('field')=='degree_level')
    for label in ('diploma','UNSW Diploma','unsw_diploma'):
        assert get_actual_value({'degree_level':label},degree_rule) is None
    assert get_actual_value({'degree_level':'bachelor'},degree_rule)=='bachelor'
    assert get_actual_value({'degree_level':'master_coursework'},degree_rule)=='master_coursework'
    assert get_actual_value({'degree_level':'diploma'}, {**degree_rule,'source_ids':['other_scholarship']})=='diploma'


def test_exact_evidence_leaf_mapping_but_no_overall_release():
    catalog,sources,reviews=fixture()
    award=next(a for a in catalog if a['id']==SID)
    normalized=normalize_review(award,reviews[SID],sources)
    audit=reviews[SID]['policy_family_reviews']['initial_public_eligibility_completeness']
    assert normalized['status']=='ready_for_human_release_review'
    assert len(normalized['source_trace'])==len(audit['mapped_requirement_ids'])==11
    assert set(c['id'] for c in normalized['source_trace'])==set(audit['mapped_requirement_ids'])
    assert audit['applicability_degree_levels']==['bachelor','master_coursework']
    assert audit['automated_eligibility_release_attested'] is True
    assert reviews[SID]['automated_eligibility_allowed'] is True


def test_released_preview_directs_to_verified_api_without_second_engine():
    catalog,sources,reviews=fixture()
    with patch('backend.app.verified_partial_preview.evaluate_verified_tree',side_effect=AssertionError('No staged Prolog for released scholarship')):
        result=preview_staged_requirements(catalog,sources,reviews,SID,{'degree_level':'bachelor'})
    assert result['status']=='released_use_verified_eligibility_api'
    assert result['published_initial_policy_assessment'] is None


@pytest.mark.parametrize('degree',['diploma','UNSW Diploma','unsw_diploma'])
def test_diploma_scope_gate_prevents_false_eligibility_even_if_other_facts_violated(degree):
    from backend.app.verified_evaluation_service import evaluate_documented_target
    catalog,sources,_=fixture()
    award=next(a for a in catalog if a['id']==SID)
    with patch('backend.app.profile_evaluator.evaluate_target',side_effect=AssertionError('Out-of-scope Diploma must not reach Prolog')):
        result=evaluate_documented_target(award,{'degree_level':degree,'nationality':'Australia'},'scholarship',sources=sources)
    assert result['status']=='unknown'
    assert result['evaluation_performed'] is False
    assert result['evidence_audit']['evidence_status']=='out_of_reviewed_degree_route_scope'


@pytest.mark.parametrize('commencement',['2025','2028','2029',2028])
def test_unreviewed_unsw_commencement_round_returns_unknown_before_prolog(commencement):
    from backend.app.verified_evaluation_service import evaluate_documented_target
    catalog,sources,_=fixture()
    award=next(a for a in catalog if a['id']==SID)
    with patch('backend.app.profile_evaluator.evaluate_target',side_effect=AssertionError('Unreviewed intake may not reach Prolog')):
        result=evaluate_documented_target(award,{'degree_level':'bachelor','unsw_isa_commencement_year':commencement},'scholarship',sources=sources)
    assert result['status']=='unknown' and not result['evaluation_performed']
    assert result['evidence_audit']['evidence_status']=='out_of_reviewed_application_cycle_scope'


def test_missing_evidence_fails_closed_before_prolog():
    from copy import deepcopy
    from backend.app.verified_evaluation_service import evaluate_documented_target
    catalog,sources,_=fixture()
    award=deepcopy(next(a for a in catalog if a['id']==SID))
    award['eligibility_rules'][0]['evidence_excerpt']=''
    with patch('backend.app.profile_evaluator.evaluate_target',side_effect=AssertionError('No Prolog with missing evidence')):
        result=evaluate_documented_target(award,{'degree_level':'bachelor'},'scholarship',sources=sources)
    assert result['status']=='unknown' and not result['evaluation_performed']


@pytest.mark.skipif(__import__('shutil').which('swipl') is None, reason='SWI-Prolog required on Mac')
def test_released_2026_27_coursework_uses_real_prolog():
    from backend.app.verified_evaluation_service import evaluate_documented_target
    catalog,sources,_=fixture()
    award=next(a for a in catalog if a['id']==SID)
    # Missing applicant attestations must never be fabricated.
    result=evaluate_documented_target(award,{'degree_level':'bachelor','nationality':'Vietnam'},'scholarship',sources=sources)
    assert result['status']=='unknown'
    assert result['reasoning_engine']=='swi_prolog'
    assert result['evaluation_performed'] is True
    assert len(result['conditions'])==10


def test_swi_prolog_respects_degree_scope_without_inventing_diploma_exclusion():
    import shutil
    if shutil.which('swipl') is None:
        pytest.skip('SWI-Prolog is required for this integration test')
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    catalog,sources,reviews=fixture()
    award=next(a for a in catalog if a['id']==SID)
    normalized=normalize_review(award,reviews[SID],sources)
    degree_rule=next(r for r in normalized['proposed_eligibility_rules'] if r.get('field')=='degree_level')
    for degree, expected in [('bachelor','satisfied'),('master_coursework','satisfied'),('diploma','unknown')]:
        result=evaluate_verified_tree([degree_rule],{'degree_level':degree},get_actual_value,set(award['source_ids']))
        assert result['reasoning_engine']=='swi_prolog'
        assert result['status']==expected
