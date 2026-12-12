"""Stage one genuinely sourced DAAD EPOS criterion and preview it with SWI-Prolog.

This is an ATOMIC REQUIREMENT preview, never an overall scholarship decision.
The full eligibility Evidence Gate remains CLOSED; verified catalog is untouched.

From project root:
 python3 scripts/stage_daad_epos_prolog_1c4d11.py --dry-run
 python3 scripts/stage_daad_epos_prolog_1c4d11.py --apply
 python3 scripts/stage_daad_epos_prolog_1c4d11.py --profile path/to/profile.json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree

CATALOG = ROOT / 'data/verified/scholarships.json'
SOURCES = ROOT / 'data/verified/sources.json'
REVIEWS = ROOT / 'reports/requirement_reviews.json'
BACKUP = ROOT / 'reports/requirement_reviews.json.pre_1c4d11.bak'
TARGET = 'daad_epos'
CLAIM_ID = 'daad_epos_post_bachelor_relevant_work_2y'

# Source: DAAD's official scholarship database, EPOS > Application requirements,
# professional experience. This criterion is programme-wide; programme-specific
# exceptions and all OTHER mandatory requirements still need human review.
CLAIM = {
    'id': CLAIM_ID,
    'family': 'experience',
    'kind': 'mandatory',
    'field': 'professional_experience_years',
    'operator': 'minimum',
    'expected': 2,
    'source_ids': ['src_daad_epos'],
    'evidence_locator': (
        'DAAD EPOS official scholarship database > Application requirements: '
        'at least two years of related professional experience after first degree '
        '(Bachelor) at the time of application'
    ),
    'evidence_reviewed': True,
    'evidence_excerpt': 'at least two years of related professional experience after the first degree (bachelor) at the time of application.',
}


def load_data() -> tuple[list, list, dict]:
    return tuple(json.loads(p.read_text(encoding='utf-8')) for p in (CATALOG, SOURCES, REVIEWS))


def stage(catalog: list, sources: list, reviews: dict) -> tuple[dict, bool]:
    by_id = {item['id']: item for item in catalog}
    if len(by_id) != len(catalog) or TARGET not in by_id:
        raise ValueError('Catalog must contain unique scholarship IDs including daad_epos')
    if set(reviews) != set(by_id):
        raise ValueError('Expected full 54-scholarship review mapping; apply 1C.4d.9 first')
    if 'src_daad_epos' not in by_id[TARGET].get('source_ids', []):
        raise ValueError('DAAD EPOS scholarship does not reference the official source')
    source = next((s for s in sources if s.get('id') == 'src_daad_epos'), None)
    if not isinstance(source, dict) or source.get('source_type') != 'official_scholarship_provider' or not source.get('url', '').startswith('https://'):
        raise ValueError('Missing official DAAD source registry entry')
    out = copy.deepcopy(reviews)
    r = out[TARGET]
    if r.get('automated_eligibility_allowed') is True or r.get('mandatory_requirements_exhaustive') is True:
        raise ValueError('Cannot modify activated/signed-off reviews')
    claims = r.get('requirements')
    if not isinstance(claims, list):
        raise ValueError('Malformed requirements list')
    same_id = [x for x in claims if x.get('id') == CLAIM_ID]
    if same_id and same_id != [CLAIM]:
        raise ValueError('Existing claim with same ID differs; manual reconciliation required')
    changed = not same_id
    if changed:
        claims.append(copy.deepcopy(CLAIM))
    # Do not reset any existing source findings or outstanding requirements.
    # Preserve flags false and make completion impossible from this operation.
    for key in ('mandatory_requirements_exhaustive', 'exceptions_reviewed',
                'programme_routes_reviewed', 'cycle_evidence_reviewed',
                'automated_eligibility_allowed'):
        if r.get(key) is True:
            raise ValueError(f'Review field {key} unexpectedly signed off')
    if not r.get('unresolved_mandatory_requirements'):
        raise ValueError('Missing unresolved requirements; this is NOT a complete review')
    normalized = normalize_review(by_id[TARGET], r, sources)
    if normalized['status'] != 'incomplete_review' or normalized['eligibility_automation_activated']:
        raise ValueError('Unsafe state: review would bypass evidence gate')
    if len(normalized['proposed_eligibility_rules']) != 1:
        # Do not accidentally conflate this preview with other atomic claims.
        raise ValueError('Expected exactly one staged atomic criterion for this preview')
    return out, changed


def preview(catalog: list, sources: list, reviews: dict, profile: dict) -> dict:
    if not isinstance(profile, dict):
        raise ValueError('Profile must be a JSON object')
    by_id = {item['id']: item for item in catalog}
    normalized = normalize_review(by_id[TARGET], reviews[TARGET], sources)
    if normalized['status'] != 'incomplete_review':
        raise ValueError('Only incomplete previews are supported; do not bypass the gate')
    rules = normalized['proposed_eligibility_rules']
    if len(rules) != 1:
        raise ValueError('Unexpected number of staged rules')
    # The actual comparison is ONLY in SWI-Prolog.
    evaluation = evaluate_verified_tree(rules, profile, get_actual_value, set(by_id[TARGET]['source_ids']))
    return {
        'scholarship_id': TARGET,
        'scope': 'one_verified_atomic_criterion_only',
        'atomic_rule': CLAIM_ID,
        'atomic_result': evaluation,
        'overall_scholarship_eligibility': 'unknown',
        'reasons_overall_unknown': normalized['unresolved_mandatory_requirements'],
        'eligibility_automation_activated': False,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--profile', type=Path, help='Evaluate ONLY this atomic rule using SWI-Prolog')
    args = ap.parse_args()
    catalog, sources, reviews = load_data()
    merged, changed = stage(catalog, sources, reviews)
    if args.profile:
        p = args.profile if args.profile.is_absolute() else ROOT / args.profile
        profile = json.loads(p.read_text(encoding='utf-8'))
        print(json.dumps(preview(catalog, sources, merged, profile), ensure_ascii=False, indent=2))
        return
    print(f'Catalog preserved: {len(catalog)}; DAAD EPOS atomic criterion: {CLAIM_ID}')
    print(f'New atomic criterion staged: {int(changed)}')
    print('Incomplete review; whole scholarship eligibility remains UNKNOWN; zero activations')
    if args.dry_run:
        print('Dry run: no writes')
        return
    if not changed:
        print('Already staged; no changes')
        return
    if BACKUP.exists():
        raise FileExistsError(f'Backup already exists: {BACKUP}; do not overwrite')
    shutil.copy2(REVIEWS, BACKUP)
    tmp = REVIEWS.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, REVIEWS)
    print('Backup:', BACKUP)
    print('Saved:', REVIEWS)


if __name__ == '__main__':
    main()
