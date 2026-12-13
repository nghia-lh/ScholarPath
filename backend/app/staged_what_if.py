"""Evidence-scoped What-if for the verified catalog.

Both scenarios are evaluated independently by the existing SWI-Prolog staged
preview. This module compares returned labels; it never infers eligibility,
changes policy, or turns a staged result into a final scholarship decision.
"""
from __future__ import annotations

from typing import Any

from .verified_partial_preview import PartialPreviewError, compare_student_to_staged_catalog
from .fact_identity import changed_profile_fields

STAGED_STATUSES = frozenset({'satisfied', 'violated', 'unknown'})


def _staged_status(row: dict[str, Any]) -> str | None:
    if row.get('overall_scholarship_eligibility') != 'unknown' or row.get('eligibility_automation_activated') is not False:
        raise PartialPreviewError('What-if input violates the overall eligibility safety gate')
    if row.get('status') != 'partial_prolog_preview':
        return None
    result = row.get('staged_requirements_result')
    if not isinstance(result, dict) or result.get('reasoning_engine') != 'swi_prolog':
        raise PartialPreviewError('What-if requires actual SWI-Prolog staged results')
    status = result.get('status')
    if status not in STAGED_STATUSES:
        raise PartialPreviewError('Unrecognized SWI-Prolog staged status')
    # Oxford has a verified course-specific deadline and degree. The generic
    # scheme self-report can be SATISFIED while the selected course is unknown
    # or its deadline is VIOLATED. A what-if must use the preferred scoped
    # Prolog route result, NEVER the generic staged summary for Oxford.
    if row.get('scholarship_id') == 'oxford_clarendon_scholarship':
        presentation = row.get('initial_preview_presentation')
        route = row.get('verified_course_initial_scope_preview')
        if not isinstance(presentation, dict) or not isinstance(route, dict):
            raise PartialPreviewError('Oxford what-if requires verified course presentation')
        preferred = presentation.get('preferred_status')
        if (presentation.get('preferred_result_key') != 'verified_course_initial_scope_preview'
                or preferred not in STAGED_STATUSES
                or preferred != route.get('status')
                or route.get('overall_scholarship_eligibility') != 'unknown'
                or route.get('eligibility_automation_activated') is not False):
            raise PartialPreviewError('Unsafe Oxford course what-if presentation')
        if preferred != 'unknown' and (route.get('reasoning_engine') != 'swi_prolog'
                or route.get('reason') != 'verified_course_initial_rule_tree_evaluated_by_prolog'):
            raise PartialPreviewError('Oxford course what-if needs SWI-Prolog route result')
        return preferred
    return status


def compare_staged_what_if(
    baseline: dict[str, Any], scenario: dict[str, Any],
    scholarship_id: str | None = None,
) -> dict[str, Any]:
    """Compare a user's two explicit profiles without making scholarship decisions.

    The caller chooses changes: no GPA conversions, thresholds, counterfactual
    modifications or claimed improvements are inferred by Python.
    """
    if not isinstance(baseline, dict) or not isinstance(scenario, dict):
        raise PartialPreviewError('baseline and scenario must be JSON objects')
    changed = changed_profile_fields(baseline, scenario)
    if not changed:
        raise PartialPreviewError('Scenario must modify at least one profile field')
    if len(changed) > 10:
        raise PartialPreviewError('Change at most 10 profile fields per scenario')
    before = compare_student_to_staged_catalog(baseline, scholarship_id)
    after = compare_student_to_staged_catalog(scenario, scholarship_id)
    for response in (before, after):
        if (response.get('scope') != 'staged_subset_only_NOT_overall_eligibility'
                or response.get('overall_scholarship_eligibility') != 'unknown'
                or response.get('eligibility_automation_activated') is not False):
            raise PartialPreviewError('What-if received a non-staged response')
    before_rows = before.get('results')
    after_rows = after.get('results')
    if not isinstance(before_rows, list) or not isinstance(after_rows, list):
        raise PartialPreviewError('What-if requires both complete scenario results')
    before_ids = [row.get('scholarship_id') for row in before_rows]
    after_ids = [row.get('scholarship_id') for row in after_rows]
    if (before_ids != after_ids or len(before_ids) != len(set(before_ids))
            or len(before_ids) != before.get('selected_count')
            or len(after_ids) != after.get('selected_count')
            or before.get('catalog_count') != after.get('catalog_count')):
        raise PartialPreviewError('What-if scenario catalog results differ')
    entries = []
    for a, b in zip(before_rows, after_rows):
        old, new = _staged_status(a), _staged_status(b)
        # Rule provenance is invariant under a profile-only what-if.
        if (a.get('staged_requirement_count') != b.get('staged_requirement_count')
                or a.get('status') != b.get('status')
                or a.get('source_trace') != b.get('source_trace')
                or a.get('unresolved_mandatory_requirements') != b.get('unresolved_mandatory_requirements')
                or a.get('missing_attestations') != b.get('missing_attestations')):
            raise PartialPreviewError('What-if scenarios have different staged policy scopes')
        entries.append({
            'scholarship_id': a['scholarship_id'],
            'baseline_staged_status': old,
            'scenario_staged_status': new,
            'staged_status_changed': old != new,
            'baseline_unresolved_inputs': a.get('unresolved_staged_inputs'),
            'scenario_unresolved_inputs': b.get('unresolved_staged_inputs'),
            'staged_requirement_count': a.get('staged_requirement_count', 0),
            'comparison_basis': (
                'verified_course_initial_scope_preview'
                if a.get('scholarship_id') == 'oxford_clarendon_scholarship'
                else 'staged_requirements_result'
            ),
            'overall_scholarship_eligibility': 'unknown',
            'eligibility_automation_activated': False,
        })
    return {
        'scope': 'staged_what_if_only_NOT_overall_eligibility',
        'changed_profile_fields': changed,
        'catalog_count': before['catalog_count'],
        'selected_count': len(entries),
        'changed_staged_status_count': sum(item['staged_status_changed'] for item in entries),
        'results': entries,
        'overall_scholarship_eligibility': 'unknown',
        'eligibility_automation_activated': False,
        'notice': ('Status differences are SWI-Prolog results for reviewed staged subsets '
                   'only. They are NOT scholarship eligibility, admission or funding decisions.'),
    }


