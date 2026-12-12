"""Add source-located, cycle-specific findings to current ScholarPath reviews.

This script deliberately DOES NOT produce Prolog rules, update source registry,
or set completion/activation flags. Source IDs must be registered separately
before converting claims to executable requirements.
"""
from __future__ import annotations
import argparse
import copy
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'data/verified/scholarships.json'
REVIEWS = ROOT / 'reports/requirement_reviews.json'
EVIDENCE = ROOT / 'data/review/cycle_findings_1c4d15.json'
BACKUP = ROOT / 'reports/requirement_reviews.json.pre_1c4d15.bak'
KEY = 'verified_cycle_findings_1c4d15'


def load(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def merge(catalog: list, reviews: dict, evidence: dict) -> tuple[dict, list[str]]:
    if not isinstance(catalog, list) or not isinstance(reviews, dict):
        raise ValueError('Expected scholarship catalog list and review dictionary')
    ids = [item['id'] for item in catalog]
    if len(ids) != len(set(ids)) or set(ids) != set(reviews):
        raise ValueError('Expected matching, complete and unique scholarship/review IDs')
    entries = evidence.get('entries')
    if not isinstance(entries, list) or not entries:
        raise ValueError('No evidence entries')
    out = copy.deepcopy(reviews)
    changed = []
    seen = set()
    for entry in entries:
        sid = entry.get('scholarship_id')
        if sid in seen or sid not in out:
            raise ValueError('Duplicate/unknown evidence scholarship ID')
        seen.add(sid)
        if not isinstance(entry.get('claims'), list) or not entry['claims']:
            raise ValueError(f'{sid}: missing claims')
        if not (isinstance(entry.get('source_url'), str) and entry['source_url'].startswith('https://')):
            raise ValueError(f'{sid}: invalid evidence URL')
        if not (entry.get('application_cycle') and entry.get('unresolved')):
            raise ValueError(f'{sid}: cycle/unresolved evidence missing')
        if any(x.get('automation') == 'activated' for x in entry['claims']):
            raise ValueError(f'{sid}: forbidden activation claim')
        review = out[sid]
        for flag in ('automated_eligibility_allowed', 'mandatory_requirements_exhaustive'):
            if review.get(flag) is True:
                raise ValueError(f'{sid}: signed-off review; requires manual handling')
        old = review.get(KEY)
        if old is not None and old != entry:
            raise ValueError(f'{sid}: conflicting existing cycle evidence; manual reconciliation')
        if old is None:
            review[KEY] = copy.deepcopy(entry)
            changed.append(sid)
        # REQUIREMENTS, source_ids, unresolved claims, review flags are unchanged.
    return out, changed


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    old = load(REVIEWS)
    out, changed = merge(load(CATALOG), old, load(EVIDENCE))
    print(f'Catalog preserved: {len(out)}; cycle evidence added: {len(changed)}; IDs: {changed}')
    print('No source registry, Prolog rules, GPA conversion or eligibility flags changed.')
    if args.dry_run:
        print('Dry run: no files changed')
        return
    if not changed:
        print('Already applied; no changes')
        return
    if BACKUP.exists():
        raise FileExistsError(f'Existing backup {BACKUP}; aborting to avoid overwrite')
    shutil.copy2(REVIEWS, BACKUP)
    tmp = REVIEWS.with_name(REVIEWS.name + '.1c4d15.tmp')
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, REVIEWS)
    print('Backup:', BACKUP)
    print('Saved:', REVIEWS)


if __name__ == '__main__':
    main()
