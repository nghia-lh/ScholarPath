"""Read-only catalog/review readiness inventory for ScholarPath.

Does NOT infer unreviewed eligibility, set release flags, or modify the KB.
Use this to prioritize human source review before Prolog release.
"""
from __future__ import annotations

import json
from collections import Counter

from backend.app.profile_evaluator import ALLOWED_FIELDS, validate_rule
from backend.app.scholarship_followup_service import SPECIALIZED_FIELDS
from backend.app.requirement_normalizer import (
    SUPPORTED_FAMILIES, RequirementReviewError, normalize_review,
    reconcile_research_findings,
)
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_ATTESTATIONS = (
    'mandatory_requirements_exhaustive', 'exceptions_reviewed',
    'programme_routes_reviewed', 'cycle_evidence_reviewed',
)


def _read(path: str):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def _leaves(node):
    """Visit atomic claim nodes; groups are structure, not additional facts."""
    if not isinstance(node, dict):
        raise ValueError('Invalid structured requirement claim')
    op = node.get('operator')
    if op == 'conditional':
        for key in ('condition', 'rule'):
            yield from _leaves(node.get(key))
    elif op == 'not':
        yield from _leaves(node.get('rule'))
    elif op in ('all', 'any', 'at_least'):
        children = node.get('rules')
        if not isinstance(children, list) or not children:
            raise ValueError('Invalid structured requirement group')
        for child in children:
            yield from _leaves(child)
    else:
        yield node


def _evidence_claim_issues(claims):
    """Review metadata ONLY. Never validate factual truth or grant eligibility."""
    issues = []
    for i, node in enumerate(claims):
        for leaf in _leaves(node):
            for name in ('id', 'family', 'evidence_locator', 'evidence_excerpt'):
                if not isinstance(leaf.get(name), str) or not leaf[name].strip():
                    issues.append({'claim_index': i, 'claim_id': leaf.get('id'),
                                   'problem': f'missing_{name}'})
            if leaf.get('evidence_reviewed') is not True:
                issues.append({'claim_index': i, 'claim_id': leaf.get('id'),
                               'problem': 'evidence_not_reviewed'})
    return issues


def _pending_research_findings(review):
    """Eligibility-relevant findings without exact reviewed rule + source links.

    This includes mandatory, conditional, exception and unknown-policy kinds,
    not unrelated selection/funding/renewal observations. Reuse the shared
    reconciliation contract instead of approximating it independently.
    """
    staged = [leaf for claim in review.get('requirements', [])
              for leaf in _leaves(claim)]
    links = reconcile_research_findings(review, staged)
    pending = []
    for index, (finding, link) in enumerate(zip(review.get('research_findings', []), links)):
        if not link['eligibility_blocking']:
            continue
        status = str(finding.get('mapping_status', 'unmapped'))
        pending.append({
            'index': index,
            'key': finding.get('key'),
            'family': finding.get('family', 'unclassified'),
            'field': finding.get('field'),
            'mapping_status': status,
            'source_ids': finding.get('source_ids', []),
            'evidence_locator': finding.get('evidence_locator'),
            'mapping_claim_not_reconciled': status.startswith(('staged_', 'staging_'))
                                            or status in ('mapped_to_reviewed_rule', 'fully_mapped'),
            'reconciliation_issues': list(link['problems']),
        })
    return pending



def _criterion_contract(claim: dict) -> dict:
    """Inspect an existing staged leaf; never infer an eligibility verdict.

    Contract validation is strictly about accepted DSL/profile inputs. It does
    not prove that a field is rendered in React or that an official policy is
    exhaustive or verified. The latter are separate review activities.
    """
    field = claim.get('field')
    family = claim.get('family')
    reasons = []
    if not isinstance(field, str) or field not in ALLOWED_FIELDS:
        reasons.append('profile_field_not_registered')
    if family not in SUPPORTED_FAMILIES:
        reasons.append('requirement_family_not_registered')
    if not reasons:
        # The actual evaluator contract validates field-specific parameters
        # (e.g. GPA scale, exact course, test name/date, work cutoff).
        proposal = {k: v for k, v in claim.items() if k not in ('id', 'kind', 'family',
                       'evidence_locator', 'evidence_excerpt', 'evidence_reviewed')}
        proposal['verified'] = True
        try:
            validate_rule(proposal)
        except (ValueError, TypeError) as exc:
            reasons.append('rule_schema_rejected:' + type(exc).__name__)
    return {
        'claim_id': claim.get('id'),
        'family': family,
        'field': field,
        'backend_contract': 'supported' if not reasons else 'blocked',
        'input_stage': ('specialized_followup' if field in SPECIALIZED_FIELDS
                        else 'basic_profile') if not reasons else 'needs_developer_review',
        'issues': reasons,
        'ui_field_rendering_verified': False,
        'prolog_result_verified_by_this_audit': False,
    }


