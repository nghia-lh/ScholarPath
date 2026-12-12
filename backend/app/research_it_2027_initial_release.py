"""Two *bounded* 2027 IT-PhD scholarship prerequisite screens (Batch 237).

This is NOT catalog-wide scholarship eligibility, verified admission, application
readiness, competitive selection or any award entitlement. Rules are existing,
source-reviewed atomic requirements, evaluated exclusively by SWI-Prolog.

Only a self-selected, independently source-identified IT PhD and its Australian
campus are in scope. No GPA-to-grade, IELTS-to-qualification or ranking decision
is made in Python. Faculty-specific restrictions narrow the published OR tree.
"""
from __future__ import annotations

import hashlib
from datetime import date
import json
from pathlib import Path
from typing import Any

from . import verified_catalog
from .research_official_funding_reference import (
    official_research_funding_reference, official_research_application_award_terms,
)
from .profile_evaluator import get_actual_value, numeric_score
from .requirement_normalizer import normalize_review
from .source_evidence import audit_target_evidence
from .verified_tree_bridge import evaluate_verified_tree

SIGNOFF = 'research_it_phd_2027_initial_scope_1c4d237'
MONASH = 'monash_graduate_scholarship'
MELBOURNE = 'melbourne_graduate_research_2026_review'
POLICIES = {
    MONASH: {
        'programme_id': 'monash_it_phd_0190_2027',
        'programme_source_id': 'src_monash_it_phd_0190_2027',
        'programme_url': 'https://www.monash.edu/study/courses/find-a-course/information-technology-0190',
        'scholarship_url': 'https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/monash-graduate-scholarship-mgs',
        'application_url': 'https://www.monash.edu/graduate-research/study/apply',
        'source_id': 'src_monash_graduate_scholarship',
        'sha256': '071edcbcc3037bb7b81e5c29b7408b1d643f1cafd2b3be9fe5249d8aea326802',
        'course_campus': 'Clayton',
        'leaf_ids': ['monash_mgs_2026_research_degree', 'monash_mgs_australian_campus',
                     'monash_mgs_english_proficiency'],
    },
    MELBOURNE: {
        'programme_id': 'melbourne_engineering_it_phd_2027',
        'programme_source_id': 'src_melbourne_engineering_it_phd_2027',
        'programme_url': 'https://study.unimelb.edu.au/find/courses/graduate/doctor-of-philosophy-engineering-and-it',
        'scholarship_url': 'https://scholarships.unimelb.edu.au/awards/graduate-research-scholarships',
        'application_url': 'https://study.unimelb.edu.au/find/courses/graduate/doctor-of-philosophy-engineering-and-it/fees/',
        'source_id': 'src_melbourne_graduate_research_2026_review',
        'sha256': 'aa4e6ea8f7063dcf7d32872740a7cc26d9c6b3770a600781875b975403990518',
        'course_campus': 'Parkville',
        'leaf_ids': ['melbourne_graduate_research_official_degree_scope_2026_2027',
                     'melbourne_new_research_application_submitted',
                     'melbourne_new_research_course_entry_requirements_met'],
    },
}
# Batch 282: independently reviewed MPhil routes. These extend the bounded
# screen, not the scholarship-wide policy signoff or historical 2026 release.
MASTER_ROUTES = {
    MONASH: {
        'programme_id': 'monash_it_mphil_3337_2027',
        'programme_source_id': 'src_monash_it_mphil_3337_2027',
        'programme_url': 'https://www.monash.edu/study/courses/find-a-course/information-technology-3337?international=true',
        'course_campus': 'Australia',  # explicit applicant confirmation, not a named campus inference
        'degree_level': 'research_master',
        'full_time_excerpt': '2 years (full time)',
    },
    MELBOURNE: {
        'programme_id': 'melbourne_engineering_it_mphil_2027',
        'programme_source_id': 'src_melbourne_engineering_it_mphil_2027',
        'programme_url': 'https://study.unimelb.edu.au/find/courses/graduate/master-of-philosophy-engineering-and-it/fees',
        'course_campus': 'Parkville',
        'degree_level': 'research_master',
        'full_time_excerpt': '2 years full time / 4 years part time',
    },
}


def _route(sid: str, programme_id: str | None = None) -> dict:
    if programme_id == MASTER_ROUTES[sid]['programme_id']:
        return MASTER_ROUTES[sid]
    return {**POLICIES[sid], 'degree_level': 'phd',
            'full_time_excerpt': VERIFIED_FULL_TIME_COURSE_EXCERPT[sid]}


PROLOG_STATUSES = {'satisfied': 'eligible', 'violated': 'ineligible', 'unknown': 'unknown'}

# These are *positive* source-verified applicant categories, not exclusive
# scholarship restrictions: both university scholarships also accept domestic
# students. This bounded 2027 publication covers international applicants only.
# SWI-Prolog checks the applicant's self-declared international status; Python
# never infers residency from citizenship and never decides scholarship fit.
INTERNATIONAL_ROUTE_RULE = '2027_verified_research_international_applicant_route'
INTERNATIONAL_EVIDENCE = {
    MONASH: 'both domestic and international students undertaking Research Doctorate and Research Masters degrees at a Monash campus in Australia',
    MELBOURNE: 'Domestic and international students',
}

def _international_route_rule(sid: str) -> dict[str, Any]:
    """Source-backed bounded route leaf, not global eligibility or citizenship law."""
    policy = POLICIES[sid]
    source_rows = [row for row in verified_catalog.get_verified_sources()
                   if row.get('id') == policy['source_id']]
    if len(source_rows) != 1 or source_rows[0].get('url') != policy['scholarship_url']:
        raise RuntimeError('Australian scholarship applicant category source mismatch')
    return {
        'id': f'{sid}_{INTERNATIONAL_ROUTE_RULE}',
        'kind': 'mandatory', 'family': 'reviewed_international_applicant_route',
        'field': 'is_international_student', 'operator': 'equals',
        'expected': True, 'source_ids': [policy['source_id']],
        'verified': True, 'evidence_reviewed': True,
        'evidence_locator': 'Official university scholarship > Eligibility / Eligible student type',
        'evidence_excerpt': INTERNATIONAL_EVIDENCE[sid],
    }


