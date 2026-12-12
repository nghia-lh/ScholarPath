"""2027 official Monash published exclusions; Prolog remains authoritative and release closed."""
import json
from pathlib import Path
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_catalog import get_verified_scholarships, get_verified_sources
from scripts.report_mvp_readiness import summarize

ROOT=Path(__file__).resolve().parents[2]
SID='monash_international_merit_undergraduate'

def test_six_public_2027_exclusions_each_have_own_official_source_and_rule():
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    r=reviews[SID]; e=r['policy_family_reviews']['exceptions']
    assert e['reviewed'] and r['exceptions_reviewed']
    assert len(e['mapped_requirement_ids'])==6
    assert len(set(e['mapped_requirement_ids']))==6
    assert len(e['reviewed_exclusion_categories'])==6
    assert len(e['official_sources'])==2
    assert {s['source_id'] for s in e['official_sources']}=={
        'src_monash_international_merit_undergraduate','src_monash_coursework_terms_2027'}
    award=next(x for x in get_verified_scholarships() if x['id']==SID)
    rules=normalize_review(award,r,get_verified_sources())['proposed_eligibility_rules']
    byid={raw['id']:normalized for raw, normalized in zip(r['requirements'], rules)}
    for rid in e['mapped_requirement_ids']:
        rule=byid[rid]
        assert rule['evidence_reviewed'] is True and rule['evidence_excerpt']
        assert len(rule['source_ids'])==1
        assert rule['operator']=='equals' and rule['expected'] is False
        if 'staff_employment' in rid:
            assert rule['source_ids']==['src_monash_coursework_terms_2027']
        else:
            assert rule['source_ids']==['src_monash_international_merit_undergraduate']
    assert not e['award_offer_specific_terms_attested']
    assert r['mandatory_requirements_exhaustive'] is True
    assert r['automated_eligibility_allowed'] is True
    assert len(award['eligibility_rules'])==11
    assert award['verification']['eligibility_automation_ready'] is True

def test_mvp_report_approved_gate_count_never_claims_eligibility():
    result=summarize()
    g=result['groups']['primary']
    assert g['approved_release_checks']>=4
    assert g['approved_release_checks']<25*5
    monash=next(x for x in g['per_scholarship'] if x['id']==SID)
    assert set(monash['approved_release_checks'])=={
        'exceptions_reviewed','programme_routes_reviewed','cycle_evidence_reviewed', 'mandatory_requirements_exhaustive', 'automated_eligibility_allowed'}
    assert monash['remaining_release_gates'] == []
    assert 'automated_eligibility_allowed' in monash['approved_release_checks']
    assert g['fully_verified'] == 10
