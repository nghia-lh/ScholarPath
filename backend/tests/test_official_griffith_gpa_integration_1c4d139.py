"""An official threshold supplies operands; only Prolog judges GPA eligibility."""
from __future__ import annotations
import copy
import shutil
import pytest
from backend.app import verified_tree_bridge as bridge
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_catalog import get_verified_scholarships

SID = "griffith_international_academic_merit"
SRC = "src_griffith_international_academic_merit"
RULE = {"field":"gpa", "operator":"minimum", "expected":4.5, "scale":"7.0",
        "verified":True, "source_ids":[SRC]}


def profile(**overrides):
    base = {"gpa":3.6, "gpa_scale":"4.0", "gpa_minimum_passing_grade":2.0,
            "gpa_qualification_type":"tertiary", "griffith_commencement_intake":"2027-T1"}
    base.update(overrides)
    return base


def fake_evaluate(monkeypatch, data, sid=SID, rule=None):
    captured = {}
    monkeypatch.setattr(bridge.shutil, "which", lambda n: "/mock/swipl")
    def evaluate_requirements(compiled, values):
        captured["compiled"] = compiled
        captured["values"] = values
        return {"reasoning_engine":"swi_prolog", "status":"unknown", "checks":[
            {"id":"requirement_0", "status":"unknown", "actual":values["value_0"],
             "expression":compiled[0]["expr"]}]}
    monkeypatch.setattr(bridge, "evaluate_requirements", evaluate_requirements)
    initial = copy.deepcopy(rule or RULE)
    out = bridge.evaluate_verified_tree([initial], data, get_actual_value, {SRC}, scholarship_id=sid)
    assert out["reasoning_engine"] == "swi_prolog"
    assert out["status"] == "unknown"  # mock returns unknown, Python never decides
    assert (rule or RULE) == initial  # original rule unmodified
    return captured["compiled"][0]["expr"], captured["values"]["value_0"]


def test_same_scale_without_conversion_unchanged(monkeypatch):
    expr, value = fake_evaluate(monkeypatch, {"gpa":5.0,"gpa_scale":"7.0"})
    assert (expr["value"], value) == (4.5, 5.0)


def test_official_equivalence_changes_only_threshold_and_has_provenance(monkeypatch):
    expr, value = fake_evaluate(monkeypatch, profile())
    assert (expr["value"], value) == (2.4, 3.6)
    assert "Griffith" in expr["note"]
    assert "International-Academic-Merit-Scholarship-GPA-Conversion.pdf" in expr["note"]
    assert expr["source_ids"] == [SRC]


@pytest.mark.parametrize("changes", [
    {"gpa_minimum_passing_grade":None},
    {"gpa_minimum_passing_grade":3},
    {"gpa_qualification_type":None},
    {"gpa_qualification_type":"secondary"},
    {"griffith_commencement_intake":"2025-T3"},
    {"gpa_scale":"100"},
    {"gpa_scale":"7.0"},
])
def test_missing_ambiguous_or_unsupported_equivalence_stays_unknown(monkeypatch, changes):
    p=profile()
    p.update(changes)
    expr, actual = fake_evaluate(monkeypatch, p)
    assert actual is None or changes.get("gpa_scale") == "7.0"
    assert expr["value"] == 4.5


def test_other_scholarship_cannot_borrow_table(monkeypatch):
    expr, actual = fake_evaluate(monkeypatch, profile(), sid="griffith_guprs")
    assert actual is None
    assert expr["value"] == 4.5


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("gpa,expected",[(3.6,"satisfied"),(2.3,"violated")])
def test_real_swi_prolog_uses_official_threshold(gpa,expected):
    p=profile()
    p["gpa"]=gpa
    result=bridge.evaluate_verified_tree([RULE],p,get_actual_value,{SRC},scholarship_id=SID)
    assert result["status"] == expected
    assert result["conditions"][0]["expected"] == 2.4
    assert result["conditions"][0]["actual"] == gpa
