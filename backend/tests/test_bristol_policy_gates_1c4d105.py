"""Bristol Think Big 2027/28 admission and external funding evidence gates."""
import json
from pathlib import Path
import shutil
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review

ROOT=Path(__file__).resolve().parents[2]
SID='bristol_think_big_scholarship'
SRC='src_bristol_think_big_2027_terms'
IN_PERSON='is_bristol_in_person_programme'
EXTERNAL='has_bristol_external_full_tuition_funding'

def context():
    awards=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return next(a for a in awards if a['id']==SID),sources,reviews

def rules():
    _,_,reviews=context()
    nodes=reviews[SID]['requirements']
    return {n['field']:n for n in (x.get('rule',x) for x in nodes) if n.get('field') in (IN_PERSON,EXTERNAL)}

def test_policy_gates_remain_staged():
    award,sources,reviews=context()
    r=rules()
    assert set(r)=={IN_PERSON,EXTERNAL}
    for rule in r.values():
        assert rule['source_ids']==[SRC]
        assert rule['evidence_reviewed'] is True
        assert rule['evidence_locator'] and rule['evidence_excerpt']
        validate_rule({**rule,'verified':True})
        with pytest.raises(ValueError):
            validate_rule({**rule,'verified':True,'source_ids':['src_unsw_international_student_award']})
    assert any(n.get('operator')=='not' and n.get('rule',{}).get('field')==EXTERNAL for n in reviews[SID]['requirements'])
    assert reviews[SID]['automated_eligibility_allowed'] is True
    assert normalize_review(award,reviews[SID],sources)['status']=='ready_for_human_release_review'

@pytest.mark.parametrize('field',(IN_PERSON,EXTERNAL))
def test_no_cross_award_claims_or_boolean_coercion(field):
    rule=rules()[field]
    for raw in ('yes','no',1,0,None,[],{}):
        assert get_actual_value({'institutional_claims':{'bristol':{field:raw}}},rule) is None
    for raw in (True,False):
        assert get_actual_value({'institutional_claims':{'bristol':{field:raw}}},rule) is raw
    assert get_actual_value({field:True},rule) is None
    assert get_actual_value({'institutional_claims':{'unsw':{field:True}}},rule) is None
    assert get_actual_value({'institutional_claims':{'bristol':{field:True}}},{**rule,'source_ids':['src_unsw_international_student_award']}) is None

def test_frontend_null_mapping_and_labels():
    ui=(ROOT/'frontend/src/App.tsx').read_text()
    for field,state in ((IN_PERSON,'bristol_in_person'),(EXTERNAL,'bristol_external_full_tuition')):
        assert ui.count(state+': "",')==2
        assert f'{field}: profile.{state}' in ui
        assert f'profile.{state} === ""' in ui
        assert f'["{state}",' in ui

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
def test_external_full_tuition_not_rule_truth_table_is_prolog_only():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    award,sources,reviews=context()
    nodes=normalize_review(award,reviews[SID],sources)['proposed_eligibility_rules']
    exclusion=next(n for n in nodes if n.get('operator')=='not' and n['rule']['field']==EXTERNAL)
    for fact, expected in ((True,'violated'),(False,'satisfied'),(None,'unknown')):
        profile={'institutional_claims':{'bristol':{EXTERNAL:fact}}}
        result=evaluate_verified_tree([exclusion],profile,get_actual_value,set(award['source_ids']))
        assert result['status']==expected
        assert result['reasoning_engine']=='swi_prolog'
