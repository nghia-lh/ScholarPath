"""Oxford 2027/28: verified source boundaries + explanation-derived user facts.

These are *not* global scholarship releases, admission decisions or award promises.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
from unittest.mock import patch

import pytest

from backend.app.oxford_route_what_if import compare_oxford_course_choices
from backend.app.oxford_clarendon_route_preview import preview_oxford_verified_course_initial_scope
from backend.app.requirement_normalizer import normalize_review
from scripts import audit_research_release_candidates_1c4d198 as audit_module

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'
BASE = {
    'degree_level': 'phd', 'oxford_entry_cycle': '2027/28',
    'has_deferred_graduate_offer': False, 'is_continuing_same_degree': False,
    'oxford_application_submitted_at': '2026-12-01T10:00:00Z',
}


def test_manual_official_four_course_recheck_integrity_is_distinct_from_release():
    out = audit_module.audit()
    ox = out['targets'][SID]
    assert ox['official_four_route_manual_recheck'] == {
        'source_registry_consistent': True, 'route_count': 4,
        'manual_review_only_no_runtime_fetch': True, 'eligibility_release_allowed': False,
    }
    assert ox['review_flags']['automated_eligibility_allowed'] is False
    assert out['blocker_summary']['source_content_rechecked_live'] is False
    assert out['no_release_performed'] is True


@pytest.mark.parametrize('field,value', [
    ('deadline_local', '2027-01-08T12:00'),
    ('source_id', 'src_oxford_dphil_computer_science_2027_28'),
    ('entry_cycle', '2028/29'),
    ('official_url', 'https://example.invalid'),
])
def test_recheck_fails_closed_on_modified_evidence(monkeypatch, field, value):
    original = Path.read_text

    def tampered(path, *args, **kwargs):
        content = original(path, *args, **kwargs)
        if str(path).endswith('reports/requirement_reviews.json'):
            d = json.loads(content)
            d[SID]['policy_family_reviews']['oxford_2027_28_official_route_recheck_1c4d209']['route_facts'][2][field] = value
            return json.dumps(d)
        return content

    monkeypatch.setattr(Path, 'read_text', tampered)
    with pytest.raises(ValueError, match='Oxford 2027/28 four-course official source recheck mismatch'):
        audit_module.audit()


def test_mismatched_prolog_explanations_fail_closed_without_invented_questions():
    from backend.app import verified_catalog
    award = next(x for x in verified_catalog.get_verified_scholarships() if x['id'] == SID)
    sources = verified_catalog.get_verified_sources()
    review = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())[SID]
    rules = normalize_review(award, review, sources)['proposed_eligibility_rules']
    with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree') as engine:
        engine.return_value = {'reasoning_engine': 'swi_prolog', 'status': 'satisfied', 'conditions': []}
        result = preview_oxford_verified_course_initial_scope(
            award, sources, review, {**BASE, 'preferred_course_code': 'RD_CN1'}, rules,
        )
    assert result['status'] == 'unknown'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['prolog_unresolved_inputs'] == []
    assert result['followup_status'] == 'explanation_unavailable'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_prolog_real_unknown_inputs_drive_exact_oxford_questions():
    profile = {**BASE, 'has_deferred_graduate_offer': None, 'oxford_application_submitted_at': None}
    out = compare_oxford_course_choices(profile, acknowledge_hypothetical=True)
    dphil = next(r for r in out['alternatives'] if r['course_code']=='RD_CN1')
    assert dphil['initial_conditions_status'] == 'unknown'
    assert dphil['reasoning_engine'] == 'swi_prolog'
    assert dphil['followup_status'] == 'needs_input'
    questions = {q['field']:q for q in dphil['prolog_unresolved_inputs']}
    assert set(questions)=={'has_deferred_graduate_offer','oxford_application_submitted_at'}
    assert all(v['input_state']=='missing' for v in questions.values())
    assert all(v['condition_status']=='unknown' for v in questions.values())
    assert dphil['overall_scholarship_eligibility']=='unknown'
    assert dphil['admission_eligibility']=='not_evaluated'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_prolog_invalid_declared_date_is_unresolved_not_missing_or_ineligible():
    profile = {**BASE, 'oxford_application_submitted_at': 'not-a-date'}
    out = compare_oxford_course_choices(profile, acknowledge_hypothetical=True)
    dphil = next(r for r in out['alternatives'] if r['course_code']=='RD_CN1')
    assert dphil['initial_conditions_status']=='unknown'
    assert dphil['followup_status']=='needs_input'
    assert dphil['prolog_unresolved_inputs']==[{
        'field':'oxford_application_submitted_at',
        'input_state':'supplied_but_unresolved',
        'source_ids':['src_oxford_dphil_computer_science_2027_28'],
        'condition_status':'unknown',
    }]


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_prolog_known_violations_do_not_request_more_profile_facts():
    profile={**BASE,'has_deferred_graduate_offer':True,'oxford_application_submitted_at':None}
    out=compare_oxford_course_choices(profile,acknowledge_hypothetical=True)
    dphil=next(r for r in out['alternatives'] if r['course_code']=='RD_CN1')
    assert dphil['initial_conditions_status']=='violated'
    assert dphil['prolog_unresolved_inputs']==[]
    assert dphil['followup_status']=='staged_requirement_violated'
    assert dphil['overall_scholarship_eligibility']=='unknown'
