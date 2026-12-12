"""UNSW ISA 2026 policy: official country, current student exception, tuition gate.

Applicant attestations are not proof; their semantics are evaluated by SWI-Prolog.
Do not mark the scholarship release-ready from these staged conditions.
"""
import json
from pathlib import Path
import shutil
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
SID = 'unsw_international_student_award'
SRC = 'src_unsw_international_student_award'
COUNTRY = 'has_unsw_isa_eligible_country_citizenship'
NO_CURRENT = 'is_unsw_isa_not_current_student'
EXCEPTION = 'has_unsw_isa_completed_undergrad_to_postgrad'
TUITION = 'has_unsw_isa_tuition_payable_to_unsw'
FIELDS = [COUNTRY, NO_CURRENT, EXCEPTION, TUITION]


def load():
    awards = json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return next(x for x in awards if x['id']==SID),sources,reviews


def leaves():
    award,sources,reviews=load()
    groups=reviews[SID]['requirements']
    rules=[r for group in groups for r in group.get('rules',[group])]
    return {r['field']:r for r in rules if r.get('field') in FIELDS}


def test_gates_are_source_scoped_and_release_stays_blocked():
    award,sources,reviews=load()
    found=leaves()
    assert set(found)==set(FIELDS)
    for field, rule in found.items():
        assert rule['source_ids']==[SRC]
        assert rule['kind']=='mandatory' and rule['evidence_reviewed'] is True
        assert rule['evidence_locator'] and rule['evidence_excerpt']
        validate_rule({**rule,'verified':True})
        with pytest.raises(ValueError):
            validate_rule({**rule,'verified':True,'source_ids':['src_unsw_international_scientia_coursework']})
        with pytest.raises(ValueError):
            validate_rule({**rule,'verified':True,'expected':False})
    groups=[g for g in reviews[SID]['requirements'] if g.get('operator')=='any']
    assert any({x['field'] for x in g['rules']}=={NO_CURRENT,EXCEPTION} for g in groups)
    assert reviews[SID]['automated_eligibility_allowed'] is True
    assert normalize_review(award,reviews[SID],sources)['status']=='ready_for_human_release_review'


@pytest.mark.parametrize('field',FIELDS)
def test_no_string_coercion_or_cross_award_leakage(field):
    rule=leaves()[field]
    for raw in (None, 'yes','no',0,1,{},[]):
        assert get_actual_value({'institutional_claims':{'unsw':{field:raw}}},rule) is None
    for value in (True,False):
        assert get_actual_value({'institutional_claims':{'unsw':{field:value}}},rule) is value
    assert get_actual_value({field:True},rule) is None
    assert get_actual_value({'institutional_claims':{'griffith':{field:True}}},rule) is None
    assert get_actual_value({'institutional_claims':{'unsw':{field:True}}},
                            {**rule,'source_ids':['src_unsw_international_scientia_coursework']}) is None


def test_frontend_exposes_null_preserving_inputs():
    code=(ROOT/'frontend/src/App.tsx').read_text()
    for field,ui in {
        COUNTRY:'unsw_isa_eligible_country',NO_CURRENT:'unsw_isa_not_current_student',
        EXCEPTION:'unsw_isa_completed_undergrad_to_postgrad',TUITION:'unsw_isa_tuition_payable'
    }.items():
        assert code.count(ui+': "",')==2
        assert f'{field}: profile.{ui}' in code
        assert f'profile.{ui} === "" ? null' in code
        assert f'value={{profile.{ui}}}' in code


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_current_student_exception_truth_table_is_exclusively_prolog():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    award,sources,reviews=load()
    groups=normalize_review(award,reviews[SID],sources)['proposed_eligibility_rules']
    group=next(g for g in groups if g.get('operator')=='any' and
               {r['field'] for r in g['rules']}=={NO_CURRENT,EXCEPTION})
    for new,exception,expected in [
        (True,None,'satisfied'),(False,True,'satisfied'),
        (False,False,'violated'),(None,None,'unknown'),
        (False,None,'unknown'),(None,False,'unknown'),
    ]:
        p={'institutional_claims':{'unsw':{NO_CURRENT:new,EXCEPTION:exception}}}
        result=evaluate_verified_tree([group],p,get_actual_value,set(award['source_ids']))
        assert result['status']==expected
        assert result['reasoning_engine']=='swi_prolog'
