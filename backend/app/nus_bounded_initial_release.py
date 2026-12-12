"""Two narrowly reviewed NUS 2026/27 *scholarship-entry* academic policy scopes.

This is not an admission verdict, document-readiness verdict, competitive
selection, or award. A student must explicitly select one of the two previously
verified NUS Computing PhDs. The existing official-source rule trees are sent
to SWI-Prolog: Python may gate scope and resolve a sourced programme fact but
must never calculate any applicant's eligibility or honours equivalence.
"""
from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Any

from . import verified_catalog
from .research_official_funding_reference import (
    official_research_funding_reference, official_research_application_award_terms,
)
from .nus_asean_programme_context import (
    VERIFIED_NUS_PHD_PROGRAMMES, resolve_nus_asean_programme_fact,
)
from .profile_evaluator import get_actual_value
from .requirement_normalizer import normalize_review
from .source_evidence import audit_target_evidence
from .verified_tree_bridge import evaluate_verified_tree

SIGNOFF = 'nus_two_computing_phd_academic_baseline_1c4d234'
POLICIES = {
    'nus_research_scholarship': {
        'source_id': 'src_nus_research',
        'url': 'https://nusgs.nus.edu.sg/scholarships/nus-research-scholarship',
        'ids': ('nus_research_degree_scope', 'nus_research_at_nus_institutional_scope',
                'nus_research_official_upper_honours_equivalent'),
        'route_field': 'is_nus_research_degree_at_nus',
        'honours_field': 'has_nus_research_upper_honours_or_equivalent',
        'review_digest': 'b9ac6b2615fa71129ade5fdc6fb74ce4e2374f076356e53fba3bd417f0b49535',
    },
    'nus_asean_research_scholarship': {
        'source_id': 'src_nus_asean',
        'url': 'https://nusgs.nus.edu.sg/scholarships/nus-asean-research-scholarship',
        'ids': ('nus_asean_research_phd_scope', 'nus_asean_research_not_singapore',
                'nus_asean_research_verified_asean_country_membership',
                'nus_asean_research_upper_honours_equivalence',
                'nus_asean_research_at_nus'),
        'route_field': 'is_nus_asean_research_degree_at_nus',
        'honours_field': 'has_nus_asean_official_upper_honours_or_equivalent',
        'review_digest': '8c1cedb2a5a97abb3fbb6a098d98c676045e2e974a344047a032a704e48c167a',
    },
}
LABELS = {'satisfied': 'eligible', 'violated': 'ineligible', 'unknown': 'unknown'}
# Official NUS graduate-school text explicitly distinguishes four compulsory
# *application assessment components* from optional GRE/research/language
# evidence. They are application-readiness facts, not scholarship eligibility
# verdicts and not an instruction to upload or verify scans in this DSS.
# The user supplies academic facts; no Python document checklist is allowed to
# override, weaken, or strengthen any SWI-Prolog eligibility result.
NUS_APPLICATION_EVIDENCE = (
    ('relevant_degree_gpa', 'Academic record / GPA in a relevant degree'),
    ('statement_of_purpose', 'Statement of purpose describing research interests'),
    ('letters_of_recommendation', 'Academic or professional recommendations'),
    ('curriculum_vitae', 'CV with academic achievements and relevant experience'),
)
NUS_OPTIONAL_SUPPORTING_EVIDENCE = (
    'GRE or other standardised test scores',
    'Publications and research-project experience',
    'English language evidence such as IELTS/TOEFL when applicable',
)


def nus_official_application_context(sid: str) -> dict[str, Any]:
    """Disclose NUS application facts without making an eligibility judgment."""
    if sid not in POLICIES:
        raise ValueError('Unreviewed NUS research policy')
    return {
        'assessment_stage': 'application_readiness_separate_from_prolog_eligibility',
        'source_id': POLICIES[sid]['source_id'],
        'official_source_url': POLICIES[sid]['url'],
        'compulsory_application_components': [
            {'id': name, 'description': text} for name, text in NUS_APPLICATION_EVIDENCE
        ],
        'optional_competitive_evidence': list(NUS_OPTIONAL_SUPPORTING_EVIDENCE),
        'status': 'not_evaluated',
        'requires_document_upload': False,
        'prolog_eligibility_unchanged': True,
    }

