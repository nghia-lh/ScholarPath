"""Generic SWI-Prolog preview for staged claims of any catalog scholarship.

Run from project root:
  python3 scripts/preview_verified_requirements_1c4d14.py \\
      --scholarship daad_epos --profile reports/daad_epos_preview_profile.json

No catalog, Prolog KB, or review mutations. No full scholarship eligibility.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.verified_partial_preview import preview_staged_requirements


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scholarship", required=True)
    parser.add_argument("--profile", required=True, type=Path)
    args = parser.parse_args()
    profile_path = args.profile if args.profile.is_absolute() else ROOT / args.profile
    result = preview_staged_requirements(
        load(ROOT / "data/verified/scholarships.json"),
        load(ROOT / "data/verified/sources.json"),
        load(ROOT / "reports/requirement_reviews.json"),
        args.scholarship,
        load(profile_path),
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
