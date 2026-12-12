"""Fulbright 2027-28: dated work history + document readiness preview.

This is NOT a scholarship eligibility decision. All Boolean/numeric comparison
is delegated to SWI-Prolog. No knowledge-base or release flags are edited.
"""
from __future__ import annotations

import copy
import math
from datetime import date, timedelta
from typing import Any

from .fulbright_partial_tree_1c4d17 import (
    CYCLE, KEY, SID, SOURCES, FulbrightPreviewError, preview_fulbright,
)
from .verified_tree_bridge import evaluate_verified_tree

DEADLINE = date(2026, 4, 15)
DAYS_PER_YEAR = 365.2425
DOCUMENT_IDS = {
    'application', 'essays', 'recommendations', 'degree_transcripts',
    'language_score_report', 'curriculum_vitae', 'cv_length',
    'translated_academic_records', 'prior_j_visa_ds2019',
    'recommendation_sources',
}


def _date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def derive_fulbright_post_bachelor_years(profile: dict[str, Any]) -> float | None:
    """Resolve applicant-declared work periods as of 2026-04-15.

    No requirement that the work is related to the target academic field.
    Missing history is unknown; a supplied empty list means zero years.
    No employment-document authenticity is asserted.
    """
    if not isinstance(profile, dict):
        return None
    graduation = _date(profile.get('bachelor_completion_date'))
    if graduation is None or graduation > DEADLINE:
        return None
    records = profile.get('professional_experiences')
    if not isinstance(records, list):
        return None
    periods = []
    for item in records:
        if not isinstance(item, dict) or item.get('employment_type') != 'professional':
            return None
        start = _date(item.get('start_date'))
        if start is None:
            return None
        if item.get('ongoing') is True and item.get('end_date') in (None, ''):
            end = DEADLINE
        else:
            end = _date(item.get('end_date'))
        if end is None or end < start:
            return None
        # A future end is allowed for historical simulations, but not counted.
        end = min(end, DEADLINE)
        start = max(start, graduation)
        if start <= end:
            periods.append((start, end))
    periods.sort()
    merged: list[tuple[date, date]] = []
    for start, end in periods:
        if merged and start <= merged[-1][1] + timedelta(days=1):
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    days = sum((end - start).days + 1 for start, end in merged)
    return days / DAYS_PER_YEAR


def _get_detail(catalog: list[dict], reviews: dict) -> dict:
    if len([x for x in catalog if isinstance(x,dict) and x.get('id') == SID]) != 1:
        raise FulbrightPreviewError('Expected exactly one Fulbright catalog record')
    record = reviews.get(SID)
    if not isinstance(record, dict) or record.get('mandatory_requirements_exhaustive') is True:
        raise FulbrightPreviewError('Missing or untrusted incomplete review')
    detail = record.get(KEY)
    if not isinstance(detail, dict) or detail.get('application_cycle') != CYCLE:
        raise FulbrightPreviewError('Missing cycle-matched source review')
    docs = detail.get('rule_scopes', {}).get('application_documents')
    if not isinstance(docs, list) or len(docs) != len(DOCUMENT_IDS):
        raise FulbrightPreviewError('Incomplete document claim set')
    if {x.get('id') for x in docs if isinstance(x,dict)} != DOCUMENT_IDS:
        raise FulbrightPreviewError('Wrong document claim set')
    for item in docs:
        source_ids = item.get('source_ids')
        if (not item.get('locator') or not item.get('statement')
                or not isinstance(source_ids,list) or not source_ids
                or any(x not in SOURCES for x in source_ids)):
            raise FulbrightPreviewError('Document claim missing source provenance')
    return detail


def _documents_tree(detail: dict) -> dict:
    claims = {item['id']: item for item in detail['rule_scopes']['application_documents']}
    def leaf(claim: str, field: str, op: str='equals', expected: Any=True):
        return {'field':field, 'operator':op, 'expected':expected,
                'verified':True, 'source_ids':claims[claim]['source_ids']}
    def either(first: dict, second: dict):
        return {'operator':'any','rules':[first,second]}
    def not_true(claim: str, field: str):
        return {'operator':'not','rule':leaf(claim,field)}
    return {'operator':'all','rules':[
        leaf('application','fb_online_application_submitted'),
        leaf('essays','fb_study_objectives_present'),
        leaf('essays','fb_personal_statement_present'),
        leaf('recommendations','fb_recommendation_count','minimum',3),
        leaf('recommendation_sources','fb_recommenders_acceptable'),
        leaf('degree_transcripts','fb_degree_and_transcripts_present'),
        leaf('language_score_report','fb_language_report_uploaded'),
        leaf('curriculum_vitae','fb_cv_uploaded'),
        leaf('cv_length','fb_cv_pages','maximum',4),
        either(not_true('translated_academic_records','fb_academic_records_in_vietnamese'),
               leaf('translated_academic_records','fb_notarized_translations_present')),
        either(not_true('prior_j_visa_ds2019','fb_prior_j_visa'),
               leaf('prior_j_visa_ds2019','fb_ds2019_uploaded')),
    ]}


def preview_fulbright_evidence(catalog: list[dict], reviews: dict,
                               profile: dict[str,Any], cycle: str=CYCLE) -> dict:
    """Preview verified criteria, derived work years, and application documents.

    Work is derived from dated history rather than taking the profile's claimed
    years. Document facts remain applicant assertions; unknowns are preserved.
    """
    if cycle != CYCLE:
        raise FulbrightPreviewError('Only historical 2027-2028 supported')
    if not isinstance(profile,dict):
        raise FulbrightPreviewError('Profile must be an object')
    detail = _get_detail(catalog,reviews)
    amended = copy.deepcopy(profile)
    facts = amended.get('fulbright_2027_2028_facts')
    if facts is None:
        facts = {}
    if not isinstance(facts,dict):
        raise FulbrightPreviewError('Cycle facts must be a dictionary')
    facts = dict(facts)
    years = derive_fulbright_post_bachelor_years(profile)
    # The user-provided summary is *always* discarded, even when history is missing.
    facts.pop('fb_post_bachelor_work_years', None)
    if years is not None:
        facts['fb_post_bachelor_work_years'] = years
    amended['fulbright_2027_2028_facts'] = facts
    core = preview_fulbright(catalog,reviews,amended,cycle=cycle)
    documentary = profile.get('fulbright_document_facts',{})
    if not isinstance(documentary,dict):
        raise FulbrightPreviewError('Document facts must be a dictionary')
    tree = _documents_tree(detail)
    def resolver(_profile: dict, rule: dict):
        value = documentary.get(rule['field'])
        if rule['field'] in {'fb_cv_pages','fb_recommendation_count'}:
            if type(value) is int and 0 <= value <= 100:
                return value
            return None
        return value if type(value) is bool else None
    doc_result = evaluate_verified_tree([tree],profile,resolver,SOURCES)
    if doc_result.get('reasoning_engine') != 'swi_prolog':
        raise FulbrightPreviewError('SWI-Prolog required for document checks')
    return {
        'scholarship_id':SID,
        'application_cycle':CYCLE,
        'work_history_derived_years':years,
        'work_history_as_of':DEADLINE.isoformat(),
        'work_history_is_self_reported':True,
        'core_partial_tree':core['partial_tree_result'],
        'document_readiness_tree':doc_result,
        'overall_scholarship_eligibility':'unknown',
        'eligibility_automation_activated':False,
        'unresolved_mandatory_requirements':core['unresolved_mandatory_requirements'],
        'note':'Historical 2027-2028 preview only; submitted facts are not independently authenticated.'
    }
