"""1C.4d.23: deterministic source-traced reconciliation queue, ALL scholarships.

READ-ONLY regarding source data and live eligibility. --apply writes ONLY
reports/requirement_reconciliation_1c4d23.json. Nothing is released,
no GPA conversions or conditions are inferred, and no applicant is evaluated.
A finding's source registry membership is NOT confirmation of factual accuracy.
Official content, cycle, applicability and omissions require human verification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import sys
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.stage_reviewed_requirement_trees_1c4d22 import build as stage_build
from backend.app.scholarship_criteria_service import _claim_leaves
from scripts.audit_all_scholarship_requirements_1c4d20 import read_json, _unique_ids

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports' / 'requirement_reconciliation_1c4d23.json'
REVIEW_FLAGS = (
    'mandatory_requirements_exhaustive', 'exceptions_reviewed',
    'programme_routes_reviewed', 'cycle_evidence_reviewed',
)
MAPPING_PROOF = {'mapped_to_reviewed_rule', 'fully_mapped'}
SCOPE_MARKERS = ('not verified', 'to be verified', 'varies', 'check scholarship-specific')


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _canonical_hash(payload: Any) -> str:
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:20]


def _source_refs(raw: Any, owned: set[str], sources: dict[str, dict]) -> tuple[list[dict], list[str]]:
    errors: list[str] = []
    refs: list[dict] = []
    if not isinstance(raw, list) or not raw:
        return [], ['source_ids_missing_or_invalid']
    if len(raw) != len(set(x for x in raw if isinstance(x, str))):
        errors.append('source_id_repeated')
    for sid in raw:
        if not _text(sid):
            errors.append('source_id_not_text')
            continue
        item = sources.get(sid)
        if item is None:
            errors.append('source_id_not_registered')
        if sid not in owned:
            errors.append('source_not_owned_by_scholarship')
        refs.append({'source_id': sid, 'url': item.get('url') if item else None,
                     'registry_status': item.get('status') if item else None,
                     'registry_checked_at': item.get('verified_at') if item else None,
                     'primary_content_reverified_in_this_run': False})
    return refs, sorted(set(errors))


def build(scholarships: list[dict], sources: list[dict], reviews: dict[str, Any],
          staged: dict[str, Any]) -> dict[str, Any]:
    ids = _unique_ids(scholarships, 'scholarships')
    _unique_ids(sources, 'sources')
    if not isinstance(reviews, dict) or set(reviews) - ids:
        raise ValueError('Orphan or invalid scholarship reviews')
    source_map = {item['id']: item for item in sources}
    staging_rows = staged.get('rows')
    if not isinstance(staging_rows, list):
        raise ValueError('Invalid staging report')
    stages = {row.get('scholarship_id'): row for row in staging_rows}
    if len(stages) != len(staging_rows) or set(stages) != ids:
        raise ValueError('Staging must cover every scholarship exactly once')
    rows = []
    jobs = []
    for award in scholarships:
        sid = award['id']
        review = reviews.get(sid)
        if review is not None and not isinstance(review, dict):
            raise ValueError(f'{sid}: invalid review')
        review = review or {}
        owned = award.get('source_ids', [])
        if not isinstance(owned, list) or any(not isinstance(x, str) for x in owned):
            raise ValueError(f'{sid}: invalid catalog source_ids')
        claims = review.get('requirements', [])
        findings = review.get('research_findings', [])
        if not isinstance(claims, list) or not isinstance(findings, list):
            raise ValueError(f'{sid}: invalid requirements/findings')
        if any(not isinstance(item, dict) for item in claims + findings):
            raise ValueError(f'{sid}: malformed claims/findings')
        cycle = review.get('application_cycle')
        cycle_uncertain = not _text(cycle) or any(marker in cycle.lower() for marker in SCOPE_MARKERS)
        missing_signoffs = [flag for flag in REVIEW_FLAGS if review.get(flag) is not True]
        leaves = [leaf for claim in claims for leaf in _claim_leaves(claim, sid)]
        claim_map = {leaf.get('id'): leaf for leaf in leaves if _text(leaf.get('id'))}
        if len(claim_map) != len(leaves):
            raise ValueError(f'{sid}: duplicate/invalid claim IDs')
        local_jobs = []
        for index, finding in enumerate(findings):
            refs, errors = _source_refs(finding.get('source_ids'), set(owned), source_map)
            if not _text(finding.get('statement')):
                errors.append('statement_missing')
            if not _text(finding.get('evidence_locator')):
                errors.append('evidence_locator_missing')
            requirement_id = finding.get('requirement_id')
            is_claim_link = _text(requirement_id) and requirement_id in claim_map
            if _text(requirement_id) and not is_claim_link:
                errors.append('linked_claim_missing')
            if is_claim_link and set(finding.get('source_ids') or []) != set(claim_map[requirement_id].get('source_ids') or []):
                errors.append('linked_claim_source_mismatch')
            mapping_status = finding.get('mapping_status')
            if mapping_status in MAPPING_PROOF and not is_claim_link:
                errors.append('mapping_asserted_without_valid_claim_link')
            if cycle_uncertain:
                errors.append('application_cycle_not_precise')
            errors = sorted(set(errors))
            # This is a review queue, not an eligibility result or 'verified' assertion.
            if errors:
                next_action = 'resolve_trace_or_cycle'
            elif mapping_status in MAPPING_PROOF and is_claim_link:
                next_action = 'verify_claim_semantic_equivalence_and_completeness'
            elif finding.get('kind') in {'funding', 'selection', 'competitive', 'retention'}:
                next_action = 'review_noneligibility_classification'
            else:
                next_action = 'review_requirement_scope_and_map_to_dsl'
            fingerprint_payload = {
                'scholarship_id': sid, 'cycle': cycle,
                'kind': finding.get('kind'), 'statement': finding.get('statement'),
                'source_ids': finding.get('source_ids'),
                'evidence_locator': finding.get('evidence_locator'),
            }
            job = {
                'finding_id': f'{sid}:f:{_canonical_hash(fingerprint_payload)}',
                'scholarship_id': sid, 'finding_index': index,
                'application_cycle': cycle, 'application_cycle_needs_review': cycle_uncertain,
                'finding_kind_as_recorded': finding.get('kind'),
                'statement_as_recorded_unverified_this_run': finding.get('statement'),
                'mapping_status_as_recorded': mapping_status,
                'linked_requirement_id': requirement_id if _text(requirement_id) else None,
                'source_references': refs,
                'evidence_locator_as_recorded': finding.get('evidence_locator'),
                'blocking_issues': errors,
                'next_review_action': next_action,
                'reviewed_against_live_official_source': False,
                'approved_for_eligibility_release': False,
            }
            jobs.append(job)
            local_jobs.append(job)
        rows.append({
            'scholarship_id': sid,
            'application_cycle': cycle,
            'application_cycle_needs_review': cycle_uncertain,
            'claim_count': len(leaves),
            'finding_count': len(local_jobs),
            'unresolved_mandatory_requirements': review.get('unresolved_mandatory_requirements', []),
            'missing_signoffs': missing_signoffs,
            'staging_blocking_issues': stages[sid].get('blocking_issues', []),
            'finding_ids': [j['finding_id'] for j in local_jobs],
            'eligibility_automation_activated': False,
        })
    # Two identical findings should be flagged rather than silently merged.
    counts = Counter(j['finding_id'] for j in jobs)
    for job in jobs:
        if counts[job['finding_id']] > 1:
            job['blocking_issues'] = sorted(set(job['blocking_issues'] + ['duplicate_finding_identity']))
    return {
        'audit_version': '1C.4d.23',
        'purpose': 'manual_source_reconciliation_queue_not_eligibility',
        'scholarship_count': len(rows), 'source_count': len(sources),
        'finding_count': len(jobs),
        'cycle_scope_review_needed_count': sum(r['application_cycle_needs_review'] for r in rows),
        'next_action_counts': dict(sorted(Counter(j['next_review_action'] for j in jobs).items())),
        'rows': rows, 'review_jobs': jobs,
        'live_primary_sources_checked_this_run': False,
        'knowledge_base_modified': False, 'prolog_eligibility_executed': False,
        'eligibility_automation_activated': False,
        'expired_scholarships_excluded': False,
    }


def run(root: Path = ROOT) -> dict[str, Any]:
    # Rebuild staging from current catalog to avoid trusting an outdated report.
    scholarships = read_json(root / 'data/verified/scholarships.json')
    sources = read_json(root / 'data/verified/sources.json')
    reviews = read_json(root / 'reports/requirement_reviews.json')
    return build(scholarships, sources, reviews, stage_build(scholarships, sources, reviews))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    data = run()
    content = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n'
    if args.apply:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(content, encoding='utf-8')
        print(f'Report written: {OUT}')
        print(f"Scholarships: {data['scholarship_count']}; findings: {data['finding_count']}; uncertain cycles: {data['cycle_scope_review_needed_count']}")
    else:
        print(content)


if __name__ == '__main__':
    main()
