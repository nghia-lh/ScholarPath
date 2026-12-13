
"""
ScholarPath - Verified Rule Tree Adapter.

Compile evidence-backed rules to the existing Prolog JSON DSL.
Python validates and resolves inputs, but SWI-Prolog alone
determines eligibility and explanation-tree statuses.
"""

from __future__ import annotations

import math
import shutil
import copy
from typing import Any, Callable

from .prolog_bridge import evaluate_requirements
from .fact_identity import same_json_fact
from .academic_background import CreditLowerBound


OPERATORS = {
    "minimum": "min",
    "maximum": "max",
    "equals": "equals",
    "one_of": "in",
}

GROUPS = {"all", "any"}


class RuleTreeError(ValueError):
    """Invalid or untrusted verified rule tree."""


class PrologResponseError(RuntimeError):
    """Engine response integrity failure, not an applicant or policy error."""


def canonicalize_nationality_label(value: Any) -> Any:
    """Normalize unambiguous country aliases on BOTH sides of Prolog comparisons.

    This does not decide which nationalities are eligible. All eligibility
    checks, including exclusions, remain in SWI-Prolog.
    """
    if not isinstance(value, str) or not value.strip():
        return value
    aliases = {
        "australia": "Australia", "au": "Australia", "aus": "Australia",
        "new zealand": "New Zealand", "nz": "New Zealand", "nzl": "New Zealand",
        "aotearoa": "New Zealand",
        "singapore": "Singapore", "sg": "Singapore", "sgp": "Singapore",
        "republic of singapore": "Singapore",
        "vietnam": "Vietnam", "viet nam": "Vietnam", "vn": "Vietnam",
        "vnm": "Vietnam", "socialist republic of viet nam": "Vietnam",
        # Official ASEAN scholarship pages use country names that differ from
        # common applicant labels. Canonicalize BOTH profile and rule values.
        "laos": "Laos", "lao pdr": "Laos",
        "lao people's democratic republic": "Laos", "lao peoples democratic republic": "Laos",
        "brunei": "Brunei", "brunei darussalam": "Brunei",
        "timor-leste": "Timor-Leste", "timor leste": "Timor-Leste",
        "east timor": "Timor-Leste",
    }
    return aliases.get(value.strip().casefold(), value.strip())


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

    if operator == "conditional":
        # A reviewed requirement restricted to a reviewed applicability
        # condition, e.g. GRE only for a particular programme/field.
        # No Python decision about whether the condition holds.
        condition = rule.get("condition")
        consequence = rule.get("rule")
        if not isinstance(condition, dict) or not isinstance(consequence, dict):
            raise RuleTreeError(
                "conditional requires condition and rule objects"
            )
        return {
            "kind": "conditional",
            "condition": _compile_rule(
                condition, profile, resolver, trusted_sources,
                values, f"{key}_condition",
            ),
            "requirement": _compile_rule(
                consequence, profile, resolver, trusted_sources,
                values, f"{key}_requirement",
            ),
        }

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
        resolved = resolver(profile, rule)
        lower_bound = isinstance(resolved, CreditLowerBound)
        if lower_bound and (field != "completed_subject_credits" or operator not in {"minimum", "maximum"}):
            raise RuleTreeError("Credit lower bounds require a numeric coursework rule")
        actual = _safe_scalar(resolved.value if lower_bound else resolved)
    except (KeyError, TypeError, ValueError) as exc:
        raise RuleTreeError(
            f"Cannot resolve field {field}"
        ) from exc

    # Compare canonical country labels, not an ISO alias against a full name.
    # SWI-Prolog still makes the eligibility decision.
    if field == "nationality":
        actual = canonicalize_nationality_label(actual)
        if operator == "one_of":
            expected = [canonicalize_nationality_label(v) for v in expected]
        elif operator == "equals":
            expected = canonicalize_nationality_label(expected)

    note = None
    profile_input_field = None

    # Reject wrong-typed boolean operands before compiling the policy. A
    # numeric 0/1 or a text yes/no is not a JSON boolean declaration.
    if actual is not None:
        expected_values = expected if operator == "one_of" else [expected]
        boolean_only = all(type(v) is bool for v in expected_values)
        boolean_allowed = any(type(v) is bool for v in expected_values)
        if ((boolean_only and type(actual) is not bool)
                or (type(actual) is bool and not boolean_allowed)):
            actual = None
            note = "Incompatible fact type; a valid declaration is needed."

    # Match the core's explicit missing sentinels for transport integrity.
    if isinstance(actual, str) and actual in {"unknown", "null", "not_provided"}:
        actual = None

    # This is a comparability check, not eligibility logic.
    # Never guess a conversion between GPA scales.
    if field == "gpa":
        required_scale = rule.get("scale")
        actual_scale = profile.get("gpa_scale")

        def _scale_number(v):
            try:
                if isinstance(v, bool) or v is None or str(v).strip() == "":
                    return None
                n = float(v)
                return n if math.isfinite(n) and n > 0 else None
            except (ValueError, TypeError, OverflowError):
                return None

        required_number = _scale_number(required_scale)
        actual_number = _scale_number(actual_scale)
        # "4" and "4.0" represent the same grading scale, not a conversion.
        if (required_number is None or actual_number is None
                or required_number != actual_number
                or isinstance(actual, bool)
                or not isinstance(actual, (int, float))
                or not 0 <= actual <= actual_number):
            actual = None
            note = (
                "GPA scales are missing or incompatible; "
                "a comparable GPA on the required scale or an applicable official equivalence is needed. No document upload is required."
            )

    if field == "is_maastricht_2027_35_or_younger_on_sept_1" and source_ids == ["src_maastricht_nl_high_potential_scholarship"]:
        claims = profile.get("institutional_claims")
        scoped = claims.get("maastricht_2027") if isinstance(claims, dict) else None
        if isinstance(scoped, dict) and scoped.get("date_of_birth") not in (None, ""):
            profile_input_field = "date_of_birth"
            note = ("SWI-Prolog evaluated the declared birth date against the 1 September 2027 age limit."
                    if actual is not None else "The supplied birth date or age declaration is invalid, conflicting, or not comparable; review the input.")

    griffith_qualification_fields = {
        "has_guiprs_2027_honours_2a_or_equivalent": "griffith_guiprs",
        "has_guprs_2027_first_class_honours": "griffith_guprs",
        "has_guprs_2027_significant_research_masters": "griffith_guprs",
    }
    if field in griffith_qualification_fields and source_ids == ["src_" + griffith_qualification_fields[field]]:
        claims = profile.get("institutional_claims")
        scoped = claims.get(griffith_qualification_fields[field]) if isinstance(claims, dict) else None
        raw = scoped.get(field) if isinstance(scoped, dict) else None
        if actual is True and raw is None:
            profile_input_field = "academic_history"
            note = ("SWI-Prolog established a reviewed qualification pathway from the declared academic history. "
                    "See Griffith Equivalent Qualifications for HDR Program Admission (research-study/equivalent-qualifications) "
                    "and the separate research readiness explanation. This is not an admission or award decision.")

    if rule.get("official_gpa_reference_note") and note is None:
        note = rule["official_gpa_reference_note"]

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

    if profile_input_field is not None:
        expression["profile_input_field"] = profile_input_field
    if lower_bound:
        expression["actual_is_lower_bound"] = True
        expression["note"] = "Declared completed-credit subtotal, not an exhaustive total. SWI-Prolog evaluates the lower bound."
    if operator == "one_of":
        expression["values"] = expected
    else:
        expression["value"] = expected

    return expression



