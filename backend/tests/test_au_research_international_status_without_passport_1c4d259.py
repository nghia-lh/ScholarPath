"""Australian bounded scholarship screens must not demand a nationality field.

University pages expressly include international applicants; the eligible
applicant *category*, not citizenship, is the reviewed Prolog criterion.
These tests mock only the unavailable Prolog bridge when testing Python scope;
Mac SWI-Prolog regression remains the authoritative integration acceptance.
"""
from unittest.mock import patch
import pytest

from backend.app import research_it_2027_initial_release as route


@pytest.mark.parametrize('sid', [route.MONASH, route.MELBOURNE])
def test_missing_nationality_reaches_existing_prolog_route(sid):
    p = route.POLICIES[sid]
    profile = {
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': p['programme_id'],
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'research_campus': p['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'is_international_student': True,
        # Intentionally no nationality: official MGS/Melbourne scholarship
        # offers this international route without a nationality whitelist.
    }
    calls = []

    def fake_bridge(rules, facts, accessor, source_ids):
        calls.append((rules, facts, source_ids))
        return {'reasoning_engine': 'swi_prolog', 'status': 'unknown',
                'conditions': [{'id': rule.get('id', 'compound_route'), 'status': 'unknown'} for rule in rules]}

    # Follow-up normalization is independently tested elsewhere; this test
    # isolates scope admission and the verified Prolog bridge hand-off.
    with patch.object(route, 'evaluate_verified_tree', side_effect=fake_bridge), \
         patch('backend.app.scholarship_followup_service.bounded_prolog_unresolved_inputs', return_value=[]):
        result = route.evaluate_research_it_bounded_initial(sid, profile)
    assert len(calls) == 1
    rules, facts, sources = calls[0]
    assert facts['is_international_student'] is True
    assert 'nationality' not in facts
    assert any(r['field'] == 'is_international_student' for r in rules)
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['evaluation_performed'] is True
    assert result['status'] == 'unknown'  # no fabricated positive verdict
    assert result['catalog_wide_release'] is False
    assert result['award_received'] == 'not_determined'
    assert result['official_scholarship_url'] == p['scholarship_url']


@pytest.mark.parametrize('sid', [route.MONASH, route.MELBOURNE])
def test_domestic_claim_without_nationality_stays_outside_international_bounded_scope(sid):
    p = route.POLICIES[sid]
    profile = {
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': p['programme_id'],
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'research_campus': p['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'is_international_student': False,
    }
    with patch.object(route, 'evaluate_verified_tree', side_effect=AssertionError('should not run')):
        result = route.evaluate_research_it_bounded_initial(sid, profile)
    assert result['evaluation_performed'] is False
    assert result['reason'] == 'domestic_applicant_outside_international_bounded_review'
    assert result['status'] == 'unknown'  # not an actual scholarship disqualification