# The two official NUS Computing PhD pages explicitly describe admission to a
# full-time graduate programme (Structure of Programme). This is a verified
# PROGRAMME fact, not an invented generic scholarship-wide restriction. It is
# therefore a sixth/fourth bounded Prolog leaf only for the selected 2026/27
# programme, and cannot activate full-catalog scholarship eligibility.
PROGRAMME_IDENTITY_RULE_ID = 'nus_verified_2026_27_computing_phd_course_identity'
FULL_TIME_RULE_ID = 'nus_verified_2026_27_computing_phd_full_time_route'
FULL_TIME_OFFICIAL_EXCERPT = (
    'All graduate research students are admitted directly into a full-time graduate programme'
)


def _full_time_programme_rule(selected: str, sources: list[dict]) -> dict:
    source_id, expected_url = VERIFIED_NUS_PHD_PROGRAMMES[selected]
    matches = [source for source in sources if source.get('id') == source_id]
    if len(matches) != 1 or matches[0].get('url') != expected_url:
        raise RuntimeError('NUS selected full-time programme source mismatch')
    return {
        'id': FULL_TIME_RULE_ID, 'kind': 'mandatory',
        'family': 'degree_and_study_mode', 'field': 'is_full_time_study',
        'operator': 'equals', 'expected': True,
        'source_ids': [source_id], 'verified': True,
        'evidence_locator': 'NUS Computing PhD > Structure of Programme',
        'evidence_excerpt': FULL_TIME_OFFICIAL_EXCERPT,
    }



def _verified_programme_identity_rule(selected: str, sources: list[dict]) -> dict:
    """An actual source-verified NUS route identity, checked by SWI-Prolog.

    This is a publication-scope fact, NOT admission or additional scholarship
    eligibility. Never extrapolate to other NUS doctoral programmes/cycles.
    """
    source_id, expected_url = VERIFIED_NUS_PHD_PROGRAMMES[selected]
    matches = [row for row in sources if row.get('id') == source_id]
    verified_programmes = [row for row in verified_catalog.get_verified_programs()
                           if row.get('id') == selected]
    if (len(matches) != 1 or matches[0].get('url') != expected_url
            or len(verified_programmes) != 1
            or verified_programmes[0].get('verification', {}).get('source_id') != source_id
            or verified_programmes[0].get('degree_level') != 'phd'
            or verified_programmes[0].get('university') != 'National University of Singapore'):
        raise RuntimeError('NUS programme identity official source mismatch')
    return {
        'id': PROGRAMME_IDENTITY_RULE_ID, 'kind': 'mandatory',
        'family': 'verified_programme_route_identity',
        'field': 'selected_verified_programme_id', 'operator': 'equals',
        'expected': selected, 'source_ids': [source_id], 'verified': True,
        'evidence_locator': 'NUS Computing official PhD course page — programme identity',
        'evidence_excerpt': verified_programmes[0]['program_name'],
    }


def _leaf_ids(rules: list[dict[str, Any]]) -> list[str]:
    result = []
    def visit(rule):
        if rule.get('operator') in {'not', 'conditional'}:
            visit(rule['rule'])
            if rule.get('operator') == 'conditional':
                visit(rule['condition'])
        elif rule.get('operator') in {'all', 'any', 'at_least'}:
            for child in rule['rules']:
                visit(child)
        else:
            result.append(rule['id'])
    for rule in rules:
        visit(rule)
    return result


