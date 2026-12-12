"""2027 GKS U citizenship and UIC track — source-scoped three-valued Prolog."""
import json
from pathlib import Path
import shutil
import pytest
from backend.app.profile_evaluator import GKS_U_SOURCE, GKS_U_DECLARED_FIELDS, get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_eligibility_readiness import inventory
from backend.app.scholarship_followup_service import SPECIALIZED_FIELDS

ROOT=Path(__file__).resolve().parents[2]
SID="gks_undergraduate"
FIELDS=("has_gks_u_2027_non_korean_applicant_citizenship","has_gks_u_2027_invited_citizenship_for_selected_route","has_gks_u_2027_officially_confirmed_uic_route")
def setup():
    get=lambda name:json.loads((ROOT/name).read_text())
    catalog,sources,reviews=get("data/verified/scholarships.json"),get("data/verified/sources.json"),get("reports/requirement_reviews.json")
    return catalog,sources,reviews,next(a for a in catalog if a["id"]==SID)

def test_catalog_54_exact_scoping_and_review_gate():
    c,s,r,a=setup()
    assert len(c)==len(r)==54
    for sid,review in r.items():
        def walk(rules):
            for rule in rules:
                if rule.get("operator") in ("all","any","at_least"):
                    yield from walk(rule["rules"])
                elif rule.get("operator")=="conditional":
                    yield from walk([rule["condition"],rule["rule"]])
                elif rule.get("operator")=="not":yield from walk([rule["rule"]])
                else:yield rule
        for leaf in walk(review["requirements"]):
            if leaf.get("field") in FIELDS:
                assert sid==SID and leaf["source_ids"]==[GKS_U_SOURCE]
                validate_rule({**leaf,"verified":True})
        assert review["automated_eligibility_allowed"] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert set(FIELDS)<=GKS_U_DECLARED_FIELDS
    assert set(FIELDS)<=SPECIALIZED_FIELDS
    norm=normalize_review(a,r[SID],s)
    assert norm["status"]=="incomplete_review"
    assert inventory()["criteria_compatibility_summary"]["staged_backend_contract_blocked"]==0

def test_declared_facts_are_never_inferred_or_leaked():
    for field in FIELDS:
        rule=dict(field=field,operator="equals",expected=True,source_ids=[GKS_U_SOURCE],verified=True)
        for value in (True,False,None,"yes",1,[],{}):
            profile={"institutional_claims":{"gks_u_2027":{field:value}}}
            assert get_actual_value(profile,rule) is (value if isinstance(value,bool) else None)
        assert get_actual_value({field:True},rule) is None
        assert get_actual_value({"institutional_claims":{"gks_graduate":{field:True}}},rule) is None
        assert get_actual_value({"institutional_claims":{"gks_u_2027":{field:True}}}, {**rule,"source_ids":["src_gks"]}) is None

def test_ui_exposes_optional_tristate_inputs_with_no_automatic_positive():
    ui=(ROOT/"frontend/src/App.tsx").read_text()
    for field in FIELDS:
        assert f'<select value={{profile.{field}}}' in ui
        assert f'{field}: profile.{field} === "" ? null' in ui
    assert 'scholarship.id === "gks_undergraduate"' in ui

@pytest.mark.skipif(shutil.which("swipl") is None,reason="SWI-Prolog required")
@pytest.mark.parametrize("app,invited,uic,expected",[
    (True,True,None,"satisfied"),
    (True,False,True,"satisfied"),
    (True,False,False,"violated"),
    (True,False,None,"unknown"),
    (False,True,True,"violated"),
    (None,True,None,"unknown"),
])
def test_prolog_nationality_and_uic_branches(app,invited,uic,expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    c,s,r,award=setup()
    rules=normalize_review(award,r[SID],s)["proposed_eligibility_rules"]
    selection=rules[1:3]
    facts=dict(zip(FIELDS,(app,invited,uic)))
    profile={"institutional_claims":{"gks_u_2027":facts}}
    result=evaluate_verified_tree(selection,profile,get_actual_value,set(award["source_ids"]))
    assert result["status"]==expected
    assert result["reasoning_engine"]=="swi_prolog"
