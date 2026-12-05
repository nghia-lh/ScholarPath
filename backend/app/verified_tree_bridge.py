
"""
ScholarPath - Verified Rule Tree Adapter.

Compile evidence-backed rules to the existing Prolog JSON DSL.
Python validates and resolves inputs, but SWI-Prolog alone
determines eligibility and explanation-tree statuses.
"""

from __future__ import annotations

import math
import shutil
from typing import Any, Callable

from .prolog_bridge import evaluate_requirements


OPERATORS = {
    "minimum": "min",
    "maximum": "max",
    "equals": "equals",
    "one_of": "in",
}

GROUPS = {"all", "any"}


class RuleTreeError(ValueError):
    """Invalid or untrusted verified rule tree."""


def _safe_scalar(value: Any) -> Any:
    """Represent unsupported applicant data as missing."""
    if value is None or value == "":
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    return None


def _compile_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
    resolver: Callable[[dict, dict], Any],
    trusted_sources: set[str],
    values: dict[str, Any],
    key: str,
) -> dict[str, Any]:
    """Compile a rule without evaluating its truth."""

    if not isinstance(rule, dict):
        raise RuleTreeError("Rule must be an object")

    operator = rule.get("operator")

    # Protect membership checks against arrays/objects.
    if not isinstance(operator, str):
        raise RuleTreeError(
            "Rule operator must be a string"
        )

    if operator == "not":
        child = rule.get("rule")
        if not isinstance(child, dict):
            raise RuleTreeError("not requires one child rule")
        return {
            "kind": "not",
            "item": _compile_rule(
                child, profile, resolver, trusted_sources,
                values, f"{key}_0",
            ),
        }

    if operator == "at_least":
        children = rule.get("rules")
        count = rule.get("count")
        if (
            not isinstance(children, list) or not children
            or isinstance(count, bool) or not isinstance(count, int)
            or not 1 <= count <= len(children)
        ):
            raise RuleTreeError(
                "at_least requires 1 <= count <= number of children"
            )
        return {
            "kind": "at_least",
            "count": count,
            "items": [
                _compile_rule(
                    child, profile, resolver, trusted_sources,
                    values, f"{key}_{index}",
                )
                for index, child in enumerate(children)
            ],
        }

    if operator in GROUPS:
        children = rule.get("rules")

        if not isinstance(children, list) or not children:
            raise RuleTreeError(
                "Rule group must contain at least one child"
            )

        return {
            "kind": operator,
            "items": [
                _compile_rule(
                    child,
                    profile,
                    resolver,
                    trusted_sources,
                    values,
                    f"{key}_{index}",
                )
                for index, child in enumerate(children)
            ],
        }

    if operator not in OPERATORS:
        raise RuleTreeError(
            f"Unsupported verified operator: {operator}"
        )

    field = rule.get("field")

    if not isinstance(field, str) or not field.strip():
        raise RuleTreeError("Rule field is missing")

    source_ids = rule.get("source_ids")

    if rule.get("verified") is not True:
        raise RuleTreeError(
            "An unverified rule cannot be evaluated"
        )

    if not isinstance(source_ids, list) or not source_ids:
        raise RuleTreeError(
            "Rule must reference verified sources"
        )

    if not all(
        isinstance(source_id, str)
        and source_id.strip()
        and source_id in trusted_sources
        for source_id in source_ids
    ):
        raise RuleTreeError(
            "A rule references an unknown or untrusted source"
        )

    expected = rule.get("expected")

    if operator in {"minimum", "maximum"}:
        if (
            isinstance(expected, bool)
            or not isinstance(expected, (int, float))
            or not math.isfinite(expected)
        ):
            raise RuleTreeError(
                "Numeric rule requires a finite threshold"
            )

    if operator == "one_of":
        if not isinstance(expected, list):
            raise RuleTreeError("one_of requires a list")

        if not expected or any(
            _safe_scalar(value) is None
            for value in expected
        ):
            raise RuleTreeError(
                "one_of contains invalid allowed values"
            )

    if operator == "equals":
        if _safe_scalar(expected) is None:
            raise RuleTreeError(
                "equals requires an expected value"
            )

    try:
        actual = _safe_scalar(resolver(profile, rule))
    except (KeyError, TypeError, ValueError) as exc:
        raise RuleTreeError(
            f"Cannot resolve field {field}"
        ) from exc

    note = None

    # This is a comparability check, not eligibility logic.
    # Never guess a conversion between GPA scales.
    if field == "gpa":
        required_scale = rule.get("scale")
        actual_scale = profile.get("gpa_scale")

        if (
            required_scale is None
            or actual_scale is None
            or str(required_scale) != str(actual_scale)
        ):
            actual = None
            note = (
                "GPA scales are missing or incompatible; "
                "an authenticated conversion is required."
            )

    values[key] = actual

    expression = {
        "kind": OPERATORS[operator],
        "field": key,
        "source_field": field,
        "source_ids": source_ids,
        "original_operator": operator,
        "certificate": rule.get("certificate"),
        "note": note,
    }

    if operator == "one_of":
        expression["values"] = expected
    else:
        expression["value"] = expected

    return expression


