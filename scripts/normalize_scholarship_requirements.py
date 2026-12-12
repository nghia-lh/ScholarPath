"""Compile human-reviewed scholarship requirements into NON-ACTIVATED staging JSON.

Usage (from project root):
    python3 scripts/normalize_scholarship_requirements.py --reviews reports/requirement_reviews.json

Reviews JSON is a mapping from scholarship ID to its cycle-specific reviewed
requirements. All 54 scholarships are included, even when a review is absent.
The script never edits verified catalog files or switches on automation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.requirement_normalizer import normalize_all


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", type=Path, required=True,
                        help="JSON object keyed by scholarship ID (can be empty {})")
    parser.add_argument("--output", type=Path,
                        default=Path("reports/normalized_scholarship_rules.json"))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    reviews = read_json(args.reviews if args.reviews.is_absolute() else ROOT / args.reviews)
    scholarships = read_json(ROOT / "data/verified/scholarships.json")
    sources = read_json(ROOT / "data/verified/sources.json")
    output = args.output if args.output.is_absolute() else ROOT / args.output

    # Never destroy a previously reviewed report implicitly.
    if output.exists() and not args.overwrite:
        parser.error(f"Output already exists: {output}. Choose another --output or --overwrite.")

    report = normalize_all(scholarships, sources, reviews)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Normalized staging report: {output}")
    print(f"Catalog records included: {report['catalog_count']}")
    print(f"Review states: {report['status_counts']}")
    print("No scholarship activated; Prolog decisions remain gated by official evidence.")


if __name__ == "__main__":
    main()