# The exact evidence-scope exclusions already supported by profile screening.
_SCOPE_EXCLUSIONS = frozenset({
    'out_of_reviewed_degree_route_scope', 'out_of_reviewed_application_cycle_scope',
    'out_of_reviewed_scholarship_policy_scope',
})


class ScopedWhatIfError(PartialPreviewError):
    """A legitimate scope exclusion, not an engine failure or verdict."""
    def __init__(self, row):
        super().__init__('What-if comparison outside the reviewed policy scope; no eligibility change can be established.')
        self.row = row


def _verified_comparison_side(result, sid):
    if result.get('target_id') != sid:
        raise PartialPreviewError('What-if result target mismatch')
    audit = result.get('evidence_audit') or {}
    status, conditions = result.get('status'), result.get('conditions')
    if (result.get('evaluation_performed') is True and result.get('reasoning_engine') == 'swi_prolog'
            and status in STAGED_STATUSES and audit.get('evidence_status') == 'ready'
            and isinstance(conditions, list) and conditions):
        return {'prolog_status': status, 'conditions': conditions, 'scope_exclusion': None}
    if (result.get('evaluation_performed') is False and result.get('reasoning_engine') == 'not_evaluated'
            and status == 'unknown' and conditions == [] and audit.get('evidence_status') in _SCOPE_EXCLUSIONS):
        return {'prolog_status': None, 'conditions': [], 'scope_exclusion': audit['evidence_status']}
    raise PartialPreviewError('What-if requires two evidence-ready SWI-Prolog evaluations or explicit reviewed-scope exclusions')


def _valid_scope_comparison(row):
    if row.get('comparison_performed') is not False or row.get('eligibility_changed') is not False:
        return False
    evaluated = 0
    for side in ('baseline', 'scenario'):
        status, conditions, exclusion = (row.get(f'{side}_{key}') for key in ('prolog_status', 'conditions', 'scope_exclusion'))
        if status is None and conditions == [] and exclusion in _SCOPE_EXCLUSIONS:
            continue
        if status in STAGED_STATUSES and isinstance(conditions, list) and conditions and exclusion is None:
            evaluated += 1
        else:
            return False
    return evaluated < 2 and row.get('reasoning_engine') == ('mixed' if evaluated else 'not_evaluated')


