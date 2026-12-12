
"""
ScholarPath - Verified Catalog Inspector

Purpose:
    Inspect the actual structure of programs.json,
    scholarships.json and sources.json.

    Identify:
    - Available fields
    - Requirement storage locations
    - Eligibility rule coverage
    - Verification metadata
    - Source reference coverage

This script never modifies the Knowledge Base.

Run:
    python -m scripts.inspect_verified_catalog
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data" / "verified"


def load_json(filename: str) -> Any:
    path = DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(
            f"Missing catalog file: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        return json.load(file)


def get_records(
    data: Any,
    collection_name: str,
) -> list[dict[str, Any]]:
    if isinstance(data, list):
        records = data

    elif isinstance(data, dict):
        records = data.get(collection_name)

        if records is None:
            records = data.get("items")

        if not isinstance(records, list):
            raise ValueError(
                f"Cannot locate collection: "
                f"{collection_name}"
            )

    else:
        raise ValueError(
            f"Invalid collection: {collection_name}"
        )

    if not all(
        isinstance(record, dict)
        for record in records
    ):
        raise ValueError(
            "Every catalog record must be an object"
        )

    return records


def find_requirement_fields(
    record: dict[str, Any],
) -> dict[str, Any]:
    """
    Identify likely requirement containers.

    Shows field names and their data types,
    not entire records.
    """

    keywords = (
        "requirement",
        "eligib",
        "criteria",
        "condition",
        "qualification",
        "admission",
        "verification",
        "evidence",
    )

    result = {}

    for key, value in record.items():
        if any(
            keyword in key.lower()
            for keyword in keywords
        ):
            if isinstance(value, list):
                result[key] = {
                    "type": "list",
                    "length": len(value),
                }

            elif isinstance(value, dict):
                result[key] = {
                    "type": "object",
                    "keys": sorted(value.keys()),
                }

            else:
                result[key] = {
                    "type": type(value).__name__,
                    "value": value,
                }

    return result


def inspect_collection(
    name: str,
    records: list[dict[str, Any]],
) -> None:
    print()
    print("=" * 65)
    print(name.upper())
    print("=" * 65)

    print(f"Total records: {len(records)}")

    all_keys = Counter()

    rules_count = 0
    empty_rules_count = 0
    missing_rules_count = 0

    for record in records:
        all_keys.update(record.keys())

        rules = record.get("eligibility_rules")

        if isinstance(rules, list) and rules:
            rules_count += 1

        elif isinstance(rules, list):
            empty_rules_count += 1

        else:
            missing_rules_count += 1

    print()
    print("Field coverage:")

    for key, count in sorted(
        all_keys.items()
    ):
        print(
            f"  {key}: {count}/{len(records)}"
        )

    print()
    print("Eligibility rules:")

    print(
        "  Non-empty:",
        rules_count,
    )

    print(
        "  Empty lists:",
        empty_rules_count,
    )

    print(
        "  Missing or invalid:",
        missing_rules_count,
    )

    print()
    print("Individual record structure:")

    for record in records:
        record_id = record.get(
            "id",
            "<missing id>",
        )

        print()
        print("-" * 65)
        print(f"ID: {record_id}")

        verification = record.get(
            "verification",
            {},
        )

        print(
            "Verification:",
            verification,
        )

        requirement_fields = (
            find_requirement_fields(record)
        )

        print(
            "Requirement fields:",
            json.dumps(
                requirement_fields,
                indent=2,
                ensure_ascii=False,
                default=str,
            ),
        )

        source_ids = record.get(
            "source_ids",
            [],
        )

        print(
            "Top-level source_ids:",
            source_ids,
        )


def main() -> None:
    programs = get_records(
        load_json("programs.json"),
        "programs",
    )

    scholarships = get_records(
        load_json("scholarships.json"),
        "scholarships",
    )

    sources = get_records(
        load_json("sources.json"),
        "sources",
    )

    print()
    print("SCHOLARPATH VERIFIED CATALOG INSPECTION")
    print("Evaluation scope: Documented requirements")
    print("Deadline checking: Disabled")

    inspect_collection(
        "Programs",
        programs,
    )

    inspect_collection(
        "Scholarships",
        scholarships,
    )

    print()
    print("=" * 65)
    print("SOURCES")
    print("=" * 65)

    print(
        "Total sources:",
        len(sources),
    )

    for source in sources:
        print()
        print("Source ID:", source.get("id"))
        print("Available keys:", sorted(source.keys()))

    print()
    print("=" * 65)
    print("INSPECTION COMPLETE")
    print("=" * 65)

    print(
        "No catalog data was modified."
    )


if __name__ == "__main__":
    main()
