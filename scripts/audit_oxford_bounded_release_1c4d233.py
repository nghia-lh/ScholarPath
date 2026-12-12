"""Read-only safety audit of the FOUR-ROUTE Oxford initial policy release.

Inspects source metadata and human policy scope only. It does NOT evaluate a
student, fetch sources live or mark the catalog-wide policy as released.
"""
from __future__ import annotations

import json
from backend.app.oxford_bounded_initial_release import released_oxford_initial_policy_info
from backend.app import verified_catalog

EXPECTED = {
    'RD_CN1': ('phd','2026-12-02','12:00','https://www.ox.ac.uk/admissions/graduate/courses/dphil-computer-science'),
    'TM_MF1': ('master_coursework','2027-01-06','12:00','https://www.ox.ac.uk/admissions/graduate/courses/msc-advanced-computer-science'),
    'TM_FB1': ('master_coursework','2027-01-07','12:00','https://www.ox.ac.uk/admissions/graduate/courses/msc-social-data-science'),
    'RD_SJ1': ('phd','2027-01-07','12:00','https://www.ox.ac.uk/admissions/graduate/courses/dphil-information-communication-social-sciences'),
}


def audit() -> dict:
    info = released_oxford_initial_policy_info()
    reviews = json.loads((verified_catalog.DATA_DIR.parents[1] / 'reports/requirement_reviews.json').read_text(encoding='utf-8'))
    review = reviews['oxford_clarendon_scholarship']
    routes = review['policy_family_reviews']['oxford_clarendon_course_routes_1c4d188']['routes']
    src = {s['id']:s for s in verified_catalog.get_verified_sources()}
    errors = []
    if set(info['approved_course_codes']) != set(EXPECTED):
        errors.append('approved_routes_mismatch')
    for route in routes:
        code=route['course_code']
        actual=(route['degree_level'],route['funding_deadline_local_date'],
                route['funding_deadline_local_time'],route['official_url'])
        if EXPECTED.get(code)!=actual:
            errors.append(f'{code}:route_evidence_mismatch')
        if (route.get('entry_cycle')!='2027/28' or route.get('time_zone')!='Europe/London'
                or src.get(route.get('source_id'),{}).get('url')!=route['official_url']):
            errors.append(f'{code}:official_source_metadata_mismatch')
    if info['catalog_wide_release'] is not False:
        errors.append('catalog_wide_release_forbidden')
    return {
        'valid':not errors,
        'errors':errors,
        'rechecked_live_in_this_run':False,
        'source_metadata_pinned_against_manual_official_review':True,
        'bounded_initial_policy_released':True,
        'verified_route_count':len(routes),
        'catalog_wide_policy_released':False,
        'admission_or_award_selection_evaluated':False,
    }

if __name__=='__main__':
    result=audit()
    print(json.dumps(result,indent=2))
    if not result['valid']:
        raise SystemExit(1)
