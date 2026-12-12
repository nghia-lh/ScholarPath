"""1C.4d.22: stage source-traced, UNRELEASED requirement-tree proposals for every award.

No student profiles are evaluated. No prose is converted into eligibility rules.
Only SWI-Prolog may determine eligibility after a separately verified release.

Usage: python3 scripts/stage_reviewed_requirement_trees_1c4d22.py --dry-run
       python3 scripts/stage_reviewed_requirement_trees_1c4d22.py --apply
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any
import sys

# Support direct `python3 scripts/...py` invocation without installation.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.requirement_normalizer import (
    RequirementReviewError, normalize_review, reconcile_research_findings,
)
from backend.app.scholarship_criteria_service import _claim_leaves
from scripts.audit_all_scholarship_requirements_1c4d20 import read_json, _unique_ids

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'reports' / 'requirement_staging_1c4d22.json'


def _finding_links(review: dict[str, Any]) -> list[dict[str, Any]]:
    """Treat an explicit claim ID as a link candidate, not proof of equivalence."""
    leaves = [leaf for node in review.get('requirements', [])
              for leaf in _claim_leaves(node, 'review')]
    return reconcile_research_findings(review, leaves)


def build(scholarships: list[dict], sources: list[dict], reviews: dict[str, Any]) -> dict[str, Any]:
    ids = _unique_ids(scholarships, 'scholarships')
    _unique_ids(sources, 'sources')
    if not isinstance(reviews, dict) or set(reviews) - ids:
        raise ValueError('reviews must be a mapping with no orphan scholarship IDs')
    rows = []
    for scholarship in scholarships:
        sid = scholarship['id']
        review = reviews.get(sid)
        if review is None:
            rows.append({'scholarship_id': sid, 'status': 'no_review', 'application_cycle': None,
                         'proposed_eligibility_rules': [], 'source_trace': [],
                         'finding_links': [], 'blocking_issues': ['missing_review'],
                         'can_release': False})
            continue
        if not isinstance(review, dict):
            raise ValueError(f'{sid}: review must be an object')
        links = _finding_links(review)
        errors = [f"finding[{v['finding_index']}]:{p}" for v in links for p in v['problems']]
        try:
            normalized = normalize_review(scholarship, review, sources)
            tree = normalized['proposed_eligibility_rules']
            trace = normalized['source_trace']
            status = normalized['status']
            errors.extend(f"unresolved:{x}" for x in normalized['unresolved_mandatory_requirements'])
            errors.extend(f"missing_signoff:{x}" for x in normalized['missing_attestations'])
            if not trace:
                errors.append('no_staged_atomic_requirements')
            # Expose exactly the evidence blockers from the shared normalizer.
            # A review with every signoff but no source excerpt must not look
            # clean in the staging report while the Evidence Gate rejects it.
            errors.extend(f"evidence:{issue}" for issue in normalized['evidence_metadata_issues'])
            if any(x['eligibility_blocking'] for x in links):
                errors.append('research_findings_not_fully_reconciled')
        except (RequirementReviewError, TypeError, ValueError, KeyError) as exc:
            # A failed normalization must not stage partially compiled rules.
            tree, trace, status = [], [], 'invalid_review'
            errors.append(f'normalization_error:{exc}')
        rows.append({'scholarship_id': sid, 'status': status,
                     'application_cycle': review.get('application_cycle'),
                     'proposed_eligibility_rules': tree, 'source_trace': trace,
                     'finding_links': links, 'blocking_issues': sorted(set(errors)),
                     'can_release': False})
    return {'audit_version': '1C.4d.22', 'scope': 'staging_only_no_eligibility_or_release',
            'scholarship_count': len(rows),
            'structured_claim_count': sum(len(r['source_trace']) for r in rows),
            'review_finding_count': sum(len(r['finding_links']) for r in rows),
            'unreconciled_finding_count': sum(sum(v['pending_human_review'] for v in r['finding_links']) for r in rows),
            'eligibility_blocking_finding_count': sum(sum(v['eligibility_blocking'] for v in r['finding_links']) for r in rows),
            'status_counts': dict(sorted(Counter(r['status'] for r in rows).items())),
            'rows': rows, 'knowledge_base_modified': False,
            'prolog_eligibility_executed': False, 'eligibility_automation_activated': False}


def run(root: Path = ROOT) -> dict[str, Any]:
    return build(read_json(root / 'data/verified/scholarships.json'),
                 read_json(root / 'data/verified/sources.json'),
                 read_json(root / 'reports/requirement_reviews.json'))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    result = run()
    content = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n'
    if args.apply:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(content, encoding='utf-8')
        print(f'Report written: {OUTPUT}')
        print(f"Scholarships: {result['scholarship_count']}; staged claims: {result['structured_claim_count']}; unreconciled findings: {result['unreconciled_finding_count']}")
    else:
        print(content)


if __name__ == '__main__':
    main()
