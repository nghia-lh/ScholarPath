"""Read-only batch evaluation of every verified-catalog scholarship.

From project root:
    python3 scripts/evaluate_all_scholarships.py --profile profile.json
    python3 scripts/evaluate_all_scholarships.py --profile profile.json --output report.json

No profile is invented; the caller must supply a JSON object. Unknown is
reported when documentary evidence has not passed the Evidence Gate.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.all_scholarships_service import evaluate_all_scholarships


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    report = evaluate_all_scholarships(profile)
    encoded = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
        print(f"Report written: {args.output}")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
