"""Fail-closed source review for three Research MVP awards.

Reports blockers ONLY. Does not edit eligibility_rules, release flags or
Prolog KB; a staged subset can never become an overall eligibility verdict.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ('griffith_guiprs', 'griffith_guprs', 'oxford_clarendon_scholarship')
GATES = ('mandatory_requirements_exhaustive', 'exceptions_reviewed',
         'programme_routes_reviewed', 'cycle_evidence_reviewed',
         'automated_eligibility_allowed')

# Official first-party web sources inspected on 2026-12-10. These are
# audit pointers, not a claim that the policy review is exhaustive.
OFFICIAL_URLS = {
    'griffith_guiprs': 'https://www.griffith.edu.au/research-study/scholarships/guiprs',
    'griffith_guprs': 'https://www.griffith.edu.au/research-study/scholarships/guprs',
    'oxford_clarendon_scholarship': 'https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants',
}


def _leaves(rules):
    if isinstance(rules, list):
        for rule in rules:
            yield from _leaves(rule)
    elif isinstance(rules, dict):
        if 'rules' in rules:
            yield from _leaves(rules['rules'])
        elif 'rule' in rules:
            yield from _leaves(rules['rule'])
        else:
            yield rules



# Coverage map mirrors the *public initial-applicant* clauses of the official
# GUPRS 2027 Conditions of Award and its scholarship application limit.
# It deliberately excludes selection/award discretion, post-award obligations,
# and program-specific admission determinations. Checking mapped source facts
# is NOT a decision about applicant eligibility or permission to release.
GUPRS_2027_POLICY_SECTIONS = (
    ('hdr_degree_route', ('degree_level',), '1(1): eligible HDR degree route'),
    ('hdr_entry', ('has_guprs_2027_eligible_hdr_entry_or_enrolment',), '1(1)(1): HDR entry or enrolment'),
    ('qualifying_research_degree', (
        'has_guprs_2027_first_class_honours',
        'has_guprs_2027_significant_research_masters',
        'has_guprs_2027_dean_approved_equivalent_research',
    ), '1(1)(2)-(3): qualifying research background (OR)'),
    ('doctoral_degree_exclusion', (
        'degree_level', 'has_guprs_2027_no_same_or_higher_degree_conflict',
    ), '1(2)(1): doctoral-specific degree exclusion (OR)'),
    ('prior_candidature_credit', (
        'has_guprs_2027_no_prior_candidature_credit_request',
        'has_guprs_2027_prior_candidature_within_limit',
    ), '1(2)(2): credit request and 12-month limit (OR)'),
    ('prior_equivalent_award', (
        'has_guprs_2027_no_previous_equivalent_award',
        'has_guprs_2027_prior_award_terminated_within_six_months',
        'has_guprs_2027_prior_award_for_lower_degree',
        'has_guprs_2027_prior_award_transfer_application',
    ), '1(2)(3): previous scholarship and three exceptions (OR)'),
    ('recent_australia_award', (
        'has_guprs_2027_no_recent_australia_award', 'has_guprs_2027_dfat_approval',
    ), '1(2)(4): Australia Award and DFAT approval (OR)'),
    ('application_frequency', (
        'has_guprs_2027_within_two_applications_five_years',
    ), 'How to apply: maximum two applications over five years'),
)


def _guprs_policy_coverage(review):
    """Provenance/mapping audit only; NEVER evaluate a candidate or release."""
    groups = review.get('requirements') or []
    rows = []
    for key, expected, section in GUPRS_2027_POLICY_SECTIONS:
        matches = []
        for group in groups:
            leaves = list(_leaves(group))
            fields = [item.get('field') for item in leaves]
            if len(fields) != len(expected) or set(fields) != set(expected):
                continue
            # OR in the published policy must remain OR in Prolog; an
            # accidental all/AND conversion must block policy sign-off.
            expected_operator = 'any' if len(expected) > 1 else None
            operator_ok = (group.get('operator') == expected_operator) if expected_operator else (group.get('operator') in {'equals', 'one_of'})
            evidence_ok = all(
                leaf.get('source_ids') == ['src_griffith_guprs']
                and leaf.get('evidence_reviewed') is True
                and bool(leaf.get('evidence_locator'))
                and bool(leaf.get('evidence_excerpt'))
                for leaf in leaves
            )
            matches.append(operator_ok and evidence_ok)
        rows.append({
            'key': key,
            'policy_section': section,
            'mapped_fields': list(expected),
            'mapping_verified': len(matches) == 1 and matches[0],
            'caveat': 'Mapping verified is NOT eligibility release or award selection',
        })
    return rows


def audit():
    catalog = {row['id']: row for row in json.loads(
        (ROOT / 'data/verified/scholarships.json').read_text(encoding='utf-8'))}
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text(encoding='utf-8'))
    result = []
    for sid in TARGETS:
        item, review = catalog[sid], reviews[sid]
        mapped = list(_leaves(review.get('requirements', [])))
        missing_evidence = [r.get('id', '<unnamed>') for r in mapped if not (
            r.get('source_ids') and r.get('evidence_locator') and r.get('evidence_excerpt')
            and r.get('evidence_reviewed') is True)]
        blockers = [gate for gate in GATES if review.get(gate) is not True]
        unresolved = review.get('unresolved_mandatory_requirements') or []
        policy_coverage = _guprs_policy_coverage(review) if sid == 'griffith_guprs' else []
        if policy_coverage and not all(row['mapping_verified'] for row in policy_coverage):
            blockers.append('guprs_2027_policy_section_mapping_incomplete')
        # 1C4d153: approved review gates apply ONLY to official, correctly
        # source-bound 2027 standard-policy sections. A source/operator change
        # must invalidate prior review sign-off without touching eligibility.
        if sid == 'griffith_guprs':
            exception_keys = {
                'doctoral_degree_exclusion', 'prior_candidature_credit',
                'prior_equivalent_award', 'recent_australia_award',
            }
            exception_rows = [row for row in policy_coverage
                              if row['key'] in exception_keys]
            if review.get('exceptions_reviewed') is True and not (
                len(exception_rows) == len(exception_keys)
                and all(row['mapping_verified'] for row in exception_rows)
            ):
                blockers.append('reviewed_exceptions_mapping_invalid')
            if review.get('cycle_evidence_reviewed') is True and not (
                '2027' in str(review.get('application_cycle', ''))
                and len(policy_coverage) == len(GUPRS_2027_POLICY_SECTIONS)
                and all(row['mapping_verified'] for row in policy_coverage)
                and item.get('official_scholarship_url') == OFFICIAL_URLS[sid]
            ):
                blockers.append('reviewed_2027_cycle_mapping_invalid')
        # The source-linked partial tree is NOT automatically complete.
        if unresolved and 'unresolved_mandatory_requirements' not in blockers:
            blockers.append('unresolved_mandatory_requirements')
        if missing_evidence:
            blockers.append('staged_requirements_missing_evidence')
        # Protect against a silent release even when a review is accidentally
        # marked complete without eligible catalog rules.
        if not item.get('eligibility_rules'):
            blockers.append('no_released_catalog_eligibility_rules')
        if item['official_scholarship_url'] != OFFICIAL_URLS[sid]:
            blockers.append('official_source_url_mismatch')
        result.append({
            'id': sid, 'official_url': OFFICIAL_URLS[sid],
            'cycle': review.get('application_cycle'),
            'source_reviewed_atoms': len(mapped),
            'unresolved_mandatory_count': len(unresolved),
            'unresolved_mandatory': unresolved,
            'unmapped_findings': review.get('research_findings', []),
            'staged_missing_evidence': missing_evidence,
            'official_policy_section_coverage': policy_coverage,
            'application_document_guidance_only': [f.get('statement') for f in review.get('research_findings', []) if f.get('key') == 'guprs_2027_english_evidence_at_application_1c4d151' and f.get('mapping_status') == 'official_application_guidance_not_eligibility_rule'],
            'official_policy_sections_mapped': sum(r['mapping_verified'] for r in policy_coverage),
            'official_policy_sections_total': len(policy_coverage),
            'release_blockers': blockers,
            'eligibility_release': bool(item.get('verification', {}).get('eligibility_automation_ready') is True and not blockers),
            'policy_scope': (item.get('verification', {}).get('policy_scope') or {}).get('id'),
            'overall_eligibility': 'unknown',
            'partial_prolog_preview_is_not_overall_eligibility': True,
        })
    return {'batch': '1C.4d.144', 'verified_on': '2026-12-10',
            'scope': 'RESEARCH_POLICY_REVIEW_WITH_SCOPED_STANDARD_RELEASES',
            'scholarships': result,
            'all_still_blocked': all(bool(r['release_blockers']) for r in result)}


def main():
    report = audit()
    for r in report['scholarships']:
        print(f"{r['id']}: {r['source_reviewed_atoms']} staged requirements, "
              f"{r['unresolved_mandatory_count']} unresolved, "
              f"{len(r['release_blockers'])} release blockers, "
              'overall eligibility UNKNOWN')
        if r['id'] == 'griffith_guprs':
            print(f"  GUPRS 2027 source-to-Prolog policy groups: "
                  f"{r['official_policy_sections_mapped']}/{r['official_policy_sections_total']} mapped; "
                  'standard 2027 policy only; not an award selection')
    if any(not r['release_blockers'] and not r['policy_scope'] for r in report['scholarships']):
        raise SystemExit('ERROR: research release without verified policy scope')
    print('Only verified standard-policy releases are reported; no applicant eligibility or award was inferred.')

if __name__ == '__main__':
    main()