def _restore_tree(result: dict[str, Any]) -> dict[str, Any]:
    """Restore UI explanation format from Prolog output."""

    expression = result.get("expression", {})

    if not isinstance(expression, dict):
        raise RuleTreeError(
            "Invalid Prolog explanation expression"
        )

    operator = expression.get("kind")

    if not isinstance(operator, str):
        raise RuleTreeError(
            "Invalid Prolog explanation operator"
        )

    if operator in {"not", "at_least"}:
        count = (
            expression.get("count")
            if operator == "at_least"
            else None
        )

        return {
            "field": "rule_group",
            "operator": operator,
            "expected": count,
            "count": count,
            "actual": None,
            "status": result["status"],
            "source_ids": [],
            "note": (
                "The child condition is negated."
                if operator == "not"
                else (
                    f"At least {count} child conditions "
                    "are required."
                )
            ),
            "children": [
                _restore_tree(child)
                for child in result.get("children", [])
            ],
        }

    if operator in GROUPS:
        return {
            "field": "rule_group",
            "operator": operator,
            "expected": None,
            "actual": None,
            "status": result["status"],
            "source_ids": [],
            "note": (
                "All child conditions are required."
                if operator == "all"
                else (
                    "At least one child condition "
                    "is required."
                )
            ),
            "children": [
                _restore_tree(child)
                for child in result.get("children", [])
            ],
        }

    return {
        "field": expression.get("source_field"),
        "certificate": expression.get("certificate"),
        "operator": expression.get("original_operator"),
        "expected": (
            expression.get("values")
            if operator == "in"
            else expression.get("value")
        ),
        "actual": result.get("actual"),
        "status": result["status"],
        "source_ids": expression.get("source_ids", []),
        "note": expression.get("note"),
    }


def evaluate_verified_tree(
    rules: list[dict[str, Any]],
    profile: dict[str, Any],
    resolver: Callable[[dict, dict], Any],
    trusted_sources: set[str],
) -> dict[str, Any]:
    """
    Evaluate a complete verified tree in one SWI-Prolog call.

    trusted_sources must originate from the verified registry.
    The caller must separately enforce evidence completeness.
    """

    if shutil.which("swipl") is None:
        raise RuntimeError(
            "SWI-Prolog is required for verified eligibility"
        )

    if not isinstance(profile, dict):
        raise RuleTreeError("Profile must be an object")

    if not isinstance(rules, list) or not rules:
        raise RuleTreeError(
            "Verified requirements cannot be empty"
        )

    if not isinstance(trusted_sources, set) or any(
        not isinstance(source_id, str)
        for source_id in trusted_sources
    ):
        raise RuleTreeError(
            "Trusted source IDs must be a set of strings"
        )

    values: dict[str, Any] = {}

    compiled = [
        {
            "id": f"requirement_{index}",
            "expr": _compile_rule(
                rule,
                profile,
                resolver,
                trusted_sources,
                values,
                f"value_{index}",
            ),
        }
        for index, rule in enumerate(rules)
    ]

    result = evaluate_requirements(compiled, values)

    if result.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError(
            "Verified evaluation must use SWI-Prolog"
        )

    status_map = {
        "eligible": "satisfied",
        "ineligible": "violated",
        "unknown": "unknown",
    }

    overall = status_map.get(result.get("status"))

    if overall is None:
        raise RuntimeError(
            "Unexpected eligibility result from SWI-Prolog"
        )

    return {
        "status": overall,
        "conditions": [
            _restore_tree(check)
            for check in result["checks"]
        ],
        "reasoning_engine": "swi_prolog",
    }
