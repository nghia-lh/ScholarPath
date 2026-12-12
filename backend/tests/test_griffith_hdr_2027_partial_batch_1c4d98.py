"""Griffith research HDR 2027 policy: source, scope, OR, and 54-award gate."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule, GRIFFITH_RESEARCH_FIELDS, GRIFFITH_RESEARCH_SOURCE, griffith_field_source
from backend.app.requirement_normalizer import normalize_review
from backend.app.scholarship_followup_service import SPECIALIZED_FIELDS
from scripts.audit_eligibility_readiness import inventory
ROOT=Path(__file__).resolve().parents[2]
def dataset():
    load=lambda n:json.loads((ROOT/n).read_text())
    return load('data/verified/scholarships.json'),load('data/verified/sources.json'),load('reports/requirement_reviews.json')
def leaves(tree):
    for r in tree:
        op=r.get('operator')
        if op in ('all','any','at_least'): yield from leaves(r['rules'])
        elif op=='conditional':yield from leaves([r['condition'],r['rule']])
        elif op=='not':yield from leaves([r['rule']])
        else:yield r

def test_all_54_scoped_evidence_and_release_closed():
    catalog,sources,reviews=dataset()
    assert len(catalog)==len(reviews)==54
    for award in catalog:
        sid=award['id'];record=reviews[sid]
        assert record['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        for rule in leaves(record['requirements']):
            field=rule.get('field')
            for target,allowed in GRIFFITH_RESEARCH_FIELDS.items():
                if field in allowed:
                    assert sid==target
                    assert rule['source_ids']==[griffith_field_source(target, field)]
                    validate_rule({**rule,'verified':True})
    for target,allowed in GRIFFITH_RESEARCH_FIELDS.items():
        assert len([r for r in leaves(reviews[target]['requirements']) if r.get('field') in allowed]) == len(allowed)
        assert allowed <= SPECIALIZED_FIELDS
        award=next(a for a in catalog if a['id']==target)
        assert normalize_review(award,reviews[target],sources)['status']=='ready_for_human_release_review'
    assert inventory()['criteria_compatibility_summary']['staged_backend_contract_blocked']==0

def test_no_cross_award_leakage_and_bool_only():
    for sid,fs in GRIFFITH_RESEARCH_FIELDS.items():
        other=next(k for k in GRIFFITH_RESEARCH_FIELDS if k!=sid)
        for f in fs:
            rule={'field':f,'operator':'equals','expected':True,'source_ids':[griffith_field_source(sid, f)],'verified':True}
            for value in (True,False,None,1,'true',[],{}):
                p={'institutional_claims':{sid:{f:value}}}
                assert get_actual_value(p,rule) is (value if isinstance(value,bool) else None)
            assert get_actual_value({'institutional_claims':{other:{f:True}}},rule) is None
            assert get_actual_value({'institutional_claims':{sid:{f:True}}}, {**rule,'source_ids':[GRIFFITH_RESEARCH_SOURCE[other]]}) is None
            assert get_actual_value({f:True},rule) is None
            with pytest.raises(ValueError):validate_rule({**rule,'source_ids':[GRIFFITH_RESEARCH_SOURCE[other]]})

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('honours,masters,equiv,expected',[(True,None,None,'satisfied'),(False,True,None,'satisfied'),(False,False,True,'satisfied'),(False,False,False,'violated'),(None,False,False,'unknown')])
def test_guprs_research_qualifications_are_prolog_or(honours,masters,equiv,expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    awards,sources,reviews=dataset();sid='griffith_guprs';award=next(a for a in awards if a['id']==sid)
    rules=normalize_review(award,reviews[sid],sources)['proposed_eligibility_rules']
    group=next(r for r in rules if r.get('operator')=='any' and {'has_guprs_2027_first_class_honours','has_guprs_2027_significant_research_masters','has_guprs_2027_dean_approved_equivalent_research'}==set(x['field'] for x in leaves([r])))
    profile={'institutional_claims':{sid:dict(zip(('has_guprs_2027_first_class_honours','has_guprs_2027_significant_research_masters','has_guprs_2027_dean_approved_equivalent_research'),(honours,masters,equiv)))}}
    outcome=evaluate_verified_tree([group],profile,get_actual_value,set(award['source_ids']))
    assert outcome['status']==expected
    assert outcome['reasoning_engine']=='swi_prolog'


def test_frontend_griffith_2027_forms_are_source_scoped_without_default_yes():
    ui=(ROOT/'frontend/src/App.tsx').read_text()
    for target, fields in GRIFFITH_RESEARCH_FIELDS.items():
        assert f'{target}: {{' in ui
        for field in fields:
            assert f'{field}: profile.{field} === "" ? null : profile.{field} === "yes"' in ui
            assert f'{field}: "",' in ui
            assert f'field: "{field}"' in ui
    assert 'scholarship.id === "griffith_guiprs" || scholarship.id === "griffith_guprs"' in ui
