
from __future__ import annotations

import math
from typing import Any

from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
)

from .scholarship_prolog_bridge import (
    combine_with_prolog,
)

from .verified_tree_bridge import (
    RuleTreeError,
    evaluate_verified_tree,
)


# ============================================================
# SCHOLARPATH - VERIFIED ELIGIBILITY EVALUATOR
#
# SWI-Prolog is the authoritative reasoning engine.
#
# Python responsibilities:
# - Validate rule structure and evidence metadata
# - Resolve applicant profile values
# - Check GPA grading scales
# - Identify language and academic certificates
# - Prepare verified rules for SWI-Prolog
# - Format the API response
#
# SWI-Prolog responsibilities:
# - Atomic requirement comparisons
# - AND / OR logical reasoning
# - Three-valued eligibility evaluation
# - Recursive rule-tree evaluation
# - Explanation-tree statuses
#
# No Python eligibility fallback is permitted.
# ============================================================


ALLOWED_OPERATORS = {
    "minimum",
    "maximum",
    "equals",
    "one_of",
}

GROUP_OPERATORS = {
    "all",
    "any",
}

ALLOWED_FIELDS = {
    "nationality",
    "degree_level",
    "field",
    "gpa",
    "ielts",
    "toefl",
    "budget_usd",
    "language_certificates",
    "academic_tests",
}


class UnverifiedRuleError(ValueError):
    """A requirement lacks adequate verification metadata."""


# ============================================================
# 1. TARGET LOOKUP
# ============================================================


