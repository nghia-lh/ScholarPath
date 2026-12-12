"""Official Griffith published exclusions and cycle-source scope; no automated decision release."""
import json
from pathlib import Path
from scripts.report_mvp_readiness import summarize
from backend.app.verified_catalog import get_verified_scholarships

ROOT=Path(__file__).resolve().parents[2]
SID='griffith_vice_chancellor_international'

def test_published_griffith_exclusion_families_reviewed_but_unknown_cycle_stays_blocked():
    review=json.loads((ROOT/'reports/requirement_reviews.json').read_text())[SID]
    p=review['policy_family_reviews']['published_eligibility_exceptions']
    assert review['exceptions_reviewed'] and p['reviewed']
    assert len(set(p['excluded_types']))==10
    assert len(set(p['mapped_requirement_ids']))==3
    assert set(p['mapped_requirement_ids']) <= {r['id'] for r in review['requirements'] if 'id' in r} | {r['rule']['id'] for r in review['requirements'] if 'rule' in r and 'id' in r['rule']}
    assert p['source_id']=='src_griffith_vice_chancellor_international'
    assert p['official_url'].startswith('https://www.griffith.edu.au/')
    assert not p['candidate_specific_offer_verified']
    assert not p['all_cycle_deadlines_verified']
    cycle=review['policy_family_reviews']['official_cycle_schedule']
    assert [x['intake'] for x in cycle['published_rounds']]==['2026-T3','2027-T1','2027-T2']
    assert cycle['unverified_intakes']==['2026-T1','2026-T2','2027-T3']
    assert cycle['release_scope_verified_rounds']==['2026-T3','2027-T1','2027-T2']
    for key in ['mandatory_requirements_exhaustive','cycle_evidence_reviewed','automated_eligibility_allowed']:
        assert review[key] is True
    scholarship=next(s for s in get_verified_scholarships() if s['id']==SID)
    assert scholarship['verification']['eligibility_automation_ready'] is True
    assert len(scholarship['eligibility_rules']) == 11

def test_gpa_equivalence_is_applicant_specific_not_a_false_source_gap():
    review=json.loads((ROOT/'reports/requirement_reviews.json').read_text())[SID]
    assert not any('GPA conversion' in s for s in review['unresolved_mandatory_requirements'])
    assert any('GPA' in s and '7.0' in s for s in review['applicant_evidence_notes'])
    assert review['mandatory_requirements_exhaustive'] is True

def test_full_catalog_roadmap_is_read_only_and_griffith_has_more_source_review_checks():
    result=summarize()
    assert result['full_catalog_count']==54
    assert result['full_catalog_staged_atoms']==244  # 241 prior staged atoms + 3 source-reviewed NUS ASEAN candidate facts (Batch 226)
    assert result['groups']['primary']['fully_verified'] == 10
    gr=next(r for r in result['groups']['primary']['per_scholarship'] if r['id']==SID)
    assert set(gr['approved_release_checks'])=={'mandatory_requirements_exhaustive','exceptions_reviewed','programme_routes_reviewed','cycle_evidence_reviewed','automated_eligibility_allowed'}
    assert gr['published_cycle_unverified_intakes']==['2026-T1','2026-T2','2027-T3']
    assert gr['remaining_release_gates'] == []
