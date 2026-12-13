
"""ScholarPath verified profile evaluator.

SWI-Prolog is the sole eligibility reasoning engine.
The application service must enforce the Evidence Gate
before invoking evaluate_target for real catalog data.

Applicant profile values are self-reported unless
authenticated separately.
"""

from __future__ import annotations

import math
import json
from pathlib import Path
from datetime import date
from typing import Any

from .academic_fields import ACADEMIC_FIELDS as DISCOVERY_ACADEMIC_FIELDS
from .professional_experience import (
    resolve_post_bachelor_professional_years,
)
from .research_profile import resolve_research_count
from .academic_background import ACADEMIC_FIELDS, resolve_academic_value, resolve_completed_degree
from .qualification_dates import (
    parse_iso_date, test_date_comparable,
    validate_test_date_window,
)
from .scholarship_prolog_bridge import combine_with_prolog
from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
)
from .verified_tree_bridge import (
    RuleTreeError,
    PrologResponseError,
    canonicalize_nationality_label,
    evaluate_verified_tree,
)


ALLOWED_OPERATORS = {
    "minimum",
    "maximum",
    "equals",
    "one_of",
}

GROUP_OPERATORS = {
    "all",
    "any",
    "not",
    "at_least",
    "conditional",
}

RESEARCH_FIELDS = {
    "research_papers_declared_count",
    "research_papers_accepted_count",
    "research_papers_published_count",
}

GRIFFITH_VC_CITIZENSHIP_FIELD = "has_griffith_vc_au_nz_citizenship"
GRIFFITH_VC_SOURCE = "src_griffith_vice_chancellor_international"
GRIFFITH_VC_EXCLUDED_ROUTES = frozenset({"higher_degree_research", "non_award", "study_abroad", "diploma", "masters_qualifying", "geli_english"})
GRIFFITH_VC_EXCLUDED_DELIVERY = frozenset({"online", "part_time_only", "partner_delivered"})
GRIFFITH_VC_MBA_CODE = "5158"
GRIFFITH_MERIT_SOURCE = "src_griffith_international_academic_merit"
# Griffith International Academic Merit has a longer exclusion list than VC:
# exact programme codes verified against its own 2025-T3 / 2026 / 2027 page.
# A code not on the list is UNKNOWN, not approved. Do not reuse these for VC.
GRIFFITH_MERIT_EXCLUDED_CODES = frozenset({
    "5158",  # MBA
    "1306", "1280", "2099",  # Medical Science / Hons
    "1577", "2126",          # Dental Health Science / Hons
    "5703", "5099",          # Dentistry / Doctor of Medicine
    "5706", "5567",          # Speech Pathology
})
GRIFFITH_MERIT_EXCLUDED_DELIVERY = frozenset({"part_time_only", "partner_delivered"})

MONASH_MERIT_SOURCE = "src_monash_international_merit_undergraduate"
MONASH_MERIT_STAFF_SOURCE = "src_monash_coursework_terms_2027"
MONASH_MERIT_FIELDS = frozenset(('is_monash_merit_international_student', 'has_monash_merit_unconditional_offer', 'is_monash_merit_australian_campus', 'is_monash_merit_current_student', 'is_monash_merit_australian_year12_student', 'is_monash_merit_md_commencing', 'is_monash_merit_pathway_programme', 'is_monash_merit_transfer_applicant', 'is_monash_merit_full_time_long_term_staff'))

DEAKIN_EXCELLENCE_SOURCE = "src_deakin_international_excellence"
DEAKIN_EXCELLENCE_FIELDS = frozenset(('is_deakin_excellence_new_international_student', 'meets_deakin_excellence_programme_entry_requirements', 'is_deakin_excellence_health_quota_programme', 'is_deakin_excellence_resident_in_home_country'))

DEAKIN_20_SOURCE = "src_deakin_international_20_merit"
# Exact course codes on the official Deakin 20% Merit exclusions page.
# Unknown/unlisted codes never imply eligibility: only listed codes prove exclusion.
DEAKIN_20_EXCLUDED_CODES = frozenset({
    "D302", "H309", "H318", "H330", "H355", "H413", "H452",
    "H650", "H675", "H718", "H743", "H744", "H750", "H752",
    "H758", "H765", "H911",
})
NUS_SCITECH_ASIAN_SOURCE = "src_nus_science_technology_undergraduate"
DEAKIN_20_FIELDS = frozenset(('is_deakin_new_international_student', 'meets_deakin_programme_entry_requirements', 'is_deakin_excluded_health_programme', 'has_accepted_deakin_scholarship_terms', 'is_deakin_resident_in_india'))

ALLOWED_FIELDS = {
    "is_international_student",  # Source-verified Australian Research bounded applicant category.
    "maastricht_2027_programme",
    "is_maastricht_2027_non_excluded_nationality",
    "has_maastricht_2027_no_excluded_dual_citizenship",
    "is_maastricht_2027_participating_full_time_master",
    "has_maastricht_2027_no_dutch_degree_enrolment",
    "is_maastricht_2027_35_or_younger_on_sept_1",
    "has_maastricht_2027_ambassador_commitment",
    "has_maastricht_2027_met_specific_programme_admission_requirements",
    GRIFFITH_VC_CITIZENSHIP_FIELD,
    "is_monash_merit_international_student",
    "has_monash_merit_unconditional_offer",
    "is_monash_merit_australian_campus",
    "is_monash_merit_current_student",
    "is_monash_merit_australian_year12_student",
    "is_monash_merit_md_commencing",
    "is_monash_merit_pathway_programme",
    "is_monash_merit_transfer_applicant",
    "is_monash_merit_full_time_long_term_staff",
    "is_deakin_excellence_new_international_student",
    "meets_deakin_excellence_programme_entry_requirements",
    "is_deakin_excellence_health_quota_programme",
    "is_deakin_excellence_resident_in_home_country",

    "is_nus_scitech_asian_citizen",
    "is_deakin_new_international_student",
    "meets_deakin_programme_entry_requirements",
    "is_deakin_excluded_health_programme",
    "has_accepted_deakin_scholarship_terms",
    "is_deakin_resident_in_india",

    "is_guiprs_2027_non_domestic_student",
    "has_guiprs_2027_eligible_hdr_enrolment",
    "has_guiprs_2027_honours_2a_or_equivalent",
    "has_guiprs_2027_within_two_applications_five_years",
    "has_guprs_2027_eligible_hdr_entry_or_enrolment",
    "has_guprs_2027_first_class_honours",
    "has_guprs_2027_significant_research_masters",
    "has_guprs_2027_dean_approved_equivalent_research",
    "has_guprs_2027_no_same_or_higher_degree_conflict",
    "has_guprs_2027_prior_candidature_within_limit",
    "has_guprs_2027_no_prior_candidature_credit_request",
    "has_guprs_2027_no_previous_equivalent_award",
    "has_guprs_2027_previous_award_exception",
    "has_guprs_2027_prior_award_terminated_within_six_months",
    "has_guprs_2027_prior_award_for_lower_degree",
    "has_guprs_2027_prior_award_transfer_application",

    "has_guprs_2027_no_recent_australia_award",
    "has_guprs_2027_dfat_approval",
    "has_guprs_2027_within_two_applications_five_years",

    "is_gks_u_born_after_2002_03_01",
    "has_gks_u_2027_non_korean_applicant_citizenship",
    "has_gks_u_2027_invited_citizenship_for_selected_route",
    "has_gks_u_2027_officially_confirmed_uic_route",

    "has_gks_u_non_korean_parent_citizenship",
    "has_gks_u_eligible_previous_education_by_2026_12_31",
    "has_no_gks_u_prior_bachelors_degree",
    "has_no_gks_u_korean_secondary_or_associate_education",
    "has_no_gks_u_prior_korean_gov_degree_scholarship",
    "jasso_official_prior_year_grade_coefficient",
    "is_jasso_grade_equivalence_officially_confirmed",
    "is_jasso_language_exempt_preparatory_route",
    "has_jasso_jlpt_n2_or_higher",
    "jasso_eju_japanese_language_score",
    "has_jasso_recognized_japanese_level",
    "has_jasso_english_cefr_b2_or_higher",
    "is_jasso_privately_financed",
    "has_jasso_student_residence_status",
    "is_jasso_eligible_enrollment_route",
    "has_no_jasso_incompatible_scholarship",
    "has_no_jasso_exchange_support",
    "jasso_japan_supporter_income_compliant_or_absent",
    "jasso_non_tuition_monthly_allowance_jpy",
    "nationality",
    "degree_level",
    "field",
    "previous_field_of_study",
    "gpa",
    "gpa_scale",
    "ielts",
    "toefl",
    "budget_usd",
    "language_certificates",
    "academic_tests",
    "professional_experience_years",
    "class_rank_top_percent",
    "is_transfer_applicant",
    "is_applying_to_nus_undergraduate_admission",
    "is_full_time_study",
    "is_international_fee_paying",
    "meets_programme_entry_requirements",
    "is_griffith_excluded_programme",
    "has_programme_offer_by_deadline",
    "griffith_commencement_intake",
    "is_new_commencing_student",
    "has_applied_to_eligible_programme",
    "is_unsw_international_student",
    "is_unsw_isa_eligible_2026_2027_start",
    "is_unsw_isa_new_eligible_study_route",
    "has_unsw_isa_eligible_country_citizenship",
    "is_unsw_isa_not_current_student",
    "has_unsw_isa_completed_undergrad_to_postgrad",
    "has_unsw_isa_tuition_payable_to_unsw",

    "has_unsw_isa_qualifying_admission_offer",
    "has_unsw_isa_personal_statement_within_500_words",
    "is_unsw_scientia_term1_2027_eligible_route",
    "has_unsw_scientia_offer_by_2026_10_30",
    "is_unsw_scientia_pending_year12_or_uac_applicant",
    "has_bristol_offer_by_2027_04_08",
    "has_multiple_bristol_study_offers",
    "has_selected_one_bristol_offer_for_scholarship",
    "has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31",
    "is_bristol_september_2027_entry",
    "is_bristol_firm_ucas_choice",
    "is_bristol_in_person_programme",
    "has_bristol_external_full_tuition_funding",
    "has_applied_to_oxford_new_degree_by_course_funding_deadline",
    "has_applied_for_melbourne_research_degree",
    "meets_melbourne_research_course_entry_requirements",
    "is_currently_enrolled_melbourne_graduate_research",
    "has_nus_research_upper_honours_or_equivalent",
    "has_nus_asean_official_upper_honours_or_equivalent",
    "is_nus_asean_research_degree_at_nus",
    "is_nus_research_degree_at_nus",
    "is_monash_mgs_research_at_australian_campus",
    "is_monash_mgs_joint_research_with_monash_home_institution",
    "meets_monash_mgs_english_proficiency",
    "has_deferred_graduate_offer",
    "is_continuing_same_degree",

    "is_nus_melbourne_dvm_concurrent_route",
    "nus_undergraduate_school",
    "is_nus_scitech_excluded_programme",
    "has_dual_citizenship",
    "has_us_permanent_residency",
    "resided_in_vietnam_throughout_selection",
    "previous_fulbright_award",
    "intended_field_is_medicine_dentistry_or_nursing", "intended_field_is_pharmacy",
    "currently_living_or_studying_abroad",
    "us_bachelor_or_master_degree_within_three_years",
    "us_mission_employee_or_dependent_in_restricted_period",
    "fully_funded_overseas_postgraduate_scholarship_within_five_years",
    "target_is_engineering_or_physical_sciences",
    "undergraduate_field_related_to_proposed_master",
} | RESEARCH_FIELDS | ACADEMIC_FIELDS


