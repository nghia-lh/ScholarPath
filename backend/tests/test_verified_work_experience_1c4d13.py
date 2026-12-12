"""1C.4d.13: source-audited experience, reusable Prolog atomic preview."""
import importlib.util
import json
from pathlib import Path
import pytest
import shutil

ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location('workexp13',ROOT/'scripts/verified_work_experience_1c4d13.py')
MOD=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

@pytest.fixture
def data():
    return [MOD.load(p) for p in (MOD.CATALOG,MOD.SOURCES,MOD.REVIEWS,MOD.OLD_FINDINGS,MOD.NEW_FINDINGS)]

def test_all_catalog_ids_and_no_activation(data):
    catalog,_,reviews,old,new=data
    report=MOD.build_coverage(catalog,reviews,old,new)
    assert report['catalog_count']==len(catalog)==54
    assert len({r['scholarship_id'] for r in report['items']})==54
    assert report['eligibility_automation_activated'] is False
    assert all(r['overall_eligibility']=='unknown' and not r['eligibility_automation_activated'] for r in report['items'])

def test_previously_audited_findings_retained(data):
    catalog,_,reviews,old,new=data
    report=MOD.build_coverage(catalog,reviews,old,new)
    byid={x['scholarship_id']:x for x in report['items']}
    assert byid['daad_epos']['classification']=='verified_mandatory'
    assert 'daad_epos_post_bachelor_relevant_work_2y' in byid['daad_epos']['atomic_experience_rule_ids']
    assert byid['fulbright_vietnamese_student_program']['classification']=='historic_mandatory_needs_cycle_check'
    assert len(new)==9
    assert report['sourced_findings']==len(old)+len(new)
    assert report['counts']['not_yet_source_audited_for_experience']==54-len(old)-len(new)

def test_no_fake_mandatory_from_competitive_or_route(data):
    catalog,_,reviews,old,new=data
    report=MOD.build_coverage(catalog,reviews,old,new)
    byid={x['scholarship_id']:x for x in report['items']}
    for sid in ('monash_graduate_scholarship','nus_research_scholarship','daad_stem','erasmus_mundus_joint_masters'):
        assert byid[sid]['classification']!='verified_mandatory'
        assert not byid[sid]['atomic_experience_rule_ids']

def test_overlapping_evidence_rejected(data):
    catalog,_,reviews,old,new=data
    with pytest.raises(ValueError, match='overlapping'):
        MOD.build_coverage(catalog,reviews,old,new+[dict(new[0])])

def test_broken_evidence_rejected(data):
    catalog,_,reviews,old,new=data
    bad=[dict(f) for f in new]
    bad[0]['official_url']='http://not-official'
    with pytest.raises(ValueError,match='HTTPS'):
        MOD.build_coverage(catalog,reviews,old,bad)

def test_unreviewed_scholarship_never_assumed_no_work_requirement(data):
    catalog,_,reviews,old,new=data
    report=MOD.build_coverage(catalog,reviews,old,new)
    unaudited=[x for x in report['items'] if x['classification']=='not_yet_source_audited_for_experience']
    assert unaudited
    assert all(not x['source_reviewed_for_experience'] and x['remaining_uncertainty'] for x in unaudited)

@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog is required for inference")
def test_profile_unknown_is_not_satisfied(data):
    catalog,sources,reviews,*_=data
    res=MOD.preview_atomic_experience(catalog,sources,reviews,'daad_epos',{})
    assert res['overall_scholarship_eligibility']=='unknown'
    assert res['atomic_results'][0]['atomic_result']['status'] in ('unknown','conditional')

@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog is required for inference")
def test_profile_verified_atomic_prolog(data):
    catalog,sources,reviews,*_=data
    p={'bachelor_completion_date':'2022-06-01','application_reference_date':'2026-10-15',
       'professional_experiences':[{'start_date':'2022-07-01','end_date':'2025-07-01',
       'employment_type':'professional','relevant_to_target':True}]}
    res=MOD.preview_atomic_experience(catalog,sources,reviews,'daad_epos',p)
    assert res['atomic_results'][0]['atomic_result']['status']=='satisfied'
    assert res['atomic_results'][0]['atomic_result']['reasoning_engine']=='swi_prolog'
    assert res['overall_scholarship_eligibility']=='unknown'

def test_no_claim_is_not_silent_pass(data):
    catalog,sources,reviews,*_=data
    res=MOD.preview_atomic_experience(catalog,sources,reviews,'daad_stem',{})
    assert res['status']=='no_staged_verified_experience_rule'
    assert res['overall_scholarship_eligibility']=='unknown'

def test_bad_scholarship_rejected(data):
    catalog,sources,reviews,*_=data
    with pytest.raises(ValueError,match='Unknown'):
        MOD.preview_atomic_experience(catalog,sources,reviews,'fake_scholarship',{})
