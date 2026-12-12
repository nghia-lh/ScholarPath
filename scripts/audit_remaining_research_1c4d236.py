"""Fail-closed, read-only release/funding evidence audit for remaining two MVP awards.

This checks local source provenance and unresolved gates, not live site content,
programme admission, award selection or Prolog eligibility. Never auto-releases.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.app import verified_catalog

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ('monash_graduate_scholarship', 'melbourne_graduate_research_2026_review')
FLAGS = ('mandatory_requirements_exhaustive', 'exceptions_reviewed',
         'programme_routes_reviewed', 'cycle_evidence_reviewed',
         'automated_eligibility_allowed')


def _leaves(node):
    if isinstance(node, list):
        for child in node:
            yield from _leaves(child)
    elif isinstance(node, dict):
        op = node.get('operator')
        if op in ('all', 'any', 'at_least'):
            yield from _leaves(node.get('rules', []))
        elif op in ('not', 'conditional'):
            yield from _leaves(node.get('rule', {}))
            if op == 'conditional':
                yield from _leaves(node.get('condition', {}))
        else:
            yield node


def audit(catalog=None, reviews=None, sources=None):
    catalog = verified_catalog.get_verified_scholarships() if catalog is None else catalog
    sources = verified_catalog.get_verified_sources() if sources is None else sources
    reviews = (json.loads((ROOT / 'reports/requirement_reviews.json').read_text(encoding='utf-8'))
               if reviews is None else reviews)
    catalog_by_id = {r['id']: r for r in catalog}
    source_by_id = {r['id']: r for r in sources}
    problems, rows = [], []
    scope = verified_catalog.get_mvp_scope()['completion_target_15']['groups']['research']
    for sid in TARGETS:
        if sid not in scope or sid not in catalog_by_id or sid not in reviews:
            problems.append(f'{sid}: missing MVP scope, catalog, or review')
            continue
        scholarship = catalog_by_id[sid]
        review = reviews[sid]
        url = scholarship.get('official_scholarship_url')
        refs = scholarship.get('source_ids') or []
        verified = (bool(refs) and all(
            source_by_id.get(ref, {}).get('url') == url for ref in refs))
        if not verified:
            problems.append(f'{sid}: official source reference mismatch')
        leaves = list(_leaves(review.get('requirements') or []))
        ungrounded = [leaf.get('id', '<unnamed>') for leaf in leaves
                      if (not leaf.get('evidence_reviewed')
                          or not leaf.get('evidence_excerpt')
                          or not leaf.get('evidence_locator')
                          or not leaf.get('source_ids')
                          or set(leaf['source_ids']) - set(refs))]
        if ungrounded:
            problems.append(f'{sid}: {len(ungrounded)} rule leaves lack grounded evidence')
        funding = scholarship.get('funding_details') or {}
        if not funding or not set(funding.get('source_ids') or []).issubset(refs):
            problems.append(f'{sid}: funding source missing/mismatched')
        pending = [flag for flag in FLAGS if review.get(flag) is not True]
        released = scholarship.get('verification', {}).get('eligibility_automation_ready') is True
        if released != (review.get('automated_eligibility_allowed') is True):
            problems.append(f'{sid}: inconsistent release flags')
        # No silent activation while critical review gates remain open.
        if pending and (released or scholarship.get('eligibility_rules')):
            problems.append(f'{sid}: active catalog rules despite incomplete evidence gate')
        if not pending and not released:
            problems.append(f'{sid}: fully signed review not reflected in catalog release')
        rows.append({
            'id': sid, 'official_url': url,
            'application_cycle': review.get('application_cycle'),
            'source_reference_consistent': verified,
            'reviewed_leaf_count': len(leaves), 'ungrounded_leaf_ids': ungrounded,
            'missing_release_gates': pending,
            'unresolved_mandatory_review_items': review.get('unresolved_mandatory_requirements') or [],
            'catalog_released': released,
            'funding_review_status': funding.get('review_status', 'unverified'),
            'funding_policy_scope': funding.get('policy_scope'),
            'historical_2026_rate_verified_by_this_audit': False,
            'prolog_eligibility_executed': False,
        })
    return {
        'valid': not problems, 'errors': problems, 'target_count': len(TARGETS),
        'rows': rows, 'live_web_content_rechecked': False,
        'released_by_this_audit': False,
        'notice': 'This is an evidence-and-release preflight, not Prolog eligibility or an award verdict.',
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = audit()
    payload = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding='utf-8')
    else:
        print(payload)
    return 0 if result['valid'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
