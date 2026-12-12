"""Regression for country alias comparison in verified Prolog expressions.

No Python eligibility decision is made; this checks only the values sent
through the established SWI-Prolog bridge.
"""
import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import _compile_rule


@pytest.mark.parametrize("provided,expected,operator,want", [
    ("VN", "VN", "equals", "Vietnam"),
    ("VN", "Vietnam", "equals", "Vietnam"),
    ("Viet Nam", "VN", "equals", "Vietnam"),
    ("SG", "Singapore", "equals", "Singapore"),
    ("Singapore", "SG", "equals", "Singapore"),
    ("VN", ["SG", "VN"], "one_of", ["Singapore", "Vietnam"]),
])
def test_canonicalize_both_rule_and_profile_sides(provided, expected, operator, want):
    rule = {
        "field": "nationality", "operator": operator, "expected": expected,
        "verified": True, "source_ids": ["official_source"],
    }
    values = {}
    compiled = _compile_rule(rule, {"nationality": provided}, get_actual_value,
                             {"official_source"}, values, "country")
    assert values["country"] == ("Singapore" if provided in ("SG", "Singapore") else "Vietnam")
    assert compiled["values" if operator == "one_of" else "value"] == want


def test_missing_nationality_stays_unknown_input():
    rule = {"field": "nationality", "operator": "equals", "expected": "VN",
            "verified": True, "source_ids": ["official_source"]}
    values = {}
    compiled = _compile_rule(rule, {}, get_actual_value,
                             {"official_source"}, values, "country")
    assert values["country"] is None
    assert compiled["value"] == "Vietnam"


def test_other_fields_are_not_rewritten():
    rule = {"field": "degree_level", "operator": "equals", "expected": "master",
            "verified": True, "source_ids": ["official_source"]}
    values = {}
    compiled = _compile_rule(rule, {"degree_level": "master"}, get_actual_value,
                             {"official_source"}, values, "degree")
    assert compiled["value"] == "master"
    assert values["degree"] == "master"