# A deliberately narrow set of exact, controlled ScholarPath discovery-field
# labels. These fields are unambiguously outside the Fulbright health-field
# exclusions. NEVER extrapolate from arbitrary free text, similar names,
# interdisciplinary courses, or subjects absent from this list.
_FULBRIGHT_NON_HEALTH_DISCOVERY_IDS = frozenset({
    "computer_science", "artificial_intelligence", "machine_learning",
    "data_science", "software_engineering", "cybersecurity",
    "information_technology",
})
_FULBRIGHT_NON_HEALTH_FIELD_LABELS = frozenset(
    label.strip().casefold()
    for entry in DISCOVERY_ACADEMIC_FIELDS
    if entry.get("id") in _FULBRIGHT_NON_HEALTH_DISCOVERY_IDS
    for label in (entry.get("id", ""), entry.get("name", ""))
    if isinstance(label, str) and label.strip()
)

_FULBRIGHT_HEALTH_EXCLUSION_FIELDS = frozenset({
    "intended_field_is_medicine_dentistry_or_nursing",
    "intended_field_is_pharmacy",
})
# Do not infer an applicant fact for a different scholarship just because it
# happens to reuse the same profile field. The non-health inference is justified
# only for these exact source-scoped Fulbright exclusions.
_FULBRIGHT_HEALTH_POLICY_SOURCE = "src_fulbright_us_mission_2027_2028_announcement"


def _is_fulbright_health_exclusion_rule(rule: dict[str, Any]) -> bool:
    source_ids = rule.get("source_ids")
    return (
        rule.get("field") in _FULBRIGHT_HEALTH_EXCLUSION_FIELDS
        and rule.get("operator") == "equals"
        and rule.get("expected") is True
        and isinstance(source_ids, list)
        and source_ids == [_FULBRIGHT_HEALTH_POLICY_SOURCE]
    )


def _known_non_health_study_field(profile: dict[str, Any]) -> bool:
    """Recognize only exact, controlled CS/IT field labels, not loose synonyms.

    Returns False for absent or conflicting declarations. An unsupported
    field is NEVER interpreted as proof that a health-field restriction passes.
    """
    candidates = [profile.get(key) for key in ("field", "target_field_of_study")]
    declared = [value for value in candidates if value is not None and value != ""]
    return bool(declared) and all(
        isinstance(value, str)
        and value.strip().casefold() in _FULBRIGHT_NON_HEALTH_FIELD_LABELS
        for value in declared
    )


# Named programmes appearing on the official NUS Science & Technology
# Undergraduate Scholarship page (checked 2026-12-09). The page says
# "includes" for some faculty lists; this is a CONFIRMED subset, not
# an exhaustive blacklist of all other NUS programmes. Never infer
# rejection merely because a programme name is absent from this mapping.
_NUS_SCITECH_CONFIRMED_PROGRAMMES = {
    # School of Computing
    "Artificial Intelligence": "Computing",
    "Business Analytics": "Computing",
    "Business Artificial Intelligence Systems": "Computing",
    "Computer Science": "Computing",
    "Information Security": "Computing",
    # College of Design and Engineering
    "Biomedical Engineering": "Engineering",
    "Chemical Engineering": "Engineering",
    "Civil Engineering": "Engineering",
    "Computer Engineering": "Engineering",
    "Electrical Engineering": "Engineering",
    "Engineering Science": "Engineering",
    "Environmental and Sustainability Engineering": "Engineering",
    "Industrial & Systems Engineering": "Engineering",
    "Materials Science & Engineering": "Engineering",
    "Mechanical Engineering": "Engineering",
    "Robotics & Machine Intelligence": "Engineering",
    # College of Humanities and Sciences
    "Chemistry": "Science",
    "Data Science and Analytics": "Science",
    "Data Science and Economics": "Science",
    "Food Science and Technology": "Science",
    "Geospatial Intelligence": "Science",
    "Life Sciences": "Science",
    "Mathematics": "Science",
    "Pharmaceutical Science": "Science",  # different from excluded Pharmacy
    "Physics": "Science",
    "Quantitative Finance": "Science",
    "Statistics": "Science",
}
_NUS_SCITECH_EXPLICIT_EXCLUSIONS = {
    "Infrastructure and Project Management": "Engineering",
    "Environmental Studies": "Science",
    "Pharmacy": "Science",
}
_NUS_SCITECH_SOURCE = "src_nus_science_technology_undergraduate"


# Allowed exact official source IDs for institution-scoped UNSW claims.
GKS_U_SOURCE = "src_gks_u_2027_official"
MAASTRICHT_2027_PROGRAMME_SOURCE = "src_maastricht_hhp_participating_programmes_2027_28"
# Content is the exact 2027/28 official PDF whitelist, shared with frontend.
# Python only validates source integrity and passes the raw programme name;
# SWI-Prolog alone evaluates membership.
MAASTRICHT_2027_PROGRAMMES = json.loads(
    (Path(__file__).resolve().parents[2] / "data/verified/maastricht_2027_programmes.json").read_text(encoding="utf-8")
)["programmes"]
MAASTRICHT_2027_SOURCE = "src_maastricht_nl_high_potential_scholarship"
MAASTRICHT_2027_FIELDS = frozenset(('is_maastricht_2027_non_excluded_nationality', 'has_maastricht_2027_no_excluded_dual_citizenship', 'is_maastricht_2027_participating_full_time_master', 'has_maastricht_2027_no_dutch_degree_enrolment', 'is_maastricht_2027_35_or_younger_on_sept_1', 'has_maastricht_2027_ambassador_commitment', 'has_maastricht_2027_met_specific_programme_admission_requirements'))

GKS_U_DECLARED_FIELDS = frozenset({
    "is_gks_u_born_after_2002_03_01",
    "has_gks_u_2027_non_korean_applicant_citizenship",
    "has_gks_u_2027_invited_citizenship_for_selected_route",
    "has_gks_u_2027_officially_confirmed_uic_route",

    "has_gks_u_non_korean_parent_citizenship",
    "has_gks_u_eligible_previous_education_by_2026_12_31",
    "has_no_gks_u_prior_bachelors_degree",
    "has_no_gks_u_korean_secondary_or_associate_education",
    "has_no_gks_u_prior_korean_gov_degree_scholarship",
})

