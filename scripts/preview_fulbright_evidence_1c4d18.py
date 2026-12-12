"""CLI: cycle-specific Fulbright work/doc preview, no KB mutation."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from backend.app.fulbright_evidence_preview_1c4d18 import preview_fulbright_evidence

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile',type=Path,required=True)
    parser.add_argument('--catalog',type=Path,default=ROOT/'data/verified/scholarships.json')
    parser.add_argument('--reviews',type=Path,default=ROOT/'reports/requirement_reviews.json')
    args=parser.parse_args()
    catalog = json.loads(args.catalog.read_text(encoding='utf-8'))
    if isinstance(catalog,dict):
        catalog = catalog.get('scholarships',catalog.get('records',[]))
    reviews = json.loads(args.reviews.read_text(encoding='utf-8'))
    profile = json.loads(args.profile.read_text(encoding='utf-8'))
    print(json.dumps(preview_fulbright_evidence(catalog,reviews,profile),ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
