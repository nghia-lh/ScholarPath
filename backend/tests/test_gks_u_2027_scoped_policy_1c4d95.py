"""NIIED 2027 GKS-U partial rules; no inferred citizenship/grades or premature release."""
from pathlib import Path
import json
import shutil
import pytest
from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value, validate_rule, GKS_U_DECLARED_FIELDS, GKS_U_SOURCE
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
SID = "gks_undergraduate"
def fixture():
    read = lambda f: json.loads((ROOT / f).read_text())
    catalog, sources, reviews = (read("data/verified/scholarships.json"),read("data/verified/sources.json"),read("reports/requirement_reviews.json"))
    return catalog,sources,reviews,next(x for x in catalog if x["id"]==SID)

def flatten(groups):
    for group in groups:
        if group.get("operator") in ("any", "all", "at_least"):
            yield from flatten(group["rules"])
        elif group.get("operator") == "not":
            yield from flatten([group["rule"]])
        elif group.get("operator") == "conditional":
            yield from flatten([group["condition"], group["rule"]])
        else:
            yield group

def academic_alternatives(rules):
    """Select GKS-U grade OR by its verified criterion fields, not tree position.

    Other OR groups (for example nationality/UIC routes) can precede it.
    """
    matches = [
        group for group in rules
        if group.get("operator") == "any"
        and {leaf.get("field") for leaf in flatten(group.get("rules", []))}
        == {"gpa", "class_rank_top_percent"}
    ]
    assert len(matches) == 1, "Expected exactly one GKS-U academic alternatives group"
    return matches[0]


def test_academic_or_is_distinct_from_citizenship_or():
    _, sources, reviews, award = fixture()
    rules = normalize_review(award, reviews[SID], sources)["proposed_eligibility_rules"]
    academic = academic_alternatives(rules)
    assert len(list(flatten(academic["rules"]))) == 6
    assert any(
        group.get("operator") == "any"
        and {leaf.get("field") for leaf in flatten(group.get("rules", []))}
        == {"has_gks_u_2027_invited_citizenship_for_selected_route",
            "has_gks_u_2027_officially_confirmed_uic_route"}
        for group in rules
    )


def test_all_54_source_scoped_and_release_closed():
    catalog, sources, reviews, award = fixture()
    assert len(catalog) == len(reviews) == 54
    for sid,r in reviews.items():
        for leaf in flatten(r["requirements"]):
            if leaf["field"] in GKS_U_DECLARED_FIELDS:
                assert sid == SID and leaf["source_ids"] == [GKS_U_SOURCE]
                validate_rule({**leaf,"verified":True})
        assert r["automated_eligibility_allowed"] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    tree = normalize_review(award,reviews[SID],sources)
    assert tree["status"] == "incomplete_review"
    leaves = list(flatten(tree["proposed_eligibility_rules"]))
    assert len(leaves) == 16
    assert len([l for l in leaves if l["field"] == "gpa"]) == 5
    assert len([l for l in leaves if l["field"] == "class_rank_top_percent"]) == 1
    audit = inventory()
    assert audit["scholarships"] == 54
    assert audit["criteria_compatibility_summary"]["staged_backend_contract_blocked"] == 0
    assert audit["human_release_candidates"] == 10

def test_gks_claims_are_strictly_declared_and_source_scoped():
    for f in GKS_U_DECLARED_FIELDS:
        rule=dict(field=f,operator="equals",expected=True,source_ids=[GKS_U_SOURCE],verified=True)
        assert get_actual_value({"institutional_claims":{"gks_u_2027":{f:True}}},rule) is True
        assert get_actual_value({"institutional_claims":{"gks_u_2027":{f:False}}},rule) is False
        for invalid in (None,1,0,"true","false","yes",{},[]):
            assert get_actual_value({"institutional_claims":{"gks_u_2027":{f:invalid}}},rule) is None
        assert get_actual_value({f:True},rule) is None
        assert get_actual_value({"institutional_claims":{"gks_graduate":{f:True}}},rule) is None
        bad=dict(rule,source_ids=["src_gks"])
        assert get_actual_value({"institutional_claims":{"gks_u_2027":{f:True}}},bad) is None
        with pytest.raises(ValueError):validate_rule(bad)
        with pytest.raises(ValueError):validate_rule({**rule,"expected":False})

@pytest.mark.skipif(shutil.which("swipl") is None,reason="SWI-Prolog required")
@pytest.mark.parametrize("value,expected",[(True,"satisfied"),(False,"violated"),(None,"unknown")])
def test_prolog_trivalence_declared_conditions(value,expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    c,s,r,a=fixture()
    rules=normalize_review(a,r[SID],s)["proposed_eligibility_rules"]
    leaf=next(l for l in rules if l.get("field")=="is_gks_u_born_after_2002_03_01")
    out=evaluate_verified_tree([leaf],{"institutional_claims":{"gks_u_2027":{"is_gks_u_born_after_2002_03_01":value}}},get_actual_value,set(a["source_ids"]))
    assert out["status"]==expected
    assert out["reasoning_engine"]=="swi_prolog"

@pytest.mark.skipif(shutil.which("swipl") is None,reason="SWI-Prolog required")
@pytest.mark.parametrize("scale,score,expected",[("4.0",2.64,"satisfied"),("4.0",2.63,"unknown"),("4.3",2.80,"satisfied"),("4.5",2.91,"satisfied"),("5.0",3.23,"satisfied"),("100",80,"satisfied")])
def test_prolog_academic_or_exact_official_scale(scale,score,expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    c,s,r,a=fixture()
    rules=normalize_review(a,r[SID],s)["proposed_eligibility_rules"]
    grade=academic_alternatives(rules)
    profile={"gpa":score,"gpa_scale":scale}
    out=evaluate_verified_tree([grade],profile,get_actual_value,set(a["source_ids"]))
    assert out["status"]==expected

@pytest.mark.skipif(shutil.which("swipl") is None,reason="SWI-Prolog required")
def test_prolog_rank_alternative_and_missing_unknown():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    c,s,r,a=fixture()
    grade=academic_alternatives(normalize_review(a,r[SID],s)["proposed_eligibility_rules"])
    for val,expected in ((19.9,"satisfied"),(20,"satisfied"),(None,"unknown")):
        out=evaluate_verified_tree([grade],{"class_rank_top_percent":val},get_actual_value,set(a["source_ids"]))
        assert out["status"]==expected

def test_frontend_gks_source_scoped_optional_inputs():
    ui=(ROOT/"frontend/src/App.tsx").read_text()
    assert 'scholarship.id === "gks_undergraduate"' in ui
    assert 'gks_u_2027: {' in ui
    for f in GKS_U_DECLARED_FIELDS:
        assert f+': profile.'+f+' === "" ? null' in ui
        assert '<select value={profile.'+f+'}' in ui
