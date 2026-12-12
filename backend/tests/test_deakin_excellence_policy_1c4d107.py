"""2026 source-scoped Deakin Excellence policy; provisional Prolog-only eligibility."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule, DEAKIN_EXCELLENCE_FIELDS, DEAKIN_EXCELLENCE_SOURCE
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
from scripts.audit_eligibility_readiness import inventory

ROOT=Path(__file__).resolve().parents[2]
SID="deakin_international_excellence"

def load():
    def j(path):return json.loads((ROOT/path).read_text())
    awards=j("data/verified/scholarships.json")
    return next(a for a in awards if a["id"]==SID), j("data/verified/sources.json"), j("reports/requirement_reviews.json")

def leaves(node):
    if isinstance(node,list):
        for n in node:yield from leaves(n)
    elif node.get("operator") in ("all","any","at_least"):
        yield from leaves(node["rules"])
    elif node.get("operator")=="conditional":
        yield from leaves(node["condition"]);yield from leaves(node["rule"])
    elif node.get("operator")=="not":yield from leaves(node["rule"])
    else: yield node

def test_review_has_official_13_leaf_release_and_source():
    award,sources,reviews=load()
    rules=normalize_review(award,reviews[SID],sources)["proposed_eligibility_rules"]
    assert len(rules)==8
    atoms=list(leaves(rules))
    assert len(atoms)==13
    assert all(x.get("source_ids")==[DEAKIN_EXCELLENCE_SOURCE] for x in atoms)
    assert all(x.get("evidence_reviewed") is True and x.get("evidence_excerpt") for x in atoms)
    assert reviews[SID]["automated_eligibility_allowed"] is True
    assert award["verification"]["eligibility_automation_ready"] is True
    assert inventory()["human_release_candidates"] == 10

def test_excellence_claims_are_independent_of_merit_and_bristol():
    for field in DEAKIN_EXCELLENCE_FIELDS:
        rule={"field":field,"operator":"equals","expected":True,"source_ids":[DEAKIN_EXCELLENCE_SOURCE]}
        for raw in [True,False,None,"true",1]:
            profile={"institutional_claims":{"deakin_excellence":{field:raw}}}
            assert get_actual_value(profile,rule) is (raw if isinstance(raw,bool) else None)
        assert get_actual_value({"institutional_claims":{"deakin_20_merit":{field:True}}},rule) is None
        with pytest.raises(ValueError):validate_rule({**rule,"source_ids":["src_deakin_international_20_merit"]})
    ui=(ROOT/"frontend/src/App.tsx").read_text()
    assert "deakin_excellence: {" in ui
    for field in DEAKIN_EXCELLENCE_FIELDS:
        assert field in ui

@pytest.mark.skipif(shutil.which("swipl") is None,reason="SWI-Prolog required")
@pytest.mark.parametrize("degree,nationality,score,scale,home,expected",[
    ("bachelor","Vietnam",75,"100",None,"satisfied"),
    ("bachelor","Vietnam",74.9,"100",None,"violated"),
    ("bachelor","Vietnam",75,"4.0",None,"unknown"),
    ("master_coursework","Vietnam",80,"100",None,"satisfied"),
    ("master_coursework","Vietnam",79,"100",None,"violated"),
    ("master_coursework","India",75,"100",True,"satisfied"),
    ("master_coursework","India",74,"100",True,"violated"),
    ("master_coursework","India",75,"100",None,"unknown"),
    ("master_coursework","India",75,"100",False,"violated"),
    ("bachelor","Bangladesh",75,"100",False,"violated"),
    ("bachelor","Vietnam",75,"100",False,"satisfied"),
])
def test_prolog_full_policy(degree,nationality,score,scale,home,expected):
    award,sources,reviews=load()
    rules=normalize_review(award,reviews[SID],sources)["proposed_eligibility_rules"]
    profile={"degree_level":degree,"nationality":nationality,"gpa":score,"gpa_scale":scale,
             "institutional_claims":{"deakin_excellence":{
             "is_deakin_excellence_new_international_student":True,
             "meets_deakin_excellence_programme_entry_requirements":True,
             "is_deakin_excellence_health_quota_programme":False,
             "is_deakin_excellence_resident_in_home_country":home}}}
    result=evaluate_verified_tree(rules,profile,get_actual_value,set(award["source_ids"]))
    assert result["reasoning_engine"]=="swi_prolog"
    assert result["status"]==expected
