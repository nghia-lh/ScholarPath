"""Validate evidence coverage across ALL scholarship IDs; never infer eligibility.

Usage: python3 scripts/validate_official_batch_1c4d27.py --dry-run|--apply
Only --apply writes a report in reports/. No Knowledge Base modifications.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'data/review/official_requirement_evidence_1c4d27.json'
CATALOG = ROOT / 'data/verified/scholarships.json'
SOURCES = ROOT / 'data/verified/sources.json'
REPORT = ROOT / 'reports/official_batch_coverage_1c4d27.json'


class EvidenceBatchError(ValueError):
    pass


def _load(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def _index(items, label):
    if not isinstance(items, list):
        raise EvidenceBatchError(f'{label} must be a list')
    out = {}
    for row in items:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'] or row['id'] in out:
            raise EvidenceBatchError(f'invalid/duplicate {label} ID')
        out[row['id']] = row
    return out


def validate(catalog, sources, document, previous_batches=()):
    awards = _index(catalog, 'scholarship')
    source_map = _index(sources, 'source')
    if not isinstance(document, dict) or document.get('no_eligibility_release') is not True or document.get('no_conversions_inferred') is not True:
        raise EvidenceBatchError('Batch must explicitly forbid eligibility release and GPA conversion')
    batch = document.get('records')
    if not isinstance(batch, list) or not batch:
        raise EvidenceBatchError('Missing evidence records')
    seen_awards = set()
    seen_claims = set()
    source_observations = 0
    for record in batch:
        if not isinstance(record, dict):
            raise EvidenceBatchError('Invalid batch record')
        sid = record.get('scholarship_id')
        if sid not in awards or sid in seen_awards:
            raise EvidenceBatchError('Unknown or repeated scholarship in evidence batch')
        seen_awards.add(sid)
        source_id = record.get('registered_source_id')
        if source_id not in source_map or source_id not in (awards[sid].get('source_ids') or []):
            raise EvidenceBatchError(f'Source not owned by scholarship: {sid}')
        official = record.get('official_url')
        registered = source_map[source_id].get('url')
        a, b = urlparse(str(official)), urlparse(str(registered))
        if a.scheme != 'https' or b.scheme != 'https' or not a.hostname or not b.hostname or a.hostname.removeprefix('www.') != b.hostname.removeprefix('www.'):
            # One official host may serve related programmes, but unregistered host is unsafe.
            raise EvidenceBatchError(f'Official source hostname mismatch: {sid}')
        if record.get('full_requirements_verified') is not False or record.get('eligibility_automation_ready') is not False:
            raise EvidenceBatchError('Cannot release incomplete scholarship criteria')
        scope = record.get('review_scope')
        if not isinstance(scope, str) or not scope.strip():
            raise EvidenceBatchError('Unspecified page/cycle scope')
        claims = record.get('observations')
        if not isinstance(claims, list) or not claims:
            raise EvidenceBatchError('Missing source observations')
        for obs in claims:
            if not isinstance(obs, dict):
                raise EvidenceBatchError('Invalid observation')
            key = obs.get('key')
            uniq = (sid, scope, key)
            if not isinstance(key, str) or not key or uniq in seen_claims:
                raise EvidenceBatchError('Duplicate observation key in scholarship/cycle')
            seen_claims.add(uniq)
            if any(not isinstance(obs.get(field), str) or not obs[field].strip() for field in ('classification', 'statement', 'source_section', 'unresolved')):
                raise EvidenceBatchError('Observation missing a trace or an unresolved issue')
            if obs.get('status') != 'source_observation_not_released_rule':
                raise EvidenceBatchError('No observation may silently become an eligibility rule')
            source_observations += 1
    # Previously checked awards may be re-reviewed in another cycle, but these
    # particular source-page observations must not duplicate the previous batch.
    prior_ids = {r['scholarship_id'] for d in previous_batches for r in d.get('records', [])}
    duplicate_prior = sorted(seen_awards & prior_ids)
    if duplicate_prior:
        raise EvidenceBatchError(f'Previously reviewed scholarship(s) need reconciliation: {duplicate_prior}')
    return {
        'schema_version': '1C.4d.27',
        'catalog_size': len(awards),
        'catalog_ids': sorted(awards),
        'batch_verified_source_page_ids': sorted(seen_awards),
        'source_page_checked_count': len(seen_awards),
        'source_observations_count': source_observations,
        'not_checked_this_batch': sorted(set(awards) - seen_awards),
        'full_eligibility_released_count': 0,
        'scope': 'provider_page_observations_not_full_cycle_verification',
        'warning': 'Offline validator verifies internal references, not live truth of source pages; no Prolog eligibility release.',
    }


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--dry-run', action='store_true')
    group.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    existing = ROOT / 'data/review/official_requirement_evidence_1c4d26.json'
    result = validate(_load(CATALOG), _load(SOURCES), _load(EVIDENCE),
                      (_load(existing),) if existing.is_file() else ())
    if args.apply:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f'Report written: {REPORT}')
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"Checked: {result['source_page_checked_count']}/{result['catalog_size']}; observations: {result['source_observations_count']}") if args.apply else None


if __name__ == '__main__':
    main()
