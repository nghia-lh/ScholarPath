"""Ensure NUS/Australian bounded follow-up facts come only from the Prolog explanation.

No fabricated criterion truth, automatic scholarship release or document workflow.
"""
import pytest

from backend.app.scholarship_followup_service import bounded_prolog_unresolved_inputs


def test_only_unresolved_source_backed_prolog_fields_are_reported():
    rules = [
        {'field': 'degree_level', 'operator': 'equals', 'expected': 'phd',
         'source_ids': ['official_programme']},
        {'field': 'has_nus_research_upper_honours_or_equivalent',
         'operator': 'equals', 'expected': True,
         'source_ids': ['official_scholarship'],
         'evidence_locator': 'Official degree equivalence requirement'},
        {'field': 'is_full_time_study', 'operator': 'equals', 'expected': True,
         'source_ids': ['official_programme']},
    ]
    explanations = [
        {'field': 'degree_level', 'operator': 'equals', 'status': 'satisfied'},
        {'field': 'has_nus_research_upper_honours_or_equivalent', 'operator': 'equals',
         'status': 'unknown'},
        {'field': 'is_full_time_study', 'operator': 'equals', 'status': 'satisfied'},
    ]
    assert bounded_prolog_unresolved_inputs(rules, explanations) == [{
        'field': 'has_nus_research_upper_honours_or_equivalent',
        'source_ids': ['official_scholarship'],
        'evidence_locator': 'Official degree equivalence requirement',
        'reason': 'prolog_condition_unknown',
    }]
    assert bounded_prolog_unresolved_inputs(rules, [
        {**item, 'status': 'satisfied'} for item in explanations
    ]) == []


def test_unresolved_group_respects_prolog_status_and_deduplicates():
    rule = {'operator': 'any', 'rules': [
        {'field': 'research_award_A', 'operator': 'equals', 'source_ids': ['official_A']},
        {'field': 'research_award_A', 'operator': 'equals', 'source_ids': ['official_A']},
    ]}
    unknown_tree = {'operator': 'any', 'status': 'unknown', 'children': [
        {'field': 'research_award_A', 'operator': 'equals', 'status': 'unknown'},
        {'field': 'research_award_A', 'operator': 'equals', 'status': 'unknown'},
    ]}
    assert len(bounded_prolog_unresolved_inputs([rule], [unknown_tree])) == 1
    satisfied_tree = {**unknown_tree, 'status': 'satisfied'}
    assert bounded_prolog_unresolved_inputs([rule], [satisfied_tree]) == []


def test_never_infer_followups_from_mismatched_prolog_tree():
    rule = {'field': 'has_nus_research_upper_honours_or_equivalent',
            'operator': 'equals', 'source_ids': ['official']}
    with pytest.raises(ValueError, match='mismatched'):
        bounded_prolog_unresolved_inputs([rule], [{
            'field': 'unrelated', 'operator': 'equals', 'status': 'unknown',
        }])
    with pytest.raises(ValueError, match='mismatched'):
        bounded_prolog_unresolved_inputs([rule], [])


def test_no_unreleased_policy_is_activated_by_followup_helper():
    """The helper accepts only pre-evaluated rule/explanation, no scholarship ID."""
    rules = [{'field': 'is_international_student', 'operator': 'equals',
              'source_ids': ['official']}]
    tree = [{'field': 'is_international_student', 'operator': 'equals',
             'status': 'unknown'}]
    result = bounded_prolog_unresolved_inputs(rules, tree)
    assert result[0]['field'] == 'is_international_student'
    assert 'eligibility' not in result[0]
    assert 'award_received' not in result[0]
