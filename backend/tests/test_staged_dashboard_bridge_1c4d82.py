"""Protect a dashboard preview contract across all 54 scholarships.

These tests never grant full eligibility; they validate the API shape and
profile facts sent to the already-existing SWI-Prolog staged evaluator.
"""
from __future__ import annotations

from backend.app import verified_partial_preview as preview
from backend.app import verified_catalog
from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _catalog():
    return (verified_catalog.get_verified_scholarships(),
            verified_catalog.get_verified_sources(),
            json.loads((ROOT / 'reports/requirement_reviews.json').read_text(encoding='utf-8')))


def test_staged_comparison_visits_all_54_and_never_releases_eligibility(monkeypatch):
    # Synthetic engine output is deliberately scoped to a test; it cannot be
    # interpreted as a real scholarship decision or external source audit.
    awards, sources, reviews = _catalog()
    called = []

    def fake_prolog(rules, profile, resolver, trusted_sources):
        called.append(tuple(sorted(trusted_sources)))
        return {'reasoning_engine': 'swi_prolog', 'status': 'satisfied', 'conditions': []}

    monkeypatch.setattr(preview, 'evaluate_verified_tree', fake_prolog)
    result = preview.compare_student_to_staged_catalog({'nationality': 'Vietnam'})
    assert result['catalog_count'] == result['selected_count'] == len(awards) == 54
    assert {row['scholarship_id'] for row in result['results']} == {award['id'] for award in awards}
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False
    assert called  # Provenance-gated staged conditions were visited.
    for row in result['results']:
        assert row['overall_scholarship_eligibility'] == 'unknown'
        assert row['eligibility_automation_activated'] is False
        if row['status'] == 'partial_prolog_preview':
            assert row['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'


def test_nus_specialized_yes_no_not_specified_facts_are_distinct():
    awards, sources, reviews = _catalog()
    for sid in ('nus_international_undergraduate', 'nus_asean_undergraduate',
                'nus_science_technology_undergraduate'):
        scholarship = next(s for s in awards if s['id'] == sid)
        rules = normalize_review(scholarship, reviews[sid], sources)['proposed_eligibility_rules']
        transfer = next(rule for rule in rules if rule.get('field') == 'is_transfer_applicant')
        assert get_actual_value({}, transfer) is None
        assert get_actual_value({'is_transfer_applicant': False}, transfer) is False
        assert get_actual_value({'is_transfer_applicant': True}, transfer) is True
        assert get_actual_value({'is_transfer_applicant': 'false'}, transfer) is None


def test_nus_dvm_route_applies_only_to_two_source_reviewed_scholarships():
    awards, sources, reviews = _catalog()
    carrying = []
    for scholarship in awards:
        rules = normalize_review(scholarship, reviews[scholarship['id']], sources)['proposed_eligibility_rules']
        if any(r.get('operator') == 'not' and
               isinstance(r.get('rule'), dict) and
               r['rule'].get('field') == 'is_nus_melbourne_dvm_concurrent_route'
               for r in rules):
            carrying.append(scholarship['id'])
    assert set(carrying) == {'nus_international_undergraduate', 'nus_asean_undergraduate'}