def get_target(
    target_id: str,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    for item in items:
        if item.get("id") == target_id:
            return item

    raise ValueError(
        f"Unknown target ID: {target_id}"
    )


# ============================================================
# 2. VALUE HELPERS
# ============================================================


def is_present(value: Any) -> bool:
    return value is not None and value != ""


def numeric_score(value: Any) -> float | None:
    """
    Parse a numeric score without converting between
    different test types.

    SAT is not converted to IELTS.
    TOEIC is not converted to TOEFL.
    """

    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        number = float(value)

    elif isinstance(value, str):
        try:
            number = float(
                value.strip().replace(",", ".")
            )
        except ValueError:
            return None

    else:
        return None

    if not math.isfinite(number):
        return None

    return number


# ============================================================
# 3. CERTIFICATE LOOKUP
# ============================================================


def get_certificate_score(
    profile: dict[str, Any],
    field: str,
    certificate: str,
) -> float | None:
    """
    Find an explicitly named test.

    Language certificates use:
        certificate

    Academic tests use:
        exam

    Only matching test names are considered.

    If multiple numeric records match, the highest
    score is returned.

    This function does not establish certificate
    validity, expiration, accepted test version,
    or institutional score-combination policies.
    """

    records = profile.get(field)

    if not isinstance(records, list):
        return None

    name_key = (
        "certificate"
        if field == "language_certificates"
        else "exam"
    )

    scores: list[float] = []

    for record in records:
        if not isinstance(record, dict):
            continue

        if record.get(name_key) != certificate:
            continue

        score = numeric_score(
            record.get("score")
        )

        if score is not None:
            scores.append(score)

    if not scores:
        return None

    return max(scores)


# ============================================================
# 4. PROFILE FIELD RESOLUTION
# ============================================================


def get_actual_value(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> Any:
    """
    Resolve the actual applicant value for a rule.

    This function only retrieves and normalizes data.
    It does not decide whether a requirement is satisfied.
    """

    field = rule["field"]

    if field in {
        "language_certificates",
        "academic_tests",
    }:
        certificate = rule.get("certificate")

        if not isinstance(certificate, str):
            raise ValueError(
                "Certificate rule requires a certificate name"
            )

        if not certificate.strip():
            raise ValueError(
                "Certificate name cannot be empty"
            )

        return get_certificate_score(
            profile,
            field,
            certificate,
        )

    if field == "field":
        return (
            profile.get("field")
            or profile.get("target_field_of_study")
        )

    if field == "degree_level":
        return (
            profile.get("degree_level")
            or profile.get("target_degree_level")
        )

    return profile.get(field)


# ============================================================
# 5. RULE VALIDATION
# ============================================================


def validate_rule(
    rule: dict[str, Any],
) -> None:
    """
    Validate supported rule structure and evidence.

    This checks metadata consistency, but does not
    independently authenticate the source documents.
    """

    if not isinstance(rule, dict):
        raise ValueError(
            "Eligibility rule must be an object"
        )

    operator = rule.get("operator")

    # --------------------------------------------------------
    # Nested rule groups
    # --------------------------------------------------------

    if not isinstance(operator, str):
        raise ValueError("Rule operator must be a string")

    if operator == "not":
        if not isinstance(rule.get("rule"), dict):
            raise ValueError("not requires one child rule")

        validate_rule(rule["rule"])
        return

    if operator == "at_least":
        children = rule.get("rules")
        count = rule.get("count")

        if (
            not isinstance(children, list) or not children
            or isinstance(count, bool)
            or not isinstance(count, int)
            or not 1 <= count <= len(children)
        ):
            raise ValueError(
                "at_least requires 1 <= count <= number of children"
            )

        for child in children:
            validate_rule(child)

        return

    if operator in GROUP_OPERATORS:
        children = rule.get("rules")

        if (
            not isinstance(children, list)
            or not children
        ):
            raise ValueError(
                "Rule group requires nonempty rules"
            )

        for child in children:
            validate_rule(child)

        return

    # --------------------------------------------------------
    # Atomic operators
    # --------------------------------------------------------

    if operator not in ALLOWED_OPERATORS:
        raise ValueError(
            f"Unsupported rule operator: {operator}"
        )

    # --------------------------------------------------------
    # Supported profile fields
    # --------------------------------------------------------

    field = rule.get("field")

    if field not in ALLOWED_FIELDS:
        raise ValueError(
            f"Unsupported profile field: {field}"
        )

    # --------------------------------------------------------
    # Evidence metadata
    # --------------------------------------------------------

    sources = rule.get("source_ids")

    if (
        rule.get("verified") is not True
        or not isinstance(sources, list)
        or not sources
        or not all(
            isinstance(source, str) and source.strip()
            for source in sources
        )
    ):
        raise UnverifiedRuleError(
            "At least one rule lacks verification evidence"
        )

    # --------------------------------------------------------
    # Exact certificate identification
    # --------------------------------------------------------

    if field in {
        "language_certificates",
        "academic_tests",
    }:
        certificate = rule.get("certificate")

        if (
            not isinstance(certificate, str)
            or not certificate.strip()
        ):
            raise ValueError(
                "A certificate rule must name the exact test"
            )

    # --------------------------------------------------------
    # GPA grading scale
    # --------------------------------------------------------

    if field == "gpa":
        if not is_present(rule.get("scale")):
            raise ValueError(
                "GPA rule requires the source grading scale"
            )

    # --------------------------------------------------------
    # Expected values
    # --------------------------------------------------------

    expected = rule.get("expected")

    if operator in {"minimum", "maximum"}:
        if (
            isinstance(expected, bool)
            or not isinstance(expected, (int, float))
            or not math.isfinite(expected)
        ):
            raise ValueError(
                "Numeric requirement needs a finite threshold"
            )

    if operator == "one_of":
        if not isinstance(expected, list):
            raise ValueError(
                "one_of requires an expected list"
            )


# ============================================================
# 6. TRUSTED SOURCE REGISTRY
# ============================================================


def trusted_source_ids() -> set[str]:
    """
    Return uniquely identified sources from the
    local verified catalog.

    Source presence is necessary but does not prove
    that a cited page supports a particular rule.

    Detailed source review is handled by the
    Knowledge Base verification workflow.
    """

    sources = get_verified_sources()

    if not isinstance(sources, list):
        raise RuleTreeError(
            "Invalid source registry"
        )

    found: set[str] = set()
    duplicates: set[str] = set()

    for source in sources:
        if not isinstance(source, dict):
            continue

        source_id = source.get("id")

        if (
            not isinstance(source_id, str)
            or not source_id.strip()
        ):
            continue

        if source_id in found:
            duplicates.add(source_id)

        found.add(source_id)

    return found - duplicates


# ============================================================
# 7. SINGLE-RULE EVALUATION
# ============================================================


def evaluate_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """
    Backward-compatible API for evaluating one rule.

    This function never evaluates eligibility in Python.
    It delegates the complete rule to SWI-Prolog.
    """

    validate_rule(rule)

    result = evaluate_verified_tree(
        rules=[rule],
        profile=profile,
        resolver=get_actual_value,
        trusted_sources=trusted_source_ids(),
    )

    return result["conditions"][0]


def evaluate_atomic_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """
    Backward-compatible API for an atomic rule.

    The actual comparison is performed by SWI-Prolog.
    """

    if rule.get("operator") in GROUP_OPERATORS:
        raise ValueError(
            "Expected an atomic requirement"
        )

    return evaluate_rule(
        rule,
        profile,
    )


# ============================================================
# 8. VERIFIED TARGET ELIGIBILITY EVALUATION
# ============================================================


def evaluate_target(
    target: dict[str, Any],
    profile: dict[str, Any],
    target_type: str,
) -> dict[str, Any]:
    """
    Evaluate a complete rule tree using one SWI-Prolog call.

    Python:
      - Validates requirement completeness
      - Validates rule structure and metadata
      - Resolves profile data
      - Checks source references

    SWI-Prolog:
      - Evaluates atomic requirements
      - Evaluates nested AND / OR groups
      - Determines three-valued eligibility
      - Produces the explanation tree

    Rule satisfaction does not guarantee university
    admission or actual scholarship funding.
    """

    if target_type not in {
        "admission",
        "scholarship",
    }:
        raise ValueError(
            "Unsupported target type"
        )

    if (
        not isinstance(target, dict)
        or not isinstance(profile, dict)
    ):
        raise ValueError(
            "Target and profile must be objects"
        )

    verification = target.get("verification")

    if not isinstance(verification, dict):
        verification = {}

    rules = target.get("eligibility_rules")

    base = {
        "target_id": target.get("id"),
        "target_type": target_type,
        "name": (
            target.get("program_name")
            or target.get("name")
        ),
        "status": "unknown",
        "reasoning_engine": "not_evaluated",
        "conditions": [],
        "evaluation_performed": False,
    }

    # --------------------------------------------------------
    # Only complete, verified rule sets can be evaluated.
    # --------------------------------------------------------

    ready = (
        verification.get(
            "eligibility_automation_ready"
        ) is True
        and verification.get(
            "requirements_complete"
        ) is True
    )

    if not ready:
        return {
            **base,
            "reason": (
                "Verified eligibility rules are not complete"
            ),
        }

    # --------------------------------------------------------
    # An empty rule set never means eligible.
    # --------------------------------------------------------

    if (
        not isinstance(rules, list)
        or not rules
    ):
        return {
            **base,
            "reason": (
                "No eligibility rules available"
            ),
        }

    # --------------------------------------------------------
    # Validate the rules and source references.
    # --------------------------------------------------------

    try:
        for rule in rules:
            validate_rule(rule)

        # ----------------------------------------------------
        # Single call for the complete rule tree.
        #
        # No Python recursion for eligibility decisions.
        # ----------------------------------------------------

        result = evaluate_verified_tree(
            rules=rules,
            profile=profile,
            resolver=get_actual_value,
            trusted_sources=trusted_source_ids(),
        )

    except (
        UnverifiedRuleError,
        RuleTreeError,
        ValueError,
        TypeError,
    ) as exc:
        # Untrusted or malformed requirement data must
        # not result in a positive eligibility decision.
        return {
            **base,
            "reason": str(exc),
        }

    # --------------------------------------------------------
    # Verify the reported inference engine.
    # --------------------------------------------------------

    if (
        result.get("reasoning_engine")
        != "swi_prolog"
    ):
        raise RuntimeError(
            "Verified eligibility requires SWI-Prolog"
        )

    if result.get("status") not in {
        "satisfied",
        "violated",
        "unknown",
    }:
        raise RuntimeError(
            "Invalid SWI-Prolog eligibility status"
        )

    # --------------------------------------------------------
    # Preserve the existing frontend response contract.
    # --------------------------------------------------------

    return {
        **base,
        "status": result["status"],
        "reasoning_engine": "swi_prolog",
        "conditions": result["conditions"],
        "evaluation_performed": True,
        "reason": (
            "Preliminary eligibility evaluated by the "
            "unified SWI-Prolog reasoning engine. "
            "Admission or funding is not guaranteed."
        ),
    }


# ============================================================
# 9. COMPLETE PROFILE EVALUATION
# ============================================================


def evaluate_profile(
    profile: dict[str, Any],
    program_id: str | None = None,
    scholarship_id: str | None = None,
) -> dict[str, Any]:
    """
    Evaluate university admission and scholarship
    eligibility independently.

    This does not confirm that a scholarship covers
    the selected university program.
    """

    if not program_id and not scholarship_id:
        raise ValueError(
            "program_id or scholarship_id is required"
        )

    if not isinstance(profile, dict):
        raise ValueError(
            "profile must be an object"
        )

    results: list[dict[str, Any]] = []

    # --------------------------------------------------------
    # University admission
    # --------------------------------------------------------

    if program_id:
        program = get_target(
            program_id,
            get_verified_programs(),
        )

        results.append(
            evaluate_target(
                program,
                profile,
                "admission",
            )
        )

    # --------------------------------------------------------
    # Scholarship eligibility
    # --------------------------------------------------------

    if scholarship_id:
        scholarship = get_target(
            scholarship_id,
            get_verified_scholarships(),
        )

        results.append(
            evaluate_target(
                scholarship,
                profile,
                "scholarship",
            )
        )

    # --------------------------------------------------------
    # Combined logical AND evaluated by SWI-Prolog.
    # --------------------------------------------------------

    overall = combine_with_prolog(
        [
            result["status"]
            for result in results
        ]
    )

    return {
        "overall_status": overall,
        "reasoning_engine": "swi_prolog",
        "results": results,
        "program_scholarship_coverage_checked": False,
        "note": (
            "Admission and scholarship eligibility are "
            "evaluated independently. This does not confirm "
            "that a scholarship funds the selected program."
        ),
    }
