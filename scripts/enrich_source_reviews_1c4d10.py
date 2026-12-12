"""Add verified provider observations to existing 1C.4d.9 reviews, safely.

This is NOT a completed requirements review. It NEVER creates Prolog rules or
activates eligibility. It only replaces generic pending review entries with
source-specific research observations, preserving existing review claims.
"""
from __future__ import annotations
import argparse
import copy
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data/verified/scholarships.json"
SOURCES = ROOT / "data/verified/sources.json"
REVIEWS = ROOT / "reports/requirement_reviews.json"
FINDINGS = ROOT / "data/review/provider_findings_1c4d10.json"
BACKUP = ROOT / "reports/requirement_reviews.json.pre_1c4d10.bak"


def update(catalog: list, sources: list, reviews: dict, evidence: dict):
    by_id = {x['id']: x for x in catalog}
    by_src = {x['id']: x for x in sources}
    if len(by_id) != len(catalog) or len(by_src) != len(sources):
        raise ValueError('Duplicate scholarship or source ID')
    if set(reviews) != set(by_id):
        raise ValueError('Expected all 54 catalog reviews; install 1C.4d.9 first')
    result = copy.deepcopy(reviews)
    changed = []
    for sid, record in evidence['scholarships'].items():
        if sid not in by_id:
            raise ValueError(f'Unrecognized scholarship {sid}')
        source_ids = by_id[sid].get('source_ids', [])
        if len(source_ids) != 1 or source_ids[0] not in by_src:
            raise ValueError(f'Ambiguous or missing registered source for {sid}')
        src = by_src[source_ids[0]]
        if not src.get('url', '').startswith('https://'):
            raise ValueError(f'Invalid official source URL for {sid}')
        existing = result[sid]
        if (existing.get('mandatory_requirements_exhaustive') is True or
            existing.get('automated_eligibility_allowed') is True):
            raise ValueError(f'Cannot modify signed-off or active review: {sid}')
        observations = existing.setdefault('research_findings', [])
        if not isinstance(observations, list):
            raise ValueError(f'Malformed research_findings: {sid}')
        added = 0
        for item in record['findings']:
            if not isinstance(item, list) or len(item) != 3 or not all(isinstance(s, str) and s.strip() for s in item):
                raise ValueError(f'Malformed source observation: {sid}')
            kind, statement, locator = item
            if kind not in {'mandatory', 'exception', 'funding', 'selection', 'application_cycle', 'application_route', 'gpa_equivalence'}:
                raise ValueError(f'Unknown observation kind: {kind}')
            finding = {
                'kind': kind, 'statement': statement,
                'source_ids': source_ids.copy(), 'evidence_locator': locator,
                'mapping_status': 'source_observation_not_automated',
            }
            if not any(x.get('statement') == statement and x.get('source_ids') == source_ids for x in observations):
                observations.append(finding)
                added += 1
        if added:
            existing['source_review_status'] = 'provider_findings_incomplete'
            if existing.get('application_cycle', '').startswith('Not verified;'):
                existing['application_cycle'] = record['cycle']
            current_unresolved = existing.setdefault('unresolved_mandatory_requirements', [])
            for missing in record['pending']:
                if missing not in current_unresolved:
                    current_unresolved.append(missing)
            existing['reviewer_signoff'] = 'Provider-page observations 2026-12-07; mandatory criteria NOT exhaustively verified or signed off'
            changed.append(sid)
        # For all cases preserve gate: no new executable requirements or sign-off.
        existing['mandatory_requirements_exhaustive'] = False
        existing['exceptions_reviewed'] = False
        existing['programme_routes_reviewed'] = False
        existing['cycle_evidence_reviewed'] = False
        existing['automated_eligibility_allowed'] = False
    return result, changed


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    sources = json.loads(SOURCES.read_text(encoding='utf-8'))
    reviews = json.loads(REVIEWS.read_text(encoding='utf-8'))
    evidence = json.loads(FINDINGS.read_text(encoding='utf-8'))
    merged, changed = update(catalog, sources, reviews, evidence)
    print(f'Catalog entries preserved: {len(merged)}; provider source reviews enhanced: {len(changed)}')
    print('Updated IDs:', ', '.join(changed) if changed else '(already applied)')
    print('Eligibility activated: 0; Prolog rules modified: 0')
    if args.dry_run:
        print('Dry run: no files changed')
        return
    if not changed:
        print('No changes required')
        return
    if BACKUP.exists():
        raise FileExistsError(f'Backup exists; do not overwrite without inspecting: {BACKUP}')
    shutil.copy2(REVIEWS, BACKUP)
    tmp = REVIEWS.with_name(REVIEWS.name + '.tmp')
    tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    os.replace(tmp, REVIEWS)
    print('Backup:', BACKUP)
    print('Saved:', REVIEWS)


if __name__ == '__main__':
    main()