def _pending_criterion_contract(finding: dict) -> dict:
    """Do not translate a prose observation into a made-up applicant field."""
    field = finding.get('field')
    family = finding.get('family')
    return {
        'index': finding.get('index'),
        'key': finding.get('key'),
        'family': family,
        'explicit_field': field if isinstance(field, str) else None,
        'status': ('explicit_field_needs_rule_and_evidence_review'
                   if isinstance(field, str) and field in ALLOWED_FIELDS
                   else 'unknown_field_needs_human_mapping'),
        'unverified_not_a_prolog_rule': True,
    }


def inventory() -> dict:
    scholarships = _read('data/verified/scholarships.json')
    sources = _read('data/verified/sources.json')
    reviews = _read('reports/requirement_reviews.json')
    gpa = _read('data/verified/gpa_reference_rules.json')
    ids = [row.get('id') for row in scholarships]
    if len(ids) != len(set(ids)) or any(not isinstance(i, str) or not i for i in ids):
        raise ValueError('Invalid scholarship IDs')
    if not isinstance(reviews, dict):
        raise ValueError('Review registry is not a mapping')
    unknown_reviews = sorted(set(reviews) - set(ids))
    rows = []
    for row in scholarships:
        sid = row['id']
        review = reviews.get(sid)
        if review is not None and not isinstance(review, dict):
            raise ValueError('Invalid review for ' + sid)
        review = review or {}
        claims = review.get('requirements', [])
        if not isinstance(claims, list):
            raise ValueError('Invalid requirement claims for ' + sid)
        unresolved = review.get('unresolved_mandatory_requirements', [])
        if not isinstance(unresolved, list):
            unresolved = ['invalid unresolved list']
        pending_findings = _pending_research_findings(review)
        issues = _evidence_claim_issues(claims)
        leaves = [leaf for claim in claims for leaf in _leaves(claim)]
        contracts = [_criterion_contract(leaf) for leaf in leaves]
        pending_contracts = [_pending_criterion_contract(finding)
                             for finding in pending_findings]
        # The authoritative readiness gate already checks exact finding
        # links, Evidence Gate metadata, signoffs and mandatory gaps. Never
        # compute a weaker parallel "release candidate" shortcut here.
        if sid in reviews:
            try:
                normalized = normalize_review(row, review, sources)
                normalizer_status = normalized['status']
                normalization_issues = list(normalized['evidence_metadata_issues'])
            except (RequirementReviewError, ValueError, TypeError, KeyError) as exc:
                normalizer_status = 'invalid_review'
                normalization_issues = [f'normalization_failed:{type(exc).__name__}']
        else:
            normalizer_status = 'not_reviewed'
            normalization_issues = []
        ready = normalizer_status == 'ready_for_human_release_review'
        automation = bool(row.get('verification', {}).get('eligibility_automation_ready')) if isinstance(row.get('verification'), dict) else False
        rows.append({
            'id': sid,
            'review_present': sid in reviews,
            'reviewed_rule_claim_count': len(claims),
            'staged_atomic_leaf_count': len(leaves),
            'staged_families': sorted({c['family'] for c in leaves
                                       if isinstance(c.get('family'), str)}),
            'pending_mandatory_findings': pending_findings,
            'staged_metadata_issues': issues,
            'criterion_compatibility': {
                'staged_rule_contracts': contracts,
                'staged_contract_supported': sum(c['backend_contract'] == 'supported'
                                                 for c in contracts),
                'staged_contract_blocked': sum(c['backend_contract'] == 'blocked'
                                               for c in contracts),
                'pending_field_mapping': pending_contracts,
                'requires_human_review': bool(pending_contracts or unresolved or issues),
                'frontend_coverage_not_verified': True,
                'scholarship_specific_policy_exhaustiveness_not_verified': True,
            },
            'unresolved_mandatory_requirements': list(unresolved),
            # A sorted queue is not a factual completeness determination.
            'review_action_count': len(unresolved) + len(pending_findings) +
                                   len(issues) + len(normalization_issues) +
                                   sum(review.get(k) is not True
                                                     for k in REQUIRED_ATTESTATIONS),
            'missing_attestations': [k for k in REQUIRED_ATTESTATIONS if review.get(k) is not True],
            'unresolved_mandatory_count': len(unresolved),
            'candidate_for_human_release_review': ready,
            'canonical_normalizer_status': normalizer_status,
            'normalization_issues': normalization_issues,
            'catalog_automation_flag': automation,
            'review_gpa_rule_count': sum(1 for r in gpa if r.get('scholarship_id') == sid and r.get('verification_status') == 'official_rule_reviewed'),
            'has_cycle_specific_fulbright_detail': 'verified_cycle_detail_1c4d16_corrected' in review,
        })
    return {
        'scope': 'inventory_only_no_eligibility_inference',
        'scholarships': len(scholarships),
        'sources': len(sources),
        'review_records': sum(r['review_present'] for r in rows),
        'reviewed_rule_claims': sum(r['reviewed_rule_claim_count'] for r in rows),
        'human_release_candidates': sum(r['candidate_for_human_release_review'] for r in rows),
        'gpa_reviewed_reference_rules': sum(r.get('verification_status') == 'official_rule_reviewed' for r in gpa),
        'unknown_review_ids': unknown_reviews,
        'pending_mandatory_finding_count': sum(len(r['pending_mandatory_findings']) for r in rows),
        # Explicit alias: the legacy key also counts hard exceptions and
        # unclassified findings that might conceal an eligibility condition.
        'pending_eligibility_relevant_finding_count': sum(
            len(r['pending_mandatory_findings']) for r in rows),
        'staged_metadata_issue_count': sum(len(r['staged_metadata_issues']) for r in rows),
        'staged_atomic_leaf_count': sum(r['staged_atomic_leaf_count'] for r in rows),
        'criteria_compatibility_summary': {
            'staged_backend_contract_supported': sum(
                r['criterion_compatibility']['staged_contract_supported'] for r in rows),
            'staged_backend_contract_blocked': sum(
                r['criterion_compatibility']['staged_contract_blocked'] for r in rows),
            'unmapped_mandatory_findings': sum(
                len(r['criterion_compatibility']['pending_field_mapping']) for r in rows),
            'scholarships_requiring_human_criteria_review': sum(
                r['criterion_compatibility']['requires_human_review'] for r in rows),
            'ui_rendering_verified': False,
            'complete_eligibility_coverage_verified': False,
        },
        'review_queue': [r['id'] for r in sorted(rows,
            key=lambda r: (-r['staged_atomic_leaf_count'], r['review_action_count'], r['id']))],
        'completion_claim': 'NOT_VERIFIED_FOR_ANY_SCHOLARSHIP',
        'source_content_reverified_in_this_run': False,
        'eligibility_automation_activated': False,
        'rows': rows,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Read-only eligibility gap inventory')
    parser.add_argument('--write-report', action='store_true',
                        help='Write a review-only JSON snapshot under reports/ (never change KB)')
    parser.add_argument('--summary', action='store_true',
                        help='Print short compatibility and readiness totals (no verbose JSON)')
    args = parser.parse_args()
    result = inventory()
    if args.write_report:
        path = ROOT / 'reports' / 'eligibility_gap_matrix_1c4d64.json'
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                        encoding='utf-8')
        print(f'Wrote {path} with {result["scholarships"]} scholarships')
    if args.summary:
        stats = result['criteria_compatibility_summary']
        print(
            f"Scholarships: {result['scholarships']} | "
            f"Staged atoms: {result['staged_atomic_leaf_count']} | "
            f"Backend-supported: {stats['staged_backend_contract_supported']} | "
            f"Blocked: {stats['staged_backend_contract_blocked']} | "
            f"Eligibility findings for review: {result['pending_mandatory_finding_count']} | "
            f"Release candidates: {result['human_release_candidates']}"
        )
        if result['unknown_review_ids'] or stats['staged_backend_contract_blocked']:
            raise SystemExit(1)
    elif not args.write_report:
        print(json.dumps(result, ensure_ascii=False, indent=2))