GRIFFITH_RESEARCH_FIELDS = {
    "griffith_guiprs": frozenset(('is_guiprs_2027_non_domestic_student', 'has_guiprs_2027_eligible_hdr_enrolment', 'has_guiprs_2027_honours_2a_or_equivalent', 'has_guiprs_2027_within_two_applications_five_years')),
    "griffith_guprs": frozenset(('has_guprs_2027_eligible_hdr_entry_or_enrolment', 'has_guprs_2027_first_class_honours', 'has_guprs_2027_significant_research_masters', 'has_guprs_2027_dean_approved_equivalent_research', 'has_guprs_2027_no_same_or_higher_degree_conflict', 'has_guprs_2027_prior_candidature_within_limit', 'has_guprs_2027_no_prior_candidature_credit_request', 'has_guprs_2027_no_previous_equivalent_award', 'has_guprs_2027_prior_award_terminated_within_six_months', 'has_guprs_2027_prior_award_for_lower_degree', 'has_guprs_2027_prior_award_transfer_application', 'has_guprs_2027_no_recent_australia_award', 'has_guprs_2027_dfat_approval', 'has_guprs_2027_within_two_applications_five_years')),
}
GRIFFITH_RESEARCH_SOURCE = {"griffith_guiprs": "src_griffith_guiprs", "griffith_guprs": "src_griffith_guprs"}
GRIFFITH_FIELD_SOURCE_OVERRIDES: dict[str, str] = {}

def griffith_field_source(award: str, field: str) -> str:
    return GRIFFITH_FIELD_SOURCE_OVERRIDES.get(field, GRIFFITH_RESEARCH_SOURCE[award])

JASSO_SOURCE = "src_jasso_honors_conditions_2026"
JASSO_BOOLEAN_FIELDS = frozenset({
    "is_jasso_privately_financed",
    "has_jasso_student_residence_status",
    "is_jasso_eligible_enrollment_route",
    "has_no_jasso_incompatible_scholarship",
    "has_no_jasso_exchange_support",
    "jasso_japan_supporter_income_compliant_or_absent",
})
JASSO_BOOLEAN_FIELDS = JASSO_BOOLEAN_FIELDS | frozenset({
    "is_jasso_grade_equivalence_officially_confirmed",
    "is_jasso_language_exempt_preparatory_route",
    "has_jasso_jlpt_n2_or_higher",
    "has_jasso_recognized_japanese_level",
    "has_jasso_english_cefr_b2_or_higher",
})
JASSO_AMOUNT_FIELD = "jasso_non_tuition_monthly_allowance_jpy"
JASSO_GRADE_FIELD = "jasso_official_prior_year_grade_coefficient"
JASSO_EJU_FIELD = "jasso_eju_japanese_language_score"
JASSO_JAPANESE_SOURCE = "src_jasso_honors_japanese_conditions_2026"
JASSO_JAPANESE_GRADE_FIELDS = frozenset({JASSO_GRADE_FIELD, "is_jasso_grade_equivalence_officially_confirmed"})

# Official April and December 2026 UNSW ISA country lists are not identical.
# Only proven POSITIVE country membership common to both is derived as an
# applicant input fact. Non-membership NEVER proves ineligibility: additional
# citizenships and changes between award cycles remain possible. SWI-Prolog
# still evaluates the positive rule with complete three-valued explanations.
_UNSW_ISA_COUNTRY_FACTS = json.loads(
    (Path(__file__).resolve().parents[2] / "data/verified/unsw_isa_country_overlap_2026_2027.json").read_text(encoding="utf-8")
)
_UNSW_ISA_CONFIRMED_POSITIVE_COUNTRIES = frozenset(
    canonicalize_nationality_label(name) for name in _UNSW_ISA_COUNTRY_FACTS["confirmed_positive_countries"]
)

UNSW_DECLARED_FIELD_SOURCES = {
    "is_unsw_international_student": ('src_unsw_international_student_award', 'src_unsw_international_scientia_coursework'),
    "is_unsw_isa_eligible_2026_2027_start": ('src_unsw_international_student_award',),
    "is_unsw_isa_new_eligible_study_route": ('src_unsw_international_student_award',),
    "has_unsw_isa_eligible_country_citizenship": ('src_unsw_international_student_award',),
    "is_unsw_isa_not_current_student": ('src_unsw_international_student_award',),
    "has_unsw_isa_completed_undergrad_to_postgrad": ('src_unsw_international_student_award',),
    "has_unsw_isa_tuition_payable_to_unsw": ('src_unsw_international_student_award',),

    "has_unsw_isa_qualifying_admission_offer": ('src_unsw_international_student_award',),
    "has_unsw_isa_personal_statement_within_500_words": ('src_unsw_international_student_award',),
    "is_unsw_scientia_term1_2027_eligible_route": ('src_unsw_international_scientia_coursework',),
    "has_unsw_scientia_offer_by_2026_10_30": ('src_unsw_international_scientia_coursework',),
    "is_unsw_scientia_pending_year12_or_uac_applicant": ('src_unsw_international_scientia_coursework',),
}

def _nus_scitech_programme_facts(profile: dict[str, Any], rule: dict[str, Any]):
    """Return known source-scoped programme facts, never an eligibility result.

    Unknown names, inconsistent aliases, and conflicting declared fields do
    not become positive facts. Prolog still evaluates the reviewed rules.
    """
    field = rule.get("field")
    if (rule.get("source_ids") != [_NUS_SCITECH_SOURCE]
            or (field == "nus_undergraduate_school" and
                (rule.get("operator") != "one_of" or rule.get("expected") != ["Computing", "Engineering", "Science"]))
            or (field == "is_nus_scitech_excluded_programme" and
                (rule.get("operator") != "equals" or rule.get("expected") is not True))):
        return None
    name = profile.get("nus_scitech_programme_name")
    if not isinstance(name, str) or not name.strip():
        return None
    name = name.strip()
    school = _NUS_SCITECH_CONFIRMED_PROGRAMMES.get(name)
    if school is not None:
        return school, False
    school = _NUS_SCITECH_EXPLICIT_EXCLUSIONS.get(name)
    if school is not None:
        return school, True
    return None


class UnverifiedRuleError(ValueError):
    """A rule lacks required verification references."""


def get_target(
    target_id: str,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    for item in items:
        if item.get("id") == target_id:
            return item

    raise ValueError(
        f"Unknown target ID: {target_id}"
    )


def is_present(value: Any) -> bool:
    return value is not None and value != ""


def numeric_score(value: Any) -> float | None:
    """Parse numeric data without inventing conversions."""

    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float, str)):
        try:
            if isinstance(value, str):
                parsed = float(
                    value.strip().replace(",", ".")
                )
            else:
                parsed = float(value)

        except (OverflowError, ValueError):
            return None

        if math.isfinite(parsed):
            return parsed

    return None


def get_certificate_score(
    profile: dict[str, Any],
    field: str,
    certificate: str,
    rule: dict[str, Any] | None = None,
) -> float | None:
    """Retrieve a declared score for an exact test name.

    Test validity, expiration and accepted versions
    must be verified separately.
    """

    records = profile.get(field)

    if not isinstance(records, list):
        return None

    name_key = (
        "certificate"
        if field == "language_certificates"
        else "exam"
    )

    scores: list[float] = []

    for record in records:
        if not isinstance(record, dict):
            continue

        if record.get(name_key) != certificate:
            continue

        if rule is not None and not test_date_comparable(record, rule):
            continue

        score = numeric_score(record.get("score"))

        if score is not None:
            scores.append(score)

    return max(scores) if scores else None


def maastricht_programme_fact(profile: dict, *, allow_legacy_readiness: bool = False) -> str | None:
    """Read the selected programme once, using the award-scoped UI payload.

    Legacy flat inputs are supported only for separate readiness previews.
    A conflicting, malformed or explicitly empty scoped declaration is not
    replaced by an older flat value. This extracts a fact, not eligibility.
    """
    field = "maastricht_2027_programme"
    claims = profile.get("institutional_claims")
    scoped = claims.get("maastricht_2027") if isinstance(claims, dict) else None
    flat = profile.get(field)
    def text(value):
        return value.strip() if isinstance(value, str) and value.strip() else None
    if isinstance(scoped, dict):
        value = text(scoped.get(field))
        if flat not in (None, "") and (value is None or text(flat) != value):
            return None
        return value
    if scoped is not None or (claims is not None and not isinstance(claims, dict)):
        return None
    return text(flat) if allow_legacy_readiness else None


def declared_target_degree(profile: dict[str, Any]) -> str | None:
    """Reuse either declared target alias, never pick one over a conflicting value."""
    values = [profile.get(key) for key in ("degree_level", "target_degree_level")]
    supplied = [v for v in values if v not in (None, "")]
    if not supplied or any(not isinstance(v, str) or not v.strip() for v in supplied):
        return None
    return supplied[0] if all(v == supplied[0] for v in supplied) else None


