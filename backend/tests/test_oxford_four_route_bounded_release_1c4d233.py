"""Policy release boundary, source scope, and real SWI-Prolog decisions."""
import copy
import shutil
from unittest.mock import patch

import pytest
from backend.app import all_scholarships_service as service
from backend.app.oxford_bounded_initial_release import (
    APPROVED_CODES, released_oxford_initial_policy_info,
    evaluate_oxford_bounded_initial,
)

PROFILE = {
    'oxford_entry_cycle':'2027/28', 'preferred_course_code':'RD_CN1',
    'degree_level':'phd','has_deferred_graduate_offer':False,
    'is_continuing_same_degree':False,
    'oxford_application_submitted_at':'2026-12-01T10:00:00Z',
}

def test_four_course_policy_release_is_explicit_and_bounded():
    r = released_oxford_initial_policy_info()
    assert r['released_for_reviewed_routes'] is True
    assert r['catalog_wide_release'] is False
    assert r['approved_course_codes'] == list(APPROVED_CODES)
    assert r['entry_cycle'] == '2027/28'
    assert r['admission_eligibility'] == 'not_evaluated'
    assert r['award_selection'] == 'not_evaluated'

@pytest.mark.parametrize('update', [
    {'preferred_course_code': 'FORGED'},
    {'oxford_entry_cycle':'2026/27'},
    {'preferred_course_code':None},
])
def test_unknown_outside_verified_policy_routes(update):
    out=evaluate_oxford_bounded_initial({**PROFILE,**update})
    assert out['status']=='unknown' and out['evaluation_performed'] is False
    assert out['catalog_wide_release'] is False


def test_fail_closed_on_forged_prolog_result():
    forged={
        'scholarship_id':'oxford_clarendon_scholarship',
        'selected_course_code':'RD_CN1', 'entry_cycle':'2027/28',
        'overall_scholarship_eligibility':'unknown',
        'catalog_wide_release':False,'eligibility_automation_activated':False,
        'initial_conditions_status':'satisfied',
        'reason':'verified_course_initial_rule_tree_evaluated_by_prolog',
        'reasoning_engine':'python', 'conditions':[{}]*5,
    }
    with patch('backend.app.oxford_bounded_initial_release.assess_selected_oxford_course',return_value=forged):
        with pytest.raises(RuntimeError,match='Prolog'):
            evaluate_oxford_bounded_initial(PROFILE)

@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
@pytest.mark.parametrize('update,status',[
    ({},'eligible'),
    ({'has_deferred_graduate_offer':True},'ineligible'),
    ({'is_continuing_same_degree':True},'ineligible'),
    ({'oxford_application_submitted_at':None},'unknown'),
    ({'oxford_application_submitted_at':'2026-12-03T10:00:00Z'},'ineligible'),
    ({'degree_level':'master_coursework'},'ineligible'),
])
def test_bounded_release_prolog_truth_table(update,status):
    x=evaluate_oxford_bounded_initial({**PROFILE,**update})
    assert x['status']==status and x['evaluation_performed'] is True
    assert x['reasoning_engine']=='swi_prolog' and len(x['conditions'])==7
    assert x['overall_catalog_scholarship_eligibility']=='unknown'
    assert x['award_received']=='not_determined'

@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
def test_mvp_exposes_released_scoped_policy_without_releasing_global():
    x=service.screen_focused_mvp(PROFILE)
    ox=next(v for v in x['results'] if v['target_id']=='oxford_clarendon_scholarship')
    bounded=ox['bounded_initial_scheme_eligibility']
    assert bounded['status']=='eligible' and bounded['reasoning_engine']=='swi_prolog'
    assert ox['status']=='unknown' and ox['evaluation_performed'] is False
    assert x['released_catalog_wide_initial_policies_count']==10
    assert x['released_bounded_initial_policies_count']==5
    assert x['released_initial_policy_scopes_count']==15
    assert x['evaluated_count']==10


def test_release_signoff_tamper_fails_closed(monkeypatch):
    from backend.app import oxford_bounded_initial_release as release
    original = release.verified_catalog.get_verified_scholarships
    modified = copy.deepcopy(original())
    ox = next(x for x in modified if x['id']=='oxford_clarendon_scholarship')
    ox['verification']['eligibility_automation_ready'] = True
    monkeypatch.setattr(release.verified_catalog,'get_verified_scholarships',lambda: modified)
    with pytest.raises(RuntimeError,match='boundary'):
        release.released_oxford_initial_policy_info()


def test_read_only_release_audit():
    from scripts.audit_oxford_bounded_release_1c4d233 import audit
    r=audit()
    assert r['valid'] is True and r['errors']==[]
    assert r['verified_route_count']==4
    assert r['catalog_wide_policy_released'] is False
    assert r['rechecked_live_in_this_run'] is False


def test_no_oxford_course_mvp_count_separates_scoped_release(monkeypatch):
    def unknown(target, profile, target_type, *, sources):
        return {'target_id':target['id'],'status':'unknown',
                'evaluation_performed':False,'reasoning_engine':'not_evaluated'}
    monkeypatch.setattr(service,'evaluate_documented_target',unknown)
    result=service.screen_focused_mvp({'degree_level':'phd','field':'computer_science'})
    assert result['screened_count']==15
    assert result['released_bounded_initial_policies_count']==5
    assert result['released_initial_policy_scopes_count']==15
    ox=next(x for x in result['results'] if x['target_id']=='oxford_clarendon_scholarship')
    assert ox['status']=='unknown' and ox['evaluation_performed'] is False
    assert ox['bounded_initial_scheme_eligibility']['evaluation_performed'] is False
    assert ox['bounded_initial_scheme_eligibility']['status']=='unknown'
