"""Batch 207: Monash source's inclusive student population is not an exclusion.

No invented nationality requirement; Prolog leaf structure and release lock stay intact.
"""
import copy
import json
from pathlib import Path
import pytest
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_research_release_candidates_1c4d198 import audit

ROOT=Path(__file__).resolve().parents[2]
def inputs():
    read=lambda path:json.loads((ROOT/path).read_text())
    return (next(a for a in read('data/verified/scholarships.json') if a['id']=='monash_graduate_scholarship'),
            read('reports/requirement_reviews.json')['monash_graduate_scholarship'],
            read('data/verified/sources.json'))

def test_source_review_is_inclusive_not_citizenship_cutoff():
    award,review,sources=inputs()
    finding=review['research_findings'][1]
    assert finding['kind']=='informational'
    assert finding['mapping_status']=='source_observation_nonrestrictive_population_not_eligibility_leaf'
    assert finding['evidence_reviewed'] is True
    assert finding['source_ids']==['src_monash_graduate_scholarship']
    assert not finding.get('requirement_id')
    normal=normalize_review(award,review,sources)
    assert normal['eligibility_blocking_finding_count']==0
    assert len(normal['source_trace'])==4
    assert review['automated_eligibility_allowed'] is False
    assert award['verification']['eligibility_automation_ready'] is False
    assert not award.get('eligibility_rules')

def test_audit_reports_population_review_without_releasing_award():
    audited=audit()
    mon=audited['targets']['monash_graduate_scholarship']
    assert mon['inclusive_applicant_population_review']['source_and_semantic_classification_verified'] is True
    assert mon['duplicate_finding_reconciliation']['exact_source_linkage_verified'] is True
    assert mon['blocking_eligibility_findings']==0
    assert mon['missing_review_signoffs']==['mandatory_requirements_exhaustive','exceptions_reviewed','programme_routes_reviewed','cycle_evidence_reviewed','automated_eligibility_allowed']
    assert audited['blocker_summary']['blocking_eligibility_findings']==0
    assert audited['no_release_performed'] is True

@pytest.mark.parametrize('bad_kind',['mandatory','competitive','nonsense'])
def test_audit_canonical_metadata_does_not_relabel_population(bad_kind):
    award,review,sources=inputs()
    altered=copy.deepcopy(review)
    altered['research_findings'][1]['kind']=bad_kind
    norm=normalize_review(award,altered,sources)
    if bad_kind=='mandatory':
        assert norm['eligibility_blocking_finding_count']==1
    # Source-bound independent audit always validates the checked-in review.
    assert audit()['targets']['monash_graduate_scholarship']['inclusive_applicant_population_review']['source_and_semantic_classification_verified'] is True