def compare_verified_what_if(
    baseline: dict[str, Any], scenario: dict[str, Any], scholarship_id: str,
) -> dict[str, Any]:
    """Compare source-released *eligibility* by running SWI-Prolog twice.

    Unlike staged What-if, this endpoint accepts ONLY a catalog scholarship
    which has passed the actual four source review gates and has activated
    reviewed rules. Award selection/acceptance remains outside eligibility.
    Python compares Prolog statuses; it does not judge applicant criteria.
    """
    from . import verified_catalog
    from .verified_evaluation_service import evaluate_documented_target

    if not isinstance(baseline, dict) or not isinstance(scenario, dict):
        raise PartialPreviewError("Both profiles must be objects")
    if not isinstance(scholarship_id, str) or not scholarship_id.strip():
        raise PartialPreviewError("Scholarship ID is required")
    changed = changed_profile_fields(baseline, scenario)
    if not changed or len(changed) > 10:
        raise PartialPreviewError("Change between 1 and 10 profile fields")

    catalog = verified_catalog.get_verified_scholarships()
    matches = [row for row in catalog if row.get('id') == scholarship_id]
    if len(matches) != 1:
        raise PartialPreviewError("Unknown or duplicated scholarship ID")
    target = matches[0]
    verification = target.get('verification') or {}
    if (verification.get('requirements_complete') is not True
            or verification.get('eligibility_automation_ready') is not True):
        raise PartialPreviewError("This scholarship is not released for verified eligibility")
    sources = verified_catalog.get_verified_sources()
    before = evaluate_documented_target(target, baseline, 'scholarship', sources=sources)
    after = evaluate_documented_target(target, scenario, 'scholarship', sources=sources)
    a, b = (_verified_comparison_side(result, scholarship_id) for result in (before, after))
    if a['scope_exclusion'] or b['scope_exclusion']:
        # Preserve any real evaluated side, but never count an unevaluated
        # side as a Prolog UNKNOWN or an eligibility transition.
        raise ScopedWhatIfError({
            'scope': 'released_published_initial_eligibility_NOT_award_selection',
            'scholarship_id': scholarship_id,
            'changed_profile_fields': changed,
            **{f'{side}_{key}': value for side, snapshot in (('baseline', a), ('scenario', b)) for key, value in snapshot.items()},
            'comparison_performed': False, 'eligibility_changed': False,
            'reasoning_engine': 'mixed' if a['prolog_status'] is not None or b['prolog_status'] is not None else 'not_evaluated',
            'award_selection_guaranteed': False, 'availability_checked': False,
        })
    return {
        'scope': 'released_published_initial_eligibility_NOT_award_selection',
        'scholarship_id': scholarship_id,
        'changed_profile_fields': changed,
        'baseline_prolog_status': before['status'],
        'scenario_prolog_status': after['status'],
        'eligibility_changed': before['status'] != after['status'],
        'baseline_conditions': before['conditions'],
        'scenario_conditions': after['conditions'],
        'reasoning_engine': 'swi_prolog',
        'applicant_offer_or_award_verified': False,
        'award_selection_guaranteed': False,
        'availability_checked': False,
        'note': 'Both eligibility statuses come from SWI-Prolog. Assessment uses applicant-declared facts; no document upload or authentication is required by ScholarPath. A positive eligibility result does not imply a scholarship award.',
    }


def research_publication_comparison(baseline: dict, scenario: dict) -> dict | None:
    """Describe changed self-reported outputs, never calculate award merit."""
    from .fact_identity import same_json_fact
    from .research_profile import publication_counts
    from .profile_evaluator import declared_target_degree
    from .scholarship_academic_readiness import TIPS_ID, TIPS_URL, RESEARCH_AWARDS, _trusted
    from .verified_catalog import get_verified_sources
    if same_json_fact(baseline.get('research_papers'), scenario.get('research_papers')):
        return None
    if not any(declared_target_degree(p) in ('phd', 'research_master') for p in (baseline, scenario)):
        return None
    if not _trusted(TIPS_ID, TIPS_URL, get_verified_sources()):
        return None
    return {'scope': 'self_reported_research_outputs_NOT_selection_score',
            'scholarship_ids': sorted(RESEARCH_AWARDS), 'source_id': TIPS_ID, 'source_url': TIPS_URL,
            'baseline_counts': publication_counts(baseline), 'scenario_counts': publication_counts(scenario),
            'selection_determined': False, 'eligibility_inferred_from_counts': False}


