
"""ScholarPath verified profile evaluator.

SWI-Prolog is the sole eligibility reasoning engine.
The application service must enforce the Evidence Gate
before invoking evaluate_target for real catalog data.

Applicant profile values are self-reported unless
authenticated separately.
"""

from __future__ import annotations

import math
from typing import Any

from .professional_experience import (
    resolve_post_bachelor_professional_years,
)
from .research_profile import resolve_research_count
from .academic_background import ACADEMIC_FIELDS, resolve_academic_value
from .qualification_dates import (
    test_date_comparable,
    validate_test_date_window,
)
from .scholarship_prolog_bridge import combine_with_prolog
from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
)
from .verified_tree_bridge import (
    RuleTreeError,
    evaluate_verified_tree,
)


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

RESEARCH_FIELDS = {
    "research_papers_declared_count",
    "research_papers_accepted_count",
    "research_papers_published_count",
}

ALLOWED_FIELDS = {
    "nationality",
    "degree_level",
    "field",
    "previous_field_of_study",
    "gpa",
    "ielts",
    "toefl",
    "budget_usd",
    "language_certificates",
    "academic_tests",
    "professional_experience_years",
} | RESEARCH_FIELDS | ACADEMIC_FIELDS


class UnverifiedRuleError(ValueError):
    """A rule lacks required verification references."""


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


def is_present(value: Any) -> bool:
    return value is not None and value != ""


def numeric_score(value: Any) -> float | None:
    """Parse numeric data without inventing conversions."""

    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float, str)):
        try:
            if isinstance(value, str):
                parsed = float(
                    value.strip().replace(",", ".")
                )
            else:
                parsed = float(value)

        except (OverflowError, ValueError):
            return None

        if math.isfinite(parsed):
            return parsed

    return None


def get_certificate_score(
    profile: dict[str, Any],
    field: str,
    certificate: str,
    rule: dict[str, Any] | None = None,
) -> float | None:
    """Retrieve a declared score for an exact test name.

    Test validity, expiration and accepted versions
    must be verified separately.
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

        if rule is not None and not test_date_comparable(record, rule):
            continue

        score = numeric_score(record.get("score"))

        if score is not None:
            scores.append(score)

    return max(scores) if scores else None


def get_actual_value(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> Any:
    """Resolve profile values without deciding eligibility."""

    field = rule["field"]

    if field == "professional_experience_years":
        return resolve_post_bachelor_professional_years(
            profile
        )

    if field in ACADEMIC_FIELDS:
        return resolve_academic_value(profile, rule)

    if field in RESEARCH_FIELDS:
        return resolve_research_count(
            profile,
            field,
        )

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

        return get_certificate_score(
            profile,
            field,
            certificate,
            rule,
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

    if field in {
        "gpa",
        "ielts",
        "toefl",
        "budget_usd",
    }:
        return numeric_score(profile.get(field))

    return profile.get(field)


def validate_rule(
    rule: dict[str, Any],
) -> None:
    """Validate a rule; do not evaluate its truth."""

    if not isinstance(rule, dict):
        raise ValueError(
            "Eligibility rule must be an object"
        )

    operator = rule.get("operator")

    if not isinstance(operator, str):
        raise ValueError(
            "Rule operator must be a string"
        )

    if operator == "not":
        child = rule.get("rule")

        if not isinstance(child, dict):
            raise ValueError(
                "not requires one child rule"
            )

        validate_rule(child)
        return

    if operator in {
        "all",
        "any",
        "at_least",
    }:
        children = rule.get("rules")

        if (
            not isinstance(children, list)
            or not children
        ):
            raise ValueError(
                "Rule group requires nonempty rules"
            )

        if operator == "at_least":
            count = rule.get("count")

            if (
                isinstance(count, bool)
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

    if field == "has_completed_degree":
        if (
            not isinstance(rule.get("degree_level"), str)
            or not rule["degree_level"].strip()
        ):
            raise ValueError(
                "has_completed_degree requires degree_level"
            )

        if operator != "equals" or rule.get("expected") is not True:
            raise ValueError(
                "has_completed_degree requires equals true"
            )

    if field == "completed_subject_credits":
        if (
            not isinstance(rule.get("subject_code"), str)
            or not rule["subject_code"].strip()
        ):
            raise ValueError(
                "completed_subject_credits requires subject_code"
            )

        if (
            not isinstance(rule.get("credit_system"), str)
            or not rule["credit_system"].strip()
        ):
            raise ValueError(
                "completed_subject_credits requires credit_system"
            )

        if operator not in {"minimum", "maximum"}:
            raise ValueError(
                "completed_subject_credits requires "
                "a numeric comparison"
            )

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

        validate_test_date_window(rule)

    elif any(
        rule.get(key) is not None
        for key in (
            "test_date_not_before",
            "test_date_not_after",
        )
    ):
        raise ValueError(
            "Test-date bounds require a certificate rule"
        )

    if (
        field == "gpa"
        and not is_present(rule.get("scale"))
    ):
        raise ValueError(
            "GPA rule requires the source grading scale"
        )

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
        if (
            not isinstance(expected, list)
            or not expected
            or any(
                item is None
                or isinstance(item, (dict, list))
                or (
                    isinstance(item, float)
                    and not math.isfinite(item)
                )
                for item in expected
            )
        ):
            raise ValueError(
                "one_of requires a nonempty list "
                "of valid scalar values"
            )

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


def trusted_source_ids() -> set[str]:
    """Return unique source IDs from the catalog registry."""

    sources = get_verified_sources()

    if not isinstance(sources, list):
        raise RuleTreeError(
            "Invalid source registry"
        )

    seen: set[str] = set()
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

        if source_id in seen:
            duplicates.add(source_id)

        seen.add(source_id)

    return seen - duplicates


def evaluate_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """Delegate one complete rule to SWI-Prolog."""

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
    """Delegate one atomic requirement to SWI-Prolog."""

    if (
        not isinstance(rule, dict)
        or not isinstance(rule.get("operator"), str)
        or rule["operator"] in GROUP_OPERATORS
    ):
        raise ValueError(
            "Expected an atomic requirement"
        )

    return evaluate_rule(rule, profile)


def evaluate_target(
    target: dict[str, Any],
    profile: dict[str, Any],
    target_type: str,
) -> dict[str, Any]:
    """Evaluate verified requirements through SWI-Prolog.

    Public API calls must first pass Evidence Gate.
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

    if (
        not isinstance(rules, list)
        or not rules
    ):
        return {
            **base,
            "reason": "No eligibility rules available",
        }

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

    if result.get("reasoning_engine") != "swi_prolog":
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


def evaluate_profile(
    profile: dict[str, Any],
    program_id: str | None = None,
    scholarship_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate program and scholarship independently."""

    if not program_id and not scholarship_id:
        raise ValueError(
            "program_id or scholarship_id is required"
        )

    if not isinstance(profile, dict):
        raise ValueError(
            "profile must be an object"
        )

    results: list[dict[str, Any]] = []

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

    overall = combine_with_prolog(
        [
            item["status"]
            for item in results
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
