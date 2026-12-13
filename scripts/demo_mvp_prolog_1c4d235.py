"""Show actual SWI-Prolog preliminary decisions for the existing 15 MVP awards.

No LLM or Python eligibility. Use --profile with a JSON object to model a
student; default empty profile produces honest UNKNOWN values, not guesses.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from shutil import which

from backend.app.all_scholarships_service import screen_focused_mvp
from backend.app.nus_bounded_initial_release import evaluate_nus_bounded_initial
from backend.app.oxford_bounded_initial_release import evaluate_oxford_bounded_initial
from backend.app.research_it_2027_initial_release import (
    MONASH, MELBOURNE, POLICIES as RESEARCH_POLICIES, MASTER_ROUTES,
    evaluate_research_it_bounded_initial,
)


def assert_mvp_prolog_provenance(result: dict) -> None:
    """Audit real Prolog result shape without deriving any eligibility in Python."""
    if result.get('screened_count') != 15:
        raise RuntimeError('Unexpected 4+4+7 MVP scope')
    full_count = result.get('released_catalog_wide_initial_policies_count')
    bounded_count = result.get('released_bounded_initial_policies_count')
    signoffs = result.get('bounded_releases')
    if (not isinstance(full_count, int) or isinstance(full_count, bool)
            or not isinstance(bounded_count, int) or isinstance(bounded_count, bool)
            or full_count < 0 or bounded_count < 0
            or full_count + bounded_count != 15
            or result.get('released_initial_policy_scopes_count') != 15
            or not isinstance(signoffs, list) or len(signoffs) != bounded_count):
        raise RuntimeError('Unexpected reviewed release counts / disjoint policy scopes')
    rows = result.get('results')
    if not isinstance(rows, list) or len(rows) != 15:
        raise RuntimeError('MVP must return 15 individual results')
    row_ids = [r.get('target_id') for r in rows]
    if len(set(row_ids)) != 15:
        raise RuntimeError('Duplicate or missing scholarship result IDs')
    bounded_ids = [scope.get('scholarship_id') for scope in signoffs]
    if len(set(bounded_ids)) != bounded_count or any(sid not in row_ids for sid in bounded_ids):
        raise RuntimeError('Duplicate or unknown bounded scope')
    for row in rows:
        evaluated = row.get('evaluation_performed') is True
        if evaluated:
            if (row.get('reasoning_engine') != 'swi_prolog'
                    or not isinstance(row.get('conditions'), list)
                    or not row['conditions']):
                raise RuntimeError('Released scholarship missing Prolog provenance/explanation')
        elif row.get('status') != 'unknown':
            raise RuntimeError('Non-evaluated scholarship must remain UNKNOWN')
        scoped = row.get('bounded_initial_scheme_eligibility')
        if row.get('target_id') in bounded_ids and scoped is None:
            raise RuntimeError('Missing bounded result for signed-off scholarship')
        if row.get('target_id') not in bounded_ids and scoped is not None:
            raise RuntimeError('Bounded result leaked into catalog-wide release')
        if scoped is None:
            continue
        if (row.get('status') != 'unknown' or evaluated
                or scoped.get('catalog_wide_release') is not False):
            raise RuntimeError('Bounded result leaked into catalog-wide eligibility')
        if scoped.get('evaluation_performed') is True:
            if (scoped.get('reasoning_engine') != 'swi_prolog'
                    or scoped.get('status') not in ('eligible', 'ineligible', 'unknown')
                    or not isinstance(scoped.get('conditions'), list)
                    or not scoped['conditions']):
                raise RuntimeError('Bounded Prolog evaluation missing explanation')
        elif (scoped.get('status') != 'unknown'
              or scoped.get('reasoning_engine') != 'not_evaluated'):
            raise RuntimeError('Out-of-scope bounded result must remain UNKNOWN')


def run_nus_acceptance(allowed_ids: set[str] | None = None) -> list[dict]:
    """Real SWI-Prolog TRUE/FALSE/UNKNOWN acceptance, not Python eligibility."""
    base = {'nationality': 'Vietnam', 'is_international_student': True, 'degree_level': 'phd',
            'nus_entry_cycle': '2026/27',
            'selected_verified_programme_id': 'nus_computing_phd_computer_science_2026_27'}
    fields = {
        'nus_research_scholarship': 'has_nus_research_upper_honours_or_equivalent',
        'nus_asean_research_scholarship': 'has_nus_asean_official_upper_honours_or_equivalent',
    }
    rows = []
    for sid, field in fields.items():
        if allowed_ids is not None and sid not in allowed_ids:
            continue
        for value, expected in ((True, 'eligible'), (False, 'ineligible'), (None, 'unknown')):
            profile = dict(base)
            if value is not None:
                profile[field] = value
            outcome = evaluate_nus_bounded_initial(sid, profile)
            if (outcome.get('status') != expected
                    or outcome.get('reasoning_engine') != 'swi_prolog'
                    or outcome.get('evaluation_performed') is not True
                    or not isinstance(outcome.get('conditions'), list)
                    or not outcome['conditions']
                    or outcome.get('catalog_wide_release') is not False
                    or outcome.get('overall_catalog_scholarship_eligibility') != 'unknown'):
                raise RuntimeError(f'NUS Prolog acceptance failed for {sid}, official equivalence={value!r}')
            rows.append({'scholarship_id': sid, 'official_equivalence': value,
                         'expected': expected, 'actual': outcome['status'],
                         'reasoning_engine': 'swi_prolog',
                         'explanation_nodes': len(outcome['conditions']),
                         'catalog_wide_release': False})
    return rows


def run_remaining_research_acceptance(allowed_ids: set[str] | None = None) -> list[dict]:
    """Exercise Oxford + both Australian restricted policies via real SWI-Prolog.

    These prove three-valued initial prerequisites only, not scheme-wide
    eligibility, admission, award, or exhaustive funding.
    """
    oxford = {
        'oxford_entry_cycle': '2027/28',
        'preferred_course_code': 'RD_CN1',
        'degree_level': 'phd',
        'has_deferred_graduate_offer': False,
        'is_continuing_same_degree': False,
        'oxford_application_submitted_at': '2026-12-01T10:00:00Z',
    }
    cases = [
        ('oxford_clarendon_scholarship', oxford, 'eligible'),
        ('oxford_clarendon_scholarship', {**oxford, 'has_deferred_graduate_offer': True}, 'ineligible'),
        ('oxford_clarendon_scholarship', {**oxford, 'oxford_application_submitted_at': None}, 'unknown'),
    ]
    for sid, field in ((MONASH, 'meets_monash_mgs_english_proficiency'),
                       (MELBOURNE, 'has_applied_for_melbourne_research_degree')):
        base = {
            'nationality': 'Vietnam', 'is_international_student': True, 'degree_level': 'phd',
            'research_entry_cycle': '2027',
            'selected_verified_programme_id': RESEARCH_POLICIES[sid]['programme_id'],
            'research_study_mode': 'full_time',
            'research_campus': RESEARCH_POLICIES[sid]['course_campus'],
            'is_currently_enrolled_research': False,
            'is_deferred_research': False,
        }
        if sid == MELBOURNE:
            base['meets_melbourne_research_course_entry_requirements'] = True
        for fact, expected in ((True, 'eligible'), (False, 'ineligible'), (None, 'unknown')):
            updated = dict(base)
            if fact is not None:
                updated[field] = fact
            cases.append((sid, updated, expected))
    # The two new MPhil routes reuse the reviewed tree; acceptance profiles are fictional.
    for sid, field in ((MONASH, 'meets_monash_mgs_english_proficiency'),
                       (MELBOURNE, 'has_applied_for_melbourne_research_degree')):
        route = MASTER_ROUTES[sid]
        base = {'nationality': 'Vietnam', 'is_international_student': True,
                'degree_level': 'research_master', 'research_entry_cycle': '2027',
                'selected_verified_programme_id': route['programme_id'],
                'research_study_mode': 'full_time', 'research_campus': route['course_campus'],
                'is_currently_enrolled_research': False, 'is_deferred_research': False}
        if sid == MONASH:
            base['is_monash_mgs_research_at_australian_campus'] = True
        else:
            base['meets_melbourne_research_course_entry_requirements'] = True
        for fact, expected in ((True, 'eligible'), (False, 'ineligible'), (None, 'unknown')):
            cases.append((sid, {**base, field: fact}, expected))
    checked = []
    for sid, profile, expected in cases:
        if allowed_ids is not None and sid not in allowed_ids:
            continue
        actual = (evaluate_oxford_bounded_initial(profile) if sid == 'oxford_clarendon_scholarship'
                  else evaluate_research_it_bounded_initial(sid, profile))
        if (actual.get('status') != expected
                or actual.get('reasoning_engine') != 'swi_prolog'
                or actual.get('evaluation_performed') is not True
                or not actual.get('conditions')
                or actual.get('overall_catalog_scholarship_eligibility') != 'unknown'
                or actual.get('catalog_wide_release') is not False
                or actual.get('award_received') != 'not_determined'):
            raise RuntimeError(f'Prolog Research acceptance failed: {sid}, expected {expected}')
        checked.append({
            'scholarship_id': sid, 'expected': expected, 'actual': actual['status'],
            'degree_level': profile['degree_level'],
            'selected_programme_id': actual.get('selected_programme_id'),
            'reasoning_engine': 'swi_prolog', 'explanation_nodes': len(actual['conditions']),
            'catalog_wide_release': False,
        })
    return checked


# Explicit fictional counterexamples for the reviewed degree rules. These are
# acceptance expectations, never a runtime eligibility classifier.
CATALOG_WRONG_DEGREE = {
    'monash_international_merit_undergraduate': 'phd',
    'griffith_vice_chancellor_international': 'phd',
    'unsw_international_student_award': 'phd',
    'deakin_international_excellence': 'phd',
    'unsw_international_scientia_coursework': 'phd',
    'griffith_international_academic_merit': 'phd',
    'bristol_think_big_scholarship': 'phd',
    'maastricht_nl_high_potential_scholarship': 'phd',
    'griffith_guiprs': 'bachelor',
    'griffith_guprs': 'bachelor',
}


def catalog_acceptance_cases():
    """Independent fictional profiles, reusing the already reviewed truth tables.

    Each released award has a complete positive case, missing and wrong-degree
    cases, and a realistic mandatory-condition counterexample. No profiles
    are constructed by reading expected values out of the eligibility tree.
    """
    from copy import deepcopy
    from scripts.demo_prolog_dss import example_profile
    cases = []
    for sid, degree in CATALOG_WRONG_DEGREE.items():
        cases.extend([(sid, 'missing_facts', {}, 'unknown'),
                      (sid, 'wrong_degree', {'degree_level': degree}, 'violated')])

    def add(sid, profile, path, bad, *, alternative=None):
        cases.append((sid, 'positive', deepcopy(profile), 'satisfied'))
        for label, value, status in (('mandatory_counterexample', bad, 'violated'),
                                      ('missing_mandatory_fact', None, 'unknown')):
            changed = deepcopy(profile)
            obj = changed
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = value
            cases.append((sid, label, changed, status))
        if alternative is not None:
            cases.append((sid, 'documented_alternative', alternative, 'satisfied'))

    add('monash_international_merit_undergraduate', example_profile(),
        ('institutional_claims','monash_merit','has_monash_merit_unconditional_offer'), False)
    griffith = {'degree_level':'bachelor', 'nationality':'Vietnam', 'gpa':6.5, 'gpa_scale':'7.0',
                'is_full_time_study':True, 'is_international_fee_paying':True,
                'meets_programme_entry_requirements':True, 'griffith_commencement_intake':'2027-T1',
                'is_griffith_excluded_programme':False, 'has_programme_offer_by_deadline':True,
                'is_new_commencing_student':True,
                'institutional_claims':{'griffith':{'has_griffith_vc_au_nz_citizenship':False}}}
    add('griffith_vice_chancellor_international', griffith, ('gpa',), 5.9)
    merit = {**griffith, 'degree_level':'master_coursework', 'gpa':4.8,
             'institutional_claims':{'griffith':{'griffith_international_academic_merit':False}}}
    add('griffith_international_academic_merit', merit, ('gpa',), 4.4)
    deakin = {'degree_level':'bachelor','nationality':'Vietnam','gpa':75,'gpa_scale':'100',
              'institutional_claims':{'deakin_excellence':{
                  'is_deakin_excellence_new_international_student':True,
                  'meets_deakin_excellence_programme_entry_requirements':True,
                  'is_deakin_excellence_health_quota_programme':False,
                  'is_deakin_excellence_resident_in_home_country':None}}}
    add('deakin_international_excellence', deakin, ('gpa',), 74)
    isa = {'degree_level':'bachelor','nationality':'Vietnam','is_full_time_study':True,
           'institutional_claims':{'unsw':{
               'has_unsw_isa_eligible_country_citizenship':True,
               'is_unsw_international_student':True,
               'is_unsw_isa_eligible_2026_2027_start':True,
               'is_unsw_isa_new_eligible_study_route':True,
               'is_unsw_isa_not_current_student':True,
               'has_unsw_isa_completed_undergrad_to_postgrad':False,
               'has_unsw_isa_tuition_payable_to_unsw':True,
               'has_unsw_isa_qualifying_admission_offer':True,
               'has_unsw_isa_personal_statement_within_500_words':True}}}
    isa_alt=deepcopy(isa); isa_alt['degree_level']='master_coursework'
    isa_alt['institutional_claims']['unsw'].update(is_unsw_isa_not_current_student=False,has_unsw_isa_completed_undergrad_to_postgrad=True)
    add('unsw_international_student_award', isa,
        ('institutional_claims','unsw','has_unsw_isa_qualifying_admission_offer'), False, alternative=isa_alt)
    scientia = {'degree_level':'master_coursework','nationality':'Vietnam','is_full_time_study':True,
                'institutional_claims':{'unsw':{'is_unsw_international_student':True,
                    'is_unsw_scientia_term1_2027_eligible_route':True,
                    'has_unsw_scientia_offer_by_2026_10_30':True,
                    'is_unsw_scientia_pending_year12_or_uac_applicant':False}}}
    add('unsw_international_scientia_coursework', scientia,
        ('institutional_claims','unsw','has_unsw_scientia_offer_by_2026_10_30'), False)
    bristol = {'degree_level':'master_coursework','is_full_time_study':True,'has_applied_to_eligible_programme':True,
               'institutional_claims':{'bristol':{'is_international_fee_paying':True,
                   'meets_programme_entry_requirements':True,'is_bristol_in_person_programme':True,
                   'has_bristol_offer_by_2027_04_08':True,'is_bristol_september_2027_entry':True,
                   'has_bristol_external_full_tuition_funding':False,'has_multiple_bristol_study_offers':False}}}
    add('bristol_think_big_scholarship', bristol,
        ('institutional_claims','bristol','has_bristol_offer_by_2027_04_08'), False)
    maastricht = {'degree_level':'master_coursework','gpa':3.5,'gpa_scale':'4.0',
                  'institutional_claims':{'maastricht_2027':{
                      'is_maastricht_2027_non_excluded_nationality':True,
                      'has_maastricht_2027_no_excluded_dual_citizenship':True,
                      'is_maastricht_2027_participating_full_time_master':True,
                      'has_maastricht_2027_no_dutch_degree_enrolment':True,
                      'is_maastricht_2027_35_or_younger_on_sept_1':True,
                      'maastricht_2027_programme':'MSc Health and Digital Transformation',
                      'has_maastricht_2027_met_specific_programme_admission_requirements':True,
                      'has_maastricht_2027_ambassador_commitment':True}}}
    add('maastricht_nl_high_potential_scholarship', maastricht, ('gpa',), 2.9)
    sid = 'griffith_guiprs'
    claims = dict.fromkeys(('is_guiprs_2027_non_domestic_student',
                            'has_guiprs_2027_eligible_hdr_enrolment',
                            'has_guiprs_2027_honours_2a_or_equivalent',
                            'has_guiprs_2027_within_two_applications_five_years'), True)
    guiprs = {'degree_level':'research_master','institutional_claims':{sid:claims}}
    add(sid, guiprs, ('institutional_claims',sid,'has_guiprs_2027_within_two_applications_five_years'), False)
    direct = deepcopy(guiprs); direct['institutional_claims'][sid].pop('has_guiprs_2027_honours_2a_or_equivalent')
    direct['academic_history']=[{'degree_level':'bachelor','status':'completed','award_country':'Australia',
                                 'australian_aqf8_honours':True,'honours_classification':'Class IIA'}]
    cases.append((sid,'structured_honours',direct,'satisfied'))
    conflict=deepcopy(direct); conflict['institutional_claims'][sid]['has_guiprs_2027_honours_2a_or_equivalent']=False
    cases.append((sid,'structured_honours_conflict',conflict,'unknown'))
    sid='griffith_guprs'
    guprs={'degree_level':'phd','institutional_claims':{sid:{
        'has_guprs_2027_eligible_hdr_entry_or_enrolment':True,
        'has_guprs_2027_first_class_honours':True,
        'has_guprs_2027_significant_research_masters':False,
        'has_guprs_2027_dean_approved_equivalent_research':False,
        'has_guprs_2027_no_same_or_higher_degree_conflict':True,
        'has_guprs_2027_no_prior_candidature_credit_request':True,
        'has_guprs_2027_prior_candidature_within_limit':False,
        'has_guprs_2027_no_previous_equivalent_award':True,
        'has_guprs_2027_prior_award_terminated_within_six_months':False,
        'has_guprs_2027_prior_award_for_lower_degree':False,
        'has_guprs_2027_prior_award_transfer_application':False,
        'has_guprs_2027_no_recent_australia_award':True,
        'has_guprs_2027_dfat_approval':False,
        'has_guprs_2027_within_two_applications_five_years':True}}}
    alt=deepcopy(guprs); alt['institutional_claims'][sid].update(has_guprs_2027_first_class_honours=False,has_guprs_2027_significant_research_masters=True)
    add(sid,guprs,('institutional_claims',sid,'has_guprs_2027_within_two_applications_five_years'),False,alternative=alt)
    direct=deepcopy(guprs); direct['institutional_claims'][sid].pop('has_guprs_2027_first_class_honours')
    direct['academic_history']=[{'degree_level':'bachelor','status':'completed','award_country':'Australia',
                                 'australian_aqf8_honours':True,'honours_classification':'Class I'}]
    cases.append((sid,'structured_honours',direct,'satisfied'))
    lower=deepcopy(direct); lower['academic_history'][0]['honours_classification']='Class IIA'
    cases.append((sid,'structured_honours_not_first_class',lower,'unknown'))
    return cases


def explanation_leaves(nodes):
    for node in nodes:
        if node.get('field') == 'rule_group':
            yield from explanation_leaves(node.get('children', []))
        else:
            yield node


def run_catalog_acceptance(released_ids: set[str]) -> list[dict]:
    """Run actual evidence-gated decisions, with fixed independent expectations."""
    from backend.app import verified_catalog
    from backend.app.verified_evaluation_service import evaluate_documented_target
    catalog = {a['id']: a for a in verified_catalog.get_verified_scholarships()}
    sources = verified_catalog.get_verified_sources()
    trusted = {s['id'] for s in sources}
    checked = []
    for sid, case, profile, expected in catalog_acceptance_cases():
        if sid not in released_ids:
            continue
        out = evaluate_documented_target(catalog[sid], profile, 'scholarship', sources=sources)
        leaves = list(explanation_leaves(out.get('conditions') or []))
        if (out.get('target_id') != sid or out.get('status') != expected
                or out.get('reasoning_engine') != 'swi_prolog'
                or out.get('evaluation_performed') is not True
                or out.get('evidence_audit', {}).get('evidence_status') != 'ready'
                or out.get('availability_checked') is not False
                or not leaves or any(not leaf.get('source_ids')
                    or not set(leaf['source_ids']) <= trusted for leaf in leaves)):
            raise RuntimeError(f'Catalog Prolog acceptance failed: {sid}/{case}, expected {expected}, actual {out.get("status")}')
        checked.append({'scholarship_id': sid, 'case': case, 'expected': expected,
                        'actual': out['status'], 'reasoning_engine': 'swi_prolog',
                        'catalog_wide_release': True, 'conditions': out['conditions'],
                        'availability_checked': False})
    return checked


def run_final_api_acceptance() -> dict:
    """Exercise production API + SWI-Prolog, never mocked eligibility.

    All profile declarations and costs are fictional test inputs. Preserve the
    legacy fifteen-record report separately; this is the ten-policy final gate.
    """
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from backend.app.verified_catalog import final_submission_ids
    from scripts.demo_prolog_dss import example_profile, MONASH_ID

    def require(ok, message):
        if not ok:
            raise RuntimeError('Final API acceptance: ' + message)

    ids = final_submission_ids()
    before = example_profile()
    after = example_profile(is_monash_merit_current_student=True)
    baseline_snapshot = json.dumps(before, sort_keys=True)
    with TestClient(app) as client:
        def post(path, body):
            response = client.post(path, json=body)
            require(response.status_code == 200, f'{path}: HTTP {response.status_code}')
            return response.json()

        baseline = post('/api/verified/screen-mvp-scholarships', {'profile': before})
        assert_mvp_prolog_provenance(baseline)
        require(baseline['final_submission_ids'] == ids and baseline['evaluated_count'] == 10,
                'final screening did not execute all ten reviewed policies')
        rows = {r['target_id']: r for r in baseline['results']}
        require(all(rows[sid]['evaluation_performed'] is True and
                    rows[sid]['evidence_audit']['evidence_status'] == 'ready' for sid in ids),
                'final screening evidence not ready')
        require(rows[MONASH_ID]['status'] == 'eligible', 'positive Monash fixture')
        scenario = post('/api/verified/final-mvp-what-if', {'baseline': before, 'scenario': after})
        require(scenario['scholarship_ids'] == ids and len(scenario['results']) == 10,
                'What-if scope differs from Analyze Profile')
        mapping = {'eligible': 'satisfied', 'ineligible': 'violated', 'unknown': 'unknown'}
        require(all(r['baseline_prolog_status'] == mapping.get(rows[r['scholarship_id']]['status']) and
                    r['baseline_conditions'] == rows[r['scholarship_id']]['conditions'] and
                    r['reasoning_engine'] == 'swi_prolog' for r in scenario['results']),
                'What-if baseline differs from Analyze Profile')
        target = next(r for r in scenario['results'] if r['scholarship_id'] == MONASH_ID)
        require(target['scenario_prolog_status'] == 'violated' and target['eligibility_changed'],
                'Monash counterexample must change the Prolog verdict')
        require(json.dumps(before, sort_keys=True) == baseline_snapshot, 'original profile mutated')
        finance = post('/api/verified/financial-feasibility', {'currency': 'AUD', 'personal_budget': 2000,
                       'costs': {'tuition': 10000, 'living': 5000},
                       'funding': [{'id': 'griffith_guiprs', 'amount': 5000, 'status': 'prospective', 'component': 'tuition'}]})
        require(finance['current_awards_user_reported']['remaining_gap'] == '13000.00' and
                finance['hypothetical_including_prospective_awards']['remaining_gap'] == '8000.00',
                'prospective funding treated incorrectly')
        comparison = post('/api/verified/decision-comparison', {'currency': 'AUD', 'personal_budget': 2000,
                    'options': [{'id': 'A', 'academic_fit': 90, 'costs': {'tuition': 10000, 'living': 5000}},
                                {'id': 'B', 'academic_fit': 60, 'costs': {'tuition': 5000, 'living': 5000}}]})
        require(comparison['eligible_or_awarded_by_scholarpath'] is False and
                comparison['rankings_current_awards']['financial'][0]['id'] == 'B' and
                comparison['rankings_current_awards']['academic'][0]['id'] == 'A' and
                comparison['sensitivity_winner_changes'] is True, 'MCDM/sensitivity contract failed')
        discovery = client.get('/api/verified/programme-field-matches', params={'target_field': 'computer_science', 'degree_level': 'phd'})
        require(discovery.status_code == 200, 'programme discovery API failed')
        programmes = discovery.json()['programmes']
        require(programmes and all(r['funding_pathways']['self_funded']['discovery_available'] is True and
                    r['funding_pathways']['scholarship_award_confirmed'] is False and
                    (r['programme_fit'] == 'unknown' or (r['reasoning_engine'] == 'swi_prolog' and r['field_source_ids'])) for r in programmes),
                'programme field-fit/funding separation failed')
        # Batch 313: declared facts, not applicant document authentication.
        report = {'certificate': 'TOEFL iBT', 'toefl_variant': 'australia_120', 'test_date': '2026-03-01',
                  'score': 94, 'listening': 23, 'reading': 23, 'writing': 24, 'speaking': 24}
        def readiness(cert):
            return post('/api/verified/scholarship-academic-readiness', {
                'scholarship_id': 'unsw_international_student_award', 'course_code': 'unsw_cs',
                'profile': {'degree_level': 'bachelor', 'language_certificates': [cert]},
                'context': {'commencement_date': '2027-02-15', 'unsw_term': '1'}})
        valid = readiness(report)
        conflict = readiness({**report, 'score': 100})
        require(valid['standard_dated_score_component']['status'] == 'satisfied' and
                conflict['standard_dated_score_component']['status'] == 'unknown' and
                bool(conflict.get('language_report_conflicts')) and
                valid['applicant_document_verification_required'] is False and
                valid['overall_admission_eligibility'] == 'unknown',
                'self-reported TOEFL consistency / reviewed scope failed')
        require(client.post('/api/verified/final-mvp-what-if', json={'baseline': before, 'scenario': before}).status_code == 422,
                'unchanged What-if must be rejected')
    return {'passed': True, 'profile_is_fictional': True, 'final_policy_ids': ids,
            'screened_reference_records': baseline['screened_count'] - len(ids),
            'what_if_rows_checked': len(scenario['results']), 'positive_to_negative_policy': MONASH_ID,
            'financial_scenario_checked': True, 'ranking_sensitivity_checked': True,
            'programme_discovery_rows_checked': len(programmes),
            'no_change_rejected': True, 'self_reported_toefl_consistency_checked': True, 'browser_interaction_tested': False}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', type=Path, help='Existing student profile JSON object')
    parser.add_argument('--output', type=Path, help='Optional JSON report')
    parser.add_argument('--acceptance', action='store_true',
                        help='Run bounded Research and catalog-wide SWI-Prolog acceptance cases')
    args = parser.parse_args()
    if which('swipl') is None:
        parser.error('SWI-Prolog (swipl) not found. Install on Mac before acceptance testing.')
    profile = json.loads(args.profile.read_text(encoding='utf-8')) if args.profile else {}
    if not isinstance(profile, dict):
        parser.error('Profile JSON must be an object')
    result = screen_focused_mvp(profile)
    assert_mvp_prolog_provenance(result)
    if args.acceptance:
        bounded_ids = {scope['scholarship_id'] for scope in result['bounded_releases']}
        # A 15/15 catalog-wide release does not require or permit legacy
        # bounded signoff execution. Regression on released policies comes
        # from the regular 15-result, evidence-gated SWI-Prolog evaluation.
        candidates = []
        if bounded_ids.intersection({'nus_research_scholarship', 'nus_asean_research_scholarship'}):
            candidates.extend(run_nus_acceptance(bounded_ids))
        if bounded_ids.intersection({'oxford_clarendon_scholarship', MONASH, MELBOURNE}):
            candidates.extend(run_remaining_research_acceptance(bounded_ids))
        result['prolog_acceptance_cases'] = candidates
        result['prolog_acceptance_case_count'] = len(candidates)
        released_ids = {r['target_id'] for r in result['results']} - bounded_ids
        catalog_cases = run_catalog_acceptance(released_ids)
        covered_ids = {r['scholarship_id'] for r in catalog_cases}
        result['catalog_prolog_acceptance_cases'] = catalog_cases
        result['catalog_prolog_acceptance_case_count'] = len(catalog_cases)
        result['catalog_acceptance_uncovered_ids'] = sorted(released_ids - covered_ids)
        result['total_prolog_acceptance_case_count'] = len(candidates) + len(catalog_cases)
        if result['catalog_acceptance_uncovered_ids']:
            raise RuntimeError('Catalog acceptance missing released policies: ' + str(result['catalog_acceptance_uncovered_ids']))
        result['final_api_integration_acceptance'] = run_final_api_acceptance()
    payload = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding='utf-8')
        print('Prolog MVP result written:', args.output)
        if args.acceptance:
            print(f"Initial-policy SWI-Prolog acceptance: {len(covered_ids)}/{len(released_ids)}; catalog cases: {len(catalog_cases)}; final API: PASS; browser: NOT TESTED")
    else:
        print(payload)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
