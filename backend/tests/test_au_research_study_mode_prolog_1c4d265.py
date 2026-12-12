"""Full-time course route belongs to bounded SWI-Prolog, not scholarship-wide policy.

No generic MGS/Melbourne full-time exclusion is asserted. The selected IT PhD
course's published mode is separately checked and cited as a programme fact.
"""
from unittest.mock import patch
import pytest
from backend.app import research_it_2027_initial_release as m
from backend.app import verified_catalog
from backend.app.source_evidence import audit_target_evidence


@pytest.mark.parametrize('sid', [m.MONASH, m.MELBOURNE])
def test_official_course_mode_has_reviewed_provenance(sid):
    rule = m._verified_full_time_course_rule(sid)
    p = m.POLICIES[sid]
    assert rule['field'] == 'is_full_time_study'
    assert rule['operator'] == 'equals' and rule['expected'] is True
    assert rule['source_ids'] == [p['programme_source_id']]
    assert rule['family'] == 'verified_selected_programme_study_mode'
    assert rule['evidence_reviewed'] is True
    assert 'full time' in rule['evidence_excerpt'].lower()
    evidence = audit_target_evidence({
        'id': sid,
        'verification': {'requirements_complete': True, 'eligibility_automation_ready': True},
        'eligibility_rules': [rule],
    }, verified_catalog.get_verified_sources())
    assert evidence['evidence_status'] == 'ready'
    assert m.bounded_research_it_scope_info(sid)['bounded_prolog_condition_count'] == 6


@pytest.mark.parametrize('sid', [m.MONASH, m.MELBOURNE])
def test_explicit_full_time_mode_is_passed_as_a_prolog_fact(sid):
    p = m.POLICIES[sid]
    profile = {
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': p['programme_id'],
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'research_campus': p['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'is_international_student': True,
    }
    seen = []
    def bridge(rules, facts, accessor, sources):
        seen.append((rules, facts, sources))
        return {
            'reasoning_engine': 'swi_prolog', 'status': 'unknown',
            'conditions': [{'id': r.get('id', 'compound_route'), 'status': 'unknown'} for r in rules],
        }
    with patch.object(m, 'evaluate_verified_tree', side_effect=bridge), patch(
        'backend.app.scholarship_followup_service.bounded_prolog_unresolved_inputs',
        return_value=[],
    ):
        response = m.evaluate_research_it_bounded_initial(sid, profile)
    assert len(seen) == 1
    rules, facts, source_ids = seen[0]
    assert len(rules) == 6
    assert facts['is_full_time_study'] is True
    assert rules[-1]['field'] == 'is_full_time_study'
    assert p['programme_source_id'] in source_ids
    assert response['status'] == 'unknown'
    assert response['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert response['checked_requirement_count'] == 6
    assert response['catalog_wide_release'] is False


@pytest.mark.parametrize('sid', [m.MONASH, m.MELBOURNE])
def test_explicit_conflicting_full_time_never_overwritten(sid):
    p = m.POLICIES[sid]
    profile = {
        'research_entry_cycle': '2027',
        'selected_verified_programme_id': p['programme_id'],
        'degree_level': 'phd', 'research_study_mode': 'full_time',
        'research_campus': p['course_campus'],
        'is_currently_enrolled_research': False,
        'is_deferred_research': False,
        'is_international_student': True,
        'is_full_time_study': False,
    }
    with patch.object(m, 'evaluate_verified_tree', side_effect=AssertionError('no bridge')):
        response = m.evaluate_research_it_bounded_initial(sid, profile)
    assert response['status'] == 'unknown'
    assert response['evaluation_performed'] is False


@pytest.mark.parametrize('sid', [m.MONASH, m.MELBOURNE])
def test_official_course_mode_source_tamper_fails_closed(monkeypatch, sid):
    old = verified_catalog.get_verified_sources
    sources = [dict(r) for r in old()]
    for row in sources:
        if row['id'] == m.POLICIES[sid]['programme_source_id']:
            row['url'] = 'https://invalid.example/replaced-course'
    monkeypatch.setattr(verified_catalog, 'get_verified_sources', lambda: sources)
    with pytest.raises(RuntimeError):
        m._verified_full_time_course_rule(sid)
