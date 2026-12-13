"""Final evidence and API boundaries, no fabricated live policy certification."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from backend.app import verified_catalog as vc, verified_evaluation_service as svc
from backend.app import all_scholarships_service as batch
from scripts.audit_final_traceability_304 import audit, review_signoff_trace

SID = 'griffith_guprs'
ROOT = Path(__file__).resolve().parents[2]


def reviewed():
    award = next(x for x in vc.get_verified_scholarships() if x['id'] == SID)
    review = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())[SID]
    sources = vc.get_verified_sources()
    return award, review, sources


def test_review_scope_and_mandatory_mapping_actual_catalog():
    report = audit()
    assert not report['structural_errors']
    assert report['recorded_initial_review_trace_complete'] is True
    assert report['mandatory_findings_linked_count'] == 35
    assert report['full_coverage_certified'] is False
    assert report['source_content_live_revalidated'] is False


@pytest.mark.parametrize('mutation', ['flag', 'unresolved', 'missing_id', 'borrowed_source', 'duplicate_id', 'signoff'])
def test_inconsistent_review_metadata_cannot_pass(mutation):
    award, review, sources = reviewed()
    if mutation == 'flag': review['exceptions_reviewed'] = 1
    elif mutation == 'unresolved': review['unresolved_mandatory_requirements'] = ['unresolved condition']
    elif mutation == 'signoff': review['reviewer_signoff'] = ''
    elif mutation == 'duplicate_id': review['requirements'].append(deepcopy(review['requirements'][0]))
    else:
        finding = next(f for f in review['research_findings'] if f['kind'] == 'mandatory')
        if mutation == 'missing_id': finding['mapped_requirement_ids'] = ['missing']
        else: finding['source_ids'] = ['src_monash_international_merit_undergraduate']
    result = review_signoff_trace(award, review, {x['id'] for x in sources})
    assert result['issues']
    assert result['recorded_initial_review_complete'] is False


@pytest.mark.parametrize('change', [
    {'target_id': 'wrong'}, {'target_type': 'admission'},
    {'evaluation_performed': False, 'status': 'unknown'},
    {'reasoning_engine': 'python'}, {'conditions': []}, {'status': 'eligible'},
])
def test_evidence_ready_target_requires_authoritative_explanation(monkeypatch, change):
    award, _, sources = reviewed()
    result = {'target_id': SID, 'target_type': 'scholarship', 'status': 'unknown',
              'evaluation_performed': True, 'reasoning_engine': 'swi_prolog',
              'conditions': [{'status': 'unknown'}], **change}
    monkeypatch.setattr(svc.profile_evaluator, 'evaluate_target', lambda *a, **kw: result)
    with pytest.raises(RuntimeError, match='authoritative SWI-Prolog'):
        svc.evaluate_documented_target(award, {}, 'scholarship', sources=sources)


@pytest.mark.parametrize('change', [{'conditions': []}, {'evidence_audit': {'evidence_status': 'incomplete'}}])
def test_catalog_rejects_incomplete_provenance(monkeypatch, change):
    award, _, _ = reviewed()
    monkeypatch.setattr(vc, 'get_verified_scholarships', lambda: [award])
    monkeypatch.setattr(batch, 'evaluate_documented_target', lambda *a, **kw: {
        'target_id': SID, 'status': 'unknown', 'evaluation_performed': True,
        'reasoning_engine': 'swi_prolog', 'conditions': [{'status': 'unknown'}],
        'evidence_audit': {'evidence_status': 'ready'}, **change})
    with pytest.raises(RuntimeError, match='ready evidence'):
        batch.evaluate_all_scholarships({})


def test_catalog_duplicate_source_rejected_before_reasoning(monkeypatch):
    sources = vc.get_verified_sources()
    monkeypatch.setattr(vc, 'get_verified_sources', lambda: sources + [sources[0]])
    monkeypatch.setattr(batch, 'evaluate_documented_target', lambda *a, **kw: pytest.fail('unexpected evaluation'))
    with pytest.raises(ValueError, match='duplicate source'):
        batch.evaluate_all_scholarships({})


def test_final_release_cycle_labels_do_not_claim_unreviewed_policy():
    rows = {x['id']: x for x in vc.get_verified_scholarships()}
    for sid in vc.final_submission_ids():
        cycle = rows[sid]['application_cycle']
        assert 'confirm precise cycle before automation' not in cycle
        assert 'partial official policy reviewed' not in cycle
    assert 'standard initial policy only' in rows[SID]['application_cycle']