def maastricht_age_fact(scoped: dict) -> bool | None:
    """Compare a declared birth date with the existing 2027 policy using SWI-Prolog.

    The date cutoff is the day after the 36th-birthday boundary. Legacy
    scoped boolean declarations remain supported when no date is supplied.
    A conflicting declaration or malformed date must not override the facts.
    """
    field = "is_maastricht_2027_35_or_younger_on_sept_1"
    claim, raw_date = scoped.get(field), scoped.get("date_of_birth")
    if raw_date in (None, ""):
        return claim if type(claim) is bool else None
    if claim is not None and type(claim) is not bool:
        return None
    born = parse_iso_date(raw_date)
    if born is None or born > date(2027, 9, 1):
        return None
    source = MAASTRICHT_2027_SOURCE
    sources = [s for s in get_verified_sources() if s.get("id") == source]
    if (len(sources) != 1 or sources[0].get("status") != "official_source_reviewed"
            or sources[0].get("source_type") != "official_provider_or_government_listing"
            or sources[0].get("url") != "https://www.maastrichtuniversity.nl/studeren/toelating-inschrijving/financing-your-studies/scholarships/maastricht-university-nl-high"):
        return None
    rule = {"field": "birth_date_ordinal", "operator": "minimum",
            "expected": date(1991, 9, 2).toordinal(), "verified": True,
            "source_ids": [source], "evidence_reviewed": True,
            "evidence_excerpt": "You are not older than 35 years of age on 1 September 2027."}
    result = evaluate_verified_tree([rule], {"birth_date_ordinal": born.toordinal()},
                                    lambda facts, leaf: facts.get(leaf["field"]), {source})
    if result.get("reasoning_engine") != "swi_prolog" or result.get("status") not in ("satisfied", "violated"):
        return None
    derived = result["status"] == "satisfied"
    return derived if claim is None or claim is derived else None


