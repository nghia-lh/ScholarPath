"""Run historical Fulbright 2027-28 partial tree using SWI-Prolog."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.fulbright_partial_tree_1c4d17 import preview_fulbright


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--profile', required=True, type=Path)
    p.add_argument('--cycle', default='2027-2028')
    args = p.parse_args()
    load = lambda path: json.loads(path.read_text(encoding='utf-8'))
    result = preview_fulbright(
        load(ROOT/'data/verified/scholarships.json'),
        load(ROOT/'reports/requirement_reviews.json'),
        load(args.profile), args.cycle)
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == '__main__':
    main()
