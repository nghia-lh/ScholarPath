from __future__ import annotations

from typing import Any

from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
)
from .scholarship_prolog_bridge import (
    check_with_prolog,
    combine_with_prolog,
)


ALLOWED_OPERATORS = {"minimum", "equals", "one_of"}


def get_target(
    target_id: str,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    for item in items:
        if item.get("id") == target_id:
            return item

    raise ValueError(f"Unknown target ID: {target_id}")


def evaluate_target(
    target: dict[str, Any],
    profile: dict[str, Any],
    target_type: str,
) -> dict[str, Any]:
    """Đánh giá điều kiện có nguồn xác minh của một mục tiêu.

    Thiếu hoặc chưa xác minh điều kiện => unknown.
    Không dùng ngưỡng GPA / IELTS giả định.
    """

    verification = target.get("verification", {})
    ready = (
        verification.get(
            "eligibility_automation_ready", False
        )
        is True
        and verification.get(
            "requirements_complete", False
        )
        is True
    )

    rules = target.get("eligibility_rules", [])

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
    }

    if not ready:
        base["reason"] = (
            "Verified eligibility rules are not complete"
        )
        base["evaluation_performed"] = False
        return base

    if not isinstance(rules, list) or not rules:
        base["reason"] = "No eligibility rules available"
        base["evaluation_performed"] = False
        return base

    conditions = []
    statuses = []

    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Invalid eligibility rule")

        field = rule.get("field")
        operator = rule.get("operator")
        expected = rule.get("expected")
        source_ids = rule.get("source_ids", [])

        if not isinstance(field, str) or not field:
            raise ValueError("Rule field is required")

        if field not in {
            "nationality",
            "degree_level",
            "field",
            "gpa",
            "ielts",
            "toefl",
            "budget_usd",
        }:
            raise ValueError(f"Unsupported profile field: {field}")

        if operator not in ALLOWED_OPERATORS:
            raise ValueError("Unsupported rule operator")

        if (
            rule.get("verified") is not True
            or not isinstance(source_ids, list)
            or not source_ids
        ):
            base["reason"] = (
                "At least one rule lacks verification evidence"
            )
            base["evaluation_performed"] = False
            return base

        actual = profile.get(field)

        # Không được so sánh GPA khác thang điểm.
        if field == "gpa":
            required_scale = rule.get("scale")
            actual_scale = profile.get("gpa_scale")

            if (
                not required_scale
                or not actual_scale
                or str(required_scale) != str(actual_scale)
            ):
                status = "unknown"
                note = "GPA scale missing or mismatched"
            else:
                result = check_with_prolog(
                    operator, expected, actual
                )
                status = result["status"]
                note = None
        else:
            result = check_with_prolog(
                operator, expected, actual
            )
            status = result["status"]
            note = None

        conditions.append({
            "field": field,
            "operator": operator,
            "expected": expected,
            "actual": actual,
            "status": status,
            "source_ids": source_ids,
            "note": note,
        })

        statuses.append(status)

    base["conditions"] = conditions
    base["status"] = combine_with_prolog(statuses)
    base["evaluation_performed"] = True
    base["reason"] = "Evaluated verified requirement rules"

    return base


def evaluate_profile(
    profile: dict[str, Any],
    program_id: str | None = None,
    scholarship_id: str | None = None,
) -> dict[str, Any]:
    """Đánh giá độc lập admission và scholarship eligibility."""

    if not program_id and not scholarship_id:
        raise ValueError(
            "program_id or scholarship_id is required"
        )

    if not isinstance(profile, dict):
        raise ValueError("profile must be an object")

    results = []

    if program_id:
        program = get_target(
            program_id,
            get_verified_programs(),
        )
        results.append(
            evaluate_target(program, profile, "admission")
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
