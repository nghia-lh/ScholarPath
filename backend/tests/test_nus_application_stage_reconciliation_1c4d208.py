"""Batch 208: source-bound NUS initial screening vs compulsory application data.

Only SWI-Prolog handles scholarship screening; this test audits policy metadata,
not applicant eligibility or the contents of documents.
"""
import copy
import json
from pathlib import Path
import pytest
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_research_release_candidates_1c4d198 import audit

ROOT=Path(__file__).resolve().parents[2]
SID='nus_research_scholarship'

def inputs():
    read=lambda p:json.loads((ROOT/p).read_text(encoding='utf-8'))
    award=next(a for a in read('data/verified/scholarships.json') if a['id']==SID)
    return award,read('reports/requirement_reviews.json')[SID],read('data/verified/sources.json')

def test_three_source_observations_are_preserved_in_correct_stages():
    award,review,sources=inputs()
    norm=normalize_review(award,review,sources)
    assert len(norm['source_trace'])==3
    assert norm['eligibility_blocking_finding_count']==0
    for index,kind,stage,required in [
        (1,'informational','applicant_population',False),
        (3,'application_route','programme_admission',True),
        (5,'evidence','application_readiness',True),
    ]:
        finding=review['research_findings'][index]
        assert finding['kind']==kind
        assert finding['policy_stage']==stage
        assert finding['mandatory_at_own_stage'] is required
        assert finding['source_ids']==['src_nus_research']
        assert finding['evidence_reviewed'] is True
    assert review['automated_eligibility_allowed'] is False
    assert award['verification']['eligibility_automation_ready'] is False
    assert not award.get('eligibility_rules')

def test_compulsory_application_materials_are_not_erased():
    _,review,_=inputs()
    contract=review['policy_family_reviews']['nus_policy_stage_reconciliation_1c4d208']
    assert contract['compulsory_application_items']==[
        'relevant_degree_GPA','statement_of_purpose','recommendation_letters','curriculum_vitae']
    assert contract['finding_stage_contract'][2]['require_documents_uploaded_to_DSS'] is False
    assert contract['admission_not_inferred'] is True
    assert contract['full_initial_eligibility_policy_verified'] is False

@pytest.mark.parametrize('index,bad_kind',[(1,'mandatory'),(3,'mandatory'),(5,'mandatory'),(5,'optional_competitive')])
def test_reclassifying_stages_to_eligibility_fails_closed(index,bad_kind):
    award,review,sources=inputs()
    modified=copy.deepcopy(review)
    modified['research_findings'][index]['kind']=bad_kind
    normalized=normalize_review(award,modified,sources)
    if bad_kind=='mandatory':
        assert normalized['eligibility_blocking_finding_count']==1
    assert audit()['targets'][SID]['policy_stage_reconciliation']['source_and_stage_verified'] is True

def test_review_audit_exposes_remaining_gates_and_no_release():
    report=audit()
    row=report['targets'][SID]
    assert row['policy_stage_reconciliation']['source_and_stage_verified'] is True
    assert row['policy_stage_reconciliation']['compulsory_application_items_retained']==4
    assert row['blocking_eligibility_findings']==0
    assert row['missing_review_signoffs']==[
        'mandatory_requirements_exhaustive','exceptions_reviewed',
        'programme_routes_reviewed','cycle_evidence_reviewed',
        'automated_eligibility_allowed']
    assert report['blocker_summary']['blocking_eligibility_findings']==0
    assert report['no_release_performed'] is True
