"""2027/28 Bristol official public-policy coverage is not eligibility release."""
import json
from pathlib import Path

from backend.app.requirement_normalizer import normalize_review

ROOT=Path(__file__).resolve().parents[2]
SID='bristol_think_big_scholarship'
SRC='src_bristol_think_big_2027_terms'

def data():
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    awards=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    return reviews[SID], next(x for x in awards if x['id']==SID), sources

def leaves(node):
    if isinstance(node,list):
        for child in node: yield from leaves(child)
    elif isinstance(node,dict):
        if node.get('field'): yield node
        for key in ('rules','condition','rule'):
            if key in node: yield from leaves(node[key])

def test_every_public_eligibility_clause_has_source_scoped_rule():
    review, award, sources=data()
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['automated_eligibility_allowed'] is True
    by_id={a['id']:a for a in leaves(review['requirements'])}
    records=review['public_initial_policy_coverage_2027_28']['classifications']
    eligibility=[c for c in records if c['classification']=='initial_applicant_eligibility']
    assert len(eligibility)==11
    for row in eligibility:
        assert row['requirement_ids']
        for rid in row['requirement_ids']:
            rule=by_id[rid]
            assert rule['source_ids']==[SRC]
            assert rule['evidence_reviewed'] is True
            assert rule['evidence_locator'] and rule['evidence_excerpt']
            assert rule['family']==row['family']
    assert {c['classification'] for c in records if c['classification']!='initial_applicant_eligibility'} >= {
        'application_integrity_conduct_manual_review_not_initial_academic_profile',
        'post_award_conduct_not_initial_eligibility',
        'funding_combination_not_initial_academic_eligibility',
        'application_deadline_readiness_not_substantive_academic_eligibility'}

def test_completeness_gate_does_not_release_auto_eligibility():
    review,award,sources=data()
    normalized=normalize_review(award,review,sources)
    assert normalized['status']=='ready_for_human_release_review'
    assert not normalized.get('final_eligibility_rules')
    assert review['programme_routes_reviewed'] is True
    assert review['exceptions_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['automated_eligibility_allowed'] is True
    assert review['unresolved_mandatory_requirements'] == []

def test_no_duration_threshold_or_unverified_applicant_result():
    review,award,sources=data()
    fields={a['field'] for a in leaves(review['requirements'])}
    assert 'meets_programme_entry_requirements' in fields
    assert 'has_bristol_offer_by_2027_04_08' in fields
    assert 'has_bristol_external_full_tuition_funding' in fields
    assert not fields.intersection({'programme_duration_years','course_duration_years','program_duration_years'})