# Validate the transport envelope, not Prolog's inference. A corrupt/misaligned
# explanation must never be paired with another verified requirement in the UI.
_PROLOG_NODE_STATUSES = frozenset({"satisfied", "violated", "unknown"})


def _validate_prolog_explanation(
    output: Any, expression: dict[str, Any], path: str, values: dict[str, Any],
) -> None:
    """Ensure Prolog echoed the requested tree, in order, without missing nodes.

    This guard deliberately does NOT recalculate any eligibility status in
    Python: all comparisons and AND/OR/NOT/conditional logic belong to Prolog.
    """
    if not isinstance(output, dict):
        raise PrologResponseError(f"{path}: Prolog explanation must be an object")
    if output.get("status") not in _PROLOG_NODE_STATUSES:
        raise PrologResponseError(f"{path}: invalid Prolog explanation status")
    if not same_json_fact(output.get("expression"), expression):
        raise PrologResponseError(f"{path}: Prolog explanation differs from requested rule")

    kind = expression["kind"]
    if kind in {"all", "any", "at_least"}:
        expected_children = expression["items"]
    elif kind == "not":
        expected_children = [expression["item"]]
    elif kind == "conditional":
        expected_children = [expression["condition"], expression["requirement"]]
        if output.get("applicability") not in {
            "applies", "not_applicable", "unknown",
        }:
            raise PrologResponseError(f"{path}: invalid Prolog applicability")
    else:
        expected_children = []
        if "actual" not in output or not same_json_fact(output["actual"], values[expression["field"]]):
            raise PrologResponseError(f"{path}: Prolog actual differs from submitted fact")

    children = output.get("children", [])
    if not isinstance(children, list) or len(children) != len(expected_children):
        raise PrologResponseError(f"{path}: incomplete Prolog explanation children")
    for index, (child, requested) in enumerate(zip(children, expected_children)):
        _validate_prolog_explanation(child, requested, f"{path}.children[{index}]", values)