def _requirements_digest(requirements: list) -> str:
    return hashlib.sha256(json.dumps(requirements, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def _audited_rules(sid: str) -> tuple[dict, list[dict]]:
    """Fail closed if reviewed source, requirement tree, signoff or catalog flags change."""
    if sid not in POLICIES:
        raise ValueError('Unreviewed research scholarship')
    p = POLICIES[sid]
    reviews = json.loads((Path(__file__).resolve().parents[2] /
                          'reports/requirement_reviews.json').read_text(encoding='utf-8'))
    review = reviews[sid]
    signoff = (review.get('policy_family_reviews') or {}).get(SIGNOFF) or {}
    catalog = [r for r in verified_catalog.get_verified_scholarships() if r['id'] == sid]
    sources = verified_catalog.get_verified_sources()
    source = [r for r in sources if r['id'] == p['source_id']]
    if (len(catalog) != 1 or len(source) != 1 or
            source[0]['url'] != p['scholarship_url'] or
            catalog[0].get('official_scholarship_url') != p['scholarship_url'] or
            p['source_id'] not in catalog[0].get('source_ids', [])):
        raise RuntimeError('Official source/catalog source mismatch')
    row = catalog[0]
    if (row.get('verification', {}).get('eligibility_automation_ready') is not False
            or review.get('automated_eligibility_allowed') is not False
            or row.get('eligibility_rules') not in (None, [])):
        raise RuntimeError('Bounded review MUST NOT set catalog-wide policy release')
    if not (
        signoff.get('reviewed') is True
        and signoff.get('entry_cycle') == '2027'
        and signoff.get('catalog_wide_release') is False
        and signoff.get('initial_prerequisite_subset_only') is True
        and signoff.get('admission_and_competitive_awards_separate') is True
        and signoff.get('no_gpa_ielts_or_publication_threshold_inferred') is True
        and signoff.get('applicant_scope') == 'new_international_applicant_IT_PhD_specific_verified_course_only'
        and signoff.get('scope_source') == p['programme_url']
        and signoff.get('scholarship_source') == p['scholarship_url']
        and signoff.get('application_source') == p['application_url']
        and signoff.get('requirement_sha256') == p['sha256']
        and _requirements_digest(review['requirements']) == p['sha256']
        and signoff.get('not_historical_2026_eligibility') is True
        and signoff.get('award_or_admission_decision') is False
        and signoff.get('melbourne_current_enrolled_FEIT_excluded') is (sid == MELBOURNE)
    ):
        raise RuntimeError('Bounded 2027 IT-PhD signoff or policy fingerprint invalid')
    normalized = normalize_review(row, review, sources)
    if normalized['status'] != 'incomplete_review':
        raise RuntimeError('Bounded review cannot claim complete catalog eligibility')
    proposals = normalized['proposed_eligibility_rules']
    if sid == MONASH:
        if (len(proposals) != 3 or proposals[1].get('operator') != 'any'
                or len(proposals[1].get('rules', [])) != 2):
            raise RuntimeError('Monash reviewed OR route changed')
        # Joint Research Award exception is deliberately OUTSIDE this scope.
        chosen = [proposals[0], proposals[1]['rules'][0], proposals[2]]
        ids = [review['requirements'][0]['id'],
               review['requirements'][1]['rules'][0]['id'],
               review['requirements'][2]['id']]
    else:
        if (len(proposals) != 2 or proposals[1].get('operator') != 'any'
                or len(proposals[1].get('rules', [])) != 2
                or proposals[1]['rules'][0].get('operator') != 'all'
                or len(proposals[1]['rules'][0].get('rules', [])) != 2):
            raise RuntimeError('Melbourne reviewed applicant OR route changed')
        # FEIT does not reconsider currently enrolled/deferred candidates.
        # Only the NEW APPLICANT branch is published in this bounded scope.
        chosen = [proposals[0], *proposals[1]['rules'][0]['rules']]
        ids = [review['requirements'][0]['id'],
               *[r['id'] for r in review['requirements'][1]['rules'][0]['rules']]]
    if ids != p['leaf_ids']:
        raise RuntimeError('Selected audited atomic criteria changed')
    evidence = audit_target_evidence({
        'id': sid,
        'verification': {'requirements_complete': True, 'eligibility_automation_ready': True},
        'eligibility_rules': chosen,
    }, sources)
    if evidence.get('evidence_status') != 'ready':
        raise RuntimeError('Atomic rules lack ready official evidence')
    return row, chosen




# A verified full-time MODE of the *selected PhD*, not a scholarship-wide
# restriction. Both official course pages also show part-time options. This
# bounded screen only reviews the user's explicitly selected full-time route.
VERIFIED_FULL_TIME_COURSE_EXCERPT = {
    MONASH: '3-4 years (full time)',
    MELBOURNE: '4 years full time / 8 years part time',
}
FULL_TIME_COURSE_RULE_SUFFIX = 'verified_selected_IT_PhD_full_time_mode'


def _verified_full_time_course_rule(sid: str, programme_id: str | None = None) -> dict[str, Any]:
    """Audit a course-specific full-time study mode and submit it to Prolog.

    It does not claim that MGS or Melbourne Graduate Research Scholarships
    universally require full-time study; the wider scholarship policy has
    other applicant pathways that remain outside this bounded release.
    """
    policy = _route(sid, programme_id)
    source_matches = [r for r in verified_catalog.get_verified_sources()
                      if r.get('id') == policy['programme_source_id']]
    if (len(source_matches) != 1
            or source_matches[0].get('url') != policy['programme_url']
            or source_matches[0].get('source_type') != 'official_university_website'
            or source_matches[0].get('status') != 'official_source_reviewed'):
        raise RuntimeError('Verified PhD study mode has no intact official course source')
    return {
        'id': (f'{sid}_{FULL_TIME_COURSE_RULE_SUFFIX}' if policy['degree_level'] == 'phd' else f'{sid}_verified_selected_IT_MPhil_full_time_mode'),
        'kind': 'mandatory',
        'family': 'verified_selected_programme_study_mode',
        'field': 'is_full_time_study', 'operator': 'equals',
        'expected': True,
        'source_ids': [policy['programme_source_id']],
        'verified': True, 'evidence_reviewed': True,
        'evidence_locator': 'Official university research course page > Duration / study mode',
        'evidence_excerpt': policy['full_time_excerpt'],
    }


def _verified_programme_route_rule(sid: str, programme_id: str | None = None) -> dict[str, Any]:
    """Produce a source-backed *programme identity* criterion for Prolog.

    This is a bounded-route identity check, NOT an extra unsourced scholarship
    condition. Never derive admission, a scholarship award or a study-mode rule.
    """
    policy = _route(sid, programme_id)
    programme_matches = [r for r in verified_catalog.get_verified_programs()
                         if r.get('id') == policy['programme_id']]
    source_matches = [r for r in verified_catalog.get_verified_sources()
                      if r.get('id') == policy['programme_source_id']]
    if len(programme_matches) != 1 or len(source_matches) != 1:
        raise RuntimeError('Selected Australian research PhD has no unique official catalog source')
    programme, source = programme_matches[0], source_matches[0]
    verification = programme.get('verification') or {}
    if not (programme.get('degree_level') == policy['degree_level']
            and programme.get('country') == 'Australia'
            and verification.get('source_id') == policy['programme_source_id']
            and verification.get('status') == 'official_source_reviewed_partial'
            and verification.get('eligibility_automation_ready') is False
            and source.get('source_type') == 'official_university_website'
            and source.get('url') == policy['programme_url']
            and source.get('status') == 'official_source_reviewed'
            and source.get('program_id', programme['id']) == programme['id']):
        raise RuntimeError('Australian PhD programme identity/provenance mismatch')
    return {'id': f"{sid}_verified_2027_IT_{policy['degree_level']}_programme_route" if policy['degree_level'] != 'phd' else f"{sid}_verified_2027_IT_PhD_programme_route",
            'kind': 'mandatory', 'family': 'programme_route_identity',
            'field': 'selected_verified_programme_id', 'operator': 'equals',
            'expected': policy['programme_id'],
            'source_ids': [policy['programme_source_id']], 'verified': True,
            'evidence_reviewed': True,
            'evidence_locator': 'Official university research course page — course identity',
            'evidence_excerpt': programme['program_name']}


def bounded_research_it_scope_info(sid: str, programme_id: str | None = None) -> dict[str, Any]:
    _audited_rules(sid)
    _verified_programme_route_rule(sid, programme_id)
    international_rule = _international_route_rule(sid)
    study_mode_rule = _verified_full_time_course_rule(sid, programme_id)
    reviewed = audit_target_evidence({
        'id': sid, 'verification': {
            'requirements_complete': True, 'eligibility_automation_ready': True,
        }, 'eligibility_rules': [international_rule, study_mode_rule],
    }, verified_catalog.get_verified_sources())
    if reviewed.get('evidence_status') != 'ready':
        raise RuntimeError('Australian international-applicant route lacks reviewed official evidence')
    p = _route(sid, programme_id)
    master = p['degree_level'] == 'research_master'
    # Publish both independently audited routes without changing the legacy PhD label.
    master_id = MASTER_ROUTES[sid]['programme_id']
    master_rule = _verified_programme_route_rule(sid, master_id)
    master_mode = _verified_full_time_course_rule(sid, master_id)
    if audit_target_evidence({'id': sid, 'verification': {'requirements_complete': True, 'eligibility_automation_ready': True}, 'eligibility_rules': [master_rule, master_mode]}, verified_catalog.get_verified_sources()).get('evidence_status') != 'ready':
        raise RuntimeError('MPhil route evidence not ready')
    return {
        'scholarship_id': sid,
        'release_type': ('bounded_2027_new_applicant_IT_MPhil_initial_prerequisites_only' if master else 'bounded_2027_new_applicant_IT_PhD_initial_prerequisites_only'),
        'released_for_reviewed_routes': True,
        'entry_cycle': '2027',
        'approved_programme_ids': [POLICIES[sid]['programme_id'], master_id],
        'approved_degree_levels': ['phd', 'research_master'],
        'official_programme_url': p['programme_url'],
        'official_scholarship_url': POLICIES[sid]['scholarship_url'],
        'applicant_scope': ('new_international_applicant_IT_MPhil_specific_verified_course_only' if master else 'new_international_applicant_IT_PhD_specific_verified_course_only'),
        'catalog_wide_release': False,
        'admission_eligibility': 'not_evaluated',
        'application_readiness': 'not_evaluated',
        'competitive_award_selection': 'not_evaluated',
        'official_funding_reference': official_research_funding_reference(sid),
        'official_application_award_terms': official_research_application_award_terms(sid),
        'official_competitive_selection': {
            'source_id': POLICIES[sid]['source_id'],
            'source_url': POLICIES[sid]['scholarship_url'],
            'category': 'competitive_award_selection_separate_from_prolog_entry_eligibility',
            'factors': ([
                'academic_excellence', 'research_outputs', 'prior_research_experience',
            ] if sid == MONASH else [
                'academic_results_from_prior_study', 'research_potential_in_field',
            ]),
            'universal_numeric_gpa_or_publications_cutoff': None,
            'award_selection_status': 'not_evaluated',
            'award_package_not_guaranteed': True,
        },
        'funding_entitlement': 'not_determined',
        'historical_2026_cycle_released': False,
        'reviewed_requirement_count': len(POLICIES[sid]['leaf_ids']),
        'bounded_prolog_condition_count': len(POLICIES[sid]['leaf_ids']) + 3,
    }


def _monash_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
        return parsed if parsed.isoformat() == value else None
    except ValueError:
        return None


MONASH_IT_ELP_SOURCE_ID = 'src_monash_graduate_research_elp_20261212'
MONASH_IT_ELP_URL = 'https://www.monash.edu/graduate-research/study/apply/english-language-proficiency-requirements-for-admission'
MONASH_OSR_SOURCE_ID = 'src_ielts_osr_report_20261212'
MONASH_OSR_URL = 'https://ielts.org/organisations/ielts-for-organisations/verifying-ielts-results/one-skill-retake'


def evaluate_monash_it_language_scores(profile: dict[str, Any], *, include_validity: bool = False) -> dict[str, Any]:
    """Compare each certificate independently, never infer full ELP or admission.

    Scope: 2027 selected verified IT research programme. Test date selects the
    published TOEFL scale, not a conversion. The optional approved-test pathway
    checks application and commencement dates; institutional verification and
    alternative pathways remain separate.
    """
    base = {'scope': 'monash_IT_research_language_score_component_only',
            'status': 'unknown', 'reasoning_engine': 'not_evaluated', 'conditions': [],
            'overall_language_eligibility': 'unknown', 'overall_admission_eligibility': 'unknown',
            'overall_scholarship_eligibility': 'unknown'}
    pid = profile.get('selected_verified_programme_id')
    if pid not in (POLICIES[MONASH]['programme_id'], MASTER_ROUTES[MONASH]['programme_id']) or profile.get('research_entry_cycle') != '2027':
        return base
    route = _route(MONASH, pid)
    if profile.get('degree_level') != route['degree_level'] or profile.get('target_degree_level') not in (None, route['degree_level']):
        return base
    rows = [r for r in verified_catalog.get_verified_sources() if r.get('id') == MONASH_IT_ELP_SOURCE_ID]
    if len(rows) != 1 or rows[0].get('url') != MONASH_IT_ELP_URL or rows[0].get('status') != 'official_source_reviewed' or rows[0].get('source_type') != 'official_university_website':
        return {**base, 'reason': 'unverified_language_source'}
    base['official_source_url'] = MONASH_IT_ELP_URL
    if include_validity:
        base['scope'] = 'monash_IT_research_approved_test_pathway_only'
    commencement = _monash_date(profile.get('monash_proposed_commencement_date')) if include_validity else None
    if commencement is not None and commencement.year != 2027:
        commencement = None
    application = _monash_date(profile.get('monash_application_submitted_date')) if include_validity else None
    # Application date is a declared scenario fact, not today's date.
    records = profile.get('language_certificates')
    if not isinstance(records, list):
        return base
    fields = ('score', 'reading', 'listening', 'speaking', 'writing')
    rules, facts = [], {}
    trusted_sources = {MONASH_IT_ELP_SOURCE_ID}
    for i, cert in enumerate(records):
        if not isinstance(cert, dict):
            continue
        kind = cert.get('certificate')
        if kind in ('IELTS Academic', 'IELTS Academic One Skill Retake'):
            limits, maxima, step, label = (6.5,6,6,6,6), (9,)*5, .5, kind
            if kind == 'IELTS Academic One Skill Retake':
                osr_sources = [r for r in verified_catalog.get_verified_sources() if r.get('id') == MONASH_OSR_SOURCE_ID]
                if (len(osr_sources) != 1 or osr_sources[0].get('url') != MONASH_OSR_URL
                        or osr_sources[0].get('status') != 'official_source_reviewed'):
                    # The ordinary IELTS pathway is unaffected by missing OSR evidence.
                    continue
                trusted_sources.add(MONASH_OSR_SOURCE_ID)
        elif kind == 'TOEFL iBT':
            try:
                tested = date.fromisoformat(cert.get('test_date') or '')
                if tested.isoformat() != cert.get('test_date'):
                    continue
                year = cert.get('test_year')
                if year not in (None, '', tested.year, str(tested.year)):
                    continue
            except (TypeError, ValueError):
                continue
            if tested >= date(2026,1,21):
                limits, maxima, step, label = (4,3.5,3,3.5,4.5), (6,)*5, .5, 'TOEFL iBT 1–6'
            else:
                limits, maxima, step, label = (79,13,12,18,21), (120,30,30,30,30), 1, 'TOEFL iBT 0–120'
        elif kind == 'PTE Academic':
            limits, maxima, step, label = (58,50,50,50,50), (90,)*5, 1, 'PTE Academic'
        elif kind == 'Cambridge C1 Advanced':
            limits, maxima, step, label = (176,169,169,169,169), (210,)*5, 1, 'Cambridge C1 Advanced'
        else:
            continue
        children = []
        for field, threshold, maximum in zip(fields, limits, maxima):
            name = f'monash_elp_certificate_{i+1}_{field}'
            value = numeric_score(cert.get(field))
            lower = 1 if label == 'TOEFL iBT 1–6' else 10 if label == 'PTE Academic' else 80 if label == 'Cambridge C1 Advanced' else 0
            facts[name] = value if value is not None and lower <= value <= maximum and (value / step).is_integer() else None
            children.append({'id': name, 'kind': 'mandatory', 'family': 'language_score_component',
                             'field': name, 'operator': 'minimum', 'expected': threshold,
                             'source_ids': [MONASH_IT_ELP_SOURCE_ID], 'verified': True,
                             'evidence_reviewed': True, 'evidence_locator': 'Faculty of Information Technology minimum test scores',
                             'evidence_excerpt': f'{label}: {field} minimum {threshold}'})
        if include_validity:
            tested = _monash_date(cert.get('test_date'))
            if tested is not None and cert.get('test_year') not in (None, '', tested.year, str(tested.year)):
                tested = None
            centre = cert.get('test_centre')
            # Date arithmetic only normalizes facts; Prolog owns all comparisons.
            # A two-year anniversary is excluded by the official '<2 Years' table.
            # 2027 is not a leap year, so the replacement is unambiguous.
            after = commencement.replace(year=commencement.year-2).toordinal()+1 if commencement else None
            def additional(suffix, value, op, expected, excerpt, *, sources=None, locator='English language test requirement / Test Validity'):
                name = f'monash_elp_certificate_{i+1}_{suffix}'
                facts[name] = value
                children.append({'id':name, 'kind':'mandatory', 'family':'language_test_pathway',
                                 'field':name, 'operator':op, 'expected':expected,
                                 'source_ids':sources or [MONASH_IT_ELP_SOURCE_ID], 'verified':True,
                                 'evidence_reviewed':True, 'evidence_locator':locator,
                                 'evidence_excerpt':excerpt})
            additional('official_test_centre', True if centre=='official_centre' else False if centre=='home_or_online' else None,
                       'equals', True, 'Official test centre required; home-based tests excluded.')
            # Missing commencement does not create a numeric threshold or a failed rule.
            if after is None:
                additional('commencement_date_known', None, 'equals', True, 'Test must be valid at proposed commencement.')
            else:
                value = tested.toordinal() if tested else None
                additional('test_within_two_years', value, 'minimum', after, 'Test validity: <2 years at commencement.')
                additional('test_not_after_commencement', value, 'maximum', commencement.toordinal(), 'Test must be valid at proposed commencement.')
            # The test date at the top of an OSR report is the ORIGINAL date.
            # Use the retake date separately for chronology; never restart the
            # two-year validity window or combine two independently entered reports.
            available_test = tested
            if kind == 'IELTS Academic One Skill Retake':
                retake = _monash_date(cert.get('retake_date'))
                if tested is None:
                    additional('original_test_date_known', None, 'equals', True,
                               'Original four-skill test date is needed.',
                               sources=[MONASH_OSR_SOURCE_ID], locator='IELTS One Skill Retake report dates')
                else:
                    retake_value = retake.toordinal() if retake else None
                    additional('retake_not_before_original', retake_value, 'minimum', tested.toordinal(),
                               'Retake follows the original four-skill test.',
                               sources=[MONASH_OSR_SOURCE_ID], locator='IELTS One Skill Retake report dates')
                    additional('retake_within_sixty_days', retake_value, 'maximum', tested.toordinal()+60,
                               'One Skill Retake is taken within 60 days of the original test.',
                               sources=[MONASH_OSR_SOURCE_ID], locator='IELTS One Skill Retake eligibility')
                available_test = retake
            # A test taken after application cannot evidence ELP for that
            # application. Absence of the application date is Unknown, not Fail.
            # This is a necessary date check, not proof of report availability.
            if application is None:
                additional('application_date_known', None, 'equals', True,
                           'ELP evidence is required at application.')
            else:
                additional('test_not_after_application', available_test.toordinal() if available_test else None,
                           'maximum', application.toordinal(), 'ELP evidence is required at application.')
            if commencement is not None and kind == 'IELTS Academic One Skill Retake':
                additional('retake_not_after_commencement', available_test.toordinal() if available_test else None,
                           'maximum', commencement.toordinal(), 'Test must be valid at proposed commencement.')
        rules.append({'operator': 'all', 'rules': children})
    if not rules:
        return {**base, 'reason': 'no_comparable_approved_test_certificate'}
    out = evaluate_verified_tree([{'operator': 'any', 'rules': rules}], facts,
                                 lambda f, r: f.get(r['field']), trusted_sources)
    if out.get('reasoning_engine') != 'swi_prolog' or out.get('status') not in PROLOG_STATUSES or len(out.get('conditions', [])) != 1:
        raise RuntimeError('SWI-Prolog language score result required')
    return {**base, 'status': out['status'], 'reasoning_engine': 'swi_prolog', 'conditions': out['conditions'],
            'notice': ('Approved test pathway only, based on declared facts and dates. Test chronology does not prove the report was available or accepted at application. Other English pathways and university verification remain separate.' if include_validity else 'Score component only. Test centre, validity and alternative English pathways are not decided.')}


# Monash's alternative pathways are discretionary. Passing this tree establishes
# the published factual prerequisites only, not an institutional ELP determination.
def evaluate_monash_it_prior_english_study(profile: dict[str, Any]) -> dict[str, Any]:
    base = {'scope': 'monash_IT_prior_english_study_prerequisites_only',
            'status': 'unknown', 'reasoning_engine': 'not_evaluated', 'conditions': [],
            'overall_language_eligibility': 'unknown',
            'notice': 'Published alternative pathway conditions only. Monash may require further evidence or confirmation; no automatic admission or scholarship verdict.'}
    pid = profile.get('selected_verified_programme_id')
    if pid not in (POLICIES[MONASH]['programme_id'], MASTER_ROUTES[MONASH]['programme_id']) or profile.get('research_entry_cycle') != '2027':
        return base
    degree = _route(MONASH, pid)['degree_level']
    if profile.get('degree_level') != degree or profile.get('target_degree_level') not in (None, degree):
        return base
    rows = [r for r in verified_catalog.get_verified_sources() if r.get('id') == MONASH_IT_ELP_SOURCE_ID]
    if len(rows) != 1 or rows[0].get('url') != MONASH_IT_ELP_URL or rows[0].get('status') != 'official_source_reviewed' or rows[0].get('source_type') != 'official_university_website':
        return {**base, 'reason': 'unverified_language_source'}
    base['official_source_url'] = MONASH_IT_ELP_URL
    route = profile.get('monash_elp_prior_study_route')
    if route not in ('monash_qualification', 'approved_country_study', 'recognised_english_only_institution', 'first_language_approved_country', 'monash_english_standard'):
        return {**base, 'reason': 'no_selected_prior_study_pathway'}
    def boolean(key):
        v = profile.get(key)
        return v if type(v) is bool else None
    duration = numeric_score(profile.get('monash_elp_prior_study_fte_years'))
    duration = duration if duration is not None and 0 <= duration <= 20 else None
    completed = _monash_date(profile.get('monash_elp_prior_study_completed_date'))
    # Reuse the existing declared application date; never substitute today or
    # the commencement date. Calendar arithmetic normalizes the date bounds.
    applied = _monash_date(profile.get('monash_application_submitted_date'))
    if applied is not None and (applied.year < 2026 or applied.year > 2027):
        applied = None
    facts = {'monash_elp_prior_study_route': route,
             'monash_elp_prior_study_english': boolean('monash_elp_prior_study_english'),
             'monash_elp_prior_study_completed': boolean('monash_elp_prior_study_completed'),
             'monash_elp_prior_study_fte_years': duration,
             'monash_elp_prior_study_completed_date': completed.toordinal() if completed else None,
             'monash_elp_first_language_english': boolean('monash_elp_first_language_english')}
    def leaf(field, op, expected, excerpt, suffix='', section='3. Prior tertiary study in English'):
        return {'id': field + suffix, 'kind': 'mandatory', 'family': 'language_prior_study_pathway',
                'field': field, 'operator': op, 'expected': expected,
                'source_ids': [MONASH_IT_ELP_SOURCE_ID], 'verified': True, 'evidence_reviewed': True,
                'evidence_locator': section, 'evidence_excerpt': excerpt}
    def duration_and_date(years, window, suffix):
        children = [leaf('monash_elp_prior_study_fte_years', 'minimum', years,
                         f'Minimum {years} year(s) full-time study', suffix)]
        if applied is None:
            children.append(leaf('monash_elp_application_date_known', 'equals', True,
                                 'Completion window measured from application', suffix))
        else:
            # Feb 29 is not within our accepted application years. Keep the
            # calendar boundary explicit and include the anniversary (within).
            start = applied.replace(year=applied.year-window)
            children.extend([leaf('monash_elp_prior_study_completed_date', 'minimum', start.toordinal(),
                                  f'Completed within {window} years of application', suffix+'_min'),
                             leaf('monash_elp_prior_study_completed_date', 'maximum', applied.toordinal(),
                                  'Completed by application', suffix+'_max')])
        return {'operator': 'all', 'rules': children}
    if route == 'monash_english_standard':
        # Reuse the same completion date and completion declaration, not a new
        # document workflow. Faculty IT accepts Standard; the selected route
        # is the applicant's declaration, not confirmation by Monash.
        commencement = _monash_date(profile.get('monash_proposed_commencement_date'))
        if commencement and commencement.year != 2027:
            commencement = None
        section = '4. Monash English Program; Graduate Research Admissions Procedure 1.12.3'
        children = [leaf('monash_elp_prior_study_completed', 'equals', True,
                         'Completed the Monash English Program at the Faculty IT Standard level', section=section)]
        if commencement is None:
            children.append(leaf('monash_elp_commencement_date_known', 'equals', True,
                                 'Completion within two years before proposed commencement', section=section))
        else:
            children += [leaf('monash_elp_prior_study_completed_date', 'minimum',
                              commencement.replace(year=2025).toordinal(), 'Completion within two years before commencement', '_program_min', section),
                         leaf('monash_elp_prior_study_completed_date', 'maximum',
                              commencement.toordinal(), 'Completed by proposed commencement', '_program_max', section)]
        # Scholarship consideration needs ELP evidence at application; a
        # programme planned for the future cannot be treated as completed now.
        if applied is None:
            children.append(leaf('monash_elp_application_date_known', 'equals', True,
                                 'ELP evidence at application', section=section))
        else:
            children.append(leaf('monash_elp_prior_study_completed_date', 'maximum', applied.toordinal(),
                                 'Completion by application for scholarship consideration', '_program_application', section))
        admission_source_id = 'src_monash_research_admissions_procedure_20261212'
        admission_rows = [r for r in verified_catalog.get_verified_sources() if r.get('id') == admission_source_id]
        if len(admission_rows) != 1 or admission_rows[0].get('url') != 'https://publicpolicydms.monash.edu/Monash/documents/2723244' or admission_rows[0].get('status') != 'official_source_reviewed':
            return {**base, 'reason': 'unverified_admissions_procedure'}
        for rule in children:
            rule['source_ids'] = [MONASH_IT_ELP_SOURCE_ID, admission_source_id]
        out = evaluate_verified_tree([{'operator': 'all', 'rules': children}], facts,
                                     lambda f, r: f.get(r['field']), {MONASH_IT_ELP_SOURCE_ID, admission_source_id})
        if out.get('reasoning_engine') != 'swi_prolog' or out.get('status') not in PROLOG_STATUSES or len(out.get('conditions', [])) != 1:
            raise RuntimeError('SWI-Prolog Monash English Program result required')
        return {**base, 'status': out['status'], 'reasoning_engine': 'swi_prolog', 'conditions': out['conditions'],
                'selected_pathway': route, 'notice': 'Declared completed Standard program only; institutional recognition and actual enrolment validity remain separate. An admission-only conditional offer is not an ELP-compliant scholarship offer.'}
    section = '1. Applicants from approved English-speaking countries' if route == 'first_language_approved_country' else '3. Prior tertiary study in English'
    children = [leaf('monash_elp_prior_study_completed', 'equals', True, 'Successful completion of tertiary study', section=section),
                leaf('monash_elp_prior_study_english', 'equals', True, 'Taught and assessed entirely in English', section=section)]
    if route == 'first_language_approved_country':
        children.append(leaf('monash_elp_first_language_english', 'equals', True, 'First language English; from a Monash-approved country', section=section))
    elif route == 'monash_qualification':
        children.append({'operator': 'any', 'rules': [duration_and_date(1, 2, '_monash_1'), duration_and_date(2, 5, '_monash_2')]})
    else:
        children.append(duration_and_date(2, 5, '_external'))
    out = evaluate_verified_tree([{'operator': 'all', 'rules': children}], facts,
                                 lambda f, r: f.get(r['field']), {MONASH_IT_ELP_SOURCE_ID})
    if out.get('reasoning_engine') != 'swi_prolog' or out.get('status') not in PROLOG_STATUSES or len(out.get('conditions', [])) != 1:
        raise RuntimeError('SWI-Prolog prior English study result required')
    return {**base, 'status': out['status'], 'reasoning_engine': 'swi_prolog', 'conditions': out['conditions'], 'selected_pathway': route}


MONASH_ACADEMIC_SOURCE_ID = 'src_monash_graduate_research_academic_entry_20261212'
MONASH_ACADEMIC_URL = 'https://www.monash.edu/graduate-research/study/apply/admission-criteria'


def evaluate_monash_it_academic_entry(profile: dict[str, Any]) -> dict[str, Any]:
    """Standard academic qualification component for one declared credential.

    No GPA conversion, no inference of GRC equivalence, no admission or award
    verdict. Other credentials/alternative routes may remain unassessed.
    """
    base = {'scope': 'monash_IT_research_standard_academic_qualification_component',
            'status': 'unknown', 'reasoning_engine': 'not_evaluated', 'conditions': [],
            'overall_admission_eligibility': 'unknown', 'overall_scholarship_eligibility': 'unknown'}
    pid = profile.get('selected_verified_programme_id')
    if pid not in (POLICIES[MONASH]['programme_id'], MASTER_ROUTES[MONASH]['programme_id']) or profile.get('research_entry_cycle') != '2027':
        return base
    degree = _route(MONASH, pid)['degree_level']
    if profile.get('degree_level') != degree or profile.get('target_degree_level') not in (None, degree):
        return base
    rows = [r for r in verified_catalog.get_verified_sources() if r.get('id') == MONASH_ACADEMIC_SOURCE_ID]
    if len(rows) != 1 or rows[0].get('url') != MONASH_ACADEMIC_URL or rows[0].get('status') != 'official_source_reviewed' or rows[0].get('source_type') != 'official_university_website':
        return {**base, 'reason': 'unverified_academic_source'}
    base['official_source_url'] = MONASH_ACADEMIC_URL
    section = 'PhD' if degree == 'phd' else "Master’s by Research"
    def leaf(field, operator, expected, excerpt, suffix=''):
        return {'id': 'monash_academic_' + field + suffix, 'kind': 'mandatory',
                'family': 'academic_entry_component', 'field': field, 'operator': operator,
                'expected': expected, 'source_ids': [MONASH_ACADEMIC_SOURCE_ID],
                'verified': True, 'evidence_reviewed': True,
                'evidence_locator': section + ' > Standard entry', 'evidence_excerpt': excerpt}
    def choice(field, allowed):
        value = profile.get(field)
        return value if isinstance(value, str) and value in allowed else None
    def boolean(field):
        value = profile.get(field)
        return value if type(value) is bool else None
    def number(field, lo, hi):
        value = numeric_score(profile.get(field))
        return value if value is not None and lo <= value <= hi else None
    facts = {'monash_prior_degree_type': choice('monash_prior_degree_type', ('bachelor', 'master', 'other')),
             'monash_prior_degree_years': number('monash_prior_degree_years', 0, 20),
             'monash_prior_relevant_discipline': boolean('monash_prior_relevant_discipline'),
             'monash_prior_research_project': boolean('monash_prior_research_project'),
             'monash_prior_research_fte_year_fraction': number('monash_prior_research_fte_year_fraction', 0, 20),
             'monash_prior_honours_equivalence': choice('monash_prior_honours_equivalence', ('H1', 'H2A', 'H2B_65_plus', 'below_H2B_65')),
             'monash_grc_equivalence_confirmed': boolean('monash_grc_equivalence_confirmed')}
    grades = ['H1', 'H2A'] if degree == 'phd' else ['H1', 'H2A', 'H2B_65_plus']
    grade_excerpt = ('Second Class Honours Division A' if degree == 'phd' else 'Second Class Honours Division B with mark of 65 or above')
    def common(suffix):
        return [leaf('monash_prior_relevant_discipline', 'equals', True, 'in a relevant discipline', suffix),
                leaf('monash_prior_research_project', 'equals', True, 'includes a research thesis or project', suffix),
                leaf('monash_prior_honours_equivalence', 'one_of', grades, grade_excerpt, suffix)]
    tree = {'operator': 'any', 'rules': [
        {'operator': 'all', 'rules': [leaf('monash_prior_degree_type', 'equals', 'bachelor', 'bachelor’s degree', '_bachelor'),
            leaf('monash_prior_degree_years', 'minimum', 4, 'at least four years', '_bachelor'), *common('_bachelor')]},
        {'operator': 'all', 'rules': [leaf('monash_prior_degree_type', 'equals', 'master', 'master’s degree', '_master'),
            leaf('monash_prior_research_fte_year_fraction', 'minimum', .25, 'at least 25 percent of one year of full-time study', '_master'), *common('_master')]},
        leaf('monash_grc_equivalence_confirmed', 'equals', True, 'deemed equivalent by the GRC (or delegate)')
    ]}
    out = evaluate_verified_tree([tree], facts, lambda f, r: f.get(r['field']), {MONASH_ACADEMIC_SOURCE_ID})
    if out.get('reasoning_engine') != 'swi_prolog' or out.get('status') not in PROLOG_STATUSES or len(out.get('conditions', [])) != 1:
        raise RuntimeError('SWI-Prolog academic qualification result required')
    return {**base, 'status': out['status'], 'reasoning_engine': 'swi_prolog', 'conditions': out['conditions'],
            'notice': 'Standard academic qualification check for the declared credential only. No GPA conversion or admission/award decision; other credentials, research capacity and faculty checks may remain unresolved.'}


def _evaluate_monash_declared_minimum(academic: dict[str, Any], english_fact: Any) -> dict[str, Any]:
    """Compose existing component evidence using Prolog, not Python decisions.

    The academic result is about the one declared credential, not every
    possible qualification. An unassessed alternative ELP route is not a
    negative result. Only server-derived academic results reach this helper.
    """
    expected_sources = {MONASH_ACADEMIC_SOURCE_ID: MONASH_ACADEMIC_URL,
                        POLICIES[MONASH]['source_id']: POLICIES[MONASH]['scholarship_url']}
    source_ids = set(expected_sources)
    sources = verified_catalog.get_verified_sources()
    for sid, url in expected_sources.items():
        matches = [row for row in sources if row.get('id') == sid]
        if len(matches) != 1 or matches[0].get('url') != url:
            return {'scope': 'monash_declared_academic_credential_and_english_component_only',
                    'status': 'unknown', 'reasoning_engine': 'not_evaluated', 'conditions': [],
                    'overall_admission_eligibility': 'unknown', 'overall_scholarship_eligibility': 'unknown',
                    'reason': 'unverified_combined_component_source'}
    facts = {
        'monash_declared_academic_component': (academic.get('status')
            if academic.get('reasoning_engine') == 'swi_prolog' and academic.get('status') in ('satisfied', 'violated') else None),
        'meets_monash_mgs_english_proficiency': english_fact if type(english_fact) is bool else None,
    }
    rules = [{'operator': 'all', 'rules': [
        {'id': 'monash_declared_minimum_academic', 'kind': 'mandatory',
         'family': 'declared_minimum_components', 'field': 'monash_declared_academic_component',
         'operator': 'equals', 'expected': 'satisfied', 'source_ids': [MONASH_ACADEMIC_SOURCE_ID],
         'verified': True, 'evidence_reviewed': True, 'evidence_locator': 'Graduate research academic entry requirements — standard pathways',
         'evidence_excerpt': 'Standard entry'},
        {'id': 'monash_declared_minimum_elp', 'kind': 'mandatory',
         'family': 'declared_minimum_components', 'field': 'meets_monash_mgs_english_proficiency',
         'operator': 'equals', 'expected': True, 'source_ids': [POLICIES[MONASH]['source_id']],
         'verified': True, 'evidence_reviewed': True, 'evidence_locator': 'MGS — Am I eligible?',
         'evidence_excerpt': 'meet Monash English language proficiency requirements'},
    ]}]
    out = evaluate_verified_tree(rules, facts, lambda f, r: f.get(r['field']), source_ids)
    if out.get('reasoning_engine') != 'swi_prolog' or out.get('status') not in PROLOG_STATUSES or len(out.get('conditions', [])) != 1:
        raise RuntimeError('SWI-Prolog combined minimum component result required')
    return {'scope': 'monash_declared_academic_credential_and_english_component_only',
            'status': out['status'], 'reasoning_engine': 'swi_prolog', 'conditions': out['conditions'],
            'official_source_url': POLICIES[MONASH]['application_url'],
            'overall_admission_eligibility': 'unknown', 'overall_scholarship_eligibility': 'unknown',
            'notice': 'Combined assessment of the declared academic credential and English pathway only. Other credentials or English recognition routes may remain available. Not admission, complete scholarship eligibility, or competitive selection.'}


def evaluate_melbourne_2027_round(profile: dict[str, Any]) -> dict[str, Any]:
    """Compare complete application date to a verified FEIT round, not eligibility."""
    pid = profile.get('selected_verified_programme_id')
    routes = {
        POLICIES[MELBOURNE]['programme_id']: (
            'src_melbourne_feit_phd_2027_rounds', POLICIES[MELBOURNE]['application_url'], 'phd'),
        MASTER_ROUTES[MELBOURNE]['programme_id']: (
            MASTER_ROUTES[MELBOURNE]['programme_source_id'], MASTER_ROUTES[MELBOURNE]['programme_url'], 'research_master'),
    }
    round_id = profile.get('melbourne_scholarship_round')
    dates = {'1': '2026-07-19', '2': '2026-10-11', '3': '2027-01-17', '4': '2027-04-25'}
    base = {'scope': '2027_FEIT_complete_application_round_only', 'cycle': '2027',
            'round': round_id, 'status': 'unknown', 'reasoning_engine': 'not_evaluated',
            'conditions': [], 'deadline_is_not_academic_eligibility': True,
            'scholarship_eligibility': 'unknown', 'award_selection': 'not_evaluated'}
    if (not isinstance(pid, str) or pid not in routes or not isinstance(round_id, str)
            or round_id not in dates or profile.get('research_entry_cycle') != '2027'
            or profile.get('degree_level') != routes[pid][2]
            or profile.get('target_degree_level') not in (None, routes[pid][2])
            or profile.get('is_currently_enrolled_research') is not False
            or profile.get('is_deferred_research') is not False):
        return {**base, 'reason': 'outside_reviewed_FEIT_new_application_round'}
    sid, url, _ = routes[pid]
    rows = [r for r in verified_catalog.get_verified_sources() if r.get('id') == sid]
    if (len(rows) != 1 or rows[0].get('url') != url or rows[0].get('program_id') != pid
            or rows[0].get('status') != 'official_source_reviewed'
            or rows[0].get('source_type') != 'official_university_website'):
        return {**base, 'reason': 'unverified_FEIT_round_source'}
    base.update(official_source_url=url, official_deadline_date=dates[round_id],
                commencement_period='Jan-Jun 2027' if round_id in ('1','2') else 'Jul-Dec 2027')
    raw = profile.get('melbourne_application_complete_date')
    if raw is None or raw == '':
        submitted = None
    else:
        try:
            submitted = date.fromisoformat(raw)
            if submitted.isoformat() != raw:
                raise ValueError('non-canonical date')
        except (TypeError, ValueError):
            return {**base, 'reason': 'invalid_complete_application_date'}
    # Date of receipt of a COMPLETE application, not date of a draft or offer.
    rule = {'id': 'melbourne_FEIT_2027_round_' + round_id, 'kind': 'mandatory',
            'family': 'application_timing_separate_from_eligibility',
            'field': 'melbourne_application_complete_date', 'operator': 'maximum',
            'expected': date.fromisoformat(dates[round_id]).toordinal(),
            'source_ids': [sid], 'verified': True, 'evidence_reviewed': True,
            'evidence_locator': 'Course fees & scholarships > 2027 scholarship rounds',
            'evidence_excerpt': f'Round {round_id}: closing date {dates[round_id]}; complete admission application required.'}
    out = evaluate_verified_tree([rule], {'melbourne_application_complete_date': submitted.toordinal() if submitted else None},
                                 lambda facts, criterion: facts.get(criterion['field']), {sid})
    if (out.get('reasoning_engine') != 'swi_prolog' or out.get('status') not in PROLOG_STATUSES
            or len(out.get('conditions', [])) != 1):
        raise RuntimeError('SWI-Prolog application timing result required')
    result = {**base, 'status': out['status'], 'reasoning_engine': 'swi_prolog',
              'conditions': out['conditions'], 'source_ids': [sid]}
    if 'has_applied_for_melbourne_research_degree' in profile:
        applied = profile['has_applied_for_melbourne_research_degree']
        applied_rule = {'id': 'melbourne_FEIT_new_application_submitted', 'kind': 'mandatory',
                        'family': 'application_consideration_separate_from_eligibility',
                        'field': 'has_applied_for_melbourne_research_degree', 'operator': 'equals', 'expected': True,
                        'source_ids': [sid], 'verified': True, 'evidence_reviewed': True,
                        'evidence_locator': 'Course fees & scholarships > Melbourne Graduate Research Scholarships',
                        'evidence_excerpt': 'New students who apply by the relevant closing date are automatically considered.'}
        facts = {'melbourne_application_complete_date': submitted.toordinal() if submitted else None,
                 'has_applied_for_melbourne_research_degree': applied if type(applied) is bool else None}
        consideration = evaluate_verified_tree([applied_rule, rule], facts,
                                               lambda f, r: f.get(r['field']), {sid})
        if consideration.get('reasoning_engine') != 'swi_prolog' or consideration.get('status') not in PROLOG_STATUSES or len(consideration.get('conditions', [])) != 2:
            raise RuntimeError('SWI-Prolog consideration result required')
        result['automatic_consideration'] = {**consideration, 'overall_scholarship_eligibility': 'unknown',
                                             'award_selection': 'not_evaluated'}
    return result


MONASH_JOINT_SOURCE_ID = 'src_monash_joint_awards_home_institution_20261212'
MONASH_JOINT_URL = 'https://www.monash.edu/graduate-research/programs-industry/research-degrees/joint-research-awards'


def evaluate_monash_joint_home_role(profile: dict[str, Any]) -> dict[str, Any]:
    """Declared joint-award home institution component, not programme admission.

    A Monash-host student may have funding from their home institution. This
    check does not infer the joint agreement, partner, intake or admission.
    """
    base = {'scope': 'monash_joint_award_home_institution_only', 'status': 'unknown',
            'reasoning_engine': 'not_evaluated', 'conditions': [],
            'overall_scholarship_eligibility': 'unknown'}
    if profile.get('research_entry_cycle') != '2027' or profile.get('degree_level') not in ('phd','research_master'):
        return base
    if profile.get('target_degree_level') not in (None, profile.get('degree_level')):
        return base
    rows = [r for r in verified_catalog.get_verified_sources() if r.get('id') == MONASH_JOINT_SOURCE_ID]
    if len(rows) != 1 or rows[0].get('url') != MONASH_JOINT_URL or rows[0].get('status') != 'official_source_reviewed' or rows[0].get('source_type') != 'official_university_website':
        return {**base, 'reason':'unverified_joint_award_source'}
    rule = {'id':'monash_joint_award_home_institution', 'kind':'mandatory', 'family':'joint_award_route',
            'field':'monash_joint_award_role', 'operator':'equals', 'expected':'monash_home',
            'source_ids':[MONASH_JOINT_SOURCE_ID], 'verified':True, 'evidence_reviewed':True,
            'evidence_locator':'Joint research awards > Scholarships',
            'evidence_excerpt':'Monash home students are eligible to apply for centrally allocated scholarships.'}
    role = profile.get('monash_joint_award_role')
    # An existing contradictory joint attestation cannot establish a positive route.
    claim = profile.get('is_monash_mgs_joint_research_with_monash_home_institution')
    if role not in ('monash_home','monash_host') or (claim is not None and (type(claim) is not bool or claim != (role=='monash_home'))):
        role = None
    out = evaluate_verified_tree([rule], {'monash_joint_award_role':role}, lambda f,r:f.get(r['field']), {MONASH_JOINT_SOURCE_ID})
    if out.get('reasoning_engine') != 'swi_prolog' or out.get('status') not in PROLOG_STATUSES or len(out.get('conditions', [])) != 1:
        raise RuntimeError('SWI-Prolog joint award role result required')
    return {**base, 'status':out['status'], 'reasoning_engine':'swi_prolog', 'conditions':out['conditions'],
            'official_source_url':MONASH_JOINT_URL,
            'notice':'Home-institution condition only. Partner agreement, programme applicability, ELP, admission and scholarship selection are not determined.'}


def evaluate_research_it_bounded_initial(sid: str, profile: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(profile, dict):
        raise ValueError('profile must be an object')
    programme_id = profile.get('selected_verified_programme_id')
    p = _route(sid, programme_id)
    info = bounded_research_it_scope_info(sid, programme_id)
    master = p['degree_level'] == 'research_master'
    result = {**info, 'status': 'unknown', 'evaluation_performed': False,
              'reasoning_engine': 'not_evaluated', 'conditions': [],
              'overall_catalog_scholarship_eligibility': 'unknown',
              'award_received': 'not_determined', 'application_availability_checked': False}
    if sid == MONASH and profile.get('monash_joint_award_role') not in (None, ''):
        # A joint route is not a verified standalone IT course route. Preserve
        # the bounded overall Unknown while exposing the independent Prolog fact.
        return {**result, 'reason':'joint_award_outside_standalone_programme_scope',
                'joint_home_role_preview':evaluate_monash_joint_home_role(profile)}
    # Study mode is a strict user-supplied boolean. Values such as the string
    # "false" or numeric 0 are not acceptable confirmations of a full-time
    # course and must not silently pass the bounded-route guard.
    full_time_claim = profile.get('is_full_time_study')
    if full_time_claim is not None and type(full_time_claim) is not bool:
        return {**result, 'reason': 'invalid_full_time_study_fact'}
    # Admission/enrolment flags must be genuine JSON booleans. In particular,
    # 0 == False and 1 == True in Python, but those integers are not documented
    # applicant statements and must not silently qualify for the bounded route.
    for field in ('is_currently_enrolled_research', 'is_deferred_research',
                  'is_currently_enrolled_melbourne_graduate_research',
                  'is_monash_mgs_research_at_australian_campus',
                  'is_monash_mgs_joint_research_with_monash_home_institution'):
        claim = profile.get(field)
        if claim is not None and type(claim) is not bool:
            return {**result, 'reason': 'invalid_research_route_boolean_fact',
                    'invalid_field': field}
    # These checks restrict the reviewed *publication scope*, not the scholarship
    # eligibility of an applicant outside it. Out-of-scope always means UNKNOWN.
    if (profile.get('research_entry_cycle') != '2027'
            or profile.get('selected_verified_programme_id') != p['programme_id']
            or profile.get('degree_level') != p['degree_level']
            or profile.get('target_degree_level') not in (None, p['degree_level'])
            # Applicant nationality is not an official prerequisite here.
            # The separate international-student status flows into SWI-Prolog;
            # never infer residency/fee status from citizenship.
            or profile.get('research_study_mode') != 'full_time'
            or profile.get('is_full_time_study') is False
            or profile.get('research_campus') != p['course_campus']
            or profile.get('is_currently_enrolled_research') is not False
            or profile.get('is_deferred_research') is not False):
        return {**result, 'reason': ('outside_reviewed_2027_new_international_IT_MPhil_scope' if master else 'outside_reviewed_2027_new_international_IT_PhD_scope')}
    # Explicit domestic claims lie outside this INTERNATIONAL bounded review,
    # not outside the actual scholarship (which also accepts domestic students).
    # Without a declaration, let Prolog return UNKNOWN and expose the missing
    # fact in the explanation tree; do not manufacture an international status.
    if profile.get('is_international_student') is False:
        return {**result, 'reason': 'domestic_applicant_outside_international_bounded_review'}
    international_claim = profile.get('is_international_student')
    if international_claim is not None and type(international_claim) is not bool:
        return {**result, 'reason': 'invalid_international_student_fact'}
    row, rules = _audited_rules(sid)
    programme_rule = _verified_programme_route_rule(sid, programme_id)
    international_rule = _international_route_rule(sid)
    study_mode_rule = _verified_full_time_course_rule(sid, programme_id)
    bounded_rules = [*rules, programme_rule, international_rule, study_mode_rule]
    facts = dict(profile)
    # The user explicitly selected research_study_mode=full_time above.
    # Map that declaration to the shared structured fact for SWI-Prolog.
    # Do not overwrite a contradictory explicit false claim (screened above).
    if facts.get('is_full_time_study') is None:
        facts['is_full_time_study'] = True
    if sid == MONASH:
        if (profile.get('is_monash_mgs_research_at_australian_campus') is False
                or profile.get('is_monash_mgs_joint_research_with_monash_home_institution') is True):
            return {**result, 'reason': 'conflicting_or_unreviewed_monash_research_route'}
        # Campus is the official named Australian campus; the STUDENT must
        # explicitly select the course and campus, not merely an IT keyword.
        # MPhil source does not establish a named campus: explicit applicant
        # confirmation is required; do not manufacture the fact.
        if not master:
            facts['is_monash_mgs_research_at_australian_campus'] = True
    else:
        if profile.get('is_currently_enrolled_melbourne_graduate_research') is True:
            return {**result, 'reason': 'FEIT_current_student_excluded_from_reconsideration'}
        # Preserve user-reported applied/entry facts; never infer admission.
    language_test_pathway = None
    if sid == MONASH and profile.get('monash_proposed_commencement_date'):
        language_test_pathway = evaluate_monash_it_language_scores(profile, include_validity=True)
        # A successful approved test route is a Prolog-derived input to the
        # existing ELP leaf, not a Python eligibility verdict. Failed/unknown
        # test routes cannot rule out prior study or other approved pathways.
        if language_test_pathway.get('reasoning_engine') == 'swi_prolog' and language_test_pathway.get('status') == 'satisfied':
            claim = facts.get('meets_monash_mgs_english_proficiency')
            if claim is None:
                facts['meets_monash_mgs_english_proficiency'] = True
            elif claim is not True:
                facts['meets_monash_mgs_english_proficiency'] = None
    output = evaluate_verified_tree(
        bounded_rules, facts, get_actual_value,
        set(row['source_ids']) | {p['programme_source_id']})
    if output.get('reasoning_engine') != 'swi_prolog':
        raise RuntimeError('Only SWI-Prolog may evaluate 2027 initial prerequisites')
    raw = output.get('status')
    if raw not in PROLOG_STATUSES or len(output.get('conditions', [])) != len(bounded_rules):
        raise RuntimeError('Missing SWI-Prolog verdict or explanation tree')
    from .scholarship_followup_service import bounded_prolog_unresolved_inputs
    unresolved = bounded_prolog_unresolved_inputs(bounded_rules, output['conditions'])
    # Optional 2027 Monash R1 deadline what-if is an independent Prolog tree,
    # never a Python or Prolog override of academic scholarship eligibility.
    application_timing = None
    if sid == MONASH and profile.get('monash_scholarship_round') is not None:
        from .monash_2027_international_deadline import evaluate_monash_2027_international_round_deadline
        application_timing = evaluate_monash_2027_international_round_deadline(profile)
    elif sid == MELBOURNE and profile.get('melbourne_scholarship_round') is not None:
        application_timing = evaluate_melbourne_2027_round(profile)
    language_score_preview = (evaluate_monash_it_language_scores(profile)
                              if sid == MONASH and 'language_certificates' in profile else None)
    prior_english_study = (evaluate_monash_it_prior_english_study(profile)
                           if sid == MONASH and profile.get('monash_elp_prior_study_route') else None)
    academic_entry_preview = (evaluate_monash_it_academic_entry(profile)
                              if sid == MONASH and 'monash_prior_degree_type' in profile else None)
    declared_minimum = (_evaluate_monash_declared_minimum(academic_entry_preview, facts.get('meets_monash_mgs_english_proficiency'))
                        if academic_entry_preview is not None else None)
    return {**result, 'status': PROLOG_STATUSES[raw], 'prolog_status': raw,
            **({'declared_minimum_preview': declared_minimum} if declared_minimum is not None else {}),
            **({'academic_entry_preview': academic_entry_preview} if academic_entry_preview is not None else {}),
            **({'language_score_preview': language_score_preview} if language_score_preview is not None else {}),
            **({'language_test_pathway': language_test_pathway} if language_test_pathway is not None else {}),
            **({'prior_english_study': prior_english_study} if prior_english_study is not None else {}),
            'evaluation_performed': True, 'reasoning_engine': 'swi_prolog',
            'conditions': output['conditions'], 'selected_programme_id': p['programme_id'],
            **({'application_timing': application_timing} if application_timing is not None else {}),
            'prolog_unresolved_inputs': unresolved,
            'checked_requirement_count': len(bounded_rules),
            'source_ids': list(dict.fromkeys([*row['source_ids'], p['programme_source_id']])),
            'reason': ('only_source_reviewed_2027_initial_IT_MPhil_conditions_evaluated' if master else 'only_source_reviewed_2027_initial_IT_PhD_conditions_evaluated'),
            'programme_condition_source_id': p['programme_source_id'],
            'international_route_source_id': POLICIES[sid]['source_id'],
            'notice': 'This is ONLY an initial prerequisite subset for a verified IT research degree. '
                      'It is NOT complete scholarship eligibility, admission, application '
                      'readiness, merit ranking, or an award. Course-specific entry and '
                      'language equivalence must be verified separately. No raw GPA/IELTS '
                      'or publications were converted into official equivalences.'}
