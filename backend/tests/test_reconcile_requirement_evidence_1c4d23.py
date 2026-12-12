"""1C.4d.23 evidence reconciliation tests: catalog-wide and synthetic safety."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from scripts.reconcile_requirement_evidence_1c4d23 import build, run
from scripts.stage_reviewed_requirement_trees_1c4d22 import build as stage_build

ROOT = Path(__file__).resolve().parents[2]
AWARD = {'id': 'sample', 'source_ids': ['official']}
SOURCES = [{'id': 'official', 'url': 'https://example.invalid/sample', 'status': 'registered'}]
FINDING = {'kind': 'mandatory', 'statement': 'Synthetic qualification (not a real threshold)',
           'source_ids': ['official'], 'evidence_locator': 'Synthetic section',
           'mapping_status': 'unmapped'}
REVIEW = {'application_cycle': '2025/2026', 'requirements': [], 'research_findings': [FINDING],
          'mandatory_requirements_exhaustive': False, 'exceptions_reviewed': False,
          'programme_routes_reviewed': False, 'cycle_evidence_reviewed': False,
          'reviewer_signoff': 'Synthetic test', 'unresolved_mandatory_requirements': ['incomplete']}


def make(award=None, sources=None, review=None):
    awards = [award or AWARD]
    registries = sources if sources is not None else SOURCES
    reviews = {'sample': review if review is not None else REVIEW}
    return build(awards, registries, reviews, stage_build(awards, registries, reviews))


def test_real_catalog_covers_each_scholarship_and_finding():
    report = run()
    catalog = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    assert {r['scholarship_id'] for r in report['rows']} == {a['id'] for a in catalog}
    assert len(report['rows']) == len(catalog)
    assert report['finding_count'] == sum(len(x.get('research_findings', [])) for x in reviews.values())
    assert all(j['approved_for_eligibility_release'] is False for j in report['review_jobs'])
    assert not report['knowledge_base_modified'] and not report['prolog_eligibility_executed']


def test_report_determinism_and_source_integrity():
    paths = [ROOT / 'data/verified/scholarships.json', ROOT / 'reports/requirement_reviews.json']
    before = [p.read_bytes() for p in paths]
    a = run()
    assert a == run()
    assert [p.read_bytes() for p in paths] == before
    assert len({j['finding_id'] for j in a['review_jobs']}) == a['finding_count']


def test_synthetic_closed_cycle_not_filtered_or_marked_ineligible():
    review = copy.deepcopy(REVIEW)
    review['application_cycle'] = '2020/2021 (closed)'
    result = make(review=review)
    assert len(result['review_jobs']) == 1
    assert not result['expired_scholarships_excluded']
    assert 'eligibility_result' not in result['review_jobs'][0]


def test_unmapped_finding_is_not_promoted_to_rule():
    data = make()
    job = data['review_jobs'][0]
    assert job['next_review_action'] == 'review_requirement_scope_and_map_to_dsl'
    assert not job['approved_for_eligibility_release']
    assert data['rows'][0]['claim_count'] == 0


def test_missing_or_unowned_source_flagged():
    review = copy.deepcopy(REVIEW)
    review['research_findings'][0]['source_ids'] = ['unknown']
    job = make(review=review)['review_jobs'][0]
    assert 'source_id_not_registered' in job['blocking_issues']
    assert 'source_not_owned_by_scholarship' in job['blocking_issues']


def test_unknown_cycle_is_flagged_not_guessed():
    review = copy.deepcopy(REVIEW)
    review['application_cycle'] = 'Not verified; check scholarship-specific intake'
    data = make(review=review)
    assert data['cycle_scope_review_needed_count'] == 1
    assert 'application_cycle_not_precise' in data['review_jobs'][0]['blocking_issues']


def test_unsupported_mapping_claim_does_not_prove_match():
    review = copy.deepcopy(REVIEW)
    review['research_findings'][0]['mapping_status'] = 'fully_mapped'
    job = make(review=review)['review_jobs'][0]
    assert 'mapping_asserted_without_valid_claim_link' in job['blocking_issues']
    assert job['approved_for_eligibility_release'] is False


def test_duplicate_findings_flagged_not_dropped():
    review = copy.deepcopy(REVIEW)
    review['research_findings'].append(copy.deepcopy(FINDING))
    data = make(review=review)
    assert data['finding_count'] == 2
    assert all('duplicate_finding_identity' in j['blocking_issues'] for j in data['review_jobs'])


def test_noneligibility_finding_not_silently_made_hard_rule():
    review = copy.deepcopy(REVIEW)
    review['research_findings'][0]['kind'] = 'funding'
    job = make(review=review)['review_jobs'][0]
    assert job['next_review_action'] == 'review_noneligibility_classification'


def test_orphan_review_or_duplicate_catalog_rejected():
    with pytest.raises(ValueError):
        build([AWARD, AWARD], SOURCES, {'sample': REVIEW}, {'rows': []})
    with pytest.raises(ValueError):
        build([AWARD], SOURCES, {'missing': REVIEW}, {'rows': []})


def test_stale_or_incomplete_staging_rejected():
    with pytest.raises(ValueError):
        build([AWARD], SOURCES, {'sample': REVIEW}, {'rows': []})
