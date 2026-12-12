"""Officially published Research MVP funding facts, *not* award entitlement.

Only provider-published figures are exposed. An academic eligibility result from
SWI-Prolog never guarantees scholarship selection, payment, or a tuition award.
Rates MUST NOT be extrapolated into other cycles or summed across packages.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

_REFERENCES: dict[str, dict[str, Any]] = {
    "oxford_clarendon_scholarship": {
        "source_id": "src_oxford_clarendon_scholarship",
        "source_url": "https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants",
        "scholarship_cycle": "2027/28",
        "reference_rate_cycle": "2025/26",
        "currency": "GBP",
        "fee_cover": "full_course_fees_for_awardees_subject_to_fee_liability_terms",
        "full_time_living_grant_minimum_per_year": 20780,
        "full_time_living_grant_minimum_is_for_target_cycle": False,
        "part_time_support": "variable_study_support_grant_not_full_time_stipend",
        "notes": "£20,780 is the explicitly dated 2025-26 illustration on Oxford's official page, NOT a verified 2027/28 rate. Continuation charges and modular fee limitations apply.",
    },
    "nus_research_scholarship": {
        "source_id": "src_nus_research",
        "source_url": "https://nusgs.nus.edu.sg/scholarships/nus-research-scholarship/",
        "scholarship_cycle": "2026/27",
        "rate_effective_from": "2026-01-01",
        "currency": "SGD",
        "monthly_stipends": {
            "phd": {"singapore_citizen": 3800, "singapore_permanent_resident": 3400, "international": 3000},
            "research_master": {"singapore_citizen": 3800, "singapore_permanent_resident": 3000, "international": 2900},
        },
        "tuition": "full_waiver_for_awardees",
        "normal_award_years": {"phd": 4, "research_master": 2},
        "notes": "NUS lists these stipend rates effective 1 January 2026; no payment is inferred from eligibility.",
    },
    "nus_asean_research_scholarship": {
        "source_id": "src_nus_asean",
        "source_url": "https://nusgs.nus.edu.sg/scholarships/nus-asean-research-scholarship",
        "scholarship_cycle": "2026/27",
        "rate_effective_from": "2026-01-01",
        "currency": "SGD",
        "monthly_stipends": {"phd": {"eligible_international_asean": 3000}},
        "post_phd_qualifying_exam_monthly_increase": 500,
        "post_exam_increase_requires_passed_exam": True,
        "tuition": "full_waiver_for_awardees",
        "normal_award_years": {"phd": 4},
        "notes": "The additional SGD 500/month is conditional on passing the PhD qualifying examination, not guaranteed at initial eligibility.",
    },
    "monash_graduate_scholarship": {
        "source_id": "src_monash_graduate_scholarship",
        "source_url": "https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/monash-graduate-scholarship-mgs",
        "scholarship_cycle": "2027",
        "reference_rate_cycle": "2027",
        "currency": "AUD",
        "living_stipend_per_year": 41100,
        "tuition": "not_included_in_MGS_stipend;_separate_tuition_scholarship_may_be_packaged",
        "relocation_allowance": "conditional_and_amount_not_stated_on_this_listing",
        "notes": "MGS is a stipend; the official listing says tuition awards for international students are separate and may be packaged.",
    },
    "melbourne_graduate_research_2026_review": {
        "source_id": "src_melbourne_graduate_research_2026_review",
        "source_url": "https://scholarships.unimelb.edu.au/awards/graduate-research-scholarships",
        "scholarship_cycle": "2027",
        "reference_rate_cycle": "2027",
        "currency": "AUD",
        "published_packages": ["fee_offset_only", "stipend_and_fee_offset"],
        "stipend_and_fee_offset_living_per_year": 41100,
        "stipend_max_years": {"phd": 3.5, "research_master": 2},
        "fee_offset_max_years": {"phd": 4, "research_master": 2},
        "fee_offset": "full_for_awardees_in_applicable_package",
        "relocation_grant_from_outside_australia": 3000,
        "relocation_grant_from_other_australian_state": 2000,
        "notes": "The two award packages must not be conflated. Stipend is competitive, not entailed by basic eligibility. Benefits and dates reflect the provider's published 2027 text, not a reconstructed 2026 snapshot.",
    },
}


def official_research_funding_reference(scholarship_id: str) -> dict[str, Any]:
    """Return immutable-to-callers published facts for five existing Research IDs."""
    if scholarship_id not in _REFERENCES:
        raise ValueError("No source-verified funding reference for this scholarship")
    return {
        **deepcopy(_REFERENCES[scholarship_id]),
        "funding_stage": "published_reference_only_not_award_or_eligibility",
        "award_received": "not_determined",
        "awarded_amount_for_applicant": None,
        "amount_not_a_prolog_eligibility_input": True,
        "current_live_source_rechecked_on": "2026-12-12",
    }


# Application and post-award terms verified on the five providers' own
# scholarship pages (2026-12-12).  None is an additional pre-award Prolog
# eligibility rule.  In particular a scholarship holder's future obligations
# MUST NOT be used to reject an applicant with no scholarship offer.
_OFFICIAL_TERMS: dict[str, dict[str, Any]] = {
    "oxford_clarendon_scholarship": {
        "application_method": "automatic_consideration_with_timely_new_course_application",
        "separate_scholarship_application_required": False,
        "application_timing": "relevant_December_or_January_course_funding_deadline",
        "selection": "academic_merit_and_potential_competitive_not_guaranteed",
        "scheme_scope_reference": {
            "source_url": "https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon",
            "degree_types": ["masters", "dphil"],
            "study_modes": ["full_time", "part_time"],
            "nationality_restriction": False,
            "subject_restriction": False,
            "course_specific_deadline_required": True,
            "not_a_verified_course_registry": True,
        },
        "selection_stages": ["course_application", "departmental_admission_and_nomination", "divisional_shortlist", "conditional_scholarship_offer", "funding_package_confirmation"],
        "admission_offer_conditions_still_apply": True,
        "notes": "A deferred graduate offer and continuing the same Oxford degree are excluded by separate reviewed Prolog rules; course-specific dates are not universal.",
    },
    "nus_research_scholarship": {
        "application_method": "indicate_interest_in_gradapp_admission_application",
        "duration": "initially_one_year_renewable_each_semester_at_university_discretion",
        "renewal_condition": "satisfactory_progress",
        "maximum_award_years": {"phd": 4, "research_master": 2},
        "international_student_service_commitment": "Graduate_Assistantship_Programme_after_award",
        "outside_work_or_concurrent_awards": "prior_university_approval_required_while_on_scholarship",
        "specific_service_bond": "none_stated",
        "award_conditions_reference": {
            "source_url": "https://nusgs.nus.edu.sg/wp-content/uploads/2026/07/NUS-Research-Scholarship-Terms-Conditions.pdf",
            "document_version": "2025-10-30",
            "stage": "after_award_only",
            "full_time_required_while_funded": True,
            "singapore_residence_required_while_funded": True,
            "international_assistantship_total_hours": {"phd": 416, "two_year_research_master": 156, "one_year_research_master": 78},
            "international_assistantship_and_other_work_max_hours_per_week": 16,
            "locators": ["clauses 2–9", "Annex A", "Annex B"],
            "funding_stops_on_part_time_conversion": True,
            "phd_post_qualifying_exam_additional_monthly_stipend_cap_sgd": 500,
            "additional_stipend_conditional": True,
            "additional_stipend_latest_candidature_month": 48,
            "separate_travel_or_living_cost_assistance": False,
            "eligibility_rule": False,
        },
        "application_windows": {"august": "faculty_specific_deadline", "january": "faculty_specific_deadline"},
        "application_outcome_months_typical": {"august": "May", "january": "October"},
    },
    "nus_asean_research_scholarship": {
        "application_method": "apply_through_gradapp_admission_application",
        "duration": "initially_one_year_renewable_each_semester_at_university_discretion",
        "renewal_condition": "satisfactory_progress",
        "maximum_award_years": {"phd": 4},
        "international_student_service_commitment": "Graduate_Assistantship_Programme_after_award",
        "outside_work_or_concurrent_awards": "prior_university_approval_required_while_on_scholarship",
        "specific_service_bond": "none_stated",
    },
    "monash_graduate_scholarship": {
        "application_method": "with_research_course_application_or_current_student_portal",
        "separate_specific_scholarship_selection_required": False,
        "awarded_package": "MGS_stipend_only;_tuition_scholarships_separately_assessed",
        "selection": "competitive_academic_excellence_research_outputs_prior_experience",
        "published_round_closing_days": {"international_R1_2027": "02-28", "domestic_R2": "05-31", "international_R3": "08-31", "domestic_R4": "10-31"},
        "rounds_are_application_timing_not_eligibility": True,
        "separate_tuition_award_reference": {
            "source_id": "src_monash_international_tuition_scholarship",
            "source_url": "https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/international-tuition-scholarship",
            "award": "MITS", "covers": ["course_tuition", "single_OSHC"],
            "international_only": True, "separate_competitive_award": True,
            "entitlement_inferred_from_MGS": False,
        },
        "selection_procedure_reference": {
            "source_id": "src_monash_rtp_procedure_review_20261212",
            "source_url": "https://publicpolicydms.monash.edu/Monash/documents/1935809",
            "locator": "Sections 2.6 and 3.1–3.6",
            "competitive_priorities_not_hard_MGS_cutoffs": [
                "first_class_honours_or_equivalent", "full_time", "internal_mode",
                "remaining_duration_over_12_months_EFT", "no_prior_same_level_research_degree",
                "no_prior_government_or_Monash_research_award_over_six_months"],
            "equivalent_government_fee_award_restriction_applies_to_tuition_sponsorship_not_MGS_stipend": True,
            "procedure_version": "3.1", "amendment_effective": "2026-05-28",
            "review_date": "2027-06-30",
            "stipend_duration_reference": {"phd_eft_years": 3.5, "research_master_eft_years": 2,
                "prior_study_reduces_duration": True, "part_time_pro_rata": True,
                "ceases_at_thesis_submission": True, "locator": "4.7–4.13"},
            "concurrent_stipends_permitted": True, "concurrent_stipends_locator": "4.28.3",
            "concurrent_stipends_automatically_compatible": False,
            "concurrent_stipends_termination_exception_locator": "6.3.7 (cross-reference to 2.6)",
            "concurrent_stipends_review_note": "Clause 6.3.7 retains a termination provision for another equivalent stipend above 75% of the stipend rate and noncompliance with clause 2.6. Clause 2.6 concerns fee sponsorship. Do not infer unconditional compatibility; obtain clarification for the specific award package.",
            "post_award_conditions_locator": "4.10–4.24, 4.28–4.49, 6.1–6.4",
            "post_award_conditions_summary": "Prior enrolment reduces tenure; approved leave can suspend or adjust funding; thesis submission or maximum tenure ends funding. Progress, enrolment, approved load/mode and truthful information must be maintained. These are not new-applicant rejection rules.",
            "external_mode_reference": "Domestic off-campus within Australia considered only in limited cases (3.4); international students subject to ESOS cannot enrol externally (3.5). Do not infer ESOS status from nationality.",
            "part_time_reference": "Domestic case-by-case conversion (4.42); international ESOS part-time stipend exception requires compassionate or compelling circumstances (4.44). Do not infer blanket ineligibility or approval.",
            "current_student_reference": "Current Monash research students may apply; start no earlier than offer date (4.17). Prior enrolment reduces award duration (4.9).",
            "joint_home_reference": "Partner-home joint awards are excluded from this procedure; Monash-home students use normal Monash procedures plus partner admission requirements.",
            "part_time_is_not_blanket_exclusion": True,
            "part_time_requires_applicable_exception_review": True,
            "study_load_locator": "3.3.2, 4.42–4.44",
        },
        "notes": "The stipend and separately packaged tuition award must not be treated as one automatic entitlement.",
    },
    "melbourne_graduate_research_2026_review": {
        "application_method": "new_student_automatic_consideration_after_timely_research_course_application",
        "current_or_deferred_student_process": "faculty_specific_reconsideration_not_automatically_in_new_applicant_route",
        "awarded_package": "fee_offset_only_or_competitive_stipend_plus_fee_offset",
        "selection": "academic_results_and_research_potential_for_stipend_award",
        "feit_mphil_2027_rounds": {
            "source_url": "https://study.unimelb.edu.au/find/courses/graduate/master-of-philosophy-engineering-and-it/fees",
            "source_id": "src_melbourne_engineering_it_mphil_2027",
            "scope": "FEIT_MPhil_2027_application_timing_only",
            "rounds": [
                {"round": 1, "commencement": "Jan-Jun 2027", "closing_date": "2026-07-19"},
                {"round": 2, "commencement": "Jan-Jun 2027", "closing_date": "2026-10-11"},
                {"round": 3, "commencement": "Jul-Dec 2027", "closing_date": "2027-01-17"},
                {"round": 4, "commencement": "Jul-Dec 2027", "closing_date": "2027-04-25"},
            ],
            "complete_application_required_for_round": True,
            "eligibility_rule": False,
        },
        "faculty_reconsideration_reference": {
            "source_id": "src_melbourne_faculty_reconsideration",
            "source_url": "https://scholarships.unimelb.edu.au/graduate-research-scholarship-applications-deferring-and-current-candidates",
            "FEIT_current_or_deferred_new_consideration": False,
            "other_faculties_vary": True, "existing_award_deferral_separate": True,
        },
        "award_terms_reference": {
            "source_id": "src_melbourne_grs_terms_20261212",
            "source_url": "https://gradresearch.unimelb.edu.au/scholarships/graduate-research-scholarship-terms-and-conditions",
            "stage": "after_award", "prior_study_reduces_duration": True,
            "part_time_stipend_fraction": 0.5,
            "concurrent_equivalent_commonwealth_fee_award_restriction": "RTP_offset_only",
            "historical_2026_terms_verified": False,
        },
        "notes": "The official page describes both packages; an initial screen does not confer a stipend.",
    },
}


def official_research_application_award_terms(scholarship_id: str) -> dict[str, Any]:
    """Source-backed information, kept separate from eligibility and awards.

    Every entry points back to exactly the same official scholarship detail page
    registered for its funding data.  Does not assert complete historical
    policy release or attempt to infer an applicant's adherence to future terms.
    """
    from . import verified_catalog

    if scholarship_id not in _OFFICIAL_TERMS:
        raise ValueError("No reviewed official scholarship terms for this ID")
    base = _REFERENCES[scholarship_id]
    source = [x for x in verified_catalog.get_verified_sources()
              if x.get("id") == base["source_id"]]
    scholarship = [x for x in verified_catalog.get_verified_scholarships()
                   if x.get("id") == scholarship_id]
    if (len(source) != 1 or source[0].get("url", "").rstrip("/") != base["source_url"].rstrip("/")
            or len(scholarship) != 1
            or scholarship[0].get("official_scholarship_url", "").rstrip("/") != base["source_url"].rstrip("/")
            or base["source_id"] not in scholarship[0].get("source_ids", [])):
        raise RuntimeError("Official research scholarship policy URL/source mismatch")
    if scholarship_id == "melbourne_graduate_research_2026_review":
        reference = _OFFICIAL_TERMS[scholarship_id]["feit_mphil_2027_rounds"]
        matching = [x for x in verified_catalog.get_verified_sources()
                    if x.get("id") == reference["source_id"]]
        if (len(matching) != 1 or matching[0].get("url") != reference["source_url"]
                or matching[0].get("status") != "official_source_reviewed"
                or matching[0].get("program_id") != "melbourne_engineering_it_mphil_2027"):
            raise RuntimeError("FEIT MPhil timing source mismatch")
    # Validate all newly published reference identities independently of eligibility.
    for key in ('separate_tuition_award_reference', 'selection_procedure_reference',
                'faculty_reconsideration_reference', 'award_terms_reference'):
        ref = _OFFICIAL_TERMS[scholarship_id].get(key)
        if ref is None:
            continue
        rows = [x for x in verified_catalog.get_verified_sources() if x.get('id') == ref['source_id']]
        if (len(rows) != 1 or rows[0].get('url') != ref['source_url']
                or rows[0].get('status') != 'official_source_reviewed'):
            raise RuntimeError('Official award stage reference mismatch')
    return {
        **deepcopy(_OFFICIAL_TERMS[scholarship_id]),
        "source_id": base["source_id"],
        "official_scholarship_url": base["source_url"],
        "policy_stage": "application_and_after_award_information_only",
        "eligibility_inference_engine": "swi_prolog_only",
        "eligibility_result": "not_evaluated_here",
        "award_received": "not_determined",
        "verified_page_checked_on": "2026-12-12",
    }
