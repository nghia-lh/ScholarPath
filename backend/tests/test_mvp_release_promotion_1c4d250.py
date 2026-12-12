"""Real release transitions only after evidence-gated SWI-Prolog outcomes.

No real scholarship is promoted here: simulated policy gate transitions check
that neither the aggregation nor the CLI can lock release counts to 10+5.
"""
from __future__ import annotations

import copy

import pytest

from backend.app import verified_catalog
from backend.app import all_scholarships_service as service
from scripts.demo_mvp_prolog_1c4d235 import assert_mvp_prolog_provenance

RESEARCH = (
    'oxford_clarendon_scholarship',
    'nus_research_scholarship',
    'nus_asean_research_scholarship',
    'monash_graduate_scholarship',
    'melbourne_graduate_research_2026_review',
)


@pytest.mark.parametrize('promoted', RESEARCH)
def test_promotion_supersedes_bounded_in_focused_mvp(monkeypatch, promoted):
    original = verified_catalog.get_verified_scholarships
    def catalog():
        rows = copy.deepcopy(original())
        item = next(r for r in rows if r['id'] == promoted)
        item['verification']['eligibility_automation_ready'] = True
        return rows
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', catalog)

    def signed_prolog(item, profile, kind, *, sources=None):
        if item['id'] == promoted:
            return {'target_id': promoted, 'evaluation_performed': True,
                    'status': 'satisfied', 'reasoning_engine': 'swi_prolog',
                    'evidence_audit': {'evidence_status': 'ready'},
                    'conditions': [{'id': 'simulated_prolog_evidence_leaf'}]}
        return {'target_id': item['id'], 'evaluation_performed': False, 'status': 'unknown'}
    monkeypatch.setattr(service, 'evaluate_documented_target', signed_prolog)
    output = service.screen_focused_mvp({})
    assert output['screened_count'] == 15
    assert output['released_catalog_wide_initial_policies_count'] == 11
    assert output['released_bounded_initial_policies_count'] == 4
    assert output['released_initial_policy_scopes_count'] == 15
    promoted_row = next(r for r in output['results'] if r['target_id'] == promoted)
    assert promoted_row['status'] == 'eligible'
    assert 'bounded_initial_scheme_eligibility' not in promoted_row
    assert promoted not in {r['scholarship_id'] for r in output['bounded_releases']}
    assert_mvp_prolog_provenance(output)


def test_provenance_rejects_double_counted_bounded_policy():
    result = {'screened_count': 15,
              'released_catalog_wide_initial_policies_count': 11,
              'released_bounded_initial_policies_count': 4,
              'released_initial_policy_scopes_count': 15,
              'bounded_releases': [{'scholarship_id': f'sid_{n}'} for n in range(4)],
              'results': [
                  {'target_id': f'sid_{n}', 'status': 'unknown',
                   'evaluation_performed': False,
                   'bounded_initial_scheme_eligibility': {
                       'catalog_wide_release': False, 'status': 'unknown',
                       'evaluation_performed': False, 'reasoning_engine': 'not_evaluated'
                   }} if n < 4 else
                  {'target_id': f'sid_{n}', 'status': 'eligible',
                   'evaluation_performed': True,
                   'reasoning_engine': 'swi_prolog', 'conditions': [{'id': 'test'}]}
                  for n in range(15)]}
    assert_mvp_prolog_provenance(result)
    result['results'][4]['bounded_initial_scheme_eligibility'] = result['results'][0]['bounded_initial_scheme_eligibility']
    with pytest.raises(RuntimeError, match='leaked'):
        assert_mvp_prolog_provenance(result)


def test_provenance_rejects_unsubstantiated_promotion():
    result = {'screened_count': 15,
              'released_catalog_wide_initial_policies_count': 15,
              'released_bounded_initial_policies_count': 0,
              'released_initial_policy_scopes_count': 15,
              'bounded_releases': [],
              'results': [
                  {'target_id': f'sid_{n}', 'status': 'eligible', 'evaluation_performed': True,
                   'reasoning_engine': 'python', 'conditions': [{'id': 'test'}]}
                  for n in range(15)]}
    with pytest.raises(RuntimeError, match='provenance'):
        assert_mvp_prolog_provenance(result)


@pytest.mark.parametrize('promoted', RESEARCH)
def test_release_flag_without_prolog_proof_fails_closed(monkeypatch, promoted):
    """Changing a metadata bit is never sufficient to claim scholarship release."""
    original = verified_catalog.get_verified_scholarships
    def forged_catalog():
        rows = copy.deepcopy(original())
        next(row for row in rows if row['id'] == promoted)['verification'][
            'eligibility_automation_ready'] = True
        return rows
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', forged_catalog)
    def missing_prolog(item, profile, kind, *, sources=None):
        return {'target_id': item['id'], 'status': 'unknown',
                'evaluation_performed': False, 'reasoning_engine': 'not_evaluated'}
    monkeypatch.setattr(service, 'evaluate_documented_target', missing_prolog)
    with pytest.raises(RuntimeError, match='release flag without evidence-ready SWI-Prolog'):
        service.screen_focused_mvp({})


@pytest.mark.parametrize('promoted', RESEARCH)
def test_false_prolog_promotion_requires_ready_evidence(monkeypatch, promoted):
    """The engine name is insufficient when the policy evidence gate did not pass."""
    original = verified_catalog.get_verified_scholarships
    def catalog():
        rows = copy.deepcopy(original())
        next(row for row in rows if row['id'] == promoted)['verification'][
            'eligibility_automation_ready'] = True
        return rows
    monkeypatch.setattr(verified_catalog, 'get_verified_scholarships', catalog)
    def forged_evaluation(item, profile, kind, *, sources=None):
        if item['id'] == promoted:
            return {'target_id': item['id'], 'status': 'satisfied',
                    'reasoning_engine': 'swi_prolog', 'evaluation_performed': True,
                    'evidence_audit': {'evidence_status': 'incomplete'}}
        return {'target_id': item['id'], 'status': 'unknown',
                'evaluation_performed': False}
    monkeypatch.setattr(service, 'evaluate_documented_target', forged_evaluation)
    with pytest.raises(RuntimeError, match='ready evidence and SWI-Prolog'):
        service.screen_focused_mvp({})
