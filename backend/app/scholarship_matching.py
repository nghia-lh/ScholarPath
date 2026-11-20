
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