def compare_final_mvp_what_if(baseline: dict, scenario: dict) -> dict:
    """Compare the frozen ten published policies using the existing Prolog evaluator.

    Keep all ten rows. Only explicit evidence-scope exclusions may be
    non-comparable; actual evaluation failures must still fail closed.
    """
    from .verified_catalog import final_submission_ids
    ids = final_submission_ids()
    rows = []
    for sid in ids:
        try:
            row = compare_verified_what_if(baseline, scenario, sid)
        except ScopedWhatIfError as exc:
            row = exc.row
        rows.append(row)
    for sid, row in zip(ids, rows):
        if (row.get('scholarship_id') != sid
                or row.get('scope') != 'released_published_initial_eligibility_NOT_award_selection'
                or row.get('award_selection_guaranteed') is not False
                or row.get('availability_checked') is not False):
            raise RuntimeError('Final What-if requires complete evidence-ready SWI-Prolog results')
        if row.get('comparison_performed') is False:
            valid = _valid_scope_comparison(row)
        else:
            valid = (row.get('reasoning_engine') == 'swi_prolog'
                     and row.get('baseline_prolog_status') in STAGED_STATUSES
                     and row.get('scenario_prolog_status') in STAGED_STATUSES
                     and row.get('eligibility_changed') == (row.get('baseline_prolog_status') != row.get('scenario_prolog_status'))
                     and isinstance(row.get('baseline_conditions'), list) and bool(row['baseline_conditions'])
                     and isinstance(row.get('scenario_conditions'), list) and bool(row['scenario_conditions']))
        if not valid:
            raise RuntimeError('Final What-if requires complete evidence-ready SWI-Prolog results or explicit reviewed-scope exclusions')
    compared_count = sum(row.get('comparison_performed') is not False for row in rows)
    from .scholarship_academic_readiness import compare_programme_language
    language = compare_programme_language(baseline, scenario)
    return {'scope': 'final_10_published_initial_eligibility_what_if_NOT_award_selection',
            'programme_language_comparisons': language,
            'research_publication_comparison': research_publication_comparison(baseline, scenario),
            'reasoning_engine': 'swi_prolog' if compared_count == len(ids) else 'mixed', 'scholarship_ids': ids,
            'compared_count': compared_count, 'scope_excluded_count': len(ids) - compared_count,
            'results': rows, 'changed_count': sum(row['eligibility_changed'] for row in rows),
            'availability_checked': False, 'award_selection_guaranteed': False}


def compare_bounded_what_if(baseline: dict, scenario: dict, scholarship_id: str) -> dict:
    """Compare the same signed research screens used by Analyze Profile.

    A publication-scope rejection is not a Prolog verdict. Preserve it as
    not_evaluated/unknown, and never promote a scoped result to catalog eligibility.
    """
    from .oxford_bounded_initial_release import SID, evaluate_oxford_bounded_initial
    from .nus_bounded_initial_release import POLICIES as NUS, evaluate_nus_bounded_initial
    from .research_it_2027_initial_release import POLICIES as AU, evaluate_research_it_bounded_initial
    if not isinstance(baseline, dict) or not isinstance(scenario, dict):
        raise PartialPreviewError('Both profiles must be objects')
    if not isinstance(scholarship_id, str):
        raise PartialPreviewError('Scholarship ID is required')
    changed = changed_profile_fields(baseline, scenario)
    if not 1 <= len(changed) <= 10:
        raise PartialPreviewError('Change between 1 and 10 profile fields')
    if scholarship_id == SID:
        evaluate = evaluate_oxford_bounded_initial
    elif scholarship_id in NUS:
        evaluate = lambda p: evaluate_nus_bounded_initial(scholarship_id, p)
    elif scholarship_id in AU:
        evaluate = lambda p: evaluate_research_it_bounded_initial(scholarship_id, p)
    else:
        raise PartialPreviewError('No signed bounded research policy for this scholarship')
    labels = {'satisfied': 'eligible', 'violated': 'ineligible', 'unknown': 'unknown'}
    def screen(profile):
        r = evaluate(profile)
        if (r.get('scholarship_id') != scholarship_id or r.get('catalog_wide_release') is not False
                or r.get('overall_catalog_scholarship_eligibility') != 'unknown'
                or r.get('award_received') != 'not_determined'
                or r.get('application_availability_checked') is not False):
            raise RuntimeError('Unsafe bounded policy response')
        performed = r.get('evaluation_performed')
        raw = r.get('prolog_status')
        conditions = r.get('conditions')
        if performed is True:
            if (r.get('reasoning_engine') != 'swi_prolog' or raw not in labels
                    or labels[raw] != r.get('status') or not isinstance(conditions, list) or not conditions):
                raise RuntimeError('Bounded What-if requires intact SWI-Prolog results')
        elif (performed is not False or r.get('reasoning_engine') != 'not_evaluated'
              or r.get('status') != 'unknown' or raw is not None or conditions != []):
            raise RuntimeError('Scope rejection cannot publish a Prolog verdict')
        return {k: r.get(k) for k in ('status', 'prolog_status', 'evaluation_performed',
                'reasoning_engine', 'conditions', 'reason', 'entry_cycle', 'selected_programme_id',
                'selected_course_code', 'source_ids')}
    before, after = screen(baseline), screen(scenario)
    if before['entry_cycle'] != after['entry_cycle']:
        raise RuntimeError('Bounded policy cycle changed')
    return {'scope': 'bounded_reviewed_research_what_if_NOT_catalog_eligibility',
            'scholarship_id': scholarship_id, 'changed_profile_fields': changed,
            'baseline': before, 'scenario': after,
            'screen_status_changed': before['status'] != after['status'],
            'catalog_wide_release': False, 'overall_catalog_scholarship_eligibility': 'unknown',
            'award_received': 'not_determined', 'application_availability_checked': False}