def _validate_prolog_response(result: Any, compiled: list[dict[str, Any]], values: dict[str, Any]) -> None:
    if not isinstance(result, dict):
        raise PrologResponseError("SWI-Prolog result must be an object")
    if result.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError("Verified evaluation must use SWI-Prolog")
    if result.get("status") not in {"eligible", "ineligible", "unknown"}:
        raise PrologResponseError("Invalid SWI-Prolog overall status")
    checks = result.get("checks")
    if not isinstance(checks, list) or len(checks) != len(compiled):
        raise PrologResponseError("SWI-Prolog check count differs from requested rules")
    for index, (check, request) in enumerate(zip(checks, compiled)):
        if not isinstance(check, dict) or check.get("id") != request["id"]:
            raise PrologResponseError(f"SWI-Prolog check ID/order mismatch at {index}")
        _validate_prolog_explanation(check, request["expr"], f"checks[{index}]", values)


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

    if operator == "conditional":
        children = result.get("children", [])
        if not isinstance(children, list) or len(children) != 2:
            raise RuleTreeError("Invalid Prolog conditional explanation")
        applicability = result.get("applicability")
        if applicability not in {"applies", "not_applicable", "unknown"}:
            raise RuleTreeError("Invalid conditional applicability status")
        return {
            "field": "rule_group",
            "operator": "conditional",
            "expected": None,
            "actual": None,
            "status": result["status"],
            "applicability": applicability,
            "source_ids": [],
            "note": {
                "applies": "Scope applies; the requirement must be met.",
                "not_applicable": (
                    "Scope does not apply; this requirement is not imposed."
                ),
                "unknown": (
                    "Scope is unknown; eligibility cannot be inferred."
                ),
            }[applicability],
            "children": [_restore_tree(child) for child in children],
        }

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

    is_lower_bound = expression.get("actual_is_lower_bound") is True
    return {
        "field": expression.get("source_field"),
        "certificate": expression.get("certificate"),
        "operator": expression.get("original_operator"),
        "expected": (
            expression.get("values")
            if operator == "in"
            else expression.get("value")
        ),
        # Keep the established missing-input UI contract for unresolved totals.
        # Expose the observed subtotal separately, without claiming an exact total.
        "actual": None if is_lower_bound and result["status"] == "unknown" else result.get("actual"),
        **({"observed_lower_bound": result.get("actual"), "actual_is_lower_bound": True} if is_lower_bound else {}),
        "status": result["status"],
        "source_ids": expression.get("source_ids", []),
        "note": expression.get("note"),
        **({"profile_input_field": expression["profile_input_field"]} if expression.get("profile_input_field") else {}),
    }



