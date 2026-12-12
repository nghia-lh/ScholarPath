"""Official NUS Computing 2026/27 full-time course fact belongs in Prolog.

The source-verified programme can supply the route fact, but only SWI-Prolog
may decide its truth and return a bounded policy verdict. No wider release.
"""
from __future__ import annotations

import pytest

from backend.app import nus_bounded_initial_release as nus
from backend.app.nus_asean_programme_context import VERIFIED_NUS_PHD_PROGRAMMES


@pytest.mark.parametrize("sid", list(nus.POLICIES))
@pytest.mark.parametrize("selected", list(VERIFIED_NUS_PHD_PROGRAMMES))
def test_full_time_programme_is_a_source_traced_prolog_condition(sid, selected, monkeypatch):
    def inspect_rules(rules, facts, resolver, sources):
        expected_source = VERIFIED_NUS_PHD_PROGRAMMES[selected][0]
        assert rules[-2] == {
            'id': nus.FULL_TIME_RULE_ID,
            'kind': 'mandatory', 'family': 'degree_and_study_mode',
            'field': 'is_full_time_study', 'operator': 'equals',
            'expected': True, 'source_ids': [expected_source],
            'verified': True,
            'evidence_locator': 'NUS Computing PhD > Structure of Programme',
            'evidence_excerpt': nus.FULL_TIME_OFFICIAL_EXCERPT,
        }
        assert expected_source in sources
        assert facts['is_full_time_study'] is True
        assert rules[-1]['id'] == nus.PROGRAMME_IDENTITY_RULE_ID
        assert rules[-1]['field'] == 'selected_verified_programme_id'
        assert rules[-1]['expected'] == selected
        assert rules[-1]['source_ids'] == [expected_source]
        assert len(rules) == len(nus.POLICIES[sid]['ids']) + 2
        # Build a structurally valid *unknown* explanation, not a fabricated
        # status-only tree. Batch 248 verifies that follow-ups are traceable
        # exclusively to intact Prolog explanations.
        def unknown_tree(rule):
            operator = rule.get('operator')
            value = {'status': 'unknown', 'operator': operator}
            if operator == 'not':
                value['children'] = [unknown_tree(rule['rule'])]
            elif operator in ('all', 'any', 'at_least'):
                value['children'] = [unknown_tree(r) for r in rule['rules']]
            elif operator == 'conditional':
                value['children'] = [unknown_tree(rule['condition']), unknown_tree(rule['rule'])]
                value['applicability'] = 'unknown'
            else:
                value['field'] = rule['field']
            return value
        return {'reasoning_engine': 'swi_prolog', 'status': 'unknown',
                'conditions': [unknown_tree(r) for r in rules]}

    monkeypatch.setattr(nus, 'evaluate_verified_tree', inspect_rules)
    profile = {
        'nationality': 'Vietnam', 'degree_level': 'phd',
        'nus_entry_cycle': '2026/27',
        'selected_verified_programme_id': selected,
    }
    result = nus.evaluate_nus_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['evaluation_performed'] is True
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert result['catalog_wide_release'] is False
    assert result['programme_condition_source_id'] == VERIFIED_NUS_PHD_PROGRAMMES[selected][0]


@pytest.mark.parametrize("sid", list(nus.POLICIES))
def test_declared_part_time_does_not_leak_into_full_time_prolog_leaf(sid, monkeypatch):
    def must_not_run(*args, **kwargs):
        raise AssertionError('contradictory route must stay outside signed-off scope')
    monkeypatch.setattr(nus, 'evaluate_verified_tree', must_not_run)
    profile = {
        'nationality': 'Vietnam', 'degree_level': 'phd',
        'nus_entry_cycle': '2026/27',
        'selected_verified_programme_id': 'nus_computing_phd_computer_science_2026_27',
        'is_full_time_study': False,
    }
    result = nus.evaluate_nus_bounded_initial(sid, profile)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
