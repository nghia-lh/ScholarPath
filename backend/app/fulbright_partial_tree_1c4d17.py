"""Cycle-scoped Fulbright 2027-28 partial Prolog preview; NEVER whole-award eligibility.

Source is corrected v2 review stored by 1C.4d.16 in reports/requirement_reviews.json.
All comparisons and Boolean operators are evaluated ONLY in SWI-Prolog.
Applicant profile values are assertions, not independently authenticated evidence.
"""
from __future__ import annotations

from typing import Any
from .verified_tree_bridge import evaluate_verified_tree
from .profile_evaluator import get_actual_value

SID = 'fulbright_vietnamese_student_program'
KEY = 'verified_cycle_detail_1c4d16_corrected'
CYCLE = '2027-2028'
CORE = {'citizenship_residence', 'bachelor_completed', 'experience_after_degree',
        'language_any_of', 'excluded_fields'}
EXCLUSIONS = {'prior_fulbright_award', 'living_or_studying_abroad',
              'recent_us_bachelor_or_master', 'mission_staff_and_family',
              'recent_full_postgraduate_award'}
SOURCES = {'mission_announcement_checklist_2027', 'moj_notice_265_2026'}

class FulbrightPreviewError(ValueError):
    pass


def build_tree(detail: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Match exact known source claims; fail closed on missing/conflicting provenance."""
    if (not isinstance(detail, dict) or detail.get('scholarship_id') != SID
            or detail.get('application_cycle') != CYCLE
            or detail.get('review_version') != '1c4d16_corrected_v2'
            or detail.get('mandatory_requirements_exhaustive') is not False
            or detail.get('eligibility_automation_allowed') is not False):
        raise FulbrightPreviewError('Wrong cycle, version, or unsafe release flags')
    docs = detail.get('source_documents')
    if (not isinstance(docs, list) or {x.get('id') for x in docs if isinstance(x, dict)} != SOURCES
            or len(docs) != 2 or any(not str(x.get('url','')).startswith('https://moj.gov.vn/') for x in docs)):
        raise FulbrightPreviewError('Missing or incompatible source documents')
    scopes = detail.get('rule_scopes') or {}
    core = scopes.get('core_eligibility') or []
    excluded = scopes.get('explicit_ineligibility') or []
    if ({x.get('id') for x in core if isinstance(x, dict)} != CORE
            or {x.get('id') for x in excluded if isinstance(x, dict)} != EXCLUSIONS
            or len(core) != len(CORE) or len(excluded) != len(EXCLUSIONS)):
        raise FulbrightPreviewError('Missing/extra mandatory or exclusion claims')
    trace = []
    for item in core + excluded:
        ids = item.get('source_ids')
        if (not item.get('locator') or not item.get('statement') or not isinstance(ids, list)
                or not ids or set(ids) - SOURCES or len(ids) != len(set(ids))):
            raise FulbrightPreviewError('Broken source trace for ' + str(item.get('id')))
        if item.get('kind') not in ('mandatory','mandatory_any_of','mandatory_exception','exclusion'):
            raise FulbrightPreviewError('Unsafe criterion kind')
        trace.append({'claim_id': item['id'], 'locator': item['locator'], 'source_ids': ids})
    lookup = {x['id']: x for x in core + excluded}
    def leaf(claim: str, field: str, operator: str, expected: Any, certificate: str | None = None):
        r = {'field': field, 'operator': operator, 'expected': expected,
             'verified': True, 'source_ids': lookup[claim]['source_ids']}
        if certificate is not None:
            r['certificate'] = certificate
        return r
    def neg(claim: str, field: str):
        return {'operator': 'not', 'rule': leaf(claim, field, 'equals', True)}
    language = {'operator':'any','rules':[
        leaf('language_any_of','language_certificates','minimum',6.5,'IELTS'),
        leaf('language_any_of','language_certificates','minimum',80,'TOEFL iBT'),
        leaf('language_any_of','language_certificates','minimum',8.5,'TOEFL Essentials'),
        leaf('language_any_of','language_certificates','minimum',110,'Duolingo'),
    ]}
    tree = {'operator': 'all', 'rules': [
        leaf('citizenship_residence','nationality','equals','Vietnam'),
        leaf('citizenship_residence','fb_resides_in_vietnam','equals',True),
        neg('citizenship_residence','fb_dual_citizenship'),
        leaf('bachelor_completed','fb_bachelor_completed','equals',True),
        leaf('experience_after_degree','fb_post_bachelor_work_years','minimum',2),
        language,
        {'operator':'not','rule':leaf('excluded_fields','field','one_of',
             ['medicine','dentistry','nursing'])},
        *[neg(c, 'fb_'+c) for c in sorted(EXCLUSIONS)]
    ]}
    return tree, trace


def preview_fulbright(catalog: list[dict[str,Any]], reviews: dict[str,Any],
                      profile: dict[str,Any], cycle: str = CYCLE) -> dict[str,Any]:
    if not isinstance(profile,dict) or not isinstance(reviews,dict) or not isinstance(catalog,list):
        raise FulbrightPreviewError('Invalid inputs')
    if cycle != CYCLE:
        raise FulbrightPreviewError('This preview supports historical cycle 2027-2028 only')
    matches = [x for x in catalog if isinstance(x,dict) and x.get('id') == SID]
    if len(matches) != 1 or len({x.get('id') for x in catalog if isinstance(x,dict)}) != len(catalog):
        raise FulbrightPreviewError('Catalog missing Fulbright or contains duplicate IDs')
    record = matches[0]
    review = reviews.get(SID)
    if (not isinstance(review,dict) or review.get('automated_eligibility_allowed') is True
            or review.get('mandatory_requirements_exhaustive') is True):
        raise FulbrightPreviewError('Incomplete review expected; cannot preview release-ready content')
    detail = review.get(KEY)
    tree, trace = build_tree(detail)
    allowed = set(record.get('source_ids') or [])
    # The two cycle-specific document IDs are not registered as catalog source IDs.
    # We require the signed-off corrected review and its explicit documents instead.
    if not allowed:
        raise FulbrightPreviewError('Scholarship has no catalog sources')

    asserted = profile.get('fulbright_2027_2028_facts', {})
    if not isinstance(asserted,dict):
        raise FulbrightPreviewError('Fulbright profile facts must be an object')
    bool_fields = {'fb_resides_in_vietnam','fb_dual_citizenship','fb_bachelor_completed',
                   *('fb_'+x for x in EXCLUSIONS)}
    years_field = 'fb_post_bachelor_work_years'

    def resolver(p: dict[str,Any], rule: dict[str,Any]):
        f = rule['field']
        if f in bool_fields:
            v = asserted.get(f)
            return v if type(v) is bool else None
        if f == years_field:
            v = asserted.get(f)
            return v if type(v) in (int,float) and 0 <= v <= 90 else None
        if f == 'language_certificates':
            # A raw score alone is insufficient evidence that the test was valid
            # by the historical cycle deadline. Require an explicit validity assertion.
            name = rule['certificate']
            valid = asserted.get('valid_test_'+name)
            if valid is not True:
                return None
        return get_actual_value(p,rule)

    result = evaluate_verified_tree([tree], profile, resolver, SOURCES)
    if result.get('reasoning_engine') != 'swi_prolog':
        raise FulbrightPreviewError('SWI-Prolog is required')
    return {
        'scholarship_id':SID, 'application_cycle':CYCLE,
        'scope':'verified_partial_tree_NOT_whole_scholarship_eligibility',
        'partial_tree_result':result,
        'source_trace':trace,
        'unresolved_mandatory_requirements': detail.get('unresolved', []),
        'profile_facts_are_self_asserted':True,
        'overall_scholarship_eligibility':'unknown',
        'eligibility_automation_activated':False,
        'catalog_mutated':False,
        'note':'This is a historical-cycle partial preview. No whole-scholarship pass/fail verdict is issued.'
    }
