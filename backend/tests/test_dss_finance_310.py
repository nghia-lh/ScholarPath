from copy import deepcopy
import pytest
from backend.app.financial_feasibility import evaluate_financial_plan, FinancialPlanError, UNSW_ISA, UNSW_SCIENTIA, UNSW_ISA_FAQ, MAASTRICHT_PACKAGE
from backend.app import verified_catalog


def plan():
    return {'currency':'AUD','costs':{'tuition':'60000','living':'20000'},'personal_budget':'0','funding':[
        {'id':UNSW_ISA,'amount':'12000','component':'tuition','status':'awarded'},
        {'id':UNSW_SCIENTIA,'amount':'20000','component':'tuition','status':'prospective'}],
        'stacking_assumption':'assume_permitted','unsw_isa_cycle':'2027'}


def test_isa_residual_after_scientia_preserves_baseline_and_input():
    p=plan(); before=deepcopy(p); r=evaluate_financial_plan(p)
    assert p==before
    assert r['current_awards_user_reported']['remaining_gap']=='68000.00'
    assert r['hypothetical_including_prospective_awards']['remaining_gap']=='52000.00'
    assert r['hypothetical_including_prospective_awards']['awards'][1]['applied']=='8000.00'
    assert r['reviewed_combination_rule']['source_id']==UNSW_ISA_FAQ
    p['funding'].reverse(); assert evaluate_financial_plan(p)==r


@pytest.mark.parametrize('change', ['full_tuition','missing_cycle','wrong_currency','wrong_isa','extra_award','no_remaining'])
def test_isa_pair_rejects_unreviewed_scope(change):
    p=plan()
    if change=='full_tuition': p['funding'][1]['amount']='60000'
    if change=='missing_cycle': p.pop('unsw_isa_cycle')
    if change=='wrong_currency': p['currency']='USD'
    if change=='wrong_isa': p['funding'][0]['amount']='8000'
    if change=='extra_award': p['funding'].append({'id':'custom','component':'living','amount':'10','status':'prospective'})
    if change=='no_remaining': p['costs']['tuition']='20000'; p['funding'][0]['amount']='4000'
    with pytest.raises(FinancialPlanError): evaluate_financial_plan(p)


def test_isa_combination_source_gate_and_unverified_single(monkeypatch):
    sources=verified_catalog.get_verified_sources()
    monkeypatch.setattr(verified_catalog,'get_verified_sources',lambda:[s for s in sources if s['id']!=UNSW_ISA_FAQ])
    p=plan()
    with pytest.raises(FinancialPlanError,match='official source'): evaluate_financial_plan(p)
    p['stacking_assumption']='unverified'
    assert evaluate_financial_plan(p)['hypothetical_including_prospective_awards']['remaining_gap']=='60000.00'


def test_maastricht_separate_package_components_and_no_spill():
    p={'currency':'EUR','costs':{'tuition':'25500','living':'12000','travel':'1000'},'personal_budget':'0','funding':[{'id':MAASTRICHT_PACKAGE,'component_amounts':{'tuition':'25500','living':'18600'},'status':'prospective'}]}
    r=evaluate_financial_plan(p)
    assert r['current_awards_user_reported']['remaining_gap']=='38500.00'
    assert r['hypothetical_including_prospective_awards']['remaining_gap']=='1000.00'
    assert r['hypothetical_including_prospective_awards']['awards'][0]['unused']=='6600.00'
    p['currency']='AUD'
    with pytest.raises(FinancialPlanError,match='EUR'):evaluate_financial_plan(p)
    p['currency']='EUR';p['funding'][0]={'id':MAASTRICHT_PACKAGE,'component':'all','amount':'44100','status':'prospective'}
    with pytest.raises(FinancialPlanError,match='unrestricted'):evaluate_financial_plan(p)


def test_finance_trace_all_ten_and_mcdm_delegates_to_same_calculator():
    from scripts.audit_final_traceability_304 import audit
    from backend.app.decision_comparison import compare_decision_options
    report=audit()
    assert len(report['rows'])==10 and not report['structural_errors']
    assert all(row['funding_trace']['source_ids'] and not row['funding_trace']['funding_exhaustively_verified'] for row in report['rows'])
    p=plan()
    result=compare_decision_options({'currency':'AUD','personal_budget':'0','ranking_mode':'financial_only','options':[{'id':'combined',**p},{'id':'self','costs':p['costs'],'funding':[]}]})
    assert result['alternatives'][0]['hypothetical']['remaining_gap']=='52000.00'
    assert result['alternatives'][0]['reviewed_combination_rule']['source_id']==UNSW_ISA_FAQ
