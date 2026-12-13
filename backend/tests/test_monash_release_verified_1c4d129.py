"""First genuine source-scoped release: Monash 2027 initial eligibility only.

Nothing here equates being eligible for academic-merit consideration with a
scholarship offer. SWI-Prolog must remain the only eligibility inference engine.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil

import pytest
from fastapi.testclient import TestClient

from backend.app import verified_catalog
from backend.app.main import app
from backend.app.requirement_normalizer import normalize_review
from backend.app.source_evidence import audit_target_evidence
from backend.app.verified_evaluation_service import evaluate_documented_target
from backend.app.staged_what_if import compare_verified_what_if
from backend.app.verified_partial_preview import PartialPreviewError
from scripts.demo_prolog_dss import example_profile

ROOT = Path(__file__).resolve().parents[2]
SID = 'monash_international_merit_undergraduate'


def data():
    catalog = verified_catalog.get_verified_scholarships()
    sources = verified_catalog.get_verified_sources()
    reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return catalog, sources, reviews


def test_exactly_one_scholarship_released_all_53_others_remain_locked():
    catalog, sources, reviews = data()
    assert len(catalog) == len(reviews) == 54
    released = [r for r in catalog if r['verification']['eligibility_automation_ready']]
    assert {r['id'] for r in released} == {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
    assert {sid for sid, r in reviews.items() if r['automated_eligibility_allowed']} == {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
    assert released[0]['verification']['requirements_complete'] is True
    assert released[0]['verification']['award_selection_guaranteed'] is False
    assert released[0]['verification']['individual_offer_verification_required'] is True
    assert all(not r.get('eligibility_rules') and not r.get('verification', {}).get('requirements_complete', False)
               for r in catalog if r['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_release_copies_exact_reviewed_11_rule_tree_with_two_official_sources():
    catalog, sources, reviews = data()
    award = next(x for x in catalog if x['id'] == SID)
    review = reviews[SID]
    normalized = normalize_review(award, review, sources)
    assert normalized['status'] == 'ready_for_human_release_review'
    assert normalized['evidence_gate_status'] == 'ready'
    assert normalized['eligibility_blocking_finding_count'] == 0
    assert normalized['missing_attestations'] == []
    assert normalized['unresolved_mandatory_requirements'] == []
    assert len(normalized['source_trace']) == 11
    assert award['eligibility_rules'] == normalized['proposed_eligibility_rules']
    assert {x['source_ids'][0] for x in award['eligibility_rules']} == {
        'src_monash_international_merit_undergraduate', 'src_monash_coursework_terms_2027'}
    audit = audit_target_evidence(award, sources)
    assert audit['evidence_status'] == 'ready'
    assert not audit['issues']


def test_never_infer_award_from_ready_source_metadata(monkeypatch):
    catalog, sources, reviews = data()
    award = next(x for x in catalog if x['id'] == SID)
    # Prolog is mocked ONLY as a boundary; this is not an eligibility test.
    from backend.app import profile_evaluator
    monkeypatch.setattr(profile_evaluator, 'evaluate_verified_tree', lambda **kw: {
        'reasoning_engine': 'swi_prolog', 'status': 'satisfied', 'conditions': [{'status': 'satisfied'}]})
    result = evaluate_documented_target(award, {}, 'scholarship', sources=sources)
    assert result['evaluation_performed'] is True
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == 'satisfied'
    assert 'does not' in result['disclaimer'].lower()
    assert award['verification']['award_selection_guaranteed'] is False
    assert result['availability_checked'] is False


def test_missing_evidence_fails_closed_before_prolog(monkeypatch):
    catalog, sources, _ = data()
    award = deepcopy(next(x for x in catalog if x['id'] == SID))
    award['eligibility_rules'][0]['evidence_excerpt'] = ''
    from backend.app import profile_evaluator
    def forbidden(*args, **kwargs):
        pytest.fail('Invalid evidence must not reach Prolog')
    monkeypatch.setattr(profile_evaluator, 'evaluate_target', forbidden)
    result = evaluate_documented_target(award, example_profile(), 'scholarship', sources=sources)
    assert result['evaluation_performed'] is False
    assert result['status'] == 'unknown'
    assert result['evidence_audit']['evidence_status'] == 'needs_review'


def test_verified_what_if_rejects_unreleased_awards():
    with pytest.raises(PartialPreviewError, match='not released'):
        compare_verified_what_if({}, {'nationality':'Vietnam'}, 'oxford_clarendon_scholarship')


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Mac/SWI-Prolog integration required')
def test_real_prolog_release_three_profiles_and_what_if():
    catalog, sources, _ = data()
    award = next(x for x in catalog if x['id'] == SID)
    for profile, status in (
        (example_profile(), 'satisfied'),
        (example_profile(is_monash_merit_current_student=True), 'violated'),
        (example_profile(has_monash_merit_unconditional_offer=None), 'unknown'),
    ):
        result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
        assert result['status'] == status
        assert result['reasoning_engine'] == 'swi_prolog'
        assert result['evaluation_performed'] is True
        assert len(result['conditions']) == 11
    what_if = compare_verified_what_if(example_profile(),
                example_profile(is_monash_merit_current_student=True), SID)
    assert what_if['baseline_prolog_status'] == 'satisfied'
    assert what_if['scenario_prolog_status'] == 'violated'
    assert what_if['award_selection_guaranteed'] is False
    client = TestClient(app)
    response = client.post('/api/verified/evaluate-profile', json={
        'profile': example_profile(), 'scholarship_id': SID})
    assert response.status_code == 200, response.text
    item = response.json()['results'][0]
    assert item['status'] == 'satisfied'
    assert item['reasoning_engine'] == 'swi_prolog'
    assert item['evidence_audit']['evidence_status'] == 'ready'
    response = client.post('/api/verified/verified-what-if', json={
        'scholarship_id': SID, 'baseline': example_profile(),
        'scenario': example_profile(is_monash_merit_current_student=True)})
    assert response.status_code == 200, response.text
    assert response.json()['eligibility_changed'] is True
