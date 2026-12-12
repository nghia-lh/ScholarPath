"""UNSW PUCA1029 T1 2027: pending Year 12/UAC can apply (NOT be awarded)."""
import json
from pathlib import Path
import shutil
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
SID = "unsw_international_scientia_coursework"
FIELD = "is_unsw_scientia_pending_year12_or_uac_applicant"

def fixture():
    def load(path): return json.loads((ROOT/path).read_text())
    award=next(a for a in load("data/verified/scholarships.json") if a["id"]==SID)
    sources=load("data/verified/sources.json")
    review=load("reports/requirement_reviews.json")[SID]
    group=next(r for r in review["requirements"] if r.get("operator")=="any" and
               any(c.get("field")==FIELD for c in r.get("rules",[])))
    return award,sources,review,group

def claim(field, value):
    return {"institutional_claims":{"unsw":{field:value}}}

def test_official_alternative_is_not_award_or_release():
    award,sources,review,group=fixture()
    assert group["operator"]=="any" and len(group["rules"])==2
    assert {r["field"] for r in group["rules"]}=={FIELD,"has_unsw_scientia_offer_by_2026_10_30"}
    for rule in group["rules"]:
        validate_rule({**rule,"verified":True})
        assert rule["evidence_reviewed"] and rule["evidence_excerpt"]
    assert "unconditional" in group["rules"][1]["evidence_excerpt"]
    assert review["automated_eligibility_allowed"] is True
    assert award["verification"]["eligibility_automation_ready"] is True
    assert normalize_review(award,review,sources)["status"]=="ready_for_human_release_review"
    report=inventory()
    assert report["scholarships"]==54
    assert report["human_release_candidates"] == 10
    assert report["criteria_compatibility_summary"]["staged_backend_contract_blocked"]==0

def test_pending_claim_must_be_scoped_boolean_and_correct_source():
    _,_,_,group=fixture()
    rule=group["rules"][1]
    for val in (None,"yes",1,0,[],{}):
        assert get_actual_value(claim(FIELD,val),rule) is None
    assert get_actual_value(claim(FIELD,True),rule) is True
    assert get_actual_value(claim(FIELD,False),rule) is False
    assert get_actual_value({FIELD:True},rule) is None
    assert get_actual_value({"institutional_claims":{"griffith":{FIELD:True}}},rule) is None
    assert get_actual_value(claim(FIELD,True),{**rule,"source_ids":["src_unsw_international_student_award"]}) is None
    with pytest.raises(ValueError):
        validate_rule({**rule,"verified":True,"source_ids":["src_unsw_international_student_award"]})

def test_frontend_offers_explicit_unknown_for_pending_route():
    code=(ROOT/"frontend/src/App.tsx").read_text()
    field="unsw_scientia_pending_year12_uac"
    assert code.count(field+': "",')==2
    assert "profile."+field+' === "" ? null' in code
    assert FIELD+": profile."+field in code

@pytest.mark.skipif(shutil.which("swipl") is None,reason="SWI-Prolog required")
@pytest.mark.parametrize("offer,pending,expected",[
 (True,None,"satisfied"),(False,True,"satisfied"),(False,False,"violated"),
 (None,None,"unknown"),(False,None,"unknown"),(None,True,"satisfied"),
])
def test_prolog_application_route_or(offer,pending,expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    award,sources,review,_=fixture()
    group=next(r for r in normalize_review(award,review,sources)["proposed_eligibility_rules"]
               if r.get("operator")=="any" and any(c.get("field")==FIELD for c in r.get("rules",[])))
    profile={"institutional_claims":{"unsw":{
        "has_unsw_scientia_offer_by_2026_10_30":offer,FIELD:pending}}}
    out=evaluate_verified_tree([group],profile,get_actual_value,set(award["source_ids"]))
    assert out["status"]==expected
    assert out["reasoning_engine"]=="swi_prolog"
