from copy import deepcopy
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.verified_catalog import get_verified_sources, final_submission_ids
from backend.app.financial_feasibility import evaluate_financial_plan, FinancialPlanError


def test_fee_reference_scoped_and_source_gated():
    sources=get_verified_sources()
    expected={'5612':(45500,'AUD'),'unsw_cs':(61000,'AUD'),'unsw_mit':(63000,'AUD'),'monash_c2001':(58940,'AUD'),'bristol_cs_conversion':(37300,'GBP'),'deakin_cs':(43800,'AUD'),'deakin_mit':(45800,'AUD'),'maastricht_hdt':(25500,'EUR')}
    routes=s.released_programme_routes(sources)
    assert set().union(*(set(r['scholarship_ids']) for r in routes))==set(final_submission_ids())
    assert {r['code']:(r['tuition_reference']['amount'],r['tuition_reference']['currency']) for r in routes if r['tuition_reference']}==expected
    for r in routes:
        ref=r['tuition_reference']
        if ref:
            assert ref['cycle'] and ref['period'] and ref['fee_category'] and ref['source_url'].startswith('https://')
            assert s.programme_tuition_reference(r['code'],[x for x in sources if x['id']!=ref['source_id']]) is None
    assert s.programme_tuition_reference('other',sources) is None

@pytest.mark.parametrize('sid',['deakin_international_excellence','unsw_international_student_award','unsw_international_scientia_coursework'])
def test_tuition_only_not_unrestricted(sid):
    p={'currency':'AUD','costs':{'tuition':'10000','living':'10000'},'personal_budget':'0','funding':[{'id':sid,'amount':'5000','component':'living','status':'prospective'}]}
    with pytest.raises(FinancialPlanError,match='tuition-only'):evaluate_financial_plan(p)
    p['funding'][0]['component']='tuition'
    out=evaluate_financial_plan(p)
    assert out['hypothetical_including_prospective_awards']['remaining_gap']=='15000.00'
    assert out['current_awards_user_reported']['remaining_gap']=='20000.00'


def test_self_reported_metadata_is_not_document_gate():
    out=s.evaluate_academic_readiness(s.MONASH,{'degree_level':'bachelor'})
    assert out['assessment_basis']=='student_declared_facts'
    assert out['applicant_document_verification_required'] is False
    assert out['application_documents_scope']=='external_application_guidance_only'
    assert out['overall_admission_eligibility']=='unknown'


def test_planning_preserves_alternative_branch_and_no_duplicate_score_steps():
    c={'reasoning_engine':'swi_prolog','status':'unknown','conditions':[{'field':'any','operator':'any','status':'unknown'}]}
    data={'reviewed_english_pathways':c,'language_score_component':{**c,'status':'violated'},'standard_dated_score_component':{**c,'status':'violated'}}
    old=deepcopy(data); steps=s.readiness_steps(data)
    assert [r['component'] for r in steps]==['reviewed_english_pathways','full_admission']
    assert steps[0]['conditions']==c['conditions'] and data==old
    data['reviewed_english_pathways']={**c,'status':'satisfied'}
    assert [r['component'] for r in s.readiness_steps(data)]==['full_admission']