def get_actual_value(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> Any:
    """Resolve profile values without deciding eligibility."""

    field = rule["field"]

    if field == "is_full_time_study":
        # Both are declarations of the same intended study mode, not an
        # inference from degree type or from a different research programme.
        value, mode = profile.get(field), profile.get("study_mode")
        if value is not None and not isinstance(value, bool):
            return None
        if mode in (None, ""):
            return value
        if mode not in ("full_time", "part_time"):
            return None
        derived = mode == "full_time"
        return derived if value is None or value == derived else None

    if field == "professional_experience_years":
        # A historical scholarship rule may pin the application cutoff.
        # This supplies an input to Prolog, never an eligibility decision.
        cutoff = rule.get("experience_as_of_date")
        work_profile = profile if cutoff is None else {
            **profile, "application_reference_date": cutoff
        }
        return resolve_post_bachelor_professional_years(
            work_profile,
            require_field_relevance=rule.get("experience_relevance_required", True),
        )

    if field in ACADEMIC_FIELDS:
        return resolve_academic_value(profile, rule)

    if field in RESEARCH_FIELDS:
        return resolve_research_count(
            profile,
            field,
        )

    if field in {
        "language_certificates",
        "academic_tests",
    }:
        certificate = rule.get("certificate")

        if (
            not isinstance(certificate, str)
            or not certificate.strip()
        ):
            raise ValueError(
                "A certificate rule must name the exact test"
            )

        return get_certificate_score(
            profile,
            field,
            certificate,
            rule,
        )

    if field == "griffith_commencement_intake":
        # Exact intake only. Do not infer from target degree, current year or
        # deadline status. This is an applicant's planned commencement term.
        value = profile.get(field)
        allowed = {f"{year}-T{term}" for year in (2025, 2026, 2027)
                   for term in (1, 2, 3)}
        return value if isinstance(value, str) and value in allowed else None

    if field == "nus_undergraduate_school":
        # Exact named NUS programme is stronger evidence than a generic
        # discovery field; do not overwrite a contradictory declared school.
        facts = _nus_scitech_programme_facts(profile, rule)
        value = profile.get(field)
        if value is not None:
            if not isinstance(value, str) or value not in {"Computing", "Engineering", "Science", "Other NUS programme"}:
                return None
            if facts is not None and value != facts[0]:
                return None
            return value
        return facts[0] if facts is not None else None

    if field == "is_nus_scitech_excluded_programme":
        facts = _nus_scitech_programme_facts(profile, rule)
        value = profile.get(field)
        if value is not None:
            if not isinstance(value, bool):
                return None
            if facts is not None and value is not facts[1]:
                return None
            return value
        return facts[1] if facts is not None else None

    if field == "is_applying_to_nus_undergraduate_admission":
        # An applicant intention/application route is NOT the university offer,
        # the scholarship selection result, or acceptance of the MOE Grant.
        # Never inherit a differently scoped institutional attestation.
        if rule.get("source_ids") not in (["src_nus_asean_undergraduate"],
                                          ["src_nus_international_undergraduate"],
                                          ["src_nus_science_technology_undergraduate"]):
            return None
        value = profile.get(field)
        return value if isinstance(value, bool) else None

    if any(field in allowed for allowed in GRIFFITH_RESEARCH_FIELDS.values()):
        # Applicant declarations, not institution-approved equivalences. Never
        # reuse between awards or infer a scholarship result from a GPA/degree.
        matched = next(k for k, allowed in GRIFFITH_RESEARCH_FIELDS.items() if field in allowed)
        if rule.get("source_ids") != [griffith_field_source(matched, field)]:
            return None
        claims = profile.get("institutional_claims")
        scoped = claims.get(matched) if isinstance(claims, dict) else None
        value = scoped.get(field) if isinstance(scoped, dict) else None
        if field == "has_guprs_2027_no_same_or_higher_degree_conflict":
            # GUPRS 2027 §1(2)(1): doctoral applicants must not have
            # completed a degree at the same or higher level. Reuse the
            # exact declared completed PhD record; incomplete history
            # cannot prove absence. The existing Prolog OR retains its
            # research-master alternative. No equivalence is invented.
            if rule.get("operator") != "equals" or rule.get("expected") is not True:
                return None
            if value is not None and not isinstance(value, bool):
                return None
            if (declared_target_degree(profile) == "phd"
                    and resolve_completed_degree(profile, {"degree_level": "phd"}) is True):
                return None if value is True else False
        if field in {"has_guiprs_2027_honours_2a_or_equivalent",
                     "has_guprs_2027_first_class_honours",
                     "has_guprs_2027_significant_research_masters"}:
            # Reuse only the exact published positive qualification pathways.
            # The Master's alternative never satisfies the literal Bachelor
            # first-class Honours clause. Unknown alternative routes remain.
            if rule.get("operator") != "equals" or rule.get("expected") is not True:
                return None
            if value is not None and not isinstance(value, bool):
                return None
            from .scholarship_academic_readiness import (
                direct_griffith_honours_fact, griffith_master_qualification_fact,
            )
            derived = None
            if field != "has_guprs_2027_significant_research_masters":
                derived = direct_griffith_honours_fact(profile, first_class=(matched == "griffith_guprs"))
            if derived is not True and field != "has_guprs_2027_first_class_honours":
                derived = griffith_master_qualification_fact(profile, first_class=(matched == "griffith_guprs"))
            if derived is True:
                return None if value is False else True
        return value if isinstance(value, bool) else None

    if field == "is_nus_scitech_asian_citizen":
        # This is a declared geographic citizenship fact, NOT a finding that
        # any arbitrary non-Singapore nationality belongs to Asia.
        if (rule.get("source_ids") != [NUS_SCITECH_ASIAN_SOURCE]
                or rule.get("operator") != "equals"
                or rule.get("expected") is not True):
            return None
        raw = profile.get(field)
        return raw if isinstance(raw, bool) else None

    if field == GRIFFITH_VC_CITIZENSHIP_FIELD:
        # A distinct, self-reported fact about ALL held citizenships. A
        # Vietnamese primary nationality does not disprove Australian/NZ
        # dual citizenship. Python only passes the input; Prolog decides.
        if (rule.get("source_ids") != [GRIFFITH_VC_SOURCE]
                or rule.get("operator") != "equals"
                or rule.get("expected") is not False):
            return None
        claims = profile.get("institutional_claims")
        griffith = claims.get("griffith") if isinstance(claims, dict) else None
        raw = griffith.get(field) if isinstance(griffith, dict) else None
        if raw is not None and not isinstance(raw, bool):
            return None
        primary = canonicalize_nationality_label(profile.get("nationality"))
        if isinstance(primary, str) and primary in {"Australia", "New Zealand"}:
            return None if raw is False else True
        return raw if isinstance(raw, bool) else None

    if field in MONASH_MERIT_FIELDS:
        expected_source = MONASH_MERIT_STAFF_SOURCE if field == "is_monash_merit_full_time_long_term_staff" else MONASH_MERIT_SOURCE
        if rule.get("source_ids") != [expected_source]:
            return None
        claims = profile.get("institutional_claims")
        scoped = claims.get("monash_merit") if isinstance(claims, dict) else None
        raw = scoped.get(field) if isinstance(scoped, dict) else None
        return raw if isinstance(raw, bool) else None

    if field in DEAKIN_EXCELLENCE_FIELDS:
        if rule.get("source_ids") != [DEAKIN_EXCELLENCE_SOURCE]:
            return None
        claims = profile.get("institutional_claims")
        scoped = claims.get("deakin_excellence") if isinstance(claims, dict) else None
        raw = scoped.get(field) if isinstance(scoped, dict) else None
        return raw if isinstance(raw, bool) else None

    if field in DEAKIN_20_FIELDS:
        # Award-specific applicant declarations; neither admission nor
        # a scholarship offer is inferred. Unknown remains unknown.
        if rule.get("source_ids") != [DEAKIN_20_SOURCE]:
            return None
        claims = profile.get("institutional_claims")
        deakin = claims.get("deakin_20_merit") if isinstance(claims, dict) else None
        raw = deakin.get(field) if isinstance(deakin, dict) else None
        if field == "is_deakin_excluded_health_programme":
            code = deakin.get("deakin_programme_code") if isinstance(deakin, dict) else None
            if isinstance(code, str) and code.strip():
                code = code.strip().upper()
                # This is a positive exclusion fact only. Unlisted or
                # malformed course codes stay unresolved unless separately
                # attested; no blanket approval of unknown programmes.
                if code in DEAKIN_20_EXCLUDED_CODES:
                    if raw is False:
                        return None  # conflicting applicant declarations
                    return True
        return raw if isinstance(raw, bool) else None

    if field == "maastricht_2027_programme":
        if (rule.get("source_ids") != [MAASTRICHT_2027_PROGRAMME_SOURCE]
                or rule.get("operator") != "one_of"
                or rule.get("expected") != MAASTRICHT_2027_PROGRAMMES):
            return None
        # Unsupported names still reach Prolog for the membership decision.
        return maastricht_programme_fact(profile)

    if field in MAASTRICHT_2027_FIELDS:
        # Only self-reported facts for this particular award/cycle. No inferred
        # citizenship, programme eligibility, or age from today's date.
        if (rule.get("source_ids") != [MAASTRICHT_2027_SOURCE]
                or rule.get("operator") != "equals" or rule.get("expected") is not True):
            return None
        all_claims = profile.get("institutional_claims")
        scoped = all_claims.get("maastricht_2027") if isinstance(all_claims, dict) else None
        raw = scoped.get(field) if isinstance(scoped, dict) else None
        if field == "is_maastricht_2027_35_or_younger_on_sept_1":
            return maastricht_age_fact(scoped if isinstance(scoped, dict) else {})
        if field == "is_maastricht_2027_participating_full_time_master":
            # The published criterion includes application to a participating
            # full-time programme. Intended full-time study alone never proves
            # an application or admission, but a part-time plan is incompatible.
            # Use the same validated mode fact as the other scholarships.
            if raw is not None and not isinstance(raw, bool):
                return None
            full_time = get_actual_value(profile, {"field": "is_full_time_study"})
            if full_time is False:
                return None if raw is True else False
            if full_time is None and (profile.get("study_mode") not in (None, "")
                                      or profile.get("is_full_time_study") is not None):
                return None
        return raw if isinstance(raw, bool) else None

    if field in GKS_U_DECLARED_FIELDS:
        # Signed applicant facts; independent of GPA, age calculated today,
        # degree level or other countries' scholarship claims.
        if rule.get("source_ids") != [GKS_U_SOURCE]:
            return None
        claims = profile.get("institutional_claims")
        gks = claims.get("gks_u_2027") if isinstance(claims, dict) else None
        value = gks.get(field) if isinstance(gks, dict) else None
        return value if isinstance(value, bool) else None

    if field in JASSO_BOOLEAN_FIELDS | {JASSO_AMOUNT_FIELD, JASSO_GRADE_FIELD, JASSO_EJU_FIELD}:
        # No cross-award leakage. JASSO-specific applicant attestations are
        # inputs only; SWI-Prolog makes every eligibility decision.
        expected_source = (JASSO_JAPANESE_SOURCE if field in JASSO_JAPANESE_GRADE_FIELDS
                           else JASSO_SOURCE)
        if rule.get("source_ids") != [expected_source]:
            return None
        scoped = profile.get("institutional_claims")
        jasso = scoped.get("jasso") if isinstance(scoped, dict) else None
        raw = jasso.get(field) if isinstance(jasso, dict) else None
        if field == "is_jasso_grade_equivalence_officially_confirmed" and isinstance(jasso, dict):
            # The official equivalent-grade alternative applies only when an
            # ordinary JASSO coefficient cannot be represented. Conflicting
            # claims must NOT rescue a verified below-threshold coefficient.
            coefficient = jasso.get(JASSO_GRADE_FIELD)
            if (isinstance(coefficient, (int, float)) and not isinstance(coefficient, bool)
                    and math.isfinite(coefficient) and 0 <= coefficient <= 3.0
                    and raw is True):
                # An asserted equivalence must not override a supplied official
                # coefficient. An explicit False, however, remains evidence
                # that the alternative is NOT met; let Prolog evaluate the OR.
                return None
        if field in JASSO_BOOLEAN_FIELDS:
            return raw if isinstance(raw, bool) else None
        if field == JASSO_GRADE_FIELD:
            # Only JASSO's own grade coefficient. NEVER convert a generic GPA.
            return (raw if isinstance(raw, (int, float)) and not isinstance(raw, bool)
                    and math.isfinite(raw) and 0 <= raw <= 3.0 else None)
        if field == JASSO_EJU_FIELD:
            return (raw if isinstance(raw, int) and not isinstance(raw, bool)
                    and 0 <= raw <= 400 else None)
        # This average is JPY per month, excluding tuition/enrollment fees.
        return (raw if isinstance(raw, int) and not isinstance(raw, bool)
                and 0 <= raw <= 10**12 else None)

    # UNSW applicant declarations are scholarship/source scoped. A statement
    # about one institution/award must never satisfy another award implicitly.
    if field in UNSW_DECLARED_FIELD_SOURCES:
        if (rule.get("source_ids") != [UNSW_DECLARED_FIELD_SOURCES[field][0]]
                and rule.get("source_ids") != [UNSW_DECLARED_FIELD_SOURCES[field][-1]]):
            return None
        claims = profile.get("institutional_claims")
        unsw = claims.get("unsw") if isinstance(claims, dict) else None
        value = unsw.get(field) if isinstance(unsw, dict) else None
        if field == "has_unsw_isa_eligible_country_citizenship":
            primary = profile.get("nationality")
            recognized = (isinstance(primary, str) and primary.strip() and
                          canonicalize_nationality_label(primary) in _UNSW_ISA_CONFIRMED_POSITIVE_COUNTRIES)
            # A negative applicant declaration contradicts a documented
            # positive primary-citizenship fact. Request evidence rather than
            # override that conflict or convert it into True/False.
            if recognized and value is False:
                return None
            if recognized and (value is True or value is None):
                return True
            # Raw malformed statements are never replaced by an inference.
            if value is not None and not isinstance(value, bool):
                return None
        return value if isinstance(value, bool) else None

    if field in {"has_bristol_offer_by_2027_04_08", "is_bristol_september_2027_entry", "is_bristol_firm_ucas_choice", "is_bristol_in_person_programme", "has_bristol_external_full_tuition_funding", "has_multiple_bristol_study_offers", "has_selected_one_bristol_offer_for_scholarship", "has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31"}:
        if rule.get("source_ids") != ["src_bristol_think_big_2027_terms"]:
            return None
        claims = profile.get("institutional_claims")
        bristol = claims.get("bristol") if isinstance(claims, dict) else None
        value = bristol.get(field) if isinstance(bristol, dict) else None
        return value if isinstance(value, bool) else None

    if field == "has_applied_to_oxford_new_degree_by_course_funding_deadline":
        if rule.get("source_ids") != ["src_oxford_clarendon_scholarship"]:
            return None
        claims = profile.get("institutional_claims")
        oxford = claims.get("oxford") if isinstance(claims, dict) else None
        value = oxford.get(field) if isinstance(oxford, dict) else None
        return value if isinstance(value, bool) else None

    if field in {"is_international_fee_paying", "meets_programme_entry_requirements"} and rule.get("source_ids") == ["src_bristol_think_big_2027_terms"]:
        scoped = profile.get("institutional_claims")
        bristol = scoped.get("bristol") if isinstance(scoped, dict) else None
        value = bristol.get(field) if isinstance(bristol, dict) else None
        return value if isinstance(value, bool) else None

    if field == "is_griffith_excluded_programme":
        # The two Griffith 2026/27 awards publish DIFFERENT excluded-course
        # lists. Use the claim for the exact award, never the other award.
        # Legacy unscoped API profiles remain supported when no scoped
        # Griffith claims are supplied; the frontend submits scoped claims.
        sources = {
            "src_griffith_international_academic_merit": "griffith_international_academic_merit",
            "src_griffith_vice_chancellor_international": "griffith_vice_chancellor_international",
        }
        source = rule.get("source_ids")
        if not isinstance(source, list) or len(source) != 1 or source[0] not in sources:
            return None
        claims = profile.get("institutional_claims")
        griffith = claims.get("griffith") if isinstance(claims, dict) else None
        if isinstance(griffith, dict) and source in ([GRIFFITH_VC_SOURCE], [GRIFFITH_MERIT_SOURCE]):
            # Both awards use the same official Griffith programme identifiers,
            # but the lists of exclusions differ by scholarship. Derive only a
            # POSITIVE programme-exclusion fact from an official listed code or
            # route. SWI-Prolog evaluates the existing NOT rule afterwards.
            code = griffith.get("griffith_vc_programme_code")
            route = griffith.get("griffith_vc_programme_route")
            delivery = griffith.get("griffith_vc_delivery_mode")
            if source == [GRIFFITH_VC_SOURCE]:
                excluded_codes = frozenset({GRIFFITH_VC_MBA_CODE})
                excluded_delivery = GRIFFITH_VC_EXCLUDED_DELIVERY
            else:
                excluded_codes = GRIFFITH_MERIT_EXCLUDED_CODES
                excluded_delivery = GRIFFITH_MERIT_EXCLUDED_DELIVERY
            proven_excluded = (
                isinstance(code, str) and code.strip() in excluded_codes
                or isinstance(route, str) and route in GRIFFITH_VC_EXCLUDED_ROUTES
                or isinstance(delivery, str) and delivery in excluded_delivery
            )
            if proven_excluded:
                manual = griffith.get(sources[source[0]])
                return True if manual is None or manual is True else None  # invalid/conflicting claims need review
        if isinstance(griffith, dict):
            # A scoped *citizenship* claim must not accidentally disable an
            # unrelated legacy programme-exclusion fact. However, once any
            # award-specific exclusion is present, fail closed for missing or
            # invalid keys rather than borrow the other award's answer.
            if any(award in griffith for award in sources.values()):
                value = griffith.get(sources[source[0]])
                return value if isinstance(value, bool) else None
        legacy = profile.get(field)
        return legacy if isinstance(legacy, bool) else None

    if field in {"is_international_fee_paying", "meets_programme_entry_requirements", "has_bristol_offer_by_2027_04_08", "is_bristol_september_2027_entry", "is_bristol_firm_ucas_choice", "has_applied_to_oxford_new_degree_by_course_funding_deadline", "has_applied_for_melbourne_research_degree", "meets_melbourne_research_course_entry_requirements", "is_currently_enrolled_melbourne_graduate_research", "has_nus_research_upper_honours_or_equivalent", "is_nus_research_degree_at_nus", "has_nus_asean_official_upper_honours_or_equivalent", "is_nus_asean_research_degree_at_nus", "is_monash_mgs_research_at_australian_campus", "is_monash_mgs_joint_research_with_monash_home_institution", "meets_monash_mgs_english_proficiency", "is_griffith_excluded_programme", "has_programme_offer_by_deadline", "is_new_commencing_student", "has_applied_to_eligible_programme", "has_deferred_graduate_offer", "is_continuing_same_degree", "is_full_time_study", "is_nus_melbourne_dvm_concurrent_route", "is_transfer_applicant", "has_dual_citizenship", "has_us_permanent_residency",
                 "resided_in_vietnam_throughout_selection", "previous_fulbright_award",
                 "intended_field_is_medicine_dentistry_or_nursing", "intended_field_is_pharmacy",
                 "currently_living_or_studying_abroad", "us_bachelor_or_master_degree_within_three_years", "us_mission_employee_or_dependent_in_restricted_period", "fully_funded_overseas_postgraduate_scholarship_within_five_years", "target_is_engineering_or_physical_sciences", "undergraduate_field_related_to_proposed_master"}:
        # Explicit boolean only. Missing or string values must not silently
        # satisfy a NOT rule through Python truthiness.
        value = profile.get(field)
        if isinstance(value, bool):
            # Explicit applicant statements take precedence. Prolog decides
            # the exclusion, including when a statement conflicts with a
            # self-reported field label; never overwrite an adverse fact.
            return value
        if value is not None:
            # Invalid strings/integers are not transformed into False.
            return None
        if (_is_fulbright_health_exclusion_rule(rule)
                and _known_non_health_study_field(profile)):
            # A strictly controlled, unequivocally non-health field can
            # provide the *input fact* to Prolog's NOT rule. This does not
            # evaluate the condition or the scholarship in Python.
            return False
        return None

    if field == "nationality":
        value = profile.get("nationality")
        if not isinstance(value, str) or not value.strip():
            return None
        return canonicalize_nationality_label(value)

    if field == "class_rank_top_percent":
        # Rank percentile supplied by a school: 1 means top 1%, 20 means
        # top 20%.  No inference from GPA or conversion between systems.
        rank = numeric_score(profile.get("class_rank_top_percent"))
        return rank if rank is not None and 0 <= rank <= 100 else None

    if field == "field":
        return (
            profile.get("field")
            or profile.get("target_field_of_study")
        )

    if field == "degree_level":
        degree = declared_target_degree(profile)
        # UNSW's award landing page includes a Diploma pathway, while the
        # April 2026 binding terms describe undergraduate/postgraduate
        # coursework DEGREES. The review's Bachelor/Master rule cannot prove
        # that a Diploma applicant is ineligible. Fail closed as unknown for
        # this source only until the exact Diploma/offer policy is reconciled.
        if (rule.get("source_ids") == ["src_unsw_international_student_award"]
                and isinstance(degree, str)
                and degree.strip().casefold() in {"diploma", "unsw_diploma", "unsw diploma"}):
            return None
        return degree

    if field == "gpa_scale":
        # Canonicalize the representation of the SAME scale, not the grade.
        # The Maastricht scale guard and GPA leaf must use the same basis.
        raw = numeric_score(profile.get("gpa_scale"))
        return {4.0: "4.0", 10.0: "10.0", 100.0: "100"}.get(raw)

    if field in {
        "gpa",
        "ielts",
        "toefl",
        "budget_usd",
    }:
        return numeric_score(profile.get(field))

    return profile.get(field)


def validate_rule(
    rule: dict[str, Any],
) -> None:
    """Validate a rule; do not evaluate its truth."""

    if not isinstance(rule, dict):
        raise ValueError(
            "Eligibility rule must be an object"
        )

    operator = rule.get("operator")

    if not isinstance(operator, str):
        raise ValueError(
            "Rule operator must be a string"
        )

    if operator == "conditional":
        # Validate both the scope and the requirement; Prolog decides
        # applicability and eligibility using three-valued logic.
        if not isinstance(rule.get("condition"), dict) or not isinstance(rule.get("rule"), dict):
            raise ValueError("conditional requires condition and rule objects")
        validate_rule(rule["condition"])
        validate_rule(rule["rule"])
        return

    if operator == "not":
        child = rule.get("rule")

        if not isinstance(child, dict):
            raise ValueError(
                "not requires one child rule"
            )

        validate_rule(child)
        return

    if operator in {
        "all",
        "any",
        "at_least",
    }:
        children = rule.get("rules")

        if (
            not isinstance(children, list)
            or not children
        ):
            raise ValueError(
                "Rule group requires nonempty rules"
            )

        if operator == "at_least":
            count = rule.get("count")

            if (
                isinstance(count, bool)
                or not isinstance(count, int)
                or not 1 <= count <= len(children)
            ):
                raise ValueError(
                    "at_least requires 1 <= count "
                    "<= number of children"
                )

        for child in children:
            validate_rule(child)

        return

    if operator not in ALLOWED_OPERATORS:
        raise ValueError(
            f"Unsupported rule operator: {operator}"
        )

    field = rule.get("field")

    if (
        not isinstance(field, str)
        or field not in ALLOWED_FIELDS
    ):
        raise ValueError(
            f"Unsupported profile field: {field}"
        )

    sources = rule.get("source_ids")

    if (
        rule.get("verified") is not True
        or not isinstance(sources, list)
        or not sources
        or not all(
            isinstance(source, str) and source.strip()
            for source in sources
        )
    ):
        raise UnverifiedRuleError(
            "At least one rule lacks verification evidence"
        )

    if "experience_relevance_required" in rule:
        if field != "professional_experience_years" or not isinstance(
            rule["experience_relevance_required"], bool
        ):
            raise ValueError("experience_relevance_required must be a boolean on professional experience rules")

    if "experience_as_of_date" in rule:
        cutoff = rule["experience_as_of_date"]
        if field != "professional_experience_years" or not isinstance(cutoff, str):
            raise ValueError("experience_as_of_date requires an ISO date on professional experience rules")
        try:
            parsed = date.fromisoformat(cutoff)
        except ValueError as exc:
            raise ValueError("experience_as_of_date must be an ISO date") from exc
        if parsed.isoformat() != cutoff:
            raise ValueError("experience_as_of_date must be an ISO date")

    if field == "has_completed_degree":
        if (
            not isinstance(rule.get("degree_level"), str)
            or not rule["degree_level"].strip()
        ):
            raise ValueError(
                "has_completed_degree requires degree_level"
            )

        if operator != "equals" or rule.get("expected") is not True:
            raise ValueError(
                "has_completed_degree requires equals true"
            )

    if field == "is_nus_scitech_asian_citizen":
        if (rule.get("source_ids") != [NUS_SCITECH_ASIAN_SOURCE]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("NUS Science & Technology Asian citizenship requires its official source")

    if field == GRIFFITH_VC_CITIZENSHIP_FIELD:
        if (rule.get("source_ids") != [GRIFFITH_VC_SOURCE]
                or operator != "equals" or rule.get("expected") is not False):
            raise ValueError("Griffith VC all-citizenship declaration requires its source and equals false")

    if field in MONASH_MERIT_FIELDS:
        expected_source = MONASH_MERIT_STAFF_SOURCE if field == "is_monash_merit_full_time_long_term_staff" else MONASH_MERIT_SOURCE
        if (rule.get("source_ids") != [expected_source]
                or operator != "equals" or not isinstance(rule.get("expected"), bool)):
            raise ValueError("Monash Merit policy fact requires boolean equals and its official source")

    if field in DEAKIN_EXCELLENCE_FIELDS:
        if (rule.get("source_ids") != [DEAKIN_EXCELLENCE_SOURCE]
                or operator != "equals" or not isinstance(rule.get("expected"), bool)):
            raise ValueError("Deakin Excellence policy attestation must be boolean and source-scoped")

    if field in DEAKIN_20_FIELDS:
        if rule.get("source_ids") != [DEAKIN_20_SOURCE]:
            raise ValueError("Deakin 20 Merit declarations require the exact official source")
        if operator != "equals" or not isinstance(rule.get("expected"), bool):
            raise ValueError("Deakin 20 Merit declarations require boolean equals")

    if field == "nus_undergraduate_school":
        if operator != "one_of" or rule.get("expected") != ["Computing", "Engineering", "Science"]:
            raise ValueError("nus_undergraduate_school requires source-scoped three-school one_of")
        if rule.get("source_ids") != ["src_nus_science_technology_undergraduate"]:
            raise ValueError("NUS Science & Technology school rule must have exact source scope")

    if field in {"is_international_fee_paying", "meets_programme_entry_requirements", "is_griffith_excluded_programme", "has_programme_offer_by_deadline", "is_new_commencing_student", "has_applied_to_eligible_programme", "has_deferred_graduate_offer", "is_continuing_same_degree", "is_nus_scitech_excluded_programme", "is_full_time_study", "is_nus_melbourne_dvm_concurrent_route", "is_transfer_applicant", "has_dual_citizenship", "has_us_permanent_residency",
                 "resided_in_vietnam_throughout_selection", "previous_fulbright_award",
                 "intended_field_is_medicine_dentistry_or_nursing", "intended_field_is_pharmacy",
                 "currently_living_or_studying_abroad", "us_bachelor_or_master_degree_within_three_years", "us_mission_employee_or_dependent_in_restricted_period", "fully_funded_overseas_postgraduate_scholarship_within_five_years", "target_is_engineering_or_physical_sciences", "undergraduate_field_related_to_proposed_master"}:
        if rule.get("operator") != "equals" or not isinstance(rule.get("expected"), bool):
            raise ValueError(f"{field} requires a boolean equals rule")

    if field == "is_applying_to_nus_undergraduate_admission":
        if (rule.get("source_ids") not in (
                ["src_nus_asean_undergraduate"],
                ["src_nus_international_undergraduate"],
                ["src_nus_science_technology_undergraduate"])
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("NUS freshmen application route requires exact source and boolean equals true")

    if any(field in allowed for allowed in GRIFFITH_RESEARCH_FIELDS.values()):
        matched = next(k for k, allowed in GRIFFITH_RESEARCH_FIELDS.items() if field in allowed)
        if (rule.get("source_ids") != [griffith_field_source(matched, field)]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Griffith HDR applicant fact must be positive boolean and award-source scoped")

    if field == "gpa_scale":
        if (rule.get("source_ids") != [MAASTRICHT_2027_SOURCE]
                or rule.get("operator") != "equals"
                or rule.get("expected") not in {"4.0", "10.0", "100"}):
            raise ValueError("Maastricht GPA scale guard must use an official supported scale")

    if field == "maastricht_2027_programme":
        if (rule.get("source_ids") != [MAASTRICHT_2027_PROGRAMME_SOURCE]
                or operator != "one_of"
                or rule.get("expected") != MAASTRICHT_2027_PROGRAMMES):
            raise ValueError("Maastricht programme whitelist must match official 2027/28 PDF and source")

    if field in MAASTRICHT_2027_FIELDS:
        if (rule.get("source_ids") != [MAASTRICHT_2027_SOURCE]
                or rule.get("operator") != "equals" or rule.get("expected") is not True):
            raise ValueError("Maastricht 2027-2028 fact must be positive and source scoped")

    if field in GKS_U_DECLARED_FIELDS:
        if (rule.get("source_ids") != [GKS_U_SOURCE]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("2027 GKS-U attestation must be positive boolean and official source-scoped")

    if field in JASSO_BOOLEAN_FIELDS | {JASSO_AMOUNT_FIELD, JASSO_GRADE_FIELD, JASSO_EJU_FIELD}:
        expected_source = (JASSO_JAPANESE_SOURCE if field in JASSO_JAPANESE_GRADE_FIELDS
                           else JASSO_SOURCE)
        if rule.get("source_ids") != [expected_source]:
            raise ValueError("JASSO applicant facts require exact official source")
        if field == JASSO_GRADE_FIELD:
            if operator != "minimum" or rule.get("expected") != 2.30:
                raise ValueError("JASSO grade must be the official 2.30 coefficient")
        elif field == JASSO_EJU_FIELD:
            if operator != "minimum" or rule.get("expected") != 200:
                raise ValueError("JASSO EJU Japanese must be at least 200")
        elif field == JASSO_AMOUNT_FIELD:
            if operator != "maximum" or rule.get("expected") != 90000:
                raise ValueError("JASSO allowance must be maximum JPY 90000 monthly")
        elif operator != "equals" or rule.get("expected") is not (False if field == "is_jasso_language_exempt_preparatory_route" else True):
            raise ValueError("JASSO attestation must have its exact policy polarity")

    if field in UNSW_DECLARED_FIELD_SOURCES:
        if (rule.get("source_ids") not in [[src] for src in UNSW_DECLARED_FIELD_SOURCES[field]]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("UNSW declared facts must be positive boolean and exact award-source scoped")

    if field in {"has_bristol_offer_by_2027_04_08", "is_bristol_september_2027_entry", "is_bristol_firm_ucas_choice", "is_bristol_in_person_programme", "has_bristol_external_full_tuition_funding", "has_multiple_bristol_study_offers", "has_selected_one_bristol_offer_for_scholarship", "has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31"}:
        if (rule.get("source_ids") != ["src_bristol_think_big_2027_terms"]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Bristol 2027/28 institutional claims must be source-scoped")

    if field in {"has_nus_research_upper_honours_or_equivalent", "is_nus_research_degree_at_nus", "has_nus_asean_official_upper_honours_or_equivalent", "is_nus_asean_research_degree_at_nus", "is_monash_mgs_research_at_australian_campus", "is_monash_mgs_joint_research_with_monash_home_institution", "meets_monash_mgs_english_proficiency"}:
        required_source = ("src_nus_research" if field in {"has_nus_research_upper_honours_or_equivalent", "is_nus_research_degree_at_nus"} else "src_nus_asean" if field in {"has_nus_asean_official_upper_honours_or_equivalent", "is_nus_asean_research_degree_at_nus"} else "src_monash_graduate_scholarship")
        if (rule.get("source_ids") != [required_source]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Research award self-reported fact must have exact award source and positive boolean equals")

    if field in {"has_applied_for_melbourne_research_degree", "meets_melbourne_research_course_entry_requirements", "is_currently_enrolled_melbourne_graduate_research"}:
        if (rule.get("source_ids") != ["src_melbourne_graduate_research_2026_review"]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Melbourne research applicant/enrolment facts require exact award source")

    if field == "has_applied_to_oxford_new_degree_by_course_funding_deadline":
        if (rule.get("source_ids") != ["src_oxford_clarendon_scholarship"]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Clarendon new graduate application funding deadline is source-specific")

    if field == "has_applied_to_eligible_programme":
        if (rule.get("source_ids") != ["src_bristol_think_big_2027_terms"]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Bristol application fact must use the official 2027/28 terms")

    if field in {"has_deferred_graduate_offer", "is_continuing_same_degree"}:
        if (rule.get("source_ids") != ["src_oxford_clarendon_scholarship"]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Oxford deferred/continuing exclusions require exact Clarendon source")

    if field == "griffith_commencement_intake":
        # Source-scoped and pinned to the 2025 T3–2027 and 2026–2027
        # versions published by the respective official award pages.
        merit = ["2025-T3", "2026-T1", "2026-T2", "2026-T3", "2027-T1", "2027-T2", "2027-T3"]
        vc = merit[1:]
        expected = rule.get("expected")
        source = rule.get("source_ids")
        if (operator != "one_of"
                or not ((source == ["src_griffith_international_academic_merit"] and expected == merit)
                        or (source == ["src_griffith_vice_chancellor_international"] and expected == vc))):
            raise ValueError("Griffith intake list must match the exact official cycle and award")

    if field == "is_new_commencing_student":
        if (rule.get("source_ids") != ["src_griffith_vice_chancellor_international"]
                or operator != "equals" or rule.get("expected") is not True):
            raise ValueError("Griffith new commencing student applies only to Vice Chancellor award")

    if field == "is_griffith_excluded_programme":
        # The list of excluded programmes is award-specific, even though
        # the same input field is reusable. No automatic inference from a
        # generic CS/AI degree label or another university.
        if rule.get("source_ids") not in (
            ["src_griffith_international_academic_merit"],
            ["src_griffith_vice_chancellor_international"],
        ) or operator != "equals" or rule.get("expected") is not True:
            raise ValueError("Griffith exclusion requires exact scholarship source and equals true")

    if field == "is_nus_scitech_excluded_programme":
        if rule.get("source_ids") != ["src_nus_science_technology_undergraduate"] or operator != "equals" or rule.get("expected") is not True:
            raise ValueError("NUS Science & Technology course exclusion must be source-scoped equals true")

    if field == "course_grade":
        if not isinstance(rule.get("course_id"), str) or not rule["course_id"].strip():
            raise ValueError("course_grade requires an exact reviewed course_id")
        if not is_present(rule.get("scale")):
            raise ValueError("course_grade requires grade scale")
        if operator not in {"minimum", "maximum", "equals"}:
            raise ValueError("course_grade requires grade comparison")

    if field == "subject_gpa":
        if (
            not isinstance(rule.get("subject_code"), str)
            or not rule["subject_code"].strip()
            or not isinstance(rule.get("credit_system"), str)
            or not rule["credit_system"].strip()
            or not is_present(rule.get("scale"))
            or rule.get("calculation_method") != "credit_weighted_mean"
        ):
            raise ValueError(
                "subject_gpa requires subject_code, credit_system, scale "
                "and source-reviewed credit_weighted_mean method"
            )
        if operator not in {"minimum", "maximum"}:
            raise ValueError("subject_gpa requires numeric comparison")

    if field == "completed_subject_credits":
        if (
            not isinstance(rule.get("subject_code"), str)
            or not rule["subject_code"].strip()
        ):
            raise ValueError(
                "completed_subject_credits requires subject_code"
            )

        if (
            not isinstance(rule.get("credit_system"), str)
            or not rule["credit_system"].strip()
        ):
            raise ValueError(
                "completed_subject_credits requires credit_system"
            )

        if operator not in {"minimum", "maximum"}:
            raise ValueError(
                "completed_subject_credits requires "
                "a numeric comparison"
            )

    if field in {
        "language_certificates",
        "academic_tests",
    }:
        certificate = rule.get("certificate")

        if (
            not isinstance(certificate, str)
            or not certificate.strip()
        ):
            raise ValueError(
                "A certificate rule must name the exact test"
            )

        validate_test_date_window(rule)

    elif any(
        rule.get(key) is not None
        for key in (
            "test_date_not_before",
            "test_date_not_after",
        )
    ):
        raise ValueError(
            "Test-date bounds require a certificate rule"
        )

    if (
        field == "gpa"
        and not is_present(rule.get("scale"))
    ):
        raise ValueError(
            "GPA rule requires the source grading scale"
        )

    expected = rule.get("expected")

    if operator in {"minimum", "maximum"}:
        if (
            isinstance(expected, bool)
            or not isinstance(expected, (int, float))
            or not math.isfinite(expected)
        ):
            raise ValueError(
                "Numeric requirement needs a finite threshold"
            )

    if operator == "one_of":
        if (
            not isinstance(expected, list)
            or not expected
            or any(
                item is None
                or isinstance(item, (dict, list))
                or (
                    isinstance(item, float)
                    and not math.isfinite(item)
                )
                for item in expected
            )
        ):
            raise ValueError(
                "one_of requires a nonempty list "
                "of valid scalar values"
            )

    if operator == "equals":
        if (
            expected is None
            or expected == ""
            or isinstance(expected, (dict, list))
            or (
                isinstance(expected, float)
                and not math.isfinite(expected)
            )
        ):
            raise ValueError(
                "equals requires a valid scalar expected value"
            )


def trusted_source_ids() -> set[str]:
    """Return unique source IDs from the catalog registry."""

    sources = get_verified_sources()

    if not isinstance(sources, list):
        raise RuleTreeError(
            "Invalid source registry"
        )

    seen: set[str] = set()
    duplicates: set[str] = set()

    for source in sources:
        if not isinstance(source, dict):
            continue

        source_id = source.get("id")

        if (
            not isinstance(source_id, str)
            or not source_id.strip()
        ):
            continue

        if source_id in seen:
            duplicates.add(source_id)

        seen.add(source_id)

    return seen - duplicates


def evaluate_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """Delegate one complete rule to SWI-Prolog."""

    validate_rule(rule)

    result = evaluate_verified_tree(
        rules=[rule],
        profile=profile,
        resolver=get_actual_value,
        trusted_sources=trusted_source_ids(),
    )

    return result["conditions"][0]


def evaluate_atomic_rule(
    rule: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """Delegate one atomic requirement to SWI-Prolog."""

    if (
        not isinstance(rule, dict)
        or not isinstance(rule.get("operator"), str)
        or rule["operator"] in GROUP_OPERATORS
    ):
        raise ValueError(
            "Expected an atomic requirement"
        )

    return evaluate_rule(rule, profile)


def evaluate_target(
    target: dict[str, Any],
    profile: dict[str, Any],
    target_type: str,
) -> dict[str, Any]:
    """Evaluate verified requirements through SWI-Prolog.

    Public API calls must first pass Evidence Gate.
    """

    if target_type not in {
        "admission",
        "scholarship",
    }:
        raise ValueError(
            "Unsupported target type"
        )

    if (
        not isinstance(target, dict)
        or not isinstance(profile, dict)
    ):
        raise ValueError(
            "Target and profile must be objects"
        )

    verification = target.get("verification")

    if not isinstance(verification, dict):
        verification = {}

    rules = target.get("eligibility_rules")

    base = {
        "target_id": target.get("id"),
        "target_type": target_type,
        "name": (
            target.get("program_name")
            or target.get("name")
        ),
        "status": "unknown",
        "reasoning_engine": "not_evaluated",
        "conditions": [],
        "evaluation_performed": False,
    }

    ready = (
        verification.get(
            "eligibility_automation_ready"
        ) is True
        and verification.get(
            "requirements_complete"
        ) is True
    )

    if not ready:
        return {
            **base,
            "reason": (
                "Verified eligibility rules are not complete"
            ),
        }

    if (
        not isinstance(rules, list)
        or not rules
    ):
        return {
            **base,
            "reason": "No eligibility rules available",
        }

    try:
        for rule in rules:
            validate_rule(rule)

        result = evaluate_verified_tree(
            rules=rules,
            profile=profile,
            resolver=get_actual_value,
            trusted_sources=trusted_source_ids(),
            scholarship_id=target.get("id") if target_type == "scholarship" else None,
        )

    except PrologResponseError:
        # Broken engine transport is not an unverified applicant result.
        raise
    except (
        UnverifiedRuleError,
        RuleTreeError,
        ValueError,
        TypeError,
    ) as exc:
        return {
            **base,
            "reason": str(exc),
        }

    if result.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError(
            "Verified eligibility requires SWI-Prolog"
        )

    if result.get("status") not in {
        "satisfied",
        "violated",
        "unknown",
    }:
        raise RuntimeError(
            "Invalid SWI-Prolog eligibility status"
        )

    return {
        **base,
        "status": result["status"],
        "reasoning_engine": "swi_prolog",
        "conditions": result["conditions"],
        "evaluation_performed": True,
        "reason": (
            "Preliminary eligibility evaluated by the "
            "unified SWI-Prolog reasoning engine. "
            "Admission or funding is not guaranteed."
        ),
    }


def evaluate_profile(
    profile: dict[str, Any],
    program_id: str | None = None,
    scholarship_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate program and scholarship independently."""

    if not program_id and not scholarship_id:
        raise ValueError(
            "program_id or scholarship_id is required"
        )

    if not isinstance(profile, dict):
        raise ValueError(
            "profile must be an object"
        )

    results: list[dict[str, Any]] = []

    if program_id:
        program = get_target(
            program_id,
            get_verified_programs(),
        )

        results.append(
            evaluate_target(
                program,
                profile,
                "admission",
            )
        )

    if scholarship_id:
        scholarship = get_target(
            scholarship_id,
            get_verified_scholarships(),
        )

        results.append(
            evaluate_target(
                scholarship,
                profile,
                "scholarship",
            )
        )

    overall = combine_with_prolog(
        [
            item["status"]
            for item in results
        ]
    )

    return {
        "overall_status": overall,
        "reasoning_engine": "swi_prolog",
        "results": results,
        "program_scholarship_coverage_checked": False,
        "note": (
            "Admission and scholarship eligibility are "
            "evaluated independently. This does not confirm "
            "that a scholarship funds the selected program."
        ),
    }
