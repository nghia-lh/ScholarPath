
"""
ScholarPath - Verified Knowledge Base Evidence Audit.

Run:
    python -m scripts.audit_verified_evidence

Optional:
    python -m scripts.audit_verified_evidence --json

This audit:
- Reads the existing verified catalog
- Checks requirement evidence metadata
- Reports incomplete and unreviewed targets
- Does not check deadlines or live availability
- Does not change the knowledge base
- Does not make eligibility decisions

SWI-Prolog remains the eligibility inference engine.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from backend.app.source_evidence import (
    audit_target_evidence,
)


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "verified"

COLLECTION_KEYS = {
    "programs": "programs",
    "scholarships": "scholarships",
    "sources": "sources",
}


def load_collection(
    path: Path,
    kind: str,
) -> list[dict[str, Any]]:
    """
    Read a catalog collection.

    Supports a JSON array or a top-level object
    containing a named collection or 'items'.
    """

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        key = COLLECTION_KEYS[kind]

        if key in data:
            data = data[key]
        elif "items" in data:
            data = data["items"]
        else:
            raise ValueError(
                f"{path.name}: missing '{key}' collection"
            )

    if not isinstance(data, list):
        raise ValueError(
            f"{path.name}: expected a JSON array"
        )

    if any(not isinstance(item, dict) for item in data):
        raise ValueError(
            f"{path.name}: every item must be an object"
        )

    return data


def audit_catalog(
    programs: list[dict[str, Any]],
    scholarships: list[dict[str, Any]],
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Audit every documented program and scholarship.

    No opportunity is excluded because of a deadline.
    """

    results: list[dict[str, Any]] = []

    for target_type, targets in (
        ("admission", programs),
        ("scholarship", scholarships),
    ):
        for target in targets:
            audit = audit_target_evidence(
                target,
                sources,
            )

            audit["target_type"] = target_type
            audit["name"] = (
                target.get("program_name")
                or target.get("name")
                or target.get("title")
                or target.get("id")
            )

            # Preserve historical context for reporting.
            # Neither field changes the audit verdict.
            audit["intake"] = target.get("intake")
            audit["source_edition"] = target.get(
                "source_edition"
            )

            results.append(audit)

    counts = Counter(
        result["evidence_status"]
        for result in results
    )

    return {
        "scope": "documented_requirements",
        "availability_checked": False,
        "summary": {
            "programs": len(programs),
            "scholarships": len(scholarships),
            "sources": len(sources),
            "total_targets": len(results),
            "ready": counts["ready"],
            "needs_review": counts["needs_review"],
            "incomplete": counts["incomplete"],
        },
        "results": results,
    }


def audit_data_directory(
    directory: Path = DATA_DIR,
) -> dict[str, Any]:
    programs = load_collection(
        directory / "programs.json",
        "programs",
    )

    scholarships = load_collection(
        directory / "scholarships.json",
        "scholarships",
    )

    sources = load_collection(
        directory / "sources.json",
        "sources",
    )

    return audit_catalog(
        programs,
        scholarships,
        sources,
    )


def print_report(report: dict[str, Any]) -> None:
    summary = report["summary"]

    print()
    print("=" * 60)
    print("SCHOLARPATH - KNOWLEDGE BASE EVIDENCE AUDIT")
    print("=" * 60)

    print("Scope: Documented requirements")
    print("Deadline checking: Disabled")
    print()

    print(f"Programs:      {summary['programs']}")
    print(f"Scholarships:  {summary['scholarships']}")
    print(f"Sources:       {summary['sources']}")
    print(f"Total targets: {summary['total_targets']}")
    print()

    print(f"Ready:         {summary['ready']}")
    print(f"Needs review:  {summary['needs_review']}")
    print(f"Incomplete:    {summary['incomplete']}")

    print()
    print("-" * 60)

    for item in report["results"]:
        print()
        print(
            f"[{item['evidence_status'].upper()}] "
            f"{item['target_type']}: "
            f"{item['target_id']}"
        )

        print(f"Name: {item['name']}")

        print(
            "Reviewed rules: "
            f"{item['reviewed_atomic_rules']}/"
            f"{item['total_atomic_rules']}"
        )

        for issue in item["issues"]:
            print(f"  - {issue}")

    print()
    print("=" * 60)
    print(
        "Audit status does not guarantee admission, "
        "scholarship award, or current availability."
    )
    print("=" * 60)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Audit ScholarPath verified requirement evidence"
        )
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the report as JSON",
    )

    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DATA_DIR,
        help="Directory containing the verified catalog",
    )

    args = parser.parse_args()

    report = audit_data_directory(
        args.data_dir
    )

    if args.json:
        print(
            json.dumps(
                report,
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print_report(report)


if __name__ == "__main__":
    main()
