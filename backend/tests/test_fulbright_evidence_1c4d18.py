import copy
import json
from pathlib import Path
from unittest.mock import patch
import pytest

from backend.app.fulbright_evidence_preview_1c4d18 import (
    DEADLINE, derive_fulbright_post_bachelor_years,
    preview_fulbright_evidence, FulbrightPreviewError
)
from backend.app.fulbright_partial_tree_1c4d17 import SID, KEY

ROOT = Path(__file__).resolve().parents[2]
DETAIL_PATH = ROOT/'data/review/fulbright_cycle_detail_1c4d16_corrected.json'


def fixture():
    detail=json.loads(DETAIL_PATH.read_text(encoding='utf-8'))
    return ([{'id':SID,'source_ids':['src_fulbright']}],
            {SID:{'mandatory_requirements_exhaustive':False,
                  'automated_eligibility_allowed':False,KEY:detail}})


def sample_history():
    return {'bachelor_completion_date':'2022-06-01',
            'professional_experiences':[
              {'start_date':'2022-07-01','end_date':'2024-07-01','employment_type':'professional',
               'relevant_to_target':False},
              {'start_date':'2024-06-01','end_date':'2028-07-01','employment_type':'professional',
               'relevant_to_target':False}]}


def test_derive_work_ignores_target_relevance_and_caps_at_historical_deadline():
    years=derive_fulbright_post_bachelor_years(sample_history())
    assert years is not None and 3.7 < years < 3.9


def test_work_overlapping_dates_not_double_counted():
    history=sample_history()
    history['professional_experiences'].append({'start_date':'2023-01-01','end_date':'2023-12-31','employment_type':'professional'})
    assert derive_fulbright_post_bachelor_years(history) == pytest.approx(
        derive_fulbright_post_bachelor_years(sample_history()))


def test_work_before_bachelor_not_counted():
    p={'bachelor_completion_date':'2025-06-01','professional_experiences':[
        {'start_date':'2021-01-01','end_date':'2025-07-01','employment_type':'professional'}]}
    assert derive_fulbright_post_bachelor_years(p) < 0.1


def test_missing_history_unknown_empty_history_zero():
    p={'bachelor_completion_date':'2022-01-01'}
    assert derive_fulbright_post_bachelor_years(p) is None
    p['professional_experiences']=[]
    assert derive_fulbright_post_bachelor_years(p)==0


def test_invalid_history_no_fake_years():
    p=sample_history()
    p['professional_experiences'][0]['start_date']='2022-02-30'
    assert derive_fulbright_post_bachelor_years(p) is None


def test_previewer_drops_unverified_year_summary():
    catalog,reviews=fixture()
    p={'fulbright_2027_2028_facts':{'fb_post_bachelor_work_years':38}}
    with patch('backend.app.fulbright_evidence_preview_1c4d18.preview_fulbright',return_value={
        'partial_tree_result':{'reasoning_engine':'swi_prolog'},
        'unresolved_mandatory_requirements':['host']}) as core, patch(
        'backend.app.fulbright_evidence_preview_1c4d18.evaluate_verified_tree',return_value={
        'reasoning_engine':'swi_prolog'}) as docs:
        result=preview_fulbright_evidence(catalog,reviews,p)
    assert core.call_args.args[2]['fulbright_2027_2028_facts'].get('fb_post_bachelor_work_years') is None
    assert result['work_history_derived_years'] is None
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False
    assert docs.call_count==1


def test_previewer_passes_derived_work_not_claimed_years():
    catalog,reviews=fixture()
    p={**sample_history(),'fulbright_2027_2028_facts':{'fb_post_bachelor_work_years':48}}
    with patch('backend.app.fulbright_evidence_preview_1c4d18.preview_fulbright',return_value={
        'partial_tree_result':{'reasoning_engine':'swi_prolog'},
        'unresolved_mandatory_requirements':[]}) as core, patch(
        'backend.app.fulbright_evidence_preview_1c4d18.evaluate_verified_tree',return_value={
        'reasoning_engine':'swi_prolog'}):
        result=preview_fulbright_evidence(catalog,reviews,p)
    assert core.call_args.args[2]['fulbright_2027_2028_facts']['fb_post_bachelor_work_years'] == pytest.approx(result['work_history_derived_years'])
    assert result['work_history_derived_years'] < 4


def test_document_tree_exposes_conditional_j_visa_and_translations():
    catalog,reviews=fixture()
    p={'fulbright_document_facts':{'fb_prior_j_visa':True,'fb_ds2019_uploaded':False,
         'fb_academic_records_in_vietnamese':True,'fb_notarized_translations_present':False}}
    with patch('backend.app.fulbright_evidence_preview_1c4d18.preview_fulbright',return_value={
        'partial_tree_result':{},'unresolved_mandatory_requirements':[]}),patch(
        'backend.app.fulbright_evidence_preview_1c4d18.evaluate_verified_tree',return_value={
        'reasoning_engine':'swi_prolog'}) as evaluator:
        preview_fulbright_evidence(catalog,reviews,p)
    tree,prof,resolver,sources=evaluator.call_args.args
    assert tree[0]['operator']=='all'
    assert sum(x['operator']=='any' for x in tree[0]['rules'])==2
    assert resolver(prof,{'field':'fb_ds2019_uploaded'}) is False
    assert resolver(prof,{'field':'fb_notarized_translations_present'}) is False
    assert resolver(prof,{'field':'fb_cv_pages'}) is None


def test_source_tamper_fails_closed():
    catalog,reviews=fixture()
    reviews[SID][KEY]['rule_scopes']['application_documents'][0]['source_ids']=['forged']
    with pytest.raises(FulbrightPreviewError):preview_fulbright_evidence(catalog,reviews,{})


def test_wrong_cycle_fails_closed():
    c,r=fixture()
    with pytest.raises(FulbrightPreviewError):preview_fulbright_evidence(c,r,{},'2028-2029')


def test_real_swi_prolog_documents_if_installed():
    import shutil
    if not shutil.which('swipl'):
        pytest.skip('SWI-Prolog absent from local test environment')
    c,r=fixture()
    profile={'nationality':'Vietnam','field':'computer_science',
             'bachelor_completion_date':'2022-01-01',
             'professional_experiences':[{'start_date':'2022-02-01','end_date':'2025-02-01',
                                           'employment_type':'professional'}],
             'fulbright_document_facts':{'fb_prior_j_visa':True,'fb_ds2019_uploaded':False}}
    result=preview_fulbright_evidence(c,r,profile)
    assert result['document_readiness_tree']['reasoning_engine']=='swi_prolog'
    assert result['core_partial_tree']['reasoning_engine']=='swi_prolog'
    assert result['overall_scholarship_eligibility']=='unknown'
