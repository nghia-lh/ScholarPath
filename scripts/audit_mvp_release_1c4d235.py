"""Read-only 15-award release integrity audit (not an eligibility engine).

Use with SWI-Prolog installed on the user's Mac. This script never modifies
source data, release flags, or scholarship criteria. It validates the boundary
between catalogue policy release and signed route-limited releases.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from backend.app import verified_catalog
from backend.app.knowledge_base_validator import collect_official_scholarship_link_errors
from backend.app.source_evidence import audit_target_evidence
from backend.app.oxford_bounded_initial_release import released_oxford_initial_policy_info
from backend.app.nus_bounded_initial_release import POLICIES, bounded_nus_scope_info
from backend.app.research_it_2027_initial_release import POLICIES as RESEARCH_POLICIES, bounded_research_it_scope_info

ROOT = Path(__file__).resolve().parents[1]


def audit() -> dict:
    problems: list[str] = []
    catalog_rows = verified_catalog.get_verified_scholarships()
    by_id = {row['id']: row for row in catalog_rows}
    if len(by_id) != len(catalog_rows):
        problems.append('duplicate catalog scholarship id')
    source_lookup = {row['id']: row for row in verified_catalog.get_verified_sources()}
    source_ids = set(source_lookup)
    scope = verified_catalog.get_mvp_scope()['completion_target_15']
    groups = scope['groups']
    target_ids = scope['ids']
    expected_sizes = {'bachelor': 4, 'coursework': 4, 'research': 7}
    if {k: len(groups.get(k, [])) for k in expected_sizes} != expected_sizes:
        problems.append('MVP target is not 4+4+7')
    if len(target_ids) != 15 or len(set(target_ids)) != 15:
        problems.append('MVP target must have 15 unique ids')
    if sum((groups.get(k, []) for k in expected_sizes), []) != target_ids:
        problems.append('MVP target group order differs from target ids')
    if len(catalog_rows) != 54:
        problems.append('expected 54 catalog records')
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text(encoding='utf-8'))
    flags = ('mandatory_requirements_exhaustive', 'exceptions_reviewed',
             'programme_routes_reviewed', 'cycle_evidence_reviewed',
             'automated_eligibility_allowed')
    rows = []
    for sid in target_ids:
        if sid not in by_id or sid not in reviews:
            problems.append(f'{sid}: missing catalog or policy review')
            continue
        scholarship = by_id[sid]
        # Every student-facing MVP award must link to an owned, official
        # HTTPS scholarship/scheme page, regardless of eligibility release.
        problems.extend(collect_official_scholarship_link_errors(
            scholarship, source_lookup, f'{sid}.official_link'))
        review = reviews[sid]
        verification = scholarship.get('verification') or {}
        ready = verification.get('eligibility_automation_ready') is True
        reviewed = review.get('automated_eligibility_allowed') is True
        if ready != reviewed:
            problems.append(f'{sid}: catalog/review release mismatch')
        if ready:
            if review.get('unresolved_mandatory_requirements'):
                problems.append(f'{sid}: released with unresolved mandatory policy review')
            evidence = audit_target_evidence(scholarship, verified_catalog.get_verified_sources())
            if evidence.get('evidence_status') != 'ready':
                problems.append(f'{sid}: released without complete sourced Prolog rule evidence')
            missing = [f for f in flags if review.get(f) is not True]
            if missing:
                problems.append(f'{sid}: released with missing review flags {missing}')
            if not scholarship.get('eligibility_rules'):
                problems.append(f'{sid}: released without Prolog rules')
        else:
            if scholarship.get('eligibility_rules'):
                problems.append(f'{sid}: unreleased catalog has active eligibility rules')
        owned = scholarship.get('source_ids') or []
        missing_sources = sorted(set(owned) - source_ids)
        if missing_sources or not owned:
            problems.append(f'{sid}: source refs absent/invalid: {missing_sources}')
        funding = scholarship.get('funding_details')
        rows.append({
            'id': sid,
            'catalog_initial_released': ready,
            'catalog_prolog_rule_count': len(scholarship.get('eligibility_rules') or []),
            'reviewed_requirement_count': len(review.get('requirements') or []),
            'missing_review_release_gates': [f for f in flags if review.get(f) is not True],
            'unresolved_mandatory_review_items': len(review.get('unresolved_mandatory_requirements') or []),
            'funding_details_recorded': isinstance(funding, dict) and bool(funding),
            'funding_terms_verified_exhaustively_by_this_audit': False,
            'official_scholarship_url': scholarship.get('official_scholarship_url'),
            'official_scholarship_source_id': scholarship.get('official_scholarship_source_id'),
            'official_link_scope': scholarship.get('official_link_scope'),
        })
    if any(sid not in target_ids for sid in POLICIES):
        problems.append('bounded NUS scholarships are not in MVP')
    bounded = []
    for sid, supplier in [
        ('oxford_clarendon_scholarship', released_oxford_initial_policy_info),
        *[(sid, (lambda sid=sid: bounded_nus_scope_info(sid))) for sid in POLICIES],
        *[(sid, (lambda sid=sid: bounded_research_it_scope_info(sid))) for sid in RESEARCH_POLICIES],
    ]:
        # A fully reviewed and released catalogue policy supersedes its old
        # bounded preview; never invoke a bounded signoff that intentionally
        # rejects released policies, and never count one award twice.
        if by_id.get(sid, {}).get('verification', {}).get('eligibility_automation_ready') is True:
            continue
        try:
            info = supplier()
            if info.get('catalog_wide_release') is not False or info.get('released_for_reviewed_routes') is not True:
                problems.append(f'{sid}: bounded policy has invalid release boundary')
            if by_id[sid]['verification'].get('eligibility_automation_ready') is not False:
                problems.append(f'{sid}: bounded scope marked catalog-wide')
            bounded.append({'id': sid, 'cycle': info['entry_cycle'],
                            'scope': info['release_type'], 'catalog_wide_release': False})
        except (KeyError, ValueError, RuntimeError) as exc:
            problems.append(f'{sid}: bounded signoff failed: {exc}')
    released = sum(row['catalog_initial_released'] for row in rows)
    bounded_ids = {item['id'] for item in bounded}
    unreleased_catalog = [sid for sid in target_ids if not by_id[sid].get('verification', {}).get('eligibility_automation_ready', False)]
    unreleased_research_catalog = [sid for sid in groups['research'] if sid in unreleased_catalog]
    # Release counts are derived from reviewed policy evidence, not pinned to a
    # historical milestone. A legitimate 11..15 release must not fail an audit
    # simply because this project previously had ten released policies.
    # A single scholarship can have either a full-catalog release OR a bounded
    # screen, never both counted as separate completed scholarships.
    if released + len(bounded) != 15:
        problems.append('MVP coverage must consist of exactly 15 disjoint released or bounded policies')
    if any(sid not in unreleased_catalog for sid in bounded_ids):
        problems.append('catalog-wide policy incorrectly double-counted as bounded')
    # User-approved final submission: 4 Bachelor + 4 Coursework + 2 Research.
    # The exact ten IDs must pass the original evidence gates; the five bounded
    # reviews and legacy 15-scope integrity checks remain unchanged.
    final_target = {'bachelor': 4, 'coursework': 4, 'research': 2}
    try:
        final_ids = verified_catalog.final_submission_ids()
    except (ValueError, KeyError, TypeError) as exc:
        problems.append(f'invalid final submission scope: {exc}')
        final_ids = []
    released_ids = {row['id'] for row in rows if row['catalog_initial_released']}
    if set(final_ids) - released_ids:
        problems.append('Final submission includes policies without catalog-wide release')
    released_by_group = {k: sum(sid in released_ids for sid in groups.get(k, []))
                         for k in final_target}
    remaining_by_group = {k: max(0, final_target[k] - released_by_group[k])
                          for k in final_target}
    return {
        'valid': not problems,
        'final_catalog_target': final_target,
        'final_submission_ids': final_ids,
        'final_submission_count': len(final_ids),
        'final_catalog_released_by_group': released_by_group,
        'final_catalog_remaining_by_group': remaining_by_group,
        'final_catalog_target_met': not problems and not any(remaining_by_group.values()),
        'errors': problems,
        'schema': 'scholarpath_mvp_release_integrity_1c4d235',
        'catalog_count': len(catalog_rows), 'mvp_count': len(rows),
        'group_counts': {k: len(groups.get(k, [])) for k in expected_sizes},
        'catalog_wide_released': released,
        'bounded_release_count': len(bounded),
        'released_policy_scopes': released + len(bounded),
        'fully_released_catalog_policies': released,
        'not_catalog_released_mvp_count': len(unreleased_catalog),
        'not_catalog_released_mvp_ids': unreleased_catalog,
        'not_catalog_released_research_ids': unreleased_research_catalog,
        'research_bounded_only_count': sum(sid in bounded_ids for sid in unreleased_research_catalog),
        'complete_15_scholarship_policy_release': len(unreleased_catalog) == 0,
        'bounded_releases': bounded,
        'official_scholarship_links_checked': len(rows),
        'all_15_official_scholarship_links_valid': (
            len(rows) == 15 and not any('.official_link:' in error for error in problems)
        ),
        # Legacy key retained for compatibility: this means NO available initial screen,
        # not a fully released scholarship. Use not_catalog_released_research_ids
        # to assess genuine remaining research release work.
        'unreleased_research': [sid for sid in unreleased_research_catalog if sid not in bounded_ids],
        'rows': rows,
        'prolog_authority_unchanged': True,
        'eligibility_evaluated_by_this_audit': False,
        'live_official_source_revalidation_performed': False,
        'funding_terms_exhaustively_verified': False,
        'warning': 'Bounded policy scopes are NOT catalog-wide eligibility releases or admission/award decisions.',
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, help='Optional JSON output path; otherwise stdout only')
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
