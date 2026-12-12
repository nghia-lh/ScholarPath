"""Source-scoped 2026 NUS / 2027 Monash policy lifecycle; never eligibility decisions."""
import json
from copy import deepcopy
from pathlib import Path
import pytest

from scripts import audit_research_release_candidates_1c4d198 as audit_module
from backend.app.requirement_normalizer import normalize_review

ROOT=Path(__file__).resolve().parents[2]
NUS='nus_research_scholarship'
MON='monash_graduate_scholarship'

def read():
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    awards={x['id']:x for x in json.loads((ROOT/'data/verified/scholarships.json').read_text())}
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    return reviews, awards, sources


def test_two_scheme_policy_lifecycles_official_and_stage_separated():
    result=audit_module.audit()
    assert result['targets'][NUS]['official_lifecycle_policy']=={
        'source_facts_consistent':True,'application_required_items':4,
        'optional_evidence_groups':3,'university_level_only':True,
        'postaward_restrictions_separate':True,'released':False}
    assert result['targets'][MON]['official_lifecycle_policy']=={
        'source_facts_consistent':True,'applicant_groups':5,
        'rounds_2027':4,'tuition_separate_from_stipend':True,'released':False}
    assert result['blocker_summary']['unapproved_review_signoffs']==16
    assert result['no_release_performed'] is True


def test_review_only_policy_does_not_change_any_prolog_inference_tree():
    reviews,awards,sources=read()
    for sid,section in ((NUS,'nus_official_scholarship_lifecycle_1c4d215'),
                        (MON,'monash_official_scholarship_lifecycle_1c4d215')):
        with_lifecycle=normalize_review(awards[sid],reviews[sid],sources)
        without=deepcopy(reviews[sid]);without['policy_family_reviews'].pop(section)
        baseline=normalize_review(awards[sid],without,sources)
        assert with_lifecycle['proposed_eligibility_rules']==baseline['proposed_eligibility_rules']
        assert with_lifecycle['eligibility_blocking_finding_count']==0
        assert awards[sid].get('eligibility_rules') in (None, [])
        assert reviews[sid]['automated_eligibility_allowed'] is False


@pytest.mark.parametrize('sid,field,value',[
    (NUS,'optional_application_evidence', ['GRE','publications_or_research_projects']),
    (NUS,'compulsory_graduate_application_items', ['relevant_degree_GPA']),
    (NUS,'award_terms',{'tuition':'guaranteed'}),
    (MON,'applicant_groups',['international']),
    (MON,'award_terms',{'stipend_2027_aud_annual':41100,'tuition_scholarship_separate':False}),
    (MON,'release_claim',True),
])
def test_policy_audit_detects_modified_terms_and_never_silent_release(monkeypatch,sid,field,value):
    reviews,_,_=read();altered=deepcopy(reviews)
    section=('nus_official_scholarship_lifecycle_1c4d215' if sid==NUS
             else 'monash_official_scholarship_lifecycle_1c4d215')
    altered[sid]['policy_family_reviews'][section][field]=value
    filename=(ROOT/'reports/requirement_reviews.json').resolve()
    original=Path.read_text
    def modified(self,*args,**kwargs):
        if self.resolve()==filename: return json.dumps(altered)
        return original(self,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',modified)
    with pytest.raises(ValueError,match='lifecycle official policy evidence mismatch'):
        audit_module.audit()
