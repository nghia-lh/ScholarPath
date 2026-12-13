"""Source-gated application calendar, NEVER a scholarship eligibility decision.

The catalog's historical eligibility simulations are independent of availability.
A closing date alone can establish CLOSED after expiry, but cannot establish
OPEN or UPCOMING without a verified opening date. Calendar-day status is
not a live portal check or a time-of-day guarantee. Only independently identified
cycle-specific deadlines are eligible for a calendar conclusion.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any

from .monash_2027_international_deadline import (
    DEADLINE as MONASH_2027_R1_CLOSE,
    SCHOLARSHIP_ID as MONASH_ID,
    SOURCE_ID as MONASH_SOURCE,
    SOURCE_URL as MONASH_URL,
)

STATUSES = frozenset({'open', 'closed', 'upcoming', 'unknown'})

# Cycle-specific calendar facts, independently reviewed on 2026-12-14.
# These are NOT applicant facts or eligibility predicates. No future cycles
# are extrapolated. Date-only boundary days with partial-day hours are unknown.
WINDOWS = {
    'unsw_international_scientia_coursework': {
        'cycle': 'UNSW PUCA1025, Term 1 2027, official PUCA1029 round (not other 2027 terms)',
        'source_id': 'src_unsw_international_scientia_coursework',
        'url': 'https://www.scholarships.unsw.edu.au/scholarships/id/1988',
        'opens': '2026-07-06', 'closes': '2026-10-30',
        'timezone': 'AEST (UTC+10)', 'deadline_time': '23:59 AEST (as published)',
        'opening_time': None, 'partial_boundary': (),
        'note': 'PUCA1029 Term 1 2027 only; other terms are not evaluated. The exact round page supplies the dates.',
    },
    'bristol_think_big_scholarship': {
        'cycle': '2027/28 — September 2027 entry (official Think Big terms)',
        'source_id': 'src_bristol_think_big_funding_2027',
        'url': 'https://www.bristol.ac.uk/international/fees-finance/scholarships/',
        'opens': '2026-10-27', 'closes': '2027-03-19',
        'timezone': 'Europe/London', 'deadline_time': '13:00 UK time',
        'opening_time': '10:00 UK time', 'partial_boundary': ('opens', 'closes'),
        'note': 'Date-only assessment cannot determine availability on the partial opening/closing days. A course application ID is required before applying.',
    },
    'maastricht_nl_high_potential_scholarship': {
        'cycle': '2027/2028', 'source_id': 'src_maastricht_nl_high_potential_scholarship',
        'url': 'https://www.maastrichtuniversity.nl/studeren/toelating-inschrijving/financing-your-studies/scholarships/maastricht-university-nl-high',
        'opens': '2026-10-01', 'closes': '2027-02-01',
        'timezone': 'Europe/Amsterdam', 'deadline_time': '23:59 CET',
        'opening_time': None, 'partial_boundary': (),
        'note': 'Scholarship window only. The earlier participating programme application deadline is 10 December 2026; an open scholarship window does not establish that a new programme application is possible.',
    },
}
GRIFFITH_STANDARD_CYCLE = "2027 Conditions of Award — published standard initial policy only"
GRIFFITH_IDS = {'griffith_guiprs', 'griffith_guprs'}
GRIFFITH_SOURCE = 'src_griffith_research_2027_key_dates'
GRIFFITH_URL = 'https://www.griffith.edu.au/apply/research-study'

# Published application process only; no programme-specific deadline inferred.
PROCESSES = {
    'monash_international_merit_undergraduate': ('src_monash_international_merit_undergraduate', 'https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/international-merit-5770?international=true', 'Australia/Melbourne', 'automatic_consideration', 'No separate scholarship application; undergraduate offer holders are considered automatically. No award or admission decision is inferred.'),
    'griffith_international_academic_merit': ('src_griffith_international_academic_merit', 'https://www.griffith.edu.au/international/scholarships-finance/scholarships/international-academic-merit-scholarship', 'Australia/Brisbane', 'automatic_consideration', 'Consideration occurs through the programme application; no separate scholarship form. Programme deadlines are not evaluated.'),
    'deakin_international_excellence': ('src_deakin_international_excellence', 'https://www.deakin.edu.au/study/fees-and-scholarships/scholarships/find-a-scholarship/deakin-international-scholarship-for-excellence', 'Australia/Melbourne', 'automatic_consideration', 'Applicants are automatically considered when applying for a Deakin degree, subject to the published requirements.'),
    'unsw_international_student_award': ('src_unsw_international_student_award', 'https://www.scholarships.unsw.edu.au/international-student-award', 'Australia/Sydney', 'admission_linked_statement', 'Consideration is linked to admission and requires a personal statement of at most 500 words. No separate general window has been established.'),
    'griffith_vice_chancellor_international': ('src_griffith_vice_chancellor_international', 'https://www.griffith.edu.au/international/scholarships-finance/scholarships/vice-chancellors-international-scholarship', 'Australia/Brisbane', 'separate_application', 'Apply after receiving a course offer. Deadlines depend on the commencing trimester; places are limited. No opening date or applicant-specific intake is assumed.'),
}


def _owned_source(sources, source_id, url):
    row = sources.get(source_id)
    return (isinstance(row, dict) and row.get('id') == source_id
            and row.get('url') == url
            and row.get('status') in ('official_source_reviewed', 'official_source_reviewed_partial')
            and row.get('source_type') in ('official_provider_or_government_listing', 'official_university_website'))


def _calendar_day_status(when, opens, closes, partial_boundary=()):
    if when < opens:
        return 'upcoming'
    if when > closes:
        return 'closed'
    if (when == opens and 'opens' in partial_boundary) or (when == closes and 'closes' in partial_boundary):
        return 'unknown'
    return 'open'



def _parse_day(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        result = date.fromisoformat(value)
    except ValueError:
        return None
    return result if result.isoformat() == value else None


def application_calendar_status(
    scholarship: dict[str, Any], sources: dict[str, dict[str, Any]], *,
    as_of: date | None = None,
) -> dict[str, Any]:
    """Produce a display-only status with exact cycle and evidence provenance.

    No user submitted date and no academic profile is involved. Missing or
    ambiguous cycles remain UNKNOWN, never silently interpreted as CLOSED.
    """
    sid = scholarship.get('id')
    if not isinstance(sid, str):
        sid = None
    # Monash publishes its calendar in Australia. Use the institutional
    # calendar date, not UTC (which may still be yesterday in Melbourne).
    # This affects DISPLAY-ONLY application timing, never Prolog eligibility.
    window = WINDOWS.get(sid) if isinstance(sid, str) else None
    process = PROCESSES.get(sid)
    label = (window['timezone'] if window else process[2] if process else 'Australia/Melbourne' if sid == MONASH_ID
             else 'Australia/Brisbane' if sid in GRIFFITH_IDS else 'UTC')
    reference_timezone = (timezone(timedelta(hours=10)) if label == 'AEST (UTC+10)'
                          else ZoneInfo(label))
    when = as_of if as_of is not None else datetime.now(reference_timezone).date()
    if not isinstance(when, date) or isinstance(when, datetime):
        raise ValueError('as_of must be a date')
    base = {
        'status': 'unknown', 'as_of_date': when.isoformat(),
        'calendar_timezone': label,
        'precision': 'calendar_date_only',
        'cycle': None, 'opens_on': None, 'closes_on': None,
        'source_id': None, 'source_url': None,
        'reason': 'no_verified_cycle_specific_application_window',
        'separate_from_eligibility': True,
        'verified_round': None, 'verified_round_status': None,
        'published_other_round': None,
    }
    if window:
        source_id, url = window['source_id'], window['url']
        if (scholarship.get('application_cycle') != window['cycle']
                or source_id not in scholarship.get('source_ids', [])
                or not _owned_source(sources, source_id, url)):
            return {**base, 'reason': 'official_calendar_evidence_mismatch'}
        opens, closes = date.fromisoformat(window['opens']), date.fromisoformat(window['closes'])
        status = _calendar_day_status(when, opens, closes, window['partial_boundary'])
        return {**base, 'status': status, 'cycle': window['cycle'],
                'opens_on': window['opens'], 'closes_on': window['closes'],
                'opening_time': window['opening_time'], 'deadline_time': window['deadline_time'],
                'source_id': source_id, 'source_url': url,
                'reason': 'partial_day_boundary' if status == 'unknown' else 'reviewed_cycle_calendar',
                'note': window['note'], 'source_reviewed_on': '2026-12-14'}
    if process:
        source_id, url, _, mode, note = process
        if (scholarship.get('official_scholarship_source_id') != source_id
                or scholarship.get('official_scholarship_url') != url
                or source_id not in scholarship.get('source_ids', [])
                or not _owned_source(sources, source_id, url)):
            return {**base, 'reason': 'official_calendar_evidence_mismatch'}
        result = {**base, 'source_id': source_id, 'source_url': url,
                  'application_mode': mode, 'reason': 'reviewed_application_process_no_general_window',
                  'note': note, 'source_reviewed_on': '2026-12-14'}
        if sid == 'griffith_vice_chancellor_international':
            result['cycle'] = 'Published 2026–2027 trimester deadlines'
            result['rounds'] = [
                {'id': ident, 'audience': audience, 'opens_on': None,
                 'closes_on': deadline, 'status': 'closed' if when > date.fromisoformat(deadline) else 'unknown'}
                for ident, audience, deadline in (
                    ('t3_2026', 'Trimester 3 2026', '2026-08-15'),
                    ('t1_2027', 'Trimester 1 2027 (standard)', '2026-11-28'),
                    ('t1_2027_au_year12', 'Trimester 1 2027 (Australian Year 12 only)', '2027-01-02'),
                    ('t2_2027', 'Trimester 2 2027', '2027-04-10'))]
        return result
    if sid in GRIFFITH_IDS:
        guidance = scholarship.get('application_round_guidance') or {}
        if (scholarship.get('application_cycle') != GRIFFITH_STANDARD_CYCLE
                or guidance.get('cycle') != '2027' or guidance.get('source_url') != GRIFFITH_URL
                or GRIFFITH_SOURCE not in guidance.get('source_ids', [])
                or not _owned_source(sources, GRIFFITH_SOURCE, GRIFFITH_URL)):
            return {**base, 'reason': 'official_calendar_evidence_mismatch'}
        opens, closes = date(2026, 11, 2), date(2027, 2, 5)
        # Round 1 was explicitly reported closed, not a known closing date.
        # Do not project that observation backwards to earlier dates.
        rounds = [{'id': '2027_international_round_1', 'audience': 'International open merit',
                   'status': 'closed' if when >= date(2026, 12, 10) else 'unknown',
                   'opens_on': None, 'closes_on': None},
                  {'id': '2027_international_griffith_pathway_round_2',
                   'audience': 'International Griffith Pathway applicants only',
                   'status': _calendar_day_status(when, opens, closes),
                   'opens_on': opens.isoformat(), 'closes_on': closes.isoformat()}]
        return {**base, 'cycle': '2027', 'source_id': GRIFFITH_SOURCE, 'source_url': GRIFFITH_URL,
                'reason': 'applicant_specific_round_scope', 'rounds': rounds,
                'source_reviewed_on': '2026-12-14',
                'note': 'Round 2 is restricted to qualifying Griffith Pathway applicants; calendar status does not determine pathway eligibility. Other routes are not evaluated.'}
    # Existing verified evidence: Monash expressly moved INTERNATIONAL Round 1
    # closing date for 2027 to February 28. Round 3 is NOT 2027-specific.
    if sid == MONASH_ID:
        if (scholarship.get('official_scholarship_source_id') != MONASH_SOURCE
                or scholarship.get('official_scholarship_url') != MONASH_URL
                or not _owned_source(sources, MONASH_SOURCE, MONASH_URL)
                or MONASH_SOURCE not in scholarship.get('source_ids', [])):
            return {**base, 'reason': 'official_calendar_evidence_mismatch'}
        close_date = MONASH_2027_R1_CLOSE
        # A known closing date proves CLOSED afterwards, but not whether
        # applications were already open beforehand. No fabricated start date.
        # R1 closure does not imply that the whole MGS scholarship is closed:
        # Monash also publishes an international Round 3.
        return {
            **base, 'status': 'unknown',
            'verified_round': 'international_round_1',
            'verified_round_status': 'closed' if when > close_date else 'unknown',
            'cycle': '2027', 'closes_on': close_date.isoformat(),
            'source_id': MONASH_SOURCE, 'source_url': MONASH_URL,
            'reason': ('round1_closed_other_rounds_not_verified'
                       if when > close_date else 'opening_date_not_verified'),
            'round': 'international_round_1',
            'published_other_round': {
                'round': 'international_round_3',
                'published_deadline_day_month': '08-31',
                'cycle_year_verified': False, 'status': 'unknown',
                'source_id': MONASH_SOURCE, 'source_url': MONASH_URL,
            },
            'note': ('Round 1 closed' if when > close_date else 'Round 1 opening unverified')
                    + '; other international rounds are not cycle-verified.',
        }
    # An unreviewed deadline field or a caller-controlled verification flag
    # cannot authorize an availability claim. Add further scholarship cycles
    # only after verifying their dates against an owned official source.
    return base
