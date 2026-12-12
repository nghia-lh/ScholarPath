"""Batch 205 verifies official NUS/Monash funding and cycle metadata only.

Financial terms, application dates and post-award obligations MUST NOT become
eligibility cutoffs or award guarantees; SWI-Prolog retains sole eligibility.
"""
from copy import deepcopy
from pathlib import Path
import json
import pytest

from scripts import audit_research_release_candidates_1c4d198 as research_audit
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
NUS='nus_research_scholarship'
MONASH='monash_graduate_scholarship'


def load():
    read=lambda path:json.loads((ROOT/path).read_text(encoding='utf-8'))
    return {x['id']:x for x in read('data/verified/scholarships.json')}, read('reports/requirement_reviews.json'), read('data/verified/sources.json')


def test_official_funding_and_rounds_evidence_matches_catalog():
    result=research_audit.audit()
    nus=result['targets'][NUS]['verified_2026_funding']
    mon=result['targets'][MONASH]['verified_2027_rounds_and_funding']
    assert nus=={'evidence_catalog_consistent':True,'matrix_entries':6,
                 'tuition_covered_if_awarded':True,
                 'is_award_or_eligibility_decision':False,'policy_year':2026}
    assert mon=={'evidence_catalog_consistent':True,'rounds_reviewed':4,
                 'stipend_aud_annual':41100,'tuition_is_separate':True,
                 'is_award_or_eligibility_decision':False}
    assert result['no_release_performed'] is True
    assert result['blocker_summary']['blocking_eligibility_findings']==0


def test_six_nus_citizenship_degree_cells_and_monash_distinct_windows():
    awards,reviews,_=load()
    nus=reviews[NUS]['policy_family_reviews']['nus_2026_funding_and_postaward_1c4d205']
    mon=reviews[MONASH]['policy_family_reviews']['monash_2027_rounds_and_funding_1c4d205']
    assert {(x['degree'],x['citizenship']):x['amount'] for x in nus['stipend_rates']}=={
        ('phd','international'):3000,('research_master','international'):2900,
        ('phd','singapore_permanent_resident'):3400,
        ('research_master','singapore_permanent_resident'):3000,
        ('phd','singapore_citizen'):3800,('research_master','singapore_citizen'):3800,
    }
    assert nus['rate_effective_from']=='2026-01-01'
    assert nus['duration_max_months']=={'phd':48,'research_master':24}
    assert mon['annual_stipend_aud']==41100 and mon['rate_year']==2027
    assert [(r['round'],r['applicant_group'],r['closes_month_day']) for r in mon['rounds']]==[
        (1,'international','02-28'),(2,'domestic','05-31'),
        (3,'international','08-31'),(4,'domestic','10-31')]
    assert all(x['deadline_year']==2027 for x in mon['rounds'])
    assert mon['tuition'].startswith('separate')
    assert not awards[NUS]['verification']['eligibility_automation_ready']
    assert not awards[MONASH]['verification']['eligibility_automation_ready']


def test_financial_and_application_metadata_do_not_change_prolog_rule_trees():
    awards,reviews,sources=load()
    for sid in (NUS,MONASH):
        original=normalize_review(awards[sid],reviews[sid],sources)
        stripped=deepcopy(reviews[sid]); stripped['policy_family_reviews'].pop(
            'nus_2026_funding_and_postaward_1c4d205' if sid==NUS
            else 'monash_2027_rounds_and_funding_1c4d205')
        other=normalize_review(awards[sid],stripped,sources)
        assert original['proposed_eligibility_rules']==other['proposed_eligibility_rules']
        assert original['status']=='incomplete_review'
        assert original['eligibility_blocking_finding_count']==0
        assert reviews[sid]['automated_eligibility_allowed'] is False


@pytest.mark.parametrize('scholarship,section,mutate',[
    (NUS,'nus_2026_funding_and_postaward_1c4d205',('stipend_rates',0,'amount',9999)),
    (NUS,'nus_2026_funding_and_postaward_1c4d205',('stipend_rates',1,'degree','phd')),
    (MONASH,'monash_2027_rounds_and_funding_1c4d205',('rounds',0,'closes_month_day','02-27')),
    (MONASH,'monash_2027_rounds_and_funding_1c4d205',('rounds',2,'applicant_group','domestic')),
])
def test_readonly_audit_fails_closed_on_modified_official_policy(monkeypatch,scholarship,section,mutate):
    """Ensure a corrupted review NEVER silently passes the evidence gate."""
    awards,reviews,sources=load()
    altered=deepcopy(reviews)
    values=altered[scholarship]['policy_family_reviews'][section]
    sequence,index,field,value=mutate
    values[sequence][index][field]=value
    original_read=json.loads
    original_path_read=Path.read_text
    review_path=(ROOT/'reports/requirement_reviews.json').resolve()
    def hacked_read(self,*args,**kwargs):
        if self.resolve()==review_path:
            return json.dumps(altered)
        return original_path_read(self,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',hacked_read)
    with pytest.raises(ValueError,match='evidence mismatch'):
        research_audit.audit()
