
"""ScholarPath historical scholarship scope planner.

Run from project root:
    python3 scripts/plan_historical_scholarships.py
    python3 scripts/plan_historical_scholarships.py --json

Historical or closed scholarship cycles remain included.
This tool does not evaluate student eligibility or change
the Knowledge Base.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


def load_records(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(raw, list) or not all(
        isinstance(item, dict) for item in raw
    ):
        raise ValueError(
            f"Expected an array of objects: {path}"
        )

    return raw


def classify(
    record: dict[str, Any],
    review: dict[str, Any] | None,
) -> dict[str, Any]:
    """Classify research scope, never applicant eligibility.

    Review example:
    {
        "reviewed_application_cycle": "2024/2025",
        "mandatory_requirements_reviewed": true,
        "unhandled_criterion_families": ["age_limit"],
        "limitations": [
            "Competitive selection remains manual"
        ]
    }

    Missing review data never means zero missing criteria.
    """

    verification = record.get("verification") or {}

    if not isinstance(verification, dict):
        verification = {}

    additional = None

    reviewed = (
        isinstance(review, dict)
        and review.get("mandatory_requirements_reviewed") is True
    )

    if reviewed:
        raw = review.get("unhandled_criterion_families")

        if isinstance(raw, list) and all(
            isinstance(item, str) and item.strip()
            for item in raw
        ):
            additional = len(set(raw))

    if additional is None:
        priority = "needs_requirement_review"
    elif additional <= 3:
        priority = "candidate_for_implementation"
    else:
        priority = "limitations_manual_review"

    # Application status is recorded for information only.
    # It never excludes a scholarship from research scope.
    application_status = record.get(
        "application_status",
        "not_recorded",
    )

    return {
        "id": record.get("id", "unknown"),
        "name": record.get("name", "unnamed"),
        "country": record.get("country"),
        "application_status_recorded": application_status,
        "historical_cycles_allowed": True,
        "reviewed_application_cycle": (
            (review or {}).get("reviewed_application_cycle")
        ),
        "unhandled_family_count": additional,
        "research_priority": priority,
        "limitations": (review or {}).get("limitations", []),
        "requirements_complete": (
            verification.get("requirements_complete") is True
        ),
        "eligibility_automation_ready": (
            verification.get("eligibility_automation_ready") is True
        ),
        "eligibility_conclusion": None,
    }


def build_report(
    root: Path,
    review_path: Path | None = None,
) -> dict[str, Any]:
    scholarships = load_records(
        root / "data/verified/scholarships.json"
    )

    reviews: dict[str, Any] = {}

    if review_path is not None:
        loaded = json.loads(
            review_path.read_text(encoding="utf-8")
        )

        if not isinstance(loaded, dict):
            raise ValueError(
                "Review data must be an object keyed by "
                "scholarship ID"
            )

        reviews = loaded

    entries = [
        classify(
            scholarship,
            reviews.get(scholarship.get("id")),
        )
        for scholarship in scholarships
    ]

    return {
        "policy": (
            "historical_cycles_included; "
            "applicant_eligibility_separate_from_application_status"
        ),
        "criterion_budget": (
            "0-3 explicitly reviewed unhandled families: "
            "consider implementation; "
            "4+: limitations/manual review"
        ),
        "total_records": len(entries),
        "records": entries,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
    )

    parser.add_argument(
        "--reviews",
        type=Path,
        default=None,
        help="Optional reviewer-verified scope JSON",
    )

    parser.add_argument(
        "--json",
        action="store_true",
    )

    args = parser.parse_args()

    report = build_report(
        args.root,
        args.reviews,
    )

    if args.json:
        print(
            json.dumps(
                report,
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    print(
        "ScholarPath historical-inclusive scope "
        f"— {report['total_records']} scholarships"
    )

    print(
        "Application deadlines do NOT filter records "
        "or decide eligibility.\n"
    )

    for item in report["records"]:
        cycle = (
            item["reviewed_application_cycle"]
            or "not reviewed"
        )

        missing = item["unhandled_family_count"]

        missing_text = (
            str(missing)
            if missing is not None
            else "unknown"
        )

        print(
            f"{item['id']} | "
            f"{item['research_priority']} | "
            f"cycle={cycle} | "
            f"new families={missing_text}"
        )

    print(
        "\nNo eligibility decisions were made; "
        "all mandatory requirements still need "
        "source verification."
    )


if __name__ == "__main__":
    main()
