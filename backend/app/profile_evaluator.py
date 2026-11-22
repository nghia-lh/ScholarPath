
from __future__ import annotations

import math
from typing import Any

from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
)

from .scholarship_prolog_bridge import (
    check_with_prolog,
    combine_with_prolog,
)


# ============================================================
# SCHOLARPATH - VERIFIED ELIGIBILITY EVALUATOR
#
# Module 11A
#
# - Verified rules only
# - Three-valued reasoning
# - Multiple language certificates
# - Academic standardized tests
# - Nested AND / OR conditions
# - GPA scale protection
# - SWI-Prolog reasoning
# - Backward compatibility with previous backend tests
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

    Evidence metadata must be present.

    This does not independently authenticate
    the cited source documents.
    """

    if not isinstance(rule, dict):
        raise ValueError(
            "Eligibility rule must be an object"
        )

    operator = rule.get("operator")

    # --------------------------------------------------------
    # Nested rule groups
    # --------------------------------------------------------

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
    # Atomic operator
    # --------------------------------------------------------

    if operator not in ALLOWED_OPERATORS:
        raise ValueError(
            f"Unsupported rule operator: {operator}"
        )

    # --------------------------------------------------------
    # Supported profile field
    # --------------------------------------------------------

    field = rule.get("field")

    if field not in ALLOWED_FIELDS:
        raise ValueError(
            f"Unsupported profile field: {field}"
        )

    # --------------------------------------------------------
    # Verified evidence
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
    # GPA scale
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
# 6. ATOMIC RULE EVALUATION
# ============================================================


def evaluate_atomic_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    field = rule["field"]
    operator = rule["operator"]
    expected = rule.get("expected")
    source_ids = rule["source_ids"]

    actual = get_actual_value(
        profile,
        rule,
    )

    note: str | None = None

    # --------------------------------------------------------
    # GPA must use the same grading scale
    # --------------------------------------------------------

    if field == "gpa":
        required_scale = rule["scale"]
        actual_scale = profile.get("gpa_scale")

        if (
            not is_present(actual_scale)
            or str(required_scale) != str(actual_scale)
        ):
            status = "unknown"

            note = (
                "GPA scale is missing or does not match "
                "the verified requirement scale."
            )

        else:
            result = check_with_prolog(
                operator,
                expected,
                actual,
            )

            status = result["status"]

    # --------------------------------------------------------
    # Other atomic conditions
    # --------------------------------------------------------

    else:
        result = check_with_prolog(
            operator,
            expected,
            actual,
        )

        status = result["status"]

    # --------------------------------------------------------
    # Certificate-specific explanation
    # --------------------------------------------------------

    if field in {
        "language_certificates",
        "academic_tests",
    }:
        certificate = rule["certificate"]

        if actual is None:
            note = (
                f"No usable score for {certificate} "
                "was provided. This does not establish "
                "ineligibility."
            )

        elif note is None:
            note = (
                f"Compared with the recorded "
                f"{certificate} score. "
                "Certificate validity and accepted "
                "versions are not automatically verified."
            )

    return {
        "field": field,
        "certificate": rule.get("certificate"),
        "operator": operator,
        "expected": expected,
        "actual": actual,
        "status": status,
        "source_ids": source_ids,
        "note": note,
    }


# ============================================================
# 7. RECURSIVE RULE EVALUATION
# ============================================================


def evaluate_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """
    Evaluate an atomic rule or a nested AND/OR group.

    all -> AND
    any -> OR

    Important:
    Nested OR groups must pass mode="or" explicitly.
    """

    operator = rule["operator"]

    if operator in GROUP_OPERATORS:
        children = [
            evaluate_rule(child, profile)
            for child in rule["rules"]
        ]

        statuses = [
            child["status"]
            for child in children
        ]

        mode = (
            "and"
            if operator == "all"
            else "or"
        )

        # FIX 1:
        # Preserve the group's actual logical operator.
        #
        # Previously calling combine_with_prolog(statuses)
        # made every group use AND, including "any".
        status = combine_with_prolog(
            statuses,
            mode=mode,
        )

        return {
            "field": "rule_group",
            "operator": operator,
            "expected": None,
            "actual": None,
            "status": status,
            "source_ids": [],
            "note": (
                "All child conditions are required."
                if operator == "all"
                else "At least one child condition is required."
            ),
            "children": children,
        }

    return evaluate_atomic_rule(
        rule,
        profile,
    )


# ============================================================
# 8. TARGET ELIGIBILITY EVALUATION
# ============================================================


def evaluate_target(
    target: dict[str, Any],
    profile: dict[str, Any],
    target_type: str,
) -> dict[str, Any]:
    """
    Evaluate only complete, evidence-backed rule sets.

    Incomplete or unverified requirements
    must remain unknown.
    """

    verification = target.get(
        "verification",
        {},
    )

    if not isinstance(verification, dict):
        verification = {}

    ready = (
        verification.get(
            "eligibility_automation_ready"
        ) is True
        and verification.get(
            "requirements_complete"
        ) is True
    )

    rules = target.get(
        "eligibility_rules",
        [],
    )

    base = {
        "target_id": target.get("id"),
        "target_type": target_type,
        "name": (
            target.get("program_name")
            or target.get("name")
        ),
        "status": "unknown",
        "reasoning_engine": "swi_prolog",
        "conditions": [],
        "evaluation_performed": False,
    }

    # --------------------------------------------------------
    # Requirement coverage is incomplete
    # --------------------------------------------------------

    if not ready:
        return {
            **base,
            "reason": (
                "Verified eligibility rules are not complete"
            ),
        }

    # --------------------------------------------------------
    # No rules recorded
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
    # Verify rule metadata before evaluation
    # --------------------------------------------------------

    try:
        for rule in rules:
            validate_rule(rule)

    except UnverifiedRuleError:
        return {
            **base,
            "reason": (
                "At least one rule lacks verification evidence"
            ),
        }

    # --------------------------------------------------------
    # Evaluate all top-level requirements
    # --------------------------------------------------------

    conditions = [
        evaluate_rule(rule, profile)
        for rule in rules
    ]

    statuses = [
        condition["status"]
        for condition in conditions
    ]

    # FIX 2:
    # The outer list uses AND by default.
    #
    # Do NOT pass mode="and" here.
    # Older tests monkeypatch combine_with_prolog
    # with a single-argument callable.
    status = combine_with_prolog(statuses)

    return {
        **base,
        "status": status,
        "conditions": conditions,
        "evaluation_performed": True,
        "reason": (
            "Evaluated recorded, verified requirement rules"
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
    Evaluate admission and scholarship independently.

    A scholarship evaluation does not confirm
    funding coverage for a selected program.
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
    # Overall logical AND
    # --------------------------------------------------------

    # FIX 3:
    # Keep the original single-argument interface.
    # AND is the default combination.
    overall = combine_with_prolog(
        [result["status"] for result in results]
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
