"""End-to-end source-scoped tests; SWI-Prolog alone decides grade/exception OR."""
import json,shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value,validate_rule,DEAKIN_20_FIELDS,DEAKIN_20_SOURCE
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_eligibility_readiness import inventory
ROOT=Path(__file__).resolve().parents[2]
SID="deakin_international_20_merit"
def load():
  awards=json.loads((ROOT/"data/verified/scholarships.json").read_text())
  sources=json.loads((ROOT/"data/verified/sources.json").read_text())
  reviews=json.loads((ROOT/"reports/requirement_reviews.json").read_text())
  award=next(a for a in awards if a["id"]==SID)
  return awards,sources,reviews,award

def leaves(rule):
  if isinstance(rule,list):
    for x in rule: yield from leaves(x)
  elif rule.get("operator") in ("all","any","at_least"):
    yield from leaves(rule["rules"])
  elif rule.get("operator")=="conditional":
    yield from leaves(rule["condition"]);yield from leaves(rule["rule"])
  elif rule.get("operator")=="not":
    yield from leaves(rule["rule"])
  else:yield rule

def test_source_scoped_54_no_release_and_mvp_kept():
  awards,sources,reviews,award=load()
  assert len(awards)==len(reviews)==54
  assert sum(a["id"]==SID for a in awards)==1
  tree=normalize_review(award,reviews[SID],sources)
  assert tree["status"]=="incomplete_review"
  assert len(tree["proposed_eligibility_rules"])==7
  assert reviews[SID]["automated_eligibility_allowed"] is False
  assert {x["source_ids"][0] for x in leaves(tree["proposed_eligibility_rules"])}=={DEAKIN_20_SOURCE}
  assert inventory()["criteria_compatibility_summary"]["staged_backend_contract_blocked"]==0
  from backend.app.verified_catalog import get_mvp_scope
  assert SID in get_mvp_scope()["primary_ids"]
  for id,review in reviews.items():
    if id!=SID:
      assert not (DEAKIN_20_FIELDS & {x.get("field") for x in leaves(review["requirements"])})

def test_claims_cannot_leak_or_coerce():
  for f in DEAKIN_20_FIELDS:
    rule={"field":f,"operator":"equals","expected":True,"source_ids":[DEAKIN_20_SOURCE],"verified":True}
    for x in (True,False,None,"true",1,[],{}):
      p={"institutional_claims":{"deakin_20_merit":{f:x}}}
      assert get_actual_value(p,rule) is (x if isinstance(x,bool) else None)
    assert get_actual_value({f:True},rule) is None
    assert get_actual_value({"institutional_claims":{"bristol":{f:True}}},rule) is None
    assert get_actual_value({"institutional_claims":{"deakin_20_merit":{f:True}}},{**rule,"source_ids":["src_deakin_international_excellence"]}) is None
    with pytest.raises(ValueError):validate_rule({**rule,"source_ids":["src_deakin_international_excellence"]})

def test_frontend_fields_and_100_scale():
  ui=(ROOT/"frontend/src/App.tsx").read_text()
  for f in DEAKIN_20_FIELDS:
    assert f'{f}: profile.{f} === "" ? null : profile.{f} === "yes"' in ui
  assert '["4.0", "10.0", "100"].map' in ui

@pytest.mark.skipif(shutil.which("swipl") is None,reason="SWI-Prolog required")
@pytest.mark.parametrize("degree,score,scale,nationality,residence,expected",[
 ("bachelor",65,"100","Vietnam",None,"satisfied"),
 ("bachelor",64.99,"100","Vietnam",None,"violated"),
 ("bachelor",65,"4.0","Vietnam",None,"unknown"),
 ("master",65,"100","Vietnam",None,"satisfied"),
 ("master",64,"100","Vietnam",False,"violated"),
 ("master",60,"100","India",True,"satisfied"),
 ("master",59.9,"100","India",True,"violated"),
 ("master",60,"100","India",None,"unknown"),
 ("master",60,"100","Vietnam",True,"violated"),
 ("master",60,"100","India",False,"violated"),
 ("master",65,"4.0","India",True,"unknown"),
])
def test_grades_by_prolog(degree,score,scale,nationality,residence,expected):
  from backend.app.verified_tree_bridge import evaluate_verified_tree
  _,sources,reviews,award=load()
  rules=normalize_review(award,reviews[SID],sources)["proposed_eligibility_rules"]
  branch=rules[5] if degree=="bachelor" else rules[6]
  profile={"degree_level":degree,"gpa":score,"gpa_scale":scale,"nationality":nationality,"institutional_claims":{"deakin_20_merit":{"is_deakin_resident_in_india":residence}}}
  out=evaluate_verified_tree([branch],profile,get_actual_value,set(award["source_ids"]))
  assert out["status"]==expected
  assert out["reasoning_engine"]=="swi_prolog"
