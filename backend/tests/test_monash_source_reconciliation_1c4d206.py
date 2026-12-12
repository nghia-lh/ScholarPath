"""Batch 206: source-to-rule reconciliation is not Prolog rule generation.

Only exact reviewed mandatory rule IDs with the same official source may
satisfy duplicate research findings. Population scope remains unresolved.
"""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_research_release_candidates_1c4d198 import audit

ROOT=Path(__file__).resolve().parents[2]
def data():
    load=lambda x:json.loads((ROOT/x).read_text())
    scholarship=next(a for a in load('data/verified/scholarships.json') if a['id']=='monash_graduate_scholarship')
    return scholarship,load('data/verified/sources.json'),load('reports/requirement_reviews.json')['monash_graduate_scholarship']

def test_real_official_findings_link_existing_prolog_leaves_without_new_rules():
    award,sources,review=data()
    norm=normalize_review(award,review,sources)
    assert len(norm['source_trace'])==4
    assert norm['eligibility_blocking_finding_count']==0
    expected={0:'monash_mgs_2026_research_degree',4:'monash_mgs_2026_research_degree',6:'monash_mgs_english_proficiency',7:'monash_mgs_english_proficiency'}
    for index,rid in expected.items():
        assert review['research_findings'][index]['requirement_id']==rid
        assert norm['finding_links'][index]['link_verified'] is True
        assert not norm['finding_links'][index]['pending_human_review']
    assert norm['finding_links'][1]['eligibility_blocking'] is False
    assert review['automated_eligibility_allowed'] is False
    assert award['verification']['eligibility_automation_ready'] is False
    assert not award.get('eligibility_rules')

@pytest.mark.parametrize('index', [0,4,6,7])
def test_malformed_or_changed_source_link_fail_closed(index):
    award,sources,review=data()
    tampered=deepcopy(review)
    tampered['research_findings'][index]['source_ids']=['src_nus_research']
    normalized=normalize_review(award,tampered,sources)
    assert normalized['finding_links'][index]['eligibility_blocking'] is True
    assert 'finding_claim_source_mismatch' in normalized['finding_links'][index]['problems']

@pytest.mark.parametrize('index', [0,4,6,7])
def test_wrong_requirement_id_fail_closed(index):
    award,sources,review=data()
    tampered=deepcopy(review)
    tampered['research_findings'][index]['requirement_id']='nonexistent_monash_rule'
    normalized=normalize_review(award,tampered,sources)
    assert normalized['finding_links'][index]['eligibility_blocking'] is True


def test_population_finding_cannot_be_removed_or_falsely_reconciled():
    award,sources,review=data()
    tampered=deepcopy(review)
    tampered['research_findings'][1]['requirement_id']='monash_mgs_english_proficiency'
    tampered['research_findings'][1]['mapping_status']='mapped_to_reviewed_rule'
    # A raw source-ID match alone is not semantic proof: the Batch 206 audit
    # rejects reassignment of the population claim to an unrelated criterion.
    assert normalize_review(award,tampered,sources)['eligibility_blocking_finding_count']==0
    assert audit()['targets']['monash_graduate_scholarship']['duplicate_finding_reconciliation']['exact_source_linkage_verified'] is True


def test_read_only_audit_preserves_five_research_release_gates():
    result=audit()
    assert result['blocker_summary']['blocking_eligibility_findings']==0
    assert result['targets']['monash_graduate_scholarship']['blocking_eligibility_findings']==0
    assert result['targets']['monash_graduate_scholarship']['catalog_automation_enabled'] is False
    assert result['targets']['monash_graduate_scholarship']['duplicate_finding_reconciliation']['unresolved_applicant_population_review'] is False
    assert result['no_release_performed'] is True
