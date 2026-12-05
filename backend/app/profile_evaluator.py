
"""
ScholarPath - Verified Profile Eligibility Evaluator.

SWI-Prolog is the authoritative reasoning engine.

Python responsibilities:
- Validate rule structure and verification references.
- Resolve applicant profile values.
- Identify academic and language certificates.
- Prepare the verified rule tree for SWI-Prolog.
- Preserve the frontend/API response contract.

SWI-Prolog responsibilities:
- Atomic requirement comparisons.
- AND / OR / NOT / AT_LEAST reasoning.
- Three-valued eligibility decisions.
- Recursive explanation-tree evaluation.

No Python eligibility fallback is permitted.

A preliminary eligibility result never guarantees
university admission or scholarship funding.
"""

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
from .professional_experience import (
    resolve_post_bachelor_professional_years,
)
from .verified_tree_bridge import (
    RuleTreeError,
    evaluate_verified_tree,
)


# ============================================================
# 1. RULE SCHEMA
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
    "not",
    "at_least",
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
    "professional_experience_years",
}


class UnverifiedRuleError(ValueError):
    """A rule lacks required verification references."""


# ============================================================
# 2. TARGET LOOKUP
# ============================================================

def get_target(
    target_id: str,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Find a catalog target by its canonical ID."""

    for item in items:
        if item.get("id") == target_id:
            return item

    raise ValueError(
        f"Unknown target ID: {target_id}"
    )


# ============================================================
# 3. VALUE HELPERS
# ============================================================

def is_present(value: Any) -> bool:
    """Check whether a value is provided."""
    return value is not None and value != ""


def numeric_score(value: Any) -> float | None:
    """
    Parse a numeric score.

    Does not convert between different test types
    or grading scales.

    Invalid values return None (unknown).
    """

    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except (ValueError, OverflowError):
            return None

    elif isinstance(value, str):
        try:
            number = float(
                value.strip().replace(",", ".")
            )
        except (ValueError, OverflowError):
            return None

    else:
        return None

    if not math.isfinite(number):
        return None

    return number


# ============================================================
# 4. CERTIFICATE LOOKUP
# ============================================================

def get_certificate_score(
    profile: dict[str, Any],
    field: str,
    certificate: str,
) -> float | None:
    """
    Find the score for an explicitly named test.

    language_certificates:
        Uses the 'certificate' property.

    academic_tests:
        Uses the 'exam' property.

    Only exactly matching names are considered.

    If multiple matching records exist, the highest
    numeric score is returned.

    This does not establish:
    - Certificate validity or authenticity.
    - Test expiration.
    - Accepted test versions.
    - Institutional score-combination policies.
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
# 5. PROFILE VALUE RESOLUTION
# ============================================================

def get_actual_value(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> Any:
    """
    Resolve the applicant value for a verified rule.

    This function retrieves or normalizes profile data.
    It NEVER determines rule satisfaction.

    SWI-Prolog performs the actual eligibility comparison.
    """

    field = rule["field"]

    # --------------------------------------------------------
    # Professional experience after Bachelor completion
    # --------------------------------------------------------

    if field == "professional_experience_years":
        return resolve_post_bachelor_professional_years(
            profile
        )

    # --------------------------------------------------------
    # Named certificates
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
                "Certificate rule requires an exact test name"
            )

        return get_certificate_score(
            profile,
            field,
            certificate,
        )

    # --------------------------------------------------------
    # Academic field
    # --------------------------------------------------------

    if field == "field":
        return (
            profile.get("field")
            or profile.get("target_field_of_study")
        )

    # --------------------------------------------------------
    # Target degree
    # --------------------------------------------------------

    if field == "degree_level":
        return (
            profile.get("degree_level")
            or profile.get("target_degree_level")
        )

    # --------------------------------------------------------
    # Remaining supported scalar fields
    # --------------------------------------------------------

    return profile.get(field)


# ============================================================
# 6. RULE VALIDATION
# ============================================================

def validate_rule(
    rule: dict[str, Any],
) -> None:
    """
    Validate rule structure and verification metadata.

    This is not an eligibility decision.

    The Evidence Gate must separately verify whether
    the complete set of requirements is trustworthy.
    """

    if not isinstance(rule, dict):
        raise ValueError(
            "Eligibility rule must be an object"
        )

    operator = rule.get("operator")

    if not isinstance(operator, str):
        raise ValueError(
            "Rule operator must be a string"
        )

    # --------------------------------------------------------
    # NOT
    # --------------------------------------------------------

    if operator == "not":
        child = rule.get("rule")

        if not isinstance(child, dict):
            raise ValueError(
                "not requires one child rule"
            )

        validate_rule(child)
        return

    # --------------------------------------------------------
    # AT_LEAST
    # --------------------------------------------------------

    if operator == "at_least":
        children = rule.get("rules")
        count = rule.get("count")

        if (
            not isinstance(children, list)
            or not children
            or isinstance(count, bool)
            or not isinstance(count, int)
            or not 1 <= count <= len(children)
        ):
            raise ValueError(
                "at_least requires 1 <= count "
                "<= number of children"
            )

        for child in children:
            validate_rule(child)

        return

    # --------------------------------------------------------
    # ALL / ANY
    # --------------------------------------------------------

    if operator in {"all", "any"}:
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

    field = rule.get("field")

    if (
        not isinstance(field, str)
        or field not in ALLOWED_FIELDS
    ):
        raise ValueError(
            f"Unsupported profile field: {field}"
        )

    # --------------------------------------------------------
    # Verification references
    # --------------------------------------------------------

    sources = rule.get("source_ids")

    if (
        rule.get("verified") is not True
        or not isinstance(sources, list)
        or not sources
        or not all(
            isinstance(source, str)
            and source.strip()
            for source in sources
        )
    ):
        raise UnverifiedRuleError(
            "At least one rule lacks verification evidence"
        )

    # --------------------------------------------------------
    # Certificate identity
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

    expected = rule.get("expected")

    # --------------------------------------------------------
    # Numeric thresholds
    # --------------------------------------------------------

    if operator in {"minimum", "maximum"}:
        if (
            isinstance(expected, bool)
            or not isinstance(expected, (int, float))
            or not math.isfinite(expected)
        ):
            raise ValueError(
                "Numeric requirement needs a finite threshold"
            )

    # --------------------------------------------------------
    # Membership options
    # --------------------------------------------------------

    if operator == "one_of":
        if (
            not isinstance(expected, list)
            or not expected
            or any(
                value is None
                or isinstance(value, (dict, list))
                or (
                    isinstance(value, float)
                    and not math.isfinite(value)
                )
                for value in expected
            )
        ):
            raise ValueError(
                "one_of requires a nonempty list "
                "of valid scalar values"
            )

    # --------------------------------------------------------
    # Equality values
    # --------------------------------------------------------

    if operator == "equals":
        if (
            expected is None
            or expected == ""
            or isinstance(expected, (dict, list))
            or (
                isinstance(expected, float)
                and not math.isfinite(expected)
            )
        ):
            raise ValueError(
                "equals requires a valid scalar expected value"
            )


# ============================================================
# 7. TRUSTED SOURCE REGISTRY
# ============================================================

def trusted_source_ids() -> set[str]:
    """
    Retrieve unique source identifiers from the verified
    Knowledge Base.

    Source presence alone does not prove that a quoted
    page supports a particular rule.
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
# 8. SINGLE-RULE EVALUATION
# ============================================================

def evaluate_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """
    Backward-compatible interface for one rule.

    All statuses are supplied by SWI-Prolog.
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
    Evaluate exactly one atomic requirement.

    Rule groups must use evaluate_rule().
    """

    if not isinstance(rule, dict):
        raise ValueError(
            "Expected an atomic requirement"
        )

    operator = rule.get("operator")

    if (
        not isinstance(operator, str)
        or operator in GROUP_OPERATORS
    ):
        raise ValueError(
            "Expected an atomic requirement"
        )

    return evaluate_rule(
        rule,
        profile,
    )


# ============================================================
# 9. VERIFIED TARGET EVALUATION
# ============================================================

def evaluate_target(
    target: dict[str, Any],
    profile: dict[str, Any],
    target_type: str,
) -> dict[str, Any]:
    """
    Evaluate complete verified requirements through SWI-Prolog.

    Python:
    - Checks readiness metadata.
    - Validates rule structure.
    - Resolves profile fields.
    - Prepares the Prolog call.

    SWI-Prolog:
    - Evaluates every atomic requirement.
    - Evaluates nested logical groups.
    - Produces the eligibility and explanation statuses.

    Rule satisfaction does not guarantee admission
    or actual scholarship funding.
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
    # Only verified, complete targets can be evaluated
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
    # Empty rules must not be treated as eligible
    # --------------------------------------------------------

    if (
        not isinstance(rules, list)
        or not rules
    ):
        return {
            **base,
            "reason": "No eligibility rules available",
        }

    # --------------------------------------------------------
    # Validate and delegate all reasoning to Prolog
    # --------------------------------------------------------

    try:
        for rule in rules:
            validate_rule(rule)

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
        return {
            **base,
            "reason": str(exc),
        }

    # --------------------------------------------------------
    # Enforce SWI-Prolog authority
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
    # Preserve the established API contract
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
# 10. PROFILE EVALUATION
# ============================================================

def evaluate_profile(
    profile: dict[str, Any],
    program_id: str | None = None,
    scholarship_id: str | None = None,
) -> dict[str, Any]:
    """
    Evaluate admission and scholarship requirements
    independently.

    The overall status is combined by SWI-Prolog.

    A matching scholarship does not necessarily cover
    the requested university program.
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
    # Admission requirements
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
    # Scholarship requirements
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
    # Overall AND is evaluated by SWI-Prolog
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
