"""ScholarPath faculty-specific source boundaries, not Python eligibility judgments."""
import json
from copy import deepcopy
from pathlib import Path
import pytest
from backend.app.requirement_normalizer import normalize_review
from scripts import audit_research_release_candidates_1c4d198 as research_audit

ROOT = Path(__file__).resolve().parents[2]
NUS = 'nus_research_scholarship'
MONASH = 'monash_graduate_scholarship'
NSECTION = 'nus_faculty_programme_scope_1c4d219'
MSECTION = 'monash_faculty_campus_admission_scope_1c4d219'

def load():
    r=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    a={s['id']:s for s in json.loads((ROOT/'data/verified/scholarships.json').read_text())}
    s=json.loads((ROOT/'data/verified/sources.json').read_text())
    return r,a,s

def test_new_faculty_boundaries_remain_unreleased_and_cycle_unknown():
    res=research_audit.audit()
    for sid in (NUS,MONASH):
        node=res['targets'][sid]['faculty_programme_scope_1c4d219']
        assert node['official_observations_consistent'] is True
        assert node['programme_cycle_eligibility_rule_complete'] is False
        assert node['must_not_generalize_to_all_faculties'] is True
        assert node['eligibility_release_allowed'] is False
        assert res['targets'][sid]['catalog_eligibility_rules_published'] is False
    assert res['blocker_summary']['unapproved_review_signoffs']==16
    assert res['blocker_summary']['unresolved_review_notes']==11  # Batch 283: separate Monash tuition review resolved
    assert res['no_release_performed'] is True

def test_source_review_does_not_change_staged_prolog_rules():
    reviews, awards, sources=load()
    for sid, section in ((NUS,NSECTION),(MONASH,MSECTION)):
        before=normalize_review(awards[sid],reviews[sid],sources)
        stripped=deepcopy(reviews[sid]);stripped['policy_family_reviews'].pop(section)
        after=normalize_review(awards[sid],stripped,sources)
        assert before['proposed_eligibility_rules']==after['proposed_eligibility_rules']
        assert before['eligibility_blocking_finding_count']==after['eligibility_blocking_finding_count']==0

@pytest.mark.parametrize('sid,section,path,value',[
    (NUS,NSECTION,('source_cycle_verified',),True),
    (NUS,NSECTION,('faculty_routes',0,'cycle_specific_rule_publishable'),True),
    (NUS,NSECTION,('faculty_routes',1,'prolog_eligibility_result'),'violated'),
    (NUS,NSECTION,('faculty_routes',0,'official_url'),'https://example.com'),
    (MONASH,MSECTION,('australian_campus_rounds_only',),False),
    (MONASH,MSECTION,('joint_and_part_time_routes_need_independent_review',),False),
    (MONASH,MSECTION,('initial_eligibility_released',),True),
    (MONASH,MSECTION,('official_url',),'https://example.com'),
])
def test_policy_claim_tampering_fails_closed(monkeypatch,sid,section,path,value):
    reviews,_,_=load()
    updated=deepcopy(reviews)
    obj=updated[sid]['policy_family_reviews'][section]
    for key in path[:-1]: obj=obj[key]
    obj[path[-1]]=value
    original=Path.read_text
    target=(ROOT/'reports/requirement_reviews.json').resolve()
    def replaced(self,*args,**kwargs):
        if self.resolve()==target:return json.dumps(updated)
        return original(self,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',replaced)
    with pytest.raises(ValueError,match='Research faculty programme/campus boundary review mismatch'):
        research_audit.audit()
