"""Batch 199: 2 existing research scholarships, reviewed official facts, SWI-Prolog only.
No applicant uploads, no fabricated GPA conversion or IELTS thresholds, no releases.
"""
from copy import deepcopy
from pathlib import Path
import json
import shutil
import pytest

from backend.app.profile_evaluator import validate_rule, get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_research_release_candidates_1c4d198 import audit

ROOT=Path(__file__).resolve().parents[2]
NUS='nus_research_scholarship'
MONASH='monash_graduate_scholarship'
FIELDS={
    'has_nus_research_upper_honours_or_equivalent':'src_nus_research',
    'is_nus_research_degree_at_nus':'src_nus_research',
    'is_monash_mgs_research_at_australian_campus':'src_monash_graduate_scholarship',
    'is_monash_mgs_joint_research_with_monash_home_institution':'src_monash_graduate_scholarship',
    'meets_monash_mgs_english_proficiency':'src_monash_graduate_scholarship',
}

def load():
    def read(rel): return json.loads((ROOT/rel).read_text())
    awards={i['id']:i for i in read('data/verified/scholarships.json')}
    return awards,read('data/verified/sources.json'),read('reports/requirement_reviews.json')

@pytest.mark.parametrize('sid,atoms',[(NUS,3),(MONASH,4)])
def test_source_scoped_review_not_released(sid,atoms):
    awards,sources,reviews=load()
    result=normalize_review(awards[sid],reviews[sid],sources)
    assert len(result['source_trace'])==atoms
    assert result['status']=='incomplete_review'
    assert result['eligibility_blocking_finding_count'] == 0  # older unverified mandatory findings remain
    assert result['evidence_metadata_issues']==[]
    assert reviews[sid]['automated_eligibility_allowed'] is False
    assert not awards[sid]['verification']['eligibility_automation_ready']
    assert not awards[sid].get('eligibility_rules')
    assert reviews[sid]['unresolved_mandatory_requirements']

@pytest.mark.parametrize('field,source',list(FIELDS.items()))
def test_evidence_gate_rejects_cross_award_or_truthy_string(field,source):
    rule={'field':field,'operator':'equals','expected':True,'source_ids':[source],'verified':True}
    validate_rule(rule)
    assert get_actual_value({field:True},rule) is True
    assert get_actual_value({field:False},rule) is False
    for bad in (1,0,'true','false',None):
        assert get_actual_value({field:bad},rule) is None
    for wrong_source in (['src_melbourne_graduate_research_2026_review'],['src_oxford_clarendon_scholarship'],[source,source]):
        with pytest.raises(ValueError):validate_rule({**rule,'source_ids':wrong_source})
    with pytest.raises(ValueError):validate_rule({**rule,'expected':False})

@pytest.mark.parametrize('sid,facts,status',[
 (NUS,{'degree_level':'phd','has_nus_research_upper_honours_or_equivalent':True,'is_nus_research_degree_at_nus':True},'satisfied'),
 (NUS,{'degree_level':'research_master','has_nus_research_upper_honours_or_equivalent':False,'is_nus_research_degree_at_nus':True},'violated'),
 (NUS,{'degree_level':'research_master'},'unknown'),
 (NUS,{'degree_level':'master_coursework','has_nus_research_upper_honours_or_equivalent':True,'is_nus_research_degree_at_nus':True},'violated'),
 (MONASH,{'degree_level':'phd','is_monash_mgs_research_at_australian_campus':True,'meets_monash_mgs_english_proficiency':True},'satisfied'),
 (MONASH,{'degree_level':'research_master','is_monash_mgs_research_at_australian_campus':False,'is_monash_mgs_joint_research_with_monash_home_institution':False,'meets_monash_mgs_english_proficiency':True},'violated'),
 (MONASH,{'degree_level':'research_master','is_monash_mgs_research_at_australian_campus':True},'unknown'),
 (MONASH,{'degree_level':'master_coursework','is_monash_mgs_research_at_australian_campus':True,'meets_monash_mgs_english_proficiency':True},'violated'),
])
@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
def test_prolog_research_facts_all_tree(sid,facts,status):
    awards,sources,reviews=load()
    rules=normalize_review(awards[sid],reviews[sid],sources)['proposed_eligibility_rules']
    result=evaluate_verified_tree(rules,facts,get_actual_value,set(awards[sid]['source_ids']))
    assert result['status']==status
    assert result['reasoning_engine']=='swi_prolog'
    preview=preview_staged_requirements(list(awards.values()),sources,reviews,sid,facts)
    assert preview['overall_scholarship_eligibility']=='unknown'
    assert preview['eligibility_automation_activated'] is False

def test_four_target_read_only_audit():
    before=(ROOT/'reports/requirement_reviews.json').read_bytes()
    result=audit()
    assert result['target_count']==4
    assert result['catalog_count']==54
    assert result['no_release_performed'] is True
    for sid in (NUS,MONASH):
        row=result['targets'][sid]
        assert row['reviewed_atomic_conditions']==(3 if sid==NUS else 4)
        assert row['blocking_eligibility_findings'] == 0
        assert row['evidence_metadata_issues']==[]
        assert row['catalog_automation_enabled'] is False
    assert before==(ROOT/'reports/requirement_reviews.json').read_bytes()
