
from __future__ import annotations

from typing import Any

from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
)


def normalize(value: Any) -> str:
    return str(value or "").strip().casefold()


def to_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [normalize(v) for v in value if v is not None]
    return [normalize(value)]


def match_scholarships(
    program: dict[str, Any],
    scholarships: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Lọc sơ bộ funding theo quốc gia và bậc học.

    Không đánh giá admission, eligibility hoặc award guarantee.
    """
    country = normalize(program.get("country"))
    degree = normalize(program.get("degree_level"))

    candidates = []

    for scholarship in scholarships:
        countries = to_list(
            scholarship.get(
                "countries",
                scholarship.get("country")
            )
        )
        degrees = to_list(
            scholarship.get(
                "eligible_degree_levels",
                scholarship.get("degree_level")
            )
        )

        # Loại khi có mâu thuẫn rõ ràng về bậc học.
        if degree and degrees and degree not in degrees:
            continue

        multi_country = "multiple countries" in countries
        global_scope = "all" in countries

        # Loại khi học bổng chỉ dành cho quốc gia khác.
        if (
            country
            and countries
            and country not in countries
            and not multi_country
            and not global_scope
        ):
            continue

        reasons = []
        unknowns = []

        if country and country in countries:
            reasons.append("Study country matches")
        elif multi_country or global_scope:
            unknowns.append(
                "Exact participating countries not verified"
            )
        else:
            unknowns.append(
                "Scholarship country scope not documented"
            )

        if degree and degree in degrees:
            reasons.append("Degree level matches")
        else:
            unknowns.append(
                "Degree eligibility not documented"
            )

        unknowns.extend([
            "Program-specific coverage not verified",
            "Applicant nationality eligibility not evaluated",
            "Academic and language criteria not evaluated",
            "Application availability not verified",
        ])

        candidates.append({
            "scholarship_id": scholarship.get("id"),
            "scholarship_name": scholarship.get("name"),
            "funding_type": scholarship.get("funding_type"),
            "match_status": "potential_unverified",
            "matched_factors": reasons,
            "unknown_factors": unknowns,
            "source_ids": scholarship.get("source_ids", []),
        })

    return candidates


def find_program_scholarships(program_id: str) -> dict[str, Any]:
    programs = get_verified_programs()

    program = next(
        (p for p in programs if p.get("id") == program_id),
        None,
    )

    if program is None:
        raise ValueError("Program not found")

    scholarships = get_verified_scholarships()
    candidates = match_scholarships(program, scholarships)

    return {
        "program_id": program_id,
        "program_name": program.get("program_name"),
        "country": program.get("country"),
        "degree_level": program.get("degree_level"),
        "total_candidates": len(candidates),
        "candidates": candidates,
        "eligibility_evaluated": False,
        "reasoning_engine": "preliminary_scope_filter",
    }

def assess_program_coverage(
    program: dict[str, Any],
    scholarship: dict[str, Any],
) -> dict[str, Any]:
    """Kiểm tra bằng chứng liên kết học bổng với chương trình.

    Không suy luận sinh viên đủ điều kiện nhận funding.
    """
    program_id = program.get("id")
    scholarship_id = scholarship.get("id")

    included = to_list(
        scholarship.get("applicable_program_ids")
    )
    excluded = to_list(
        scholarship.get("excluded_program_ids")
    )

    normalized_id = normalize(program_id)

    if normalized_id in excluded:
        status = "not_applicable"
        reason = "Program explicitly excluded"

    elif normalized_id in included:
        status = "verified_match"
        reason = "Program explicitly listed as covered"

    else:
        status = "needs_verification"
        reason = (
            "No program-specific coverage evidence recorded"
        )

    return {
        "program_id": program_id,
        "scholarship_id": scholarship_id,
        "coverage_status": status,
        "reason": reason,
        "eligibility_evaluated": False,
    }


def get_program_funding_coverage(
    program_id: str,
) -> dict[str, Any]:
    programs = get_verified_programs()
    scholarships = get_verified_scholarships()

    program = next(
        (p for p in programs if p.get("id") == program_id),
        None,
    )

    if program is None:
        raise ValueError("Program not found")

    results = [
        assess_program_coverage(program, scholarship)
        for scholarship in scholarships
    ]

    return {
        "program_id": program_id,
        "total_evaluated": len(results),
        "verified_matches": sum(
            r["coverage_status"] == "verified_match"
            for r in results
        ),
        "needs_verification": sum(
            r["coverage_status"] == "needs_verification"
            for r in results
        ),
        "not_applicable": sum(
            r["coverage_status"] == "not_applicable"
            for r in results
        ),
        "results": results,
    }
