"""Catalog-wide staging and fail-closed evidence-link checks; never decide eligibility."""
import copy
import json
from pathlib import Path

import pytest

from scripts.stage_reviewed_requirement_trees_1c4d22 import build, run

ROOT = Path(__file__).resolve().parents[2]
AWARD = {'id': 'fixture', 'source_ids': ['src']}
SOURCES = [{'id': 'src', 'url': 'https://example.invalid/source'}]
CLAIM = {'id': 'r1', 'kind': 'mandatory', 'family': 'academic_grade',
         'field': 'gpa', 'operator': 'minimum', 'expected': 3.0, 'scale': '4.0',
         'source_ids': ['src'], 'evidence_locator': 'section A', 'evidence_reviewed': True}
REVIEW = {'application_cycle': 'fixture cycle', 'reviewer_signoff': 'fixture reviewer',
          'requirements': [CLAIM], 'research_findings': [],
          'mandatory_requirements_exhaustive': False, 'exceptions_reviewed': False,
          'programme_routes_reviewed': False, 'cycle_evidence_reviewed': False,
          'unresolved_mandatory_requirements': ['unverified exclusion']}


def test_all_real_awards_present_once_and_no_release():
    rows = run()['rows']
    catalog = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    assert {r['scholarship_id'] for r in rows} == {s['id'] for s in catalog}
    assert len(rows) == len(catalog)
    assert all(r['can_release'] is False for r in rows)


def test_real_catalog_does_not_mutate():
    paths = [ROOT / 'data/verified/scholarships.json', ROOT / 'reports/requirement_reviews.json']
    before = [p.read_bytes() for p in paths]
    first = run()
    assert run() == first
    assert [p.read_bytes() for p in paths] == before
    assert first['prolog_eligibility_executed'] is False


def test_stages_only_reviewed_claims_without_releasing():
    row = build([AWARD], SOURCES, {'fixture': REVIEW})['rows'][0]
    assert len(row['proposed_eligibility_rules']) == 1
    assert row['source_trace'][0]['id'] == 'r1'
    assert 'missing_signoff:exceptions_reviewed' in row['blocking_issues']
    assert not row['can_release']


def test_unmapped_prose_is_not_a_rule():
    review = copy.deepcopy(REVIEW)
    review['research_findings'] = [{'statement': 'GRE required', 'mapping_status': 'unmapped'}]
    row = build([AWARD], SOURCES, {'fixture': review})['rows'][0]
    assert len(row['proposed_eligibility_rules']) == 1
    assert row['finding_links'][0]['pending_human_review']
    assert 'research_findings_not_fully_reconciled' in row['blocking_issues']


def test_false_mapped_assertion_is_flagged():
    review = copy.deepcopy(REVIEW)
    review['research_findings'] = [{'mapping_status': 'fully_mapped', 'source_ids': ['src']}]
    row = build([AWARD], SOURCES, {'fixture': review})['rows'][0]
    assert 'mapped_finding_missing_explicit_existing_requirement_id' in row['finding_links'][0]['problems']


def test_link_source_mismatch_flagged():
    review = copy.deepcopy(REVIEW)
    review['research_findings'] = [{'mapping_status': 'fully_mapped', 'requirement_id': 'r1',
                                    'source_ids': ['different']}]
    row = build([AWARD], SOURCES, {'fixture': review})['rows'][0]
    assert 'finding_claim_source_mismatch' in row['finding_links'][0]['problems']


def test_explicit_matching_link_is_traceable_but_not_release():
    review = copy.deepcopy(REVIEW)
    review['research_findings'] = [{'kind': 'mandatory', 'mapping_status': 'fully_mapped',
                                    'requirement_id': 'r1', 'source_ids': ['src']}]
    row = build([AWARD], SOURCES, {'fixture': review})['rows'][0]
    assert row['finding_links'][0]['link_verified']
    assert not row['finding_links'][0]['pending_human_review']
    assert not row['can_release']


def test_invalid_rule_fails_closed_without_partial_tree():
    review = copy.deepcopy(REVIEW)
    review['requirements'].append(dict(CLAIM, id='r2', field='not_a_real_field'))
    row = build([AWARD], SOURCES, {'fixture': review})['rows'][0]
    assert row['status'] == 'invalid_review'
    assert row['proposed_eligibility_rules'] == []
    assert row['source_trace'] == []


def test_duplicate_awards_and_orphan_reviews_rejected():
    with pytest.raises(ValueError):
        build([AWARD, AWARD], SOURCES, {'fixture': REVIEW})
    with pytest.raises(ValueError):
        build([AWARD], SOURCES, {'unknown': REVIEW})


def test_missing_review_is_not_eligible():
    row = build([AWARD], SOURCES, {})['rows'][0]
    assert row['status'] == 'no_review'
    assert row['proposed_eligibility_rules'] == []
    assert not row['can_release']


def test_staging_lists_evidence_gate_blockers_even_when_signoffs_present():
    """The reviewer must see missing evidence, not a misleading clean report."""
    review = copy.deepcopy(REVIEW)
    for key in ('mandatory_requirements_exhaustive', 'exceptions_reviewed',
                'programme_routes_reviewed', 'cycle_evidence_reviewed'):
        review[key] = True
    review['unresolved_mandatory_requirements'] = []
    row = build([AWARD], SOURCES, {'fixture': review})['rows'][0]
    assert row['status'] == 'incomplete_review'
    assert any(issue.startswith('evidence:') for issue in row['blocking_issues'])
    assert row['can_release'] is False


def test_staging_flags_no_atomic_rules_despite_all_signoffs():
    review = copy.deepcopy(REVIEW)
    review['requirements'] = []
    review['unresolved_mandatory_requirements'] = []
    for key in ('mandatory_requirements_exhaustive', 'exceptions_reviewed',
                'programme_routes_reviewed', 'cycle_evidence_reviewed'):
        review[key] = True
    row = build([AWARD], SOURCES, {'fixture': review})['rows'][0]
    assert row['status'] == 'incomplete_review'
    assert 'no_staged_atomic_requirements' in row['blocking_issues']
