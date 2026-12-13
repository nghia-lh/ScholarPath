import pytest
from backend.app.financial_feasibility import evaluate_financial_plan, FinancialPlanError
from backend.app.decision_comparison import compare_decision_options


def unsw(cycle='2027'):
    return {'id':'pair','costs':{'tuition':'63000','living':'20000'},'funding':[
        {'id':'unsw_international_scientia_coursework','amount':'20000','component':'tuition','status':'prospective'},
        {'id':'unsw_international_student_award','amount':'12600','component':'tuition','status':'prospective'}],
        'stacking_assumption':'assume_permitted','unsw_isa_cycle':cycle}


def test_combined_policy_does_not_mix_scientia_2027_with_2026():
    with pytest.raises(FinancialPlanError,match='2027'):
        evaluate_financial_plan({**unsw('2026'),'currency':'AUD','personal_budget':'0'})


@pytest.mark.parametrize('option,expected',[(unsw(),'54400.00'),({'id':'pair','costs':{'tuition':'45000','living':'40000'},'funding':[
    {'id':'griffith_guiprs','amount':'45000','component':'tuition','status':'prospective'},
    {'id':'griffith_guprs','amount':'38500','component':'living','status':'prospective'}],
    'stacking_assumption':'assume_permitted','griffith_standard_cycle':'2027'},'1500.00')])
def test_comparison_pair_uses_financial_engine_not_eligibility(option,expected):
    result=compare_decision_options({'currency':'AUD','personal_budget':'0','ranking_mode':'financial_only','options':[option,{'id':'self','costs':option['costs'],'funding':[]}]})
    row=result['alternatives'][0]
    assert row['hypothetical']['remaining_gap']==expected
    assert row['current']['remaining_gap']==row['total_cost']
    assert row['reviewed_combination_rule']['cycle']=='2027'
    assert result['alternatives'][1]['reviewed_combination_rule'] is None
