"""UNSW PUCA1025 T1 2027 initial eligibility — not an awarded scholarship."""
import json
from pathlib import Path
import shutil
import pytest
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_evaluation_service import evaluate_documented_target
from backend.app.profile_evaluator import get_actual_value

ROOT = Path(__file__).resolve().parents[2]
SID = 'unsw_international_scientia_coursework'
SRC = 'src_unsw_international_scientia_coursework'


def fixture():
    catalog=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return next(a for a in catalog if a['id']==SID),sources,reviews[SID]


def profile(**values):
    base={'degree_level':'bachelor','nationality':'Vietnam','is_full_time_study':True,
          'institutional_claims':{'unsw':{'is_unsw_international_student':True,
                                        'is_unsw_scientia_term1_2027_eligible_route':True,
                                        'has_unsw_scientia_offer_by_2026_10_30':True,
                                        'is_unsw_scientia_pending_year12_or_uac_applicant':False}}}
    return {**base,'institutional_claims':{'unsw':{**base['institutional_claims']['unsw'],**values}}}


def test_source_gate_cycle_and_historical_application_status_separate():
    award,sources,review=fixture()
    assert award['verification']['eligibility_automation_ready'] is True
    assert award['verification']['award_selection_guaranteed'] is False
    assert award['verification']['verified_official_cycle']=='UNSW Term 1 2027 PUCA1029'
    assert review['application_process_separate_from_eligibility']['requires_application'] is True
    assert review['application_process_separate_from_eligibility']['status_not_a_prolog_eligibility_condition'] is True
    assert award['application_process']['status_as_of_2026_12_10']=='closed'
    assert award['funding_details']['award_options'][0]['tuition']['percent']==100
    assert award['funding_details']['award_options'][1]['fixed_tuition_contribution']['amount']==20000
    assert not any('Asia' in str(g.get('expected')) for g in award['eligibility_rules'])
    report=normalize_review(award,review,sources)
    assert report['status']=='ready_for_human_release_review'
    assert report['evidence_gate_status']=='ready'
    assert report['eligibility_blocking_finding_count']==0
    assert len(report['proposed_eligibility_rules'])==len(award['eligibility_rules'])==5
    assert all(a==b for a,b in zip(report['proposed_eligibility_rules'],award['eligibility_rules']))
    assert {leaf['source_ids'][0] for node in award['eligibility_rules']
            for leaf in node.get('rules',[node])}=={SRC}


def test_no_invented_gpa_or_competitive_score_or_application_deadline_eligibility():
    award,sources,review=fixture()
    assert all(node.get('field') not in {'gpa','has_submitted_application_by_deadline'}
               for node in award['eligibility_rules'])
    assert review['competitive_selection_separate_from_eligibility']['no_invented_gpa_threshold']
    assert review['application_process_separate_from_eligibility']['application_deadline'].startswith('2026-10-30')
    assert award['verification']['individual_offer_verification_required']
    offer_group=next(node for node in award['eligibility_rules'] if node.get('operator')=='any')
    assert {'has_unsw_scientia_offer_by_2026_10_30','is_unsw_scientia_pending_year12_or_uac_applicant'}=={r['field'] for r in offer_group['rules']}
    for field in ('is_unsw_international_student','is_unsw_scientia_term1_2027_eligible_route'):
        leaf=next(node for node in award['eligibility_rules'] if node.get('field')==field)
        assert get_actual_value({'institutional_claims':{'unsw':{field:'yes'}}},leaf) is None


@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('inputs,expected',[
    ({},'satisfied'),
    ({'is_unsw_international_student':False},'violated'),
    ({'is_unsw_scientia_term1_2027_eligible_route':False},'violated'),
    ({'has_unsw_scientia_offer_by_2026_10_30':None,'is_unsw_scientia_pending_year12_or_uac_applicant':None},'unknown'),
    ({'has_unsw_scientia_offer_by_2026_10_30':False,'is_unsw_scientia_pending_year12_or_uac_applicant':True},'satisfied'),
    ({'has_unsw_scientia_offer_by_2026_10_30':False,'is_unsw_scientia_pending_year12_or_uac_applicant':False},'violated'),
])
def test_published_initial_eligibility_only_prolog(inputs,expected):
    award,sources,_=fixture()
    result=evaluate_documented_target(award,profile(**inputs),'scholarship',sources=sources)
    assert result['status']==expected
    assert result['reasoning_engine']=='swi_prolog'
    assert result['evaluation_performed'] is True
    assert result['evidence_audit']['evidence_status']=='ready'
    assert len(result['conditions'])==5
    assert result['availability_checked'] is False
    assert result['disclaimer']
