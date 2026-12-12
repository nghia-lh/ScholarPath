"""Classify Oxford's three non-atomic release notes without bypassing release gates."""
import json
from pathlib import Path

from backend.app.requirement_normalizer import normalize_review
from backend.app.oxford_clarendon_route_preview import _bounded_route_signoff_valid

ROOT=Path(__file__).resolve().parents[2]
SID='oxford_clarendon_scholarship'

def test_exact_three_notes_classified_verbatim_and_release_closed():
    d=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    review=d[SID]
    signoff=review['policy_family_reviews']['oxford_clarendon_release_boundaries_1c4d198']
    assert signoff['reviewed'] is True
    assert signoff['release_claim'] is False
    assert signoff['overall_scholarship_eligibility_released'] is False
    assert [item['original_note'] for item in signoff['classification']] == review['unresolved_mandatory_requirements']
    assert len(signoff['classification']) == 3
    assert review['automated_eligibility_allowed'] is False
    assert 'automated_eligibility_allowed' in signoff['candidate_release_conditions'] or 'mac_prolog_release_truth_table' in signoff['candidate_release_conditions']
    awards=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    scholarship=next(x for x in awards if x['id']==SID)
    normalized=normalize_review(scholarship,review,sources)
    assert normalized['status']=='incomplete_review'
    assert normalized['eligibility_blocking_finding_count']==0
    assert scholarship['verification']['eligibility_automation_ready'] is False
    routes=review['policy_family_reviews']['oxford_clarendon_course_routes_1c4d188']['routes']
    assert _bounded_route_signoff_valid(review,routes)
