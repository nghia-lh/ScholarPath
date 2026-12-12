"""Deakin Excellence 2026 published applicant rules, not an award grant."""
from pathlib import Path
import json, shutil, pytest
from backend.app.verified_evaluation_service import evaluate_documented_target
from backend.app.knowledge_base_validator import collect_rule_errors
from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value

ROOT=Path(__file__).resolve().parents[2]
SID='deakin_international_excellence'
SRC='src_deakin_international_excellence'

def load():
    catalog=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return next(s for s in catalog if s['id']==SID), sources, reviews[SID]

def profile(degree='bachelor',nationality='Vietnam',gpa=75,scale='100',home=None,health=False):
    return {'degree_level':degree,'nationality':nationality,'gpa':gpa,'gpa_scale':scale,
       'institutional_claims':{'deakin_excellence':{
          'is_deakin_excellence_new_international_student':True,
          'meets_deakin_excellence_programme_entry_requirements':True,
          'is_deakin_excellence_health_quota_programme':health,
          'is_deakin_excellence_resident_in_home_country':home}}}

def test_deakin_2026_published_initial_review_uses_only_existing_13_leaves():
    award,sources,review=load()
    normalized=normalize_review(award,review,sources)
    assert normalized['status']=='ready_for_human_release_review'
    assert normalized['evidence_gate_status']=='ready'
    assert normalized['eligibility_blocking_finding_count']==0
    assert len(normalized['proposed_eligibility_rules'])==len(award['eligibility_rules'])==8
    assert normalized['proposed_eligibility_rules']==award['eligibility_rules']
    assert award['verification']['eligibility_automation_ready'] is True
    assert award['verification']['award_selection_guaranteed'] is False
    assert award['funding_details']['tuition']['percent']==25
    assert len(review['research_findings'])==3
    assert all(f['mapping_status']=='mapped_to_reviewed_rule' for f in review['research_findings'])
    assert all(f['requirement_id'] for f in review['research_findings'])
    assert 'policy_snapshot_2026_12_10' in award['verification']['status']
    assert not collect_rule_errors(award['eligibility_rules'][5], {SRC},'conditional.bachelor')
    assert not collect_rule_errors(award['eligibility_rules'][6], {SRC},'conditional.postgraduate')
    assert not collect_rule_errors(award['eligibility_rules'][7], {SRC},'conditional.residency')

def test_validator_rejects_malformed_conditional_with_no_loophole():
    award,_,_=load()
    tree=award['eligibility_rules'][5]
    bad={'operator':'conditional','condition':tree['condition']}
    assert any('conditional requires' in x for x in collect_rule_errors(bad,{SRC},'x'))
    bad={'operator':'conditional','condition':{'operator':'equals','field':'gpa','expected':75},'rule':tree['rule']}
    assert collect_rule_errors(bad,{SRC},'x') # missing verified and source

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('p,status',[
    (profile(),'satisfied'),
    (profile(gpa=74),'violated'),
    (profile(gpa=3.8,scale='4.0'),'unknown'),
    (profile(degree='master_coursework',gpa=79),'violated'),
    (profile(degree='master_coursework',gpa=80),'satisfied'),
    (profile(degree='master_coursework',nationality='India',gpa=75,home=True),'satisfied'),
    (profile(degree='master_coursework',nationality='India',gpa=75,home=False),'violated'),
    (profile(degree='master_coursework',nationality='India',gpa=75,home=None),'unknown'),
    (profile(health=True),'violated'),
])
def test_deakin_initial_verified_prolog(p,status):
    award,sources,_=load()
    out=evaluate_documented_target(award,p,'scholarship',sources=sources)
    assert out['reasoning_engine']=='swi_prolog'
    assert out['evaluation_performed'] is True
    assert out['status']==status
    assert out['availability_checked'] is False
