"""Keep explicit evidence exclusions separate from actual Prolog verdicts."""
import shutil
import pytest
from backend.app import staged_what_if as w, verified_evaluation_service as svc
from backend.app import verified_catalog
from fastapi.testclient import TestClient
from backend.app.main import app

SID = 'griffith_vice_chancellor_international'
EXCLUSION = 'out_of_reviewed_application_cycle_scope'


def _side(sid, excluded=False):
    return {'target_id': sid, 'evaluation_performed': not excluded,
            'reasoning_engine': 'not_evaluated' if excluded else 'swi_prolog',
            'status': 'unknown' if excluded else 'satisfied',
            'conditions': [] if excluded else [{'status': 'satisfied'}],
            'evidence_audit': {'evidence_status': EXCLUSION if excluded else 'ready'}}


@pytest.mark.parametrize('old_excluded,new_excluded', [(True, True), (False, True), (True, False)])
def test_scope_exclusion_does_not_abort_other_comparisons(monkeypatch, old_excluded, new_excluded):
    def screen(target, profile, *args, **kwargs):
        sid = target['id']
        return _side(sid, sid == SID and (old_excluded if profile['gpa'] == 3 else new_excluded))
    monkeypatch.setattr(svc, 'evaluate_documented_target', screen)
    out = w.compare_final_mvp_what_if({'gpa':3}, {'gpa':3.5})
    assert out['scholarship_ids'] == verified_catalog.final_submission_ids()
    assert out['compared_count'] == 9 and out['scope_excluded_count'] == 1
    assert out['reasoning_engine'] == 'mixed' and out['changed_count'] == 0
    row = next(r for r in out['results'] if r['scholarship_id'] == SID)
    assert row['comparison_performed'] is False and row['eligibility_changed'] is False
    assert row['baseline_prolog_status'] == (None if old_excluded else 'satisfied')
    assert row['scenario_prolog_status'] == (None if new_excluded else 'satisfied')
    assert row['reasoning_engine'] == ('not_evaluated' if old_excluded and new_excluded else 'mixed')


@pytest.mark.parametrize('patch', [{'evidence_audit':{'evidence_status':'missing_required_policy_scope'}}, {'reasoning_engine':'python'}, {'conditions':[{}]}, {'target_id':'wrong'}])
def test_non_scope_errors_are_not_hidden(monkeypatch, patch):
    monkeypatch.setattr(svc,'evaluate_documented_target',lambda target,*args,**kwargs:{**_side(target['id'],True),**patch})
    with pytest.raises(w.PartialPreviewError):
        w.compare_final_mvp_what_if({'gpa':3},{'gpa':3.5})


@pytest.mark.skipif(not shutil.which('swipl'), reason='Real SWI-Prolog required')
def test_real_api_griffith_intake_scope():
    p={'gpa':3.0,'gpa_scale':'4.0','griffith_commencement_intake':'2027-T3'}
    response=TestClient(app).post('/api/verified/final-mvp-what-if',json={'baseline':p,'scenario':{**p,'gpa':3.5}})
    assert response.status_code==200, response.text
    out=response.json()
    assert out['compared_count']==9 and out['scope_excluded_count']==1
    row=next(r for r in out['results'] if r['scholarship_id']==SID)
    assert row['baseline_prolog_status'] is None and row['scenario_prolog_status'] is None
    assert row['baseline_scope_exclusion']==EXCLUSION and row['scenario_scope_exclusion']==EXCLUSION
    assert all(r['reasoning_engine']=='swi_prolog' for r in out['results'] if r['scholarship_id']!=SID)
