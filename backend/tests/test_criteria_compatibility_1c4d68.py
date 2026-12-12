"""Batch 68: compatibility audit must never become a second eligibility engine."""
from __future__ import annotations

from copy import deepcopy

from scripts.audit_eligibility_readiness import (
    _criterion_contract, _pending_criterion_contract, _pending_research_findings, inventory,
)


def _rule(field='gpa', **kwargs):
    return {
        'id': 'synthetic', 'family': 'academic_grade', 'field': field,
        'operator': 'minimum', 'expected': 3.2, 'scale': '4.0',
        'source_ids': ['synthetic_source'], **kwargs,
    }


def test_gpa_with_exact_scale_supports_existing_schema_only():
    result = _criterion_contract(_rule())
    assert result['backend_contract'] == 'supported'
    assert result['input_stage'] == 'basic_profile'
    assert result['ui_field_rendering_verified'] is False
    assert result['prolog_result_verified_by_this_audit'] is False


def test_invalid_gpa_scale_cannot_pass_backend_contract():
    rule = _rule()
    rule.pop('scale')
    assert _criterion_contract(rule)['backend_contract'] == 'blocked'


def test_unknown_field_is_never_treated_as_supported():
    rule = _rule(field='unimplemented_special_requirement')
    result = _criterion_contract(rule)
    assert result['backend_contract'] == 'blocked'
    assert 'profile_field_not_registered' in result['issues']


def test_specialized_academic_field_has_required_exact_parameters():
    base = _rule(field='subject_gpa')
    assert _criterion_contract(base)['backend_contract'] == 'blocked'
    base.update(subject_code='CS', credit_system='ECTS',
                calculation_method='credit_weighted_mean')
    result = _criterion_contract(base)
    assert result['backend_contract'] == 'supported'
    assert result['input_stage'] == 'specialized_followup'


def test_pending_observation_is_never_made_into_a_rule():
    missing = _pending_criterion_contract({'index': 3, 'key': 'unknown_policy',
                                          'family': 'other_mandatory'})
    assert missing['status'] == 'unknown_field_needs_human_mapping'
    assert missing['unverified_not_a_prolog_rule'] is True
    explicit = _pending_criterion_contract({'index': 3, 'field': 'nationality'})
    assert explicit['status'] == 'explicit_field_needs_rule_and_evidence_review'
    assert explicit['unverified_not_a_prolog_rule'] is True


def test_full_catalog_preserved_and_no_release_granted():
    before = inventory()
    after = inventory()
    assert before == after
    assert before['scholarships'] == 54
    assert before['completion_claim'] == 'NOT_VERIFIED_FOR_ANY_SCHOLARSHIP'
    assert before['eligibility_automation_activated'] is False
    summary = before['criteria_compatibility_summary']
    assert summary['staged_backend_contract_supported'] + summary['staged_backend_contract_blocked'] == before['staged_atomic_leaf_count']
    assert summary['unmapped_mandatory_findings'] == before['pending_mandatory_finding_count']
    assert summary['ui_rendering_verified'] is False
    assert summary['complete_eligibility_coverage_verified'] is False
    assert all(r['criterion_compatibility']['frontend_coverage_not_verified'] for r in before['rows'])


def test_historical_and_staged_fulbright_remain_in_audit():
    rows = {r['id']: r for r in inventory()['rows']}
    assert 'fulbright_vietnamese_student_program' in rows
    assert 'daad_epos' in rows
    assert rows['fulbright_vietnamese_student_program']['staged_atomic_leaf_count'] >= 12
    assert rows['fulbright_vietnamese_student_program']['criterion_compatibility']['scholarship_specific_policy_exhaustiveness_not_verified']


def test_explicit_pending_field_survives_inventory_pipeline():
    findings = _pending_research_findings({
        'research_findings': [
            {'kind': 'mandatory', 'key': 'major_grades',
             'field': 'subject_gpa', 'family': 'academic_grade'},
            {'kind': 'mandatory', 'key': 'unmapped_requirement',
             'family': 'unclassified'},
            {'kind': 'mandatory', 'key': 'staged',
             'field': 'gpa', 'mapping_status': 'staged_verified_rule'},
        ]
    })
    assert len(findings) == 3
    assert findings[2]['mapping_claim_not_reconciled'] is True
    assert findings[0]['field'] == 'subject_gpa'
    assert _pending_criterion_contract(findings[0])['status'] == (
        'explicit_field_needs_rule_and_evidence_review'
    )
    assert findings[1]['field'] is None
    assert _pending_criterion_contract(findings[1])['status'] == (
        'unknown_field_needs_human_mapping'
    )


def test_readiness_summary_is_read_only_and_consistent():
    result = inventory()
    stats = result['criteria_compatibility_summary']
    assert stats['staged_backend_contract_supported'] + stats['staged_backend_contract_blocked'] == result['staged_atomic_leaf_count']
    assert result['eligibility_automation_activated'] is False