def _apply_official_griffith_gpa_reference(
    rules: list[dict[str, Any]], profile: dict[str, Any],
) -> list[dict[str, Any]]:
    """Prepare evidence-backed comparison operands; Prolog decides the result.

    An official threshold table is not a formula for converting GPAs. We
    replace the expected 4.5/7 threshold by the *published equivalent minimum*
    on the student's original scale, leaving their actual grade unchanged.
    The substitution only applies to the exact Griffith Merit threshold and
    its independently reviewed 2026-2027 tertiary reference.
    """
    from .scholarship_gpa_reference import GpaReferenceRequest, lookup_reference

    scale = profile.get("gpa_scale")
    mark = profile.get("gpa_minimum_passing_grade")
    qualification = profile.get("gpa_qualification_type")
    intake = profile.get("griffith_commencement_intake")
    cycle = profile.get("gpa_reference_academic_cycle")
    reviewed_intakes = {f"{year}-T{term}" for year in (2026, 2027) for term in (1, 2, 3)}
    # A malformed, conflicting or explicitly different intake must not borrow
    # a reviewed table merely because its first four characters resemble a year.
    if intake not in (None, "") and (not isinstance(intake, str) or intake not in reviewed_intakes):
        return rules
    if cycle is None and isinstance(intake, str) and intake in reviewed_intakes:
        cycle = "2026-2027"
    if (cycle != "2026-2027" or qualification != "tertiary"
            or isinstance(scale, bool) or str(scale).strip() not in {"4", "4.0", "10", "10.0", "100", "100.0"}
            or isinstance(mark, bool) or not isinstance(mark, (int, float))):
        return rules
    try:
        score = profile.get("gpa")
        if isinstance(score, bool):
            return rules
        request = GpaReferenceRequest(
            scholarship_id="griffith_international_academic_merit",
            original_gpa=float(score), original_scale=int(float(scale)),
            minimum_passing_grade=float(mark), qualification_type="tertiary",
            academic_cycle=cycle,
        )
        reference = lookup_reference(request)
    except (ValueError, TypeError, OverflowError):
        return rules
    if (reference.get("status") != "official_threshold_available"
            or float(reference.get("target_minimum_gpa", -1)) != 4.5
            or float(reference.get("target_gpa_scale", -1)) != 7.0):
        return rules

    updated = copy.deepcopy(rules)

    def rewrite(node: dict[str, Any]) -> None:
        # Do not change any other rule or award; the exact GPA comparison is
        # still evaluated by SWI-Prolog with the original applicant value.
        if (node.get("field") == "gpa" and node.get("operator") == "minimum"
                and node.get("expected") == 4.5
                and str(node.get("scale")) in {"7", "7.0"}
                and "src_griffith_international_academic_merit" in node.get("source_ids", [])):
            node["expected"] = reference["original_scale_threshold"]
            node["scale"] = scale
            node["official_gpa_reference_note"] = (
                f"Official Griffith {cycle} tertiary GPA threshold table: "
                f"minimum {reference['original_scale_threshold']}/{int(float(scale))} "
                f"for passing mark {float(mark):g}; original requirement 4.5/7. "
                f"Source: {reference['source_url']} (registry: {reference['source_id']}; PDF p. 10)."
            )
        for child in node.get("rules", []):
            if isinstance(child, dict):
                rewrite(child)
        for key in ("rule", "condition"):
            child = node.get(key)
            if isinstance(child, dict):
                rewrite(child)

    for rule in updated:
        rewrite(rule)
    return updated


def evaluate_verified_tree(
    rules: list[dict[str, Any]],
    profile: dict[str, Any],
    resolver: Callable[[dict, dict], Any],
    trusted_sources: set[str],
    scholarship_id: str | None = None,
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

    # Match official GPA thresholds to the student's ORIGINAL scale before
    # constructing the Prolog expression. Only Griffith Merit has a reviewed
    # equivalent-threshold registry record at present. This operation supplies
    # documented operands, never an eligibility verdict.
    if scholarship_id == "griffith_international_academic_merit":
        rules = _apply_official_griffith_gpa_reference(rules, profile)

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

    _validate_prolog_response(result, compiled, values)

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
