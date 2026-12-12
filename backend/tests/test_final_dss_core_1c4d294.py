"""Final submission scope, profile-wide Prolog What-if and financial-only ranking."""
import copy
import shutil

import pytest
from fastapi.testclient import TestClient

from backend.app import staged_what_if, verified_catalog
from backend.app.decision_comparison import compare_decision_options, DecisionComparisonError
from backend.app.main import app
from scripts.audit_mvp_release_1c4d235 import audit


def test_final_scope_is_exactly_ten_released_and_retains_reference_data():
    ids = verified_catalog.final_submission_ids()
    catalog = verified_catalog.get_verified_scholarships()
    assert len(catalog) == 54
    assert set(ids) == {row['id'] for row in catalog if row['verification']['eligibility_automation_ready']}
    report = audit()
    assert report['valid'] and report['final_catalog_target_met']
    assert report['final_submission_ids'] == ids
    assert report['bounded_release_count'] == 5 and report['official_scholarship_links_checked'] == 15


def test_final_scope_cannot_replace_a_released_policy_with_bounded(monkeypatch):
    scope = copy.deepcopy(verified_catalog.get_mvp_scope())
    target = scope['final_submission_target_10']
    target['ids'][-1] = target['groups']['research'][-1] = 'monash_graduate_scholarship'
    monkeypatch.setattr(verified_catalog, 'get_mvp_scope', lambda: scope)
    report = audit()
    assert not report['valid'] and not report['final_catalog_target_met']
    assert 'Final submission includes policies without catalog-wide release' in report['errors']


def mock_comparison(sid):
    return {'scope':'released_published_initial_eligibility_NOT_award_selection',
            'scholarship_id':sid,'reasoning_engine':'swi_prolog',
            'baseline_prolog_status':'unknown','scenario_prolog_status':'satisfied',
            'baseline_conditions':[{'field':'mock','status':'unknown'}],
            'scenario_conditions':[{'field':'mock','status':'satisfied'}],
            'eligibility_changed':True,'award_selection_guaranteed':False,'availability_checked':False}


def test_batch_what_if_delegates_each_exact_id_to_existing_service(monkeypatch):
    ids = verified_catalog.final_submission_ids()
    before, after = {'gpa':3.0}, {'gpa':3.5}
    calls = []
    def run(a,b,sid):
        assert a == before and b == after
        calls.append(sid)
        return mock_comparison(sid)
    monkeypatch.setattr(staged_what_if,'compare_verified_what_if',run)
    r = TestClient(app).post('/api/verified/final-mvp-what-if',json={'baseline':before,'scenario':after})
    assert r.status_code == 200
    assert calls == ids == r.json()['scholarship_ids']
    assert r.json()['changed_count'] == 10
    assert before == {'gpa':3.0} and after == {'gpa':3.5}


@pytest.mark.parametrize('patch',[{'reasoning_engine':'python'}, {'award_selection_guaranteed':True}, {'baseline_conditions':[]}, {'eligibility_changed':False}, {'scholarship_id':'wrong'}])
def test_batch_what_if_rejects_untrusted_response(monkeypatch,patch):
    monkeypatch.setattr(staged_what_if,'compare_verified_what_if',lambda a,b,sid:{**mock_comparison(sid),**patch})
    r=TestClient(app).post('/api/verified/final-mvp-what-if',json={'baseline':{},'scenario':{'gpa':3}})
    assert r.status_code == 503


def test_batch_what_if_rejects_no_change():
    assert TestClient(app).post('/api/verified/final-mvp-what-if',json={'baseline':{},'scenario':{}}).status_code == 422


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
def test_real_batch_what_if_uses_all_ten():
    result = staged_what_if.compare_final_mvp_what_if({'gpa':3,'gpa_scale':'4.0'}, {'gpa':3.5,'gpa_scale':'4.0'})
    assert result['scholarship_ids'] == verified_catalog.final_submission_ids()
    assert all(row['reasoning_engine']=='swi_prolog' and row['baseline_conditions'] and row['scenario_conditions'] for row in result['results'])


def financial_payload():
    return {'currency':'USD','personal_budget':2000,'ranking_mode':'financial_only',
            'options':[{'id':'A','costs':{'tuition':10000},'academic_fit':None,'funding':[{'id':'grant','amount':9000,'component':'tuition','status':'prospective'}]}, {'id':'B','costs':{'tuition':5000},'academic_fit':90}]}


def test_financial_only_rankings_no_unknown_academic_imputation():
    result=compare_decision_options(financial_payload())
    assert result['ranking_mode']=='financial_only'
    assert set(result['rankings_current_awards']) == set(result['rankings_hypothetical_prospective']) == {'financial'}
    assert result['rankings_current_awards']['financial'][0]['id']=='B'
    assert result['rankings_hypothetical_prospective']['financial'][0]['id']=='A'
    assert all(row['academic_score'] is None for row in result['rankings_current_awards']['financial'])
    assert not result['sensitivity_current_awards'] and not result['pareto_current_awards']
    assert result['eligible_or_awarded_by_scholarpath'] is False


def test_no_implicit_missing_academic_fit_for_mcdm():
    p=financial_payload(); p.pop('ranking_mode')
    with pytest.raises(DecisionComparisonError): compare_decision_options(p)
