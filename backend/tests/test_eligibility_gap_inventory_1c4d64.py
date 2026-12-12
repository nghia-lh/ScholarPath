"""Batch 64: gap inventory is a non-decision support for human rule reviewers."""
from __future__ import annotations

import copy

import pytest

from scripts.audit_eligibility_readiness import (
    _evidence_claim_issues, _leaves, _pending_research_findings, inventory,
)


def test_nested_claims_count_only_atoms():
    node = {'operator': 'all', 'rules': [
        {'operator': 'not', 'rule': {'operator': 'equals', 'field': 'dual_citizen'}},
        {'operator': 'conditional', 'condition': {'operator': 'equals', 'field': 'degree'},
         'rule': {'operator': 'at_least', 'count': 1, 'rules': [
             {'operator': 'minimum', 'field': 'gpa'},
             {'operator': 'minimum', 'field': 'language'},
         ]}},
    ]}
    assert [x['field'] for x in _leaves(node)] == [
        'dual_citizen', 'degree', 'gpa', 'language',
    ]


def test_invalid_groups_fail_closed():
    with pytest.raises(ValueError):
        list(_leaves({'operator': 'any', 'rules': []}))
    with pytest.raises(ValueError):
        list(_leaves({'operator': 'conditional', 'rule': {}}))


def test_missing_evidence_is_reported_but_never_inferred():
    claims = [{'operator': 'minimum', 'field': 'gpa', 'id': 'r1', 'family': 'academic_grade',
               'evidence_locator': 'loc', 'evidence_reviewed': True}]
    result = _evidence_claim_issues(claims)
    assert result == [{'claim_index': 0, 'claim_id': 'r1', 'problem': 'missing_evidence_excerpt'}]


def test_unmapped_mandatory_findings_are_review_tasks_not_rules():
    review = {'research_findings': [
        {'kind': 'mandatory', 'mapping_status': 'unmapped', 'key': 'needs_review'},
        {'kind': 'mandatory', 'mapping_status': 'staged_verified_nationality', 'key': 'staged'},
        {'kind': 'competitive', 'mapping_status': 'unmapped', 'key': 'preference'},
        {'kind': 'retention', 'mapping_status': 'unmapped', 'key': 'retention'},
    ]}
    data = _pending_research_findings(review)
    assert len(data) == 2 and {row['key'] for row in data} == {'needs_review', 'staged'}
    assert next(row for row in data if row['key'] == 'staged')['mapping_claim_not_reconciled'] is True


def test_inventory_is_read_only_and_does_not_grant_eligibility():
    first = inventory()
    second = inventory()
    assert first == second
    assert first['scope'] == 'inventory_only_no_eligibility_inference'
    assert first['eligibility_automation_activated'] is False
    assert first['source_content_reverified_in_this_run'] is False
    assert first['completion_claim'] == 'NOT_VERIFIED_FOR_ANY_SCHOLARSHIP'
    assert first['human_release_candidates'] == 10
    assert first['scholarships'] == first['review_records'] == 54
    assert len(first['rows']) == 54
    assert sorted(first['review_queue']) == sorted(r['id'] for r in first['rows'])
    assert sum(row['staged_atomic_leaf_count'] for row in first['rows']) == first['staged_atomic_leaf_count']
    assert sum(len(row['pending_mandatory_findings']) for row in first['rows']) == first['pending_mandatory_finding_count']
    assert {row['id'] for row in first['rows'] if row['catalog_automation_flag']} == {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}


def test_cycle_status_never_filters_historical_scholarships():
    data = inventory()
    ids = {r['id'] for r in data['rows']}
    assert 'daad_epos' in ids
    assert 'fulbright_vietnamese_student_program' in ids
    assert 'mext_undergraduate' in ids


def test_action_queue_is_deterministic():
    rows = inventory()['rows']
    expected = sorted(rows, key=lambda r: (-r['staged_atomic_leaf_count'],
                                           r['review_action_count'], r['id']))
    assert inventory()['review_queue'] == [r['id'] for r in expected]


def test_readiness_inventory_does_not_override_evidence_gate_with_signoffs(monkeypatch):
    """All four human flags cannot bypass a missing official evidence excerpt."""
    import scripts.audit_eligibility_readiness as module

    award = {'id': 'synthetic', 'source_ids': ['official']}
    review = {
        'application_cycle': 'synthetic historical cycle',
        'reviewer_signoff': 'synthetic test reviewer',
        'mandatory_requirements_exhaustive': True,
        'exceptions_reviewed': True,
        'programme_routes_reviewed': True,
        'cycle_evidence_reviewed': True,
        'unresolved_mandatory_requirements': [],
        'research_findings': [],
        'requirements': [{
            'id': 'r1', 'kind': 'mandatory', 'family': 'academic_grade',
            'field': 'gpa', 'operator': 'minimum', 'expected': 3.0, 'scale': '4.0',
            'source_ids': ['official'], 'evidence_reviewed': True,
            'evidence_locator': 'Section A',
            # Deliberately missing evidence_excerpt.
        }],
    }
    data = {
        'data/verified/scholarships.json': [award],
        'data/verified/sources.json': [{'id': 'official', 'url': 'https://example.invalid'}],
        'reports/requirement_reviews.json': {'synthetic': review},
        'data/verified/gpa_reference_rules.json': [],
    }
    monkeypatch.setattr(module, '_read', lambda path: data[path])
    result = module.inventory()
    row = result['rows'][0]
    assert row['missing_attestations'] == []
    assert row['unresolved_mandatory_count'] == 0
    assert row['canonical_normalizer_status'] == 'incomplete_review'
    assert row['candidate_for_human_release_review'] is False
    assert result['human_release_candidates'] == 0
    assert row['normalization_issues']


def test_inventory_reconciliation_uses_same_link_checks_as_normalizer():
    review = {'requirements': [{'id': 'r1', 'source_ids': ['s1']}],
              'research_findings': [{'kind': 'mandatory',
                                     'mapping_status': 'fully_mapped',
                                     'requirement_id': 'r1', 'source_ids': []}]}
    pending = _pending_research_findings(review)
    assert len(pending) == 1
    assert 'finding_claim_source_mismatch' in pending[0]['reconciliation_issues']
    review['research_findings'][0]['source_ids'] = ['s1']
    assert _pending_research_findings(review) == []