def _audited_policy(sid: str) -> tuple[dict[str, Any], list[dict], list[dict], list[dict]]:
    if sid not in POLICIES:
        raise ValueError('Unsupported bounded NUS scholarship')
    policy = POLICIES[sid]
    reviews = json.loads((Path(__file__).resolve().parents[2] /
                         'reports/requirement_reviews.json').read_text(encoding='utf-8'))
    review = reviews[sid]
    signoff = (review.get('policy_family_reviews') or {}).get(SIGNOFF) or {}
    sources = verified_catalog.get_verified_sources()
    catalog = verified_catalog.get_verified_scholarships()
    rows = [x for x in catalog if x.get('id') == sid]
    source_rows = [x for x in sources if x.get('id') == policy['source_id']]
    if len(rows) != 1 or len(source_rows) != 1 or source_rows[0].get('url') != policy['url']:
        raise RuntimeError('NUS official scholarship record/source missing or changed')
    row = rows[0]
    normalized = normalize_review(row, review, sources)
    rules = normalized['proposed_eligibility_rules']
    ids = _leaf_ids(review['requirements'])
    review_digest = hashlib.sha256(json.dumps(
        review['requirements'], sort_keys=True, ensure_ascii=False,
        separators=(',', ':')).encode('utf-8')).hexdigest()
    scope_ok = (
        signoff.get('reviewed') is True
        and signoff.get('requirement_sha256') == policy['review_digest']
        and review_digest == policy['review_digest']
        and signoff.get('cycle') == '2026/27'
        and signoff.get('approved_programme_ids') == list(VERIFIED_NUS_PHD_PROGRAMMES)
        and signoff.get('audited_requirement_ids') == list(policy['ids'])
        and signoff.get('applicant_scope') == 'official_NUS_nationality_policy_verified_Computing_PhD_full_time'
        and signoff.get('separate_admissions_documents_competition_awards') is True
        and signoff.get('catalog_wide_release') is False
        and signoff.get('honours_requires_official_equivalence_not_raw_GPA') is True
        and review.get('automated_eligibility_allowed') is False
        and row.get('verification', {}).get('eligibility_automation_ready') is False
        and row.get('eligibility_rules') in (None, [])
        and normalized['status'] == 'incomplete_review'
        and ids == list(policy['ids'])
        and len(rules) == len(review['requirements'])
        and set(policy['ids']) == set(ids)
        and policy['source_id'] in row.get('source_ids', [])
    )
    if not scope_ok:
        raise RuntimeError('NUS human review, route or release boundary invalid')
    evidence = audit_target_evidence({
        'id': sid,
        'verification': {'requirements_complete': True,
                         'eligibility_automation_ready': True},
        'eligibility_rules': rules,
    }, sources)
    if evidence.get('evidence_status') != 'ready':
        raise RuntimeError('NUS bounded Prolog rules lack audited evidence metadata')
    return row, rules, sources, verified_catalog.get_verified_programs()


def bounded_nus_scope_info(sid: str) -> dict[str, Any]:
    _audited_policy(sid)
    return {
        'scholarship_id': sid,
        'release_type': 'bounded_initial_academic_scholarship_conditions',
        'released_for_reviewed_routes': True,
        'entry_cycle': '2026/27',
        'approved_programme_ids': list(VERIFIED_NUS_PHD_PROGRAMMES),
        'applicant_scope': 'official_NUS_nationality_policy_verified_Computing_PhD_full_time',
        'catalog_wide_release': False,
        'admission_eligibility': 'not_evaluated',
        'application_readiness': 'not_evaluated',
        'competitive_award_selection': 'not_evaluated',
        'official_funding_reference': official_research_funding_reference(sid),
        'official_application_award_terms': official_research_application_award_terms(sid),
        'official_competitive_selection': {
            'source_id': POLICIES[sid]['source_id'],
            'source_url': POLICIES[sid]['url'],
            'category': 'merit_and_application_evidence_not_extra_hard_cutoffs',
            'factors': ([
                'strength_of_academic_and_research_profile',
                'research_interest_and_relevant_experience',
                'demonstrated_academic_excellence_and_leadership_potential',
                'commitment_to_contributing_to_asean_region',
            ] if sid == 'nus_asean_research_scholarship' else [
                'strength_of_academic_and_research_profile',
                'research_interest_and_relevant_experience',
            ]),
            'gre_ielts_or_publication_numeric_cutoff': None,
            'award_selection_status': 'not_evaluated',
        },
        'official_application_context': nus_official_application_context(sid),
    }


