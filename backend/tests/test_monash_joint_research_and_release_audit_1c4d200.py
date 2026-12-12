"""Batch 200 — official Monash joint research route; SWI-Prolog owns OR logic.

Never mark a scholarship release from a route-scoped staged policy.
"""
import json
from copy import deepcopy
from pathlib import Path
import shutil
import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements
from backend.app.verified_tree_bridge import evaluate_verified_tree
from scripts.audit_research_release_candidates_1c4d198 import audit

ROOT = Path(__file__).resolve().parents[2]
SID = 'monash_graduate_scholarship'
SOURCE = 'src_monash_graduate_scholarship'
JOINT = 'is_monash_mgs_joint_research_with_monash_home_institution'
CAMPUS = 'is_monash_mgs_research_at_australian_campus'
ENGLISH = 'meets_monash_mgs_english_proficiency'


def source_data():
    awards = json.loads((ROOT/'data/verified/scholarships.json').read_text())
    reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    sources = json.loads((ROOT/'data/verified/sources.json').read_text())
    return awards, reviews, sources


def test_monash_joint_route_source_and_no_false_release():
    awards, reviews, sources = source_data()
    award = next(a for a in awards if a['id'] == SID)
    review = reviews[SID]
    tree = review['requirements'][1]
    assert tree['operator'] == 'any'
    assert {r['field'] for r in tree['rules']} == {JOINT, CAMPUS}
    for child in tree['rules']:
        assert child['source_ids'] == [SOURCE]
        assert child['evidence_reviewed'] is True
        assert child['evidence_excerpt'].strip()
    norm = normalize_review(award, review, sources)
    assert len(norm['source_trace']) == 4
    assert norm['status'] == 'incomplete_review'
    assert norm['eligibility_blocking_finding_count'] == 0
    assert award['verification']['eligibility_automation_ready'] is False
    assert review['automated_eligibility_allowed'] is False
    assert norm['catalog_mutated'] is False


@pytest.mark.parametrize('input_value,normalized',[
    (True,True),(False,False),('true',None),('false',None),(1,None),(0,None),(None,None),
])
def test_joint_research_attestation_does_not_coerce(input_value, normalized):
    rule={'field':JOINT,'operator':'equals','expected':True,'source_ids':[SOURCE],'verified':True}
    validate_rule(rule)
    assert get_actual_value({JOINT:input_value},rule) is normalized


def test_joint_route_cannot_borrow_a_different_award_source():
    rule={'field':JOINT,'operator':'equals','expected':True,'source_ids':[SOURCE],'verified':True}
    for source_ids in (['src_nus_research'], ['src_melbourne_graduate_research_2026_review'],[SOURCE,SOURCE]):
        with pytest.raises(ValueError):
            validate_rule({**rule,'source_ids':source_ids})
    with pytest.raises(ValueError):
        validate_rule({**rule,'expected':False})


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires SWI-Prolog for three-valued OR truth-table')
@pytest.mark.parametrize('campus,joint,english,expected',[
    (True,None,True,'satisfied'),
    (False,True,True,'satisfied'),
    (None,True,True,'satisfied'),
    (False,False,True,'violated'),
    (False,None,True,'unknown'),
    (None,None,True,'unknown'),
    (True,False,False,'violated'),
    (False,True,None,'unknown'),
])
def test_prolog_joint_or_three_valued_semantics(campus,joint,english,expected):
    awards,reviews,sources=source_data()
    award=next(a for a in awards if a['id']==SID)
    rules=normalize_review(award,reviews[SID],sources)['proposed_eligibility_rules']
    facts={'degree_level':'phd'}
    if campus is not None: facts[CAMPUS]=campus
    if joint is not None: facts[JOINT]=joint
    if english is not None: facts[ENGLISH]=english
    result=evaluate_verified_tree(rules,facts,get_actual_value,set(award['source_ids']))
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected
    preview=preview_staged_requirements(awards,sources,reviews,SID,facts)
    assert preview['overall_scholarship_eligibility']=='unknown'
    assert preview['eligibility_automation_activated'] is False


def test_read_only_release_audit_exposes_actionable_blockers():
    before=(ROOT/'reports/requirement_reviews.json').read_bytes()
    a=audit()
    assert a['target_count']==4
    assert a['catalog_count']==54
    assert a['no_release_performed'] is True
    syd=a['external_sydney_candidate']
    assert syd['in_verified_catalog'] is False
    assert syd['eligibility_status']=='unknown'
    assert len(syd['official_page_variants_to_disambiguate'])==3
    assert syd['unresolved']
    assert a['blocker_summary']['initial_eligibility_releases_in_this_batch']==0
    assert a['blocker_summary']['source_content_rechecked_live'] is False
    assert a['targets'][SID]['reviewed_atomic_conditions']==4
    assert a['targets'][SID]['joint_research_route_reviewed'] is True
    assert a['targets'][SID]['joint_research_home_institution_must_be_confirmed'] is True
    for sid, row in a['targets'].items():
        assert len(row['pending_eligibility_findings']) == row['blocking_eligibility_findings']
        assert len(row['remaining_review_notes']) == row['unresolved_review_notes']
        assert not row['catalog_automation_enabled'],sid
        assert 'automated_eligibility_allowed' in row['missing_review_signoffs']
    assert before==(ROOT/'reports/requirement_reviews.json').read_bytes()
