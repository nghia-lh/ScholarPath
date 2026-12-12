"""Add corrected, cycle-specific Fulbright source audit without modifying live eligibility.

Works whether 1C.4d.16 was installed or skipped. Preserves legacy review and all
54 scholarship records. Refuses any conflicting/released revision.
"""
from __future__ import annotations
import argparse
import copy
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'data/verified/scholarships.json'
REVIEWS = ROOT / 'reports/requirement_reviews.json'
FINDING = ROOT / 'data/review/fulbright_cycle_detail_1c4d16_corrected.json'
TARGET = 'fulbright_vietnamese_student_program'
KEY = 'verified_cycle_detail_1c4d16_corrected'
BACKUP = ROOT / 'reports/requirement_reviews.json.pre_1c4d16_corrected.bak'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def merge(catalog, reviews, finding):
    if not isinstance(catalog, list) or not isinstance(reviews, dict) or not isinstance(finding, dict):
        raise ValueError('Malformed catalog, review map or finding')
    ids = [r.get('id') for r in catalog if isinstance(r, dict)]
    if len(ids) != len(catalog) or len(ids) != len(set(ids)) or set(reviews) != set(ids) or TARGET not in ids:
        raise ValueError('Review map/catalog mismatch')
    if (finding.get('scholarship_id') != TARGET or finding.get('application_cycle') != '2027-2028'
            or finding.get('review_version') != '1c4d16_corrected_v2'):
        raise ValueError('Wrong scholarship, cycle or version')
    if finding.get('mandatory_requirements_exhaustive') is not False or finding.get('eligibility_automation_allowed') is not False:
        raise ValueError('Unsafe automation flags')
    sources = finding.get('source_documents')
    if not isinstance(sources, list) or len(sources) != 2:
        raise ValueError('Missing primary-source documents')
    src_ids = set()
    for s in sources:
        if not isinstance(s, dict) or not s.get('id') or not str(s.get('url', '')).startswith('https://moj.gov.vn/'):
            raise ValueError('Invalid source')
        src_ids.add(s['id'])
    if len(src_ids) != len(sources):
        raise ValueError('Duplicate source id')
    scopes = finding.get('rule_scopes')
    for key, minimum in [('core_eligibility', 5), ('explicit_ineligibility', 5),
                         ('application_documents', 6), ('programme_specific', 2),
                         ('cycle_metadata', 1), ('funding_scope', 1)]:
        if not isinstance(scopes, dict) or not isinstance(scopes.get(key), list) or len(scopes[key]) < minimum:
            raise ValueError('Incomplete scope ' + key)
        for criterion in scopes[key]:
            if not isinstance(criterion, dict) or not criterion.get('id') or not criterion.get('locator'):
                raise ValueError('Missing claim identity or locator')
            if not criterion.get('source_ids') or not set(criterion['source_ids']).issubset(src_ids):
                raise ValueError('Broken source reference')
    existing = reviews[TARGET]
    if not isinstance(existing, dict) or existing.get('automated_eligibility_allowed') is True or existing.get('mandatory_requirements_exhaustive') is True:
        raise ValueError('Refusing mutation of signed-off or malformed review')
    previous = existing.get(KEY)
    if previous is not None:
        if previous != finding:
            raise ValueError('Corrected review differs from stored revision; reconcile manually')
        return reviews, False
    updated = copy.deepcopy(reviews)
    updated[TARGET][KEY] = copy.deepcopy(finding)
    return updated, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--dry-run', action='store_true')
    group.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    catalog, reviews, finding = load(CATALOG), load(REVIEWS), load(FINDING)
    updated, changed = merge(catalog, reviews, finding)
    print(f'Catalog retained: {len(catalog)}; corrected Fulbright review newly added: {changed}')
    print('2027-2028 only; five explicit exclusions; historical IIE field-admission guidance separated.')
    print('No automatic eligibility, Prolog rules, sources.json or scholarships.json changes.')
    if args.dry_run or not changed:
        print('No writes performed')
        return
    if BACKUP.exists():
        raise FileExistsError(f'Existing backup: {BACKUP}. Inspect before retrying.')
    shutil.copy2(REVIEWS, BACKUP)
    temp = REVIEWS.with_suffix('.json.1c4d16_corrected.tmp')
    try:
        temp.write_text(json.dumps(updated, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        os.replace(temp, REVIEWS)
    finally:
        temp.unlink(missing_ok=True)
    print('Backup:', BACKUP)
    print('Updated:', REVIEWS)


if __name__ == '__main__':
    main()