def evaluate_nus_bounded_initial(sid: str, profile: dict[str, Any]) -> dict[str, Any]:
    info = bounded_nus_scope_info(sid)
    if not isinstance(profile, dict):
        raise ValueError('profile must be an object')
    default = {
        **info,
        'status': 'unknown', 'evaluation_performed': False,
        'reasoning_engine': 'not_evaluated', 'conditions': [],
        'overall_catalog_scholarship_eligibility': 'unknown',
        'award_received': 'not_determined',
        'application_availability_checked': False,
    }
    selected = profile.get('selected_verified_programme_id')
    # Scope limits only the *verified programme/cycle*, not nationality.
    # NUS Research accepts Singaporean, PR and international students; ASEAN
    # Research admits ASEAN nationals except Singapore, and the reviewed tree
    # explicitly includes 2026/27 ASEAN membership, including Timor-Leste.
    # Nationality must reach SWI-Prolog: Python must not preemptively return
    # UNKNOWN for a Malaysian/Indonesian applicant or Singaporean exclusion.
    if (profile.get('nus_entry_cycle') != '2026/27'
            or not isinstance(selected, str)
            or selected not in VERIFIED_NUS_PHD_PROGRAMMES
            or (profile.get('degree_level') or profile.get('target_degree_level')) != 'phd'):
        return {**default, 'reason': 'outside_bounded_reviewed_2026_27_applicant_scope'}
    # Do not silently treat arbitrary JSON objects as a nationality. Unknown
    # nationality is safely represented as UNKNOWN by the mandatory ASEAN
    # Prolog leaves; NUS Research has no nationality exclusion in its policy.
    if profile.get('nationality') is not None and not isinstance(profile.get('nationality'), str):
        return {**default, 'reason': 'invalid_nationality_fact'}
    if (profile.get('target_degree_level') not in (None, 'phd')
            or profile.get('degree_level') not in (None, 'phd')):
        return {**default, 'reason': 'conflicting_degree_claim'}
    # Reject malformed boolean claims before deriving the independently verified
    # full-time programme fact. A string such as "false" or integer 0 must
    # never be overwritten by True and described as a valid Prolog route.
    full_time_claim = profile.get('is_full_time_study')
    if full_time_claim is not None and type(full_time_claim) is not bool:
        return {**default, 'reason': 'invalid_full_time_study_fact'}
    # Both approved Computing PhD routes are source-verified as full-time.
    # A conflicting declared study mode cannot be silently replaced by the
    # catalogue fact, or presented as a positive SWI-Prolog assessment.
    # This is a publication-scope guard, NOT a Python eligibility verdict.
    if (profile.get('research_study_mode') not in (None, 'full_time')
            or profile.get('is_full_time_study') is False):
        return {**default, 'reason': 'conflicting_full_time_programme_claim'}
    policy = POLICIES[sid]
    # Do not allow Python's bool/int equality (1 == True) to manufacture an
    # applicant route confirmation. Invalid claims never reach SWI-Prolog.
    route_claim = profile.get(policy['route_field'])
    if route_claim is not None and type(route_claim) is not bool:
        return {**default, 'reason': 'invalid_research_programme_claim'}
    if route_claim is False:
        return {**default, 'reason': 'conflicting_research_programme_claim'}
    scholarship, rules, sources, programmes = _audited_policy(sid)
    derived, context = resolve_nus_asean_programme_fact(profile, programmes, sources)
    if not context or context.get('status') != 'verified_programme_fact_for_prolog':
        return {**default, 'reason': (context or {}).get('status', 'unverified_programme')}
    # Only a sourced, selected NUS Computing PhD supplies the route fact. The
    # academic classification MUST come from the applicant's existing official
    # equivalence input, never from an invented numeric GPA conversion.
    source_id, _ = VERIFIED_NUS_PHD_PROGRAMMES[selected]
    programme_rule = _full_time_programme_rule(selected, sources)
    identity_rule = _verified_programme_identity_rule(selected, sources)
    # Explicitly declared contradictions are refused above. The selected,
    # independently source-verified NUS PhD supplies the full-time route fact,
    # exactly as it supplies the programme-at-NUS fact. SWI-Prolog must still
    # evaluate the criterion and include its explanation; Python does not
    # infer an applicant's eligibility from these facts.
    facts = {**derived, policy['route_field']: True,
             'degree_level': 'phd', 'is_full_time_study': True}
    bounded_rules = [*rules, programme_rule, identity_rule]
    output = evaluate_verified_tree(
        bounded_rules, facts, get_actual_value,
        set(scholarship['source_ids']) | {source_id})
    if output.get('reasoning_engine') != 'swi_prolog':
        raise RuntimeError('NUS initial policy result requires SWI-Prolog')
    raw = output.get('status')
    if raw not in LABELS or not isinstance(output.get('conditions'), list) \
            or len(output['conditions']) != len(bounded_rules):
        raise RuntimeError('NUS bounded initial result lacks an intact Prolog explanation')
    from .scholarship_followup_service import bounded_prolog_unresolved_inputs
    unresolved = bounded_prolog_unresolved_inputs(bounded_rules, output['conditions'])
    return {
        **default,
        'status': LABELS[raw], 'prolog_status': raw,
        'evaluation_performed': True, 'reasoning_engine': 'swi_prolog',
        'conditions': output['conditions'],
        'prolog_unresolved_inputs': unresolved,
        'selected_programme_id': selected,
        'checked_requirement_count': len(bounded_rules),
        'source_ids': list(dict.fromkeys([*scholarship['source_ids'], source_id])),
        'programme_condition_source_id': source_id,
        'reason': 'released_only_NUS_initial_academic_conditions_for_verified_Computing_PhD',
        'notice': 'Initial academic scholarship conditions only. Admission documentation, '
                  'competitive selection, programme acceptance and award remain separate. '
                  'An unverified official honours-equivalence claim remains UNKNOWN.',
    }
