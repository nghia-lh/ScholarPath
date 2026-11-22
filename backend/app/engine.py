
"""Python reference evaluator for ScholarPath's synthetic demo.

Production eligibility reasoning uses SWI-Prolog.
This module also contains the existing demo finance/ranking utilities.
"""

from __future__ import annotations

from typing import Any

ORDER = {
    "high_school": 0,
    "bachelor": 1,
    "master": 2,
    "phd": 3,
}


def evaluate(expr: dict, profile: dict) -> dict:
    kind = expr["kind"]

    if kind in ("all", "any", "at_least"):
        children = [
            evaluate(item, profile)
            for item in expr["items"]
        ]
        statuses = [child["status"] for child in children]
        yes = statuses.count("satisfied")
        unknown = statuses.count("unknown")

        if kind == "all":
            status = (
                "unknown" if not statuses
                else "violated" if "violated" in statuses
                else "unknown" if unknown
                else "satisfied"
            )

        elif kind == "any":
            status = (
                "unknown" if not statuses
                else "satisfied" if yes
                else "unknown" if unknown
                else "violated"
            )

        else:
            n = expr["count"]
            status = (
                "unknown" if not statuses
                else "satisfied" if yes >= n
                else "violated" if yes + unknown < n
                else "unknown"
            )

        return {
            "status": status,
            "expression": expr,
            "children": children,
        }

    if kind == "not":
        child = evaluate(expr["item"], profile)
        status = {
            "satisfied": "violated",
            "violated": "satisfied",
            "unknown": "unknown",
        }[child["status"]]

        return {
            "status": status,
            "expression": expr,
            "children": [child],
        }

    if kind == "degree_at_least":
        value = profile.get("degree_level")
        expected = expr["level"]

        status = (
            "unknown"
            if value not in ORDER or expected not in ORDER
            else "satisfied"
            if ORDER[value] >= ORDER[expected]
            else "violated"
        )

        return {
            "status": status,
            "expression": expr,
            "actual": value,
        }

    field = expr["field"]
    value = profile.get(field)

    if value is None:
        status = "unknown"

    elif kind == "min":
        status = (
            "unknown"
            if isinstance(value, bool) or not isinstance(value, (int, float))
            else "satisfied"
            if value >= expr["value"]
            else "violated"
        )

    elif kind == "max":
        status = (
            "unknown"
            if isinstance(value, bool) or not isinstance(value, (int, float))
            else "satisfied"
            if value <= expr["value"]
            else "violated"
        )

    elif kind == "in":
        status = (
            "satisfied"
            if value in expr["values"]
            else "violated"
        )

    elif kind == "equals":
        status = (
            "satisfied"
            if value == expr["value"]
            else "violated"
        )

    else:
        raise ValueError(f"Unsupported requirement kind: {kind}")

    return {
        "status": status,
        "expression": expr,
        "actual": value,
    }


def evaluate_set(requirements: list, profile: dict) -> dict:
    checks = [
        {
            "id": requirement["id"],
            **evaluate(requirement["expr"], profile),
        }
        for requirement in requirements
    ]

    statuses = [check["status"] for check in checks]

    result = (
        "unknown" if not statuses
        else "ineligible" if "violated" in statuses
        else "unknown" if "unknown" in statuses
        else "eligible"
    )

    return {
        "status": result,
        "checks": checks,
        "missing_or_failed": [
            check["id"]
            for check in checks
            if check["status"] != "satisfied"
        ],
    }


def cost_of(
    program: dict,
    scholarship: dict | None = None,
) -> dict:
    tuition = program["tuition_total_usd"]
    living = program["living_total_usd"]
    other = program["other_total_usd"]
    aid = 0.0

    if scholarship:
        aid = (
            tuition * scholarship["funding"]["tuition_percent"] / 100
            + scholarship["funding"]["stipend_total_usd"]
        )

    return {
        "currency": "USD",
        "tuition": tuition,
        "living": living,
        "other": other,
        "aid": aid,
        "remaining": max(0, tuition + living + other - aid),
    }


def ranked_options(
    programs: list,
    scholarships: list,
    profile: dict,
    weights: dict,
    eligible_fn=evaluate_set,
) -> list:
    results = []

    for program in programs:
        if (
            profile.get("target_level")
            and program["degree_level"] != profile["target_level"]
        ):
            continue

        if (
            profile.get("preferred_countries")
            and program["country"] not in profile["preferred_countries"]
        ):
            continue

        admission = eligible_fn(program["requirements"], profile)

        funding_options = [None] + [
            scholarship
            for scholarship in scholarships
            if program["id"] in scholarship["applicable_programs"]
        ]

        for scholarship in funding_options:
            funding = (
                eligible_fn(scholarship["requirements"], profile)
                if scholarship
                else {
                    "status": "not_applicable",
                    "checks": [],
                    "missing_or_failed": [],
                }
            )

            cost = cost_of(program, scholarship)

            # Demo estimate, not a confirmed scholarship award.
            confirmed_cost = (
                cost
                if funding["status"] in ("eligible", "not_applicable")
                else cost_of(program)
            )

            base_cost = (
                program["tuition_total_usd"]
                + program["living_total_usd"]
                + program["other_total_usd"]
            )

            finance_score = (
                100 * (1 - confirmed_cost["remaining"] / base_cost)
                if base_cost
                else 0
            )

            raw_score = (
                weights["financial"] * finance_score
                + weights["subject"] * program["subject_score"]
                + weights["academic_fit"] * program["academic_fit_score"]
            )

            total_weight = sum(weights.values()) or 1
            rank_score = round(raw_score / total_weight, 2)

            results.append({
                "program_id": program["id"],
                "program_name": program["name"],
                "university": program["university"],
                "country": program["country"],
                "scholarship_id": scholarship["id"] if scholarship else None,
                "scholarship_name": (
                    scholarship["name"] if scholarship else "Self-funded"
                ),
                "admission": admission,
                "scholarship": funding,
                "estimated_cost_if_awarded": cost,
                "estimated_cost_without_unconfirmed_funding": confirmed_cost,
                "within_budget": (
                    profile.get("budget_usd") is not None
                    and confirmed_cost["remaining"] <= profile["budget_usd"]
                ),
                "ranking": {
                    "score": rank_score,
                    "subject_score": program["subject_score"],
                    "academic_fit_score": program["academic_fit_score"],
                    "financial_score": round(finance_score, 2),
                },
                "data_status": "synthetic_demo_not_real",
            })

    status_order = {
        "eligible": 0,
        "unknown": 1,
        "ineligible": 2,
    }

    return sorted(
        results,
        key=lambda item: (
            status_order[item["admission"]["status"]],
            status_order.get(item["scholarship"]["status"], 0),
            -item["ranking"]["score"],
        ),
    )
