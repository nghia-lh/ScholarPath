
"""Read-only ScholarPath catalog requirement coverage audit.

Run from ScholarPath_v0.2:
    python3 scripts/audit_requirement_coverage.py
    python3 scripts/audit_requirement_coverage.py --json

This script never changes the Knowledge Base.
It does not evaluate applicant eligibility.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]

CATEGORIES = {
    "citizenship_nationality": (
        "nationality",
        "citizenship",
        "eligible_countries",
        "country_of_citizenship",
    ),
    "academic_degree": (
        "degree",
        "academic",
        "gpa",
        "grade",
        "bachelor",
        "ects",
        "credits",
    ),
    "language": (
        "language",
        "english",
        "ielts",
        "toefl",
        "german",
    ),
    "experience_research": (
        "experience",
        "employment",
        "research",
        "publication",
        "proposal",
        "work",
    ),
    "documents": (
        "documents",
        "transcript",
        "recommendation",
        "cv",
        "passport",
    ),
    "deadline_intake": (
        "deadline",
        "intake",
        "application_period",
        "application_open",
    ),
    "funding": (
        "coverage",
        "stipend",
        "tuition",
        "allowance",
        "funding_amount",
        "benefits",
    ),
    "exceptions_routes": (
        "exception",
        "exemption",
        "application_route",
        "nomination",
        "eligible_program",
    ),
}


def load_list(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)

    if not isinstance(data, list):
        raise ValueError(
            f"Expected a JSON array: {path}"
        )

    if any(not isinstance(item, dict) for item in data):
        raise ValueError(
            f"Expected JSON objects: {path}"
        )

    return data


def nested_keys(
    value: Any,
    prefix: str = "",
) -> set[str]:
    found: set[str] = set()

    if isinstance(value, dict):
        for key, child in value.items():
            path = (
                f"{prefix}.{key}"
                if prefix
                else key
            )

            found.add(path.lower())
            found.update(nested_keys(child, path))

    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                found.update(
                    nested_keys(item, prefix)
                )

    return found


def audit_record(
    kind: str,
    record: dict[str, Any],
    sources: set[str],
) -> dict[str, Any]:
    verification = record.get("verification")

    if not isinstance(verification, dict):
        verification = {}

    source_ids = record.get("source_ids", [])

    if (
        kind == "programs"
        and not source_ids
        and verification.get("source_id")
    ):
        source_ids = [
            verification["source_id"]
        ]

    if not isinstance(source_ids, list):
        source_ids = []

    valid_sources = [
        sid
        for sid in source_ids
        if isinstance(sid, str)
        and sid in sources
    ]

    missing_sources = [
        sid
        for sid in source_ids
        if not isinstance(sid, str)
        or sid not in sources
    ]

    # These are only potential requirement fields.
    # They are NOT verified eligibility conditions.
    keys = nested_keys(
        record.get("requirements", {})
    )

    category_leads = {
        category: sorted(
            key
            for key in keys
            if any(
                keyword in key
                for keyword in keywords
            )
        )
        for category, keywords in CATEGORIES.items()
    }

    rules = record.get("eligibility_rules")

    blockers = verification.get(
        "automation_blockers", []
    )

    if not isinstance(blockers, list):
        blockers = []

    ready = (
        verification.get(
            "eligibility_automation_ready"
        ) is True
    )

    complete = (
        verification.get(
            "requirements_complete"
        ) is True
    )

    issues: list[str] = []

    if not valid_sources:
        issues.append(
            "no_resolved_official_source_reference"
        )

    if missing_sources:
        issues.append(
            "broken_source_reference"
        )

    if not complete:
        issues.append(
            "requirements_not_verified_complete"
        )

    if not ready:
        issues.append(
            "automation_not_ready"
        )

    if (
        not isinstance(rules, list)
        or not rules
    ):
        issues.append(
            "no_structured_eligibility_rules"
        )

    if (
        kind == "scholarships"
        and not record.get(
            "eligible_degree_levels"
        )
    ):
        issues.append("missing_degree_scope")

    if (
        kind == "scholarships"
        and not record.get("countries")
    ):
        issues.append(
            "missing_geographic_scope"
        )

    return {
        "id": record.get(
            "id",
            "<missing-id>",
        ),
        "type": kind,
        "label": (
            record.get("name")
            or record.get("program_name")
            or "<unnamed>"
        ),
        "verification_status": verification.get(
            "status",
            "unspecified",
        ),
        "requirements_complete": complete,
        "eligibility_automation_ready": ready,
        "linked_source_ids": valid_sources,
        "missing_source_ids": missing_sources,
        "structured_rule_count": (
            len(rules)
            if isinstance(rules, list)
            else 0
        ),
        "requirement_field_leads": category_leads,
        "declared_blockers": blockers,
        "audit_issues": issues,
    }


def build_report(
    root: Path,
) -> dict[str, Any]:
    folder = root / "data" / "verified"

    sources = load_list(
        folder / "sources.json"
    )

    source_ids = {
        entry["id"]
        for entry in sources
        if isinstance(entry.get("id"), str)
    }

    records = [
        audit_record(
            kind,
            record,
            source_ids,
        )
        for kind in (
            "programs",
            "scholarships",
        )
        for record in load_list(
            folder / f"{kind}.json"
        )
    ]

    issue_counts = dict(
        sorted(
            Counter(
                issue
                for rec in records
                for issue in rec["audit_issues"]
            ).items()
        )
    )

    return {
        "purpose": (
            "coverage_audit_only_"
            "no_eligibility_decisions"
        ),
        "counts": {
            "programs": sum(
                rec["type"] == "programs"
                for rec in records
            ),
            "scholarships": sum(
                rec["type"] == "scholarships"
                for rec in records
            ),
            "registered_sources": len(sources),
            "fully_verified_requirements": sum(
                rec["requirements_complete"]
                for rec in records
            ),
            "automation_ready": sum(
                rec["eligibility_automation_ready"]
                for rec in records
            ),
        },
        "issue_counts": issue_counts,
        "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="ScholarPath project root",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable audit",
    )

    args = parser.parse_args()
    report = build_report(args.root)

    if args.json:
        print(
            json.dumps(
                report,
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    counts = report["counts"]

    print(
        "SCHOLARPATH 1C.4a "
        "— READ-ONLY REQUIREMENT COVERAGE AUDIT"
    )

    print(
        "Catalog:",
        ", ".join(
            f"{key}={value}"
            for key, value in counts.items()
        ),
    )

    print(
        "Issues:",
        ", ".join(
            f"{key}={value}"
            for key, value
            in report["issue_counts"].items()
        ),
    )

    print(
        "\nPer opportunity "
        "(missing evidence != applicant ineligible):"
    )

    for rec in report["records"]:
        print(
            f"\n{rec['type']} / {rec['id']} "
            f"— {rec['label']}"
        )

        print(
            "  Issues:",
            ", ".join(rec["audit_issues"])
            or "none (audit only)",
        )

        print(
            "  Linked sources:",
            ", ".join(rec["linked_source_ids"])
            or "none",
        )

        print(
            "  Requirement leads:",
            ", ".join(
                f"{category}({len(paths)})"
                for category, paths
                in rec["requirement_field_leads"].items()
                if paths
            )
            or "none",
        )

        for blocker in rec["declared_blockers"]:
            print(
                "  Existing blocker:",
                blocker,
            )

    print(
        "\nThis report does not certify "
        "requirement completeness or "
        "enable eligibility automation."
    )


if __name__ == "__main__":
    main()
