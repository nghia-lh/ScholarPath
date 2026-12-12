"""Read-only integrity audit: NUS 2026/27 two bounded scholarship-entry scopes.

Not a live source crawl, admission validation, award or catalogue-wide release.
"""
from __future__ import annotations
import json
from backend.app.nus_bounded_initial_release import (
    POLICIES, bounded_nus_scope_info,
)
from backend.app import verified_catalog


def audit():
    problems = []
    statuses = {}
    for sid in POLICIES:
        try:
            info = bounded_nus_scope_info(sid)
            statuses[sid] = {
                'reviewed': info['released_for_reviewed_routes'],
                'source_scoped_programme_count': len(info['approved_programme_ids']),
                'catalog_wide_release': info['catalog_wide_release'],
                'academic_baseline_only': True,
                'admission_evaluated': False,
                'award_evaluated': False,
            }
        except (RuntimeError, KeyError, ValueError) as err:
            problems.append(f'{sid}: {err}')
    catalogue = verified_catalog.get_verified_scholarships()
    for sid in POLICIES:
        matching = [row for row in catalogue if row.get('id') == sid]
        if len(matching) != 1 or matching[0].get('verification', {}).get('eligibility_automation_ready') is not False:
            problems.append(f'{sid}: original catalog release flag no longer closed')
    return {
        'valid': not problems,
        'errors': problems,
        'source_metadata_pinned_to_2026_12_12_official_review': True,
        'rechecked_live_in_this_audit_run': False,
        'scope_count': len(statuses),
        'bounded_policies': statuses,
        'award_or_admission_inferred': False,
        'catalogue_wide_release_changed': False,
    }


if __name__ == '__main__':
    result = audit()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['valid'] else 1)
