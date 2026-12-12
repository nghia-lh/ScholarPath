"""Official five-page NUS scholarship terms: source evidence, not eligibility."""
import json
from copy import deepcopy
from pathlib import Path
import pytest
from scripts import audit_research_release_candidates_1c4d198 as audits
from backend.app.requirement_normalizer import normalize_review

ROOT=Path(__file__).resolve().parents[2]
SID='nus_research_scholarship'
SECTION='nus_2025_official_terms_full_document_1c4d216'

def data():
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    awards={v['id']:v for v in json.loads((ROOT/'data/verified/scholarships.json').read_text())}
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    return reviews,awards,sources

def test_full_official_terms_close_only_postaward_note():
    result=audits.audit()
    status=result['targets'][SID]['official_2025_terms_and_2026_annexes']
    assert status['full_five_page_document_reviewed'] is True
    assert status['resolved_postaward_review_note'] is True
    assert status['conditional_phd_topup_not_guaranteed'] is True
    assert result['targets'][SID]['unresolved_review_notes']==2
    assert result['blocker_summary']['unresolved_review_notes']==11  # Batch 283: separate Monash tuition review resolved
    assert result['blocker_summary']['unapproved_review_signoffs']==16
    assert result['no_release_performed'] is True

def test_review_metadata_does_not_change_prolog_rules():
    reviews,awards,sources=data()
    baseline=normalize_review(awards[SID],reviews[SID],sources)
    stripped=deepcopy(reviews[SID]);stripped['policy_family_reviews'].pop(SECTION)
    assert baseline['proposed_eligibility_rules']==normalize_review(awards[SID],stripped,sources)['proposed_eligibility_rules']
    assert baseline['eligibility_blocking_finding_count']==0
    assert not awards[SID].get('eligibility_rules')

@pytest.mark.parametrize('path,value',[
    (('annex_a','phd_post_qualifying_exam_topup_sgd_per_month_max'),1000),
    (('annex_a','topup_guaranteed'),True),
    (('annex_b','total_hours','phd'),500),
    (('finance_guards','scholarship_award_not_guaranteed'),False),
    (('verified_clause_map','work_limit_16_hours_per_week'),'unreviewed'),
    (('initial_scholarship_eligibility_released',),True),
])
def test_tampering_with_primary_policy_fails_closed(monkeypatch,path,value):
    reviews,_,_=data();fake=deepcopy(reviews)
    node=fake[SID]['policy_family_reviews'][SECTION]
    for key in path[:-1]: node=node[key]
    node[path[-1]]=value
    original=Path.read_text
    target=(ROOT/'reports/requirement_reviews.json').resolve()
    def patched(self,*args,**kwargs):
        if self.resolve()==target: return json.dumps(fake)
        return original(self,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',patched)
    with pytest.raises(ValueError,match='NUS official 2025 terms and 2026 annex evidence mismatch'):
        audits.audit()
