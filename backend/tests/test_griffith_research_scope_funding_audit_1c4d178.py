"""2027 official Griffith stipend/tuition split and no premature research release."""
import json
from pathlib import Path
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
GUIPRS = 'griffith_guiprs'
GUPRS = 'griffith_guprs'
AUDIT = 'griffith_2027_award_scope_and_finance_audit'


def fixture():
    read = lambda path: json.loads((ROOT / path).read_text(encoding='utf-8'))
    return {row['id']: row for row in read('data/verified/scholarships.json')}, read('reports/requirement_reviews.json'), {row['id']: row for row in read('data/verified/sources.json')}


def test_release_count_is_data_driven_and_no_stale_six_in_readiness():
    report = (ROOT / 'scripts/report_mvp_readiness.py').read_text(encoding='utf-8')
    assert '6 initial releases' not in report
    assert '"fully_verified"' in report
    result = summarize()
    assert result['groups']['primary']['fully_verified'] == 10
    assert result['full_catalog_count'] == 54


def test_griffith_2027_official_award_terms_separated_from_applicant_eligibility():
    awards, reviews, sources = fixture()
    assert len(awards) == len(reviews) == 54
    for sid in (GUPRS, GUIPRS):
        award, review = awards[sid], reviews[sid]
        audit = review['policy_family_reviews'][AUDIT]
        assert audit['reviewed'] is True
        assert audit['review_scope'].endswith('not exhaustive eligibility clearance')
        assert audit['source_id'] in award['source_ids']
        assert audit['official_url'] == sources[audit['source_id']]['url']
        assert audit['cycle'] == '2027 Conditions of Award'
        assert audit['competition_is_not_a_hard_eligibility_cutoff'] is True
        assert audit['application_round_is_not_substantive_eligibility'] is True
        assert audit['selected_hdr_programme_admission_must_be_independently_checked'] is True
        assert audit['application_attempt_limit'] == 'maximum_two_in_five_years'
        assert audit['release_gates_unchanged'] is True
        assert len(audit['outstanding_review']) >= 3
        assert review['automated_eligibility_allowed'] is True
        assert award['verification']['eligibility_automation_ready'] is True
        assert award['eligibility_rules']


def test_stipend_is_not_tuition_and_tuition_is_not_stipend():
    awards, reviews, _ = fixture()
    stipend = awards[GUPRS]['funding_details']
    tuition = awards[GUIPRS]['funding_details']
    gpr = reviews[GUPRS]['policy_family_reviews'][AUDIT]
    gir = reviews[GUIPRS]['policy_family_reviews'][AUDIT]
    assert stipend['tuition']['coverage'] == 'not_covered_by_this_award'
    assert [r['amount'] for r in stipend['stipend']['rates']] == [38500, 38500]
    assert [r['rate_year'] for r in stipend['stipend']['rates']] == [2027, 2027]
    assert stipend['stipend']['part_time_rate_percent_of_full_time'] == 50
    assert gpr['benefits']['living_stipend_annual_aud_full_time_2027'] == 38500
    assert gpr['benefits']['tuition'] == 'not_covered'
    assert tuition['tuition']['coverage'] == 'full_waiver'
    assert tuition['living_support']['coverage'] == 'not_included_in_this_award'
    assert gir['benefits']['tuition'] == 'fee_offset_only'
    assert gir['benefits']['living_stipend'] == 'not_included'
    assert {x['type'] for x in tuition['other_components']} == {'overseas_student_health_cover','student_services_and_amenities_fee'}
    assert 'no_auto_full_funding' in gir['funding_combination']
    assert 'no_auto_full_funding' in gpr['funding_combination']


def test_guiprs_no_universal_full_time_applicant_rejection_without_approved_variant_check():
    _, reviews, _ = fixture()
    for sid in (GUIPRS,GUPRS):
        audit = reviews[sid]['policy_family_reviews'][AUDIT]
        assert audit['study_load_requirement_stage'] == 'post_award_continuation_with_approved_part_time_exception'
        assert audit['funding_duration']['research_master_years_max'] == 2
        assert audit['funding_duration']['phd_standard_years'] == 3
        assert audit['funding_duration']['phd_extension_months'] == 'up_to_6_if_approved'
        fields = {r.get('field') for r in reviews[sid]['requirements'] if r.get('field')}
        assert 'is_full_time_study' not in fields

# These cases run against the actual SWI-Prolog bridge on the user's Mac.
# They never substitute Python for the eligibility inference engine.
import shutil
import pytest
from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid,field,value,expected', [
    (GUIPRS,'is_guiprs_2027_non_domestic_student',True,'satisfied'),
    (GUIPRS,'is_guiprs_2027_non_domestic_student',False,'violated'),
    (GUIPRS,'is_guiprs_2027_non_domestic_student',None,'unknown'),
    (GUIPRS,'has_guiprs_2027_eligible_hdr_enrolment',True,'satisfied'),
    (GUIPRS,'has_guiprs_2027_eligible_hdr_enrolment',False,'violated'),
    (GUIPRS,'has_guiprs_2027_eligible_hdr_enrolment',None,'unknown'),
    (GUIPRS,'has_guiprs_2027_honours_2a_or_equivalent',True,'satisfied'),
    (GUIPRS,'has_guiprs_2027_honours_2a_or_equivalent',False,'violated'),
    (GUIPRS,'has_guiprs_2027_honours_2a_or_equivalent',None,'unknown'),
    (GUPRS,'has_guprs_2027_eligible_hdr_entry_or_enrolment',True,'satisfied'),
    (GUPRS,'has_guprs_2027_eligible_hdr_entry_or_enrolment',False,'violated'),
    (GUPRS,'has_guprs_2027_eligible_hdr_entry_or_enrolment',None,'unknown'),
])
def test_scoped_griffith_2027_real_prolog_leaf_truth_table(sid,field,value,expected):
    awards,reviews,sources=fixture()
    rules=normalize_review(awards[sid],reviews[sid],list(sources.values()))['proposed_eligibility_rules']
    rule=next(rule for rule in rules if rule.get('field') == field)
    profile={'institutional_claims':{sid:{field:value}}}
    outcome=evaluate_verified_tree([rule],profile,get_actual_value,set(awards[sid]['source_ids']))
    assert outcome['reasoning_engine'] == 'swi_prolog'
    assert outcome['status'] == expected
    other = GUPRS if sid==GUIPRS else GUIPRS
    assert evaluate_verified_tree([rule],{'institutional_claims':{other:{field:True}}},get_actual_value,set(awards[sid]['source_ids']))['status'] == 'unknown'
