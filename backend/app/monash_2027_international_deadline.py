"""Official Monash international rounds (2027 application what-if) date-only screen.

An application-round window check, not a complete eligibility
or award verdict. SWI-Prolog alone compares the user's historical submission
date with the verified official opening and closing dates. Never use today's date or assume that an
expired application cycle makes the applicant academically ineligible.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from . import verified_catalog
from .verified_tree_bridge import evaluate_verified_tree

SCHOLARSHIP_ID = 'monash_graduate_scholarship'
SOURCE_ID = 'src_monash_graduate_scholarship'
SOURCE_URL = ('https://www.monash.edu/study/fees-scholarships/scholarships/'
              'find-a-scholarship/monash-graduate-scholarship-mgs')
WINDOW_SOURCE_ID = 'src_monash_research_application_rounds_20261212'
WINDOW_SOURCE_URL = 'https://www.monash.edu/graduate-research/study/apply'
OPENING = date(2026, 9, 1)
DEADLINE = date(2027, 2, 28)  # Official explicit 2027 round-1 change.
# Monash lists Round 3 as 31 August, without an explicit year attached.
# A 2027 what-if must NOT use the undated Round 3 notice as a
# verified 2027 closing date or claim a positive/negative date outcome.
PUBLISHED_ROUND_3_DEADLINE = date(2027, 8, 31)
ROUNDS = {
    'international_round_1': {
        'date': DEADLINE, 'locator': 'INTERNATIONAL (Round 1)',
        'excerpt': 'INTERNATIONAL (Round 1) closes 28 February (Note: R1 Closing date for 2027 has been brought forward).',
        'year_specific': True,
    },
    'international_round_3': {
        'date': PUBLISHED_ROUND_3_DEADLINE, 'locator': 'INTERNATIONAL (Round 3)',
        'excerpt': 'INTERNATIONAL (Round 3) closes 31 August',
        'year_specific': False,
    },
}



def evaluate_monash_2027_international_round_deadline(profile: dict[str, Any]) -> dict[str, Any]:
    """Return a source-scoped date criterion, never scholarship eligibility."""
    if not isinstance(profile, dict):
        raise ValueError('profile must be a dictionary')
    round_id = profile.get('monash_scholarship_round')
    round_info = ROUNDS.get(round_id) if isinstance(round_id, str) else None
    base = {
        'scholarship_id': SCHOLARSHIP_ID,
        'scope': ('2027_international_round1_application_date_only'
                  if round_id == 'international_round_1'
                  else '2027_published_international_round3_date_only'),
        'cycle': '2027', 'round': round_id,
        'official_opening_date': OPENING.isoformat() if round_id == 'international_round_1' else None,
        'published_enrolment_period': 'July–December 2027' if round_id == 'international_round_1' else None,
        'official_deadline_date': (round_info['date'].isoformat()
                                   if round_info and round_info['year_specific'] else None),
        'published_deadline_day_month': ('08-31' if round_id == 'international_round_3' else None),
        'published_round_is_explicitly_2027_specific': (round_info['year_specific'] if round_info else None),
        'official_source_id': SOURCE_ID,
        'official_source_url': SOURCE_URL,
        'status': 'unknown', 'reasoning_engine': 'not_evaluated',
        'conditions': [], 'scholarship_eligibility': 'unknown',
        'deadline_is_not_academic_eligibility': True,
        'award_selection': 'not_evaluated',
    }
    # Evidence-scope gates are deliberately separate from Prolog inference.
    if (profile.get('research_entry_cycle') != '2027' or round_info is None):
        return {**base, 'reason': 'unselected_or_unverified_2027_round'}
    sources = [s for s in verified_catalog.get_verified_sources()
               if s.get('id') == SOURCE_ID]
    scholarships = [s for s in verified_catalog.get_verified_scholarships()
                    if s.get('id') == SCHOLARSHIP_ID]
    if (len(sources) != 1 or sources[0].get('url') != SOURCE_URL
            or len(scholarships) != 1
            or SOURCE_ID not in scholarships[0].get('source_ids', [])):
        raise RuntimeError('Monash official application-round source mismatch')
    # The official page posts Round 3 as '31 August' WITHOUT a cycle year.
    # A projected 2027 date is not a verified 2027 deadline. Do not pass
    # that projection into SWI-Prolog as a mandatory application-date rule.
    # This is an evidence-scope refusal, not a Python eligibility judgement.
    if not round_info['year_specific']:
        return {**base,
                'reason': 'published_round3_year_not_verified',
                'note': ('Monash publishes 31 August for international Round 3, '
                         'but the verified source does not identify that date '
                         'as a 2027-specific closing deadline. No 2027 date '
                         'comparison or scholarship eligibility is claimed.')}
    windows = [s for s in verified_catalog.get_verified_sources() if s.get('id') == WINDOW_SOURCE_ID]
    if (len(windows) != 1 or windows[0].get('url') != WINDOW_SOURCE_URL
            or windows[0].get('status') != 'official_source_reviewed'):
        raise RuntimeError('Monash official opening date source mismatch')
    raw_date = profile.get('monash_application_submitted_date')
    if raw_date is None or raw_date == '':
        submitted = None
    elif isinstance(raw_date, str):
        try:
            submitted = date.fromisoformat(raw_date)
            if submitted.isoformat() != raw_date:
                return {**base, 'reason': 'invalid_iso_application_date'}
        except ValueError:
            return {**base, 'reason': 'invalid_iso_application_date'}
    else:
        return {**base, 'reason': 'invalid_iso_application_date'}
    rule = {
        'id': f'monash_2027_{round_id}_published_application_deadline',
        'kind': 'mandatory', 'family': 'application_timing_separate_from_eligibility',
        'field': 'monash_application_submitted_date',
        'operator': 'maximum', 'expected': round_info['date'].toordinal(),
        'source_ids': [SOURCE_ID], 'verified': True,
        'evidence_locator': 'Monash Graduate Scholarship > How to apply > ' + round_info['locator'],
        'evidence_excerpt': round_info['excerpt'],
    }
    opening_rule = {**rule, 'id': 'monash_2027_international_round_1_opening',
                    'operator': 'minimum', 'expected': OPENING.toordinal(),
                    'source_ids': [WINDOW_SOURCE_ID],
                    'evidence_locator': 'Applying with us > 3. Key dates > International applicants > R1',
                    'evidence_excerpt': 'R1: 1 September – 28 February; July – December (current year).'}
    result = evaluate_verified_tree(
        [opening_rule, rule], {'monash_application_submitted_date': submitted.toordinal() if submitted else None},
        lambda facts, criterion: facts.get(criterion['field']), {SOURCE_ID, WINDOW_SOURCE_ID},
    )
    if result.get('reasoning_engine') != 'swi_prolog' or result.get('status') not in {
            'satisfied', 'violated', 'unknown'} or len(result.get('conditions', [])) != 2:
        raise RuntimeError('SWI-Prolog date inference and explanation required')
    return {**base, 'reason': 'official_application_date_compared_by_prolog',
            'status': result['status'], 'reasoning_engine': 'swi_prolog',
            'conditions': result['conditions'], 'source_ids': [SOURCE_ID, WINDOW_SOURCE_ID],
            'official_window_source_url': WINDOW_SOURCE_URL,
            'note': ('Only the published international application window (opening and closing); '
                     'Round 3 is a posted 31 August schedule, NOT explicitly confirmed '
                     'as a 2027-specific date. Neither deadline implies complete '
                     'scholarship ineligibility or award, and neither compares to today.')}


def evaluate_monash_2027_round1_deadline(profile: dict[str, Any]) -> dict[str, Any]:
    """Backward-compatible public entry point for round 1, fail closed on other rounds."""
    if not isinstance(profile, dict):
        raise ValueError('profile must be a dictionary')
    if profile.get('monash_scholarship_round') != 'international_round_1':
        return {
            'scholarship_id': SCHOLARSHIP_ID, 'scope': '2027_international_round1_application_date_only',
            'cycle': '2027', 'round': 'international_round_1',
            'status': 'unknown', 'reasoning_engine': 'not_evaluated',
            'scholarship_eligibility': 'unknown', 'conditions': [],
            'award_selection': 'not_evaluated', 'reason': 'unselected_or_unverified_2027_round',
        }
    return evaluate_monash_2027_international_round_deadline(profile)
