
import { maastricht2027Programmes } from "./maastricht2027Programmes";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";

import AcademicBackground from "./components/AcademicBackground";
import { hasVerifiedCourseworkGap } from "./utils/courseworkPrompt";
import type {
  AcademicField,
  AcademicDegreeRecord,
  AcademicCourseRecord,
} from "./components/AcademicBackground";

import DestinationPreferences from "./components/DestinationPreferences";
import GermanGradeConversion from "./components/GermanGradeConversion";
import GpaScalePreview from "./components/GpaScalePreview";
import { officialGpaQualification, GPA_STUDY_OPTIONS } from "./utils/gpaStudyBasis";
import { EXTRA_DEMOS, inlineFieldFor, type Answer } from "./utils/guidedEligibility";

import ResearchExperience from "./components/ResearchExperience";
import type { ResearchExperienceRecord } from "./components/ResearchExperience";

import ResearchPapers from "./components/ResearchPapers";
import type { ResearchPaper } from "./components/ResearchPapers";

import ResearchProposal, {
  EMPTY_RESEARCH_PROPOSAL,
} from "./components/ResearchProposal";
import type { ResearchProposalData } from "./components/ResearchProposal";

import Qualifications from "./components/Qualifications";
import type {
  LanguageCertificate,
  AcademicTest,
} from "./components/Qualifications";

import EligibilityTree from "./components/EligibilityTree";
import EvidenceAuditPanel from "./components/EvidenceAuditPanel";
import AppLayout, { type ScholarPathView } from "./components/layout/AppLayout";
import ScholarshipDashboard, { type DashboardAssessment, type StagedScholarshipPreview as DashboardStagedScholarshipPreview } from "./components/scholarships/ScholarshipDashboard";
import ProgrammeDecisionPanel from "./components/scholarships/ProgrammeDecisionPanel";
import { assertFinalScreeningIntegrity, type ProgrammeDiscoveryRow } from "./utils/profileComparison";


import type {
  EvidenceAudit,
  EvidenceSource,
} from "./components/EvidenceAuditPanel";

import type {
  EligibilityCondition,
  EligibilityStatus,
} from "./components/EligibilityTree";


import {
  countryMatches,
  isGeographicScopeLabel,
  normalizeCountry,
  scholarshipCountryMatches,
  scholarshipDegreeMatches,
  scholarshipGeographyUncertain,
} from "./utils/opportunityFilters";

import "./App.css";
import "./components/layout/AppLayout.css";

// ==========================================================
// 1. CONFIGURATION
// ==========================================================

const API_URL = "http://127.0.0.1:8000";

const DEFAULT_COUNTRIES = [
  "Australia",
  "Austria",
  "Belgium",
  "Canada",
  "China",
  "Denmark",
  "Finland",
  "France",
  "Germany",
  "Hong Kong",
  "Ireland",
  "Italy",
  "Japan",
  "Netherlands",
  "New Zealand",
  "Norway",
  "Singapore",
  "South Korea",
  "Spain",
  "Sweden",
  "Switzerland",
  "Taiwan",
  "United Kingdom",
  "United States",
];

// ==========================================================
// 2. TYPES
// ==========================================================

type Verification = {
  source_id?: string;
  status?: string;
  eligibility_automation_ready?: boolean;
  requirements_complete?: boolean;
};

type Program = {
  id: string;
  source_ids?: string[];
  program_name?: string;
  university?: string;
  country?: string;
  degree_level?: string;
  field?: string;
  fields?: string[];
  verification?: Verification;
  study_mode_options?: Array<"full_time" | "part_time">;
  study_mode_evidence?: { source_id: string; source_url: string; evidence_excerpt: string; indicative_duration_by_mode: { full_time?: string; part_time?: string }; availability_note: string };
  programme_discovery_funding_notice?: string;
};

// Field-fit classifications come only from SWI-Prolog. They are NOT admissions
// or scholarship eligibility outcomes. Unknown results must stay discoverable.
type ProgrammeFitState = "direct_match" | "interdisciplinary_match" | "not_matched" | "unknown";
type ProgrammeFitShortlist = {
  target_field: string | null;
  degree_level: string | null;
  programmes: ProgrammeDiscoveryRow[];
};

function studyModeDiscoveryLabel(status?: string): string {
  switch (status) {
    case "published_option": return "Published on official course page";
    case "not_documented_on_reviewed_page": return "Not documented on reviewed page — check with university";
    default: return "Not yet verified — programme remains discoverable";
  }
}

type Scholarship = {
  id: string;
  source_ids?: string[];
  name?: string;
  provider?: string;
  university?: string;
  country?: string;
  countries?: string[];
  funding_type?: string;
  funding_details?: import("./utils/profileComparison").FundingMetadata;
  eligible_degree_levels?: string[];
  verification?: Verification;
};

type ProfileForm = {
  maastricht_2027_programme: string;
  is_maastricht_2027_non_excluded_nationality: "" | "yes" | "no";
  has_maastricht_2027_no_excluded_dual_citizenship: "" | "yes" | "no";
  is_maastricht_2027_participating_full_time_master: "" | "yes" | "no";
  has_maastricht_2027_no_dutch_degree_enrolment: "" | "yes" | "no";
  maastricht_date_of_birth: string;
  has_maastricht_2027_ambassador_commitment: "" | "yes" | "no";
  has_maastricht_2027_met_specific_programme_admission_requirements: "" | "yes" | "no";
  is_guiprs_2027_non_domestic_student: "" | "yes" | "no";
  has_guiprs_2027_eligible_hdr_enrolment: "" | "yes" | "no";
  has_guiprs_2027_honours_2a_or_equivalent: "" | "yes" | "no";
  has_guiprs_2027_within_two_applications_five_years: "" | "yes" | "no";
  has_guprs_2027_eligible_hdr_entry_or_enrolment: "" | "yes" | "no";
  has_guprs_2027_first_class_honours: "" | "yes" | "no";
  has_guprs_2027_significant_research_masters: "" | "yes" | "no";
  has_guprs_2027_dean_approved_equivalent_research: "" | "yes" | "no";
  has_guprs_2027_no_same_or_higher_degree_conflict: "" | "yes" | "no";
  has_guprs_2027_prior_candidature_within_limit: "" | "yes" | "no";
  has_guprs_2027_no_prior_candidature_credit_request: "" | "yes" | "no";
  has_guprs_2027_no_previous_equivalent_award: "" | "yes" | "no";
  has_guprs_2027_previous_award_exception: "" | "yes" | "no";
  has_guprs_2027_prior_award_terminated_within_six_months: "" | "yes" | "no";
  has_guprs_2027_prior_award_for_lower_degree: "" | "yes" | "no";
  has_guprs_2027_prior_award_transfer_application: "" | "yes" | "no";
  has_guprs_2027_no_recent_australia_award: "" | "yes" | "no";
  has_guprs_2027_dfat_approval: "" | "yes" | "no";
  has_guprs_2027_within_two_applications_five_years: "" | "yes" | "no";

  is_gks_u_born_after_2002_03_01: "" | "yes" | "no";
  has_gks_u_2027_non_korean_applicant_citizenship: "" | "yes" | "no";
  has_gks_u_2027_invited_citizenship_for_selected_route: "" | "yes" | "no";
  has_gks_u_2027_officially_confirmed_uic_route: "" | "yes" | "no";

  has_gks_u_non_korean_parent_citizenship: "" | "yes" | "no";
  has_gks_u_eligible_previous_education_by_2026_12_31: "" | "yes" | "no";
  has_no_gks_u_prior_bachelors_degree: "" | "yes" | "no";
  has_no_gks_u_korean_secondary_or_associate_education: "" | "yes" | "no";
  has_no_gks_u_prior_korean_gov_degree_scholarship: "" | "yes" | "no";
  jasso_official_prior_year_grade_coefficient: string;
  jasso_eju_japanese_language_score: string;
  is_jasso_grade_equivalence_officially_confirmed: "" | "yes" | "no";
  is_jasso_language_exempt_preparatory_route: "" | "yes" | "no";
  has_jasso_jlpt_n2_or_higher: "" | "yes" | "no";
  has_jasso_recognized_japanese_level: "" | "yes" | "no";
  has_jasso_english_cefr_b2_or_higher: "" | "yes" | "no";
  jasso_non_tuition_monthly_allowance_jpy: string;
  is_jasso_privately_financed: "" | "yes" | "no";
  has_jasso_student_residence_status: "" | "yes" | "no";
  is_jasso_eligible_enrollment_route: "" | "yes" | "no";
  has_no_jasso_incompatible_scholarship: "" | "yes" | "no";
  has_no_jasso_exchange_support: "" | "yes" | "no";
  jasso_japan_supporter_income_compliant_or_absent: "" | "yes" | "no";

  nationality: string;
  previous_field_of_study: string;
  target_field_of_study: string;
  target_degree_level: string;
  study_mode: "" | "full_time" | "part_time";
  nus_scitech_programme_name: string;
  nus_scitech_asian_citizen: "" | "yes" | "no";
  deakin_programme_code: string;
  nus_transfer_status: "" | "yes" | "no";
  nus_undergraduate_application: "" | "yes" | "no";
  nus_melbourne_dvm_route: "" | "yes" | "no";
  griffith_international_fee_paying: "" | "yes" | "no";
  griffith_meets_entry_requirements: "" | "yes" | "no";
  griffith_excluded_programme: "" | "yes" | "no"; // legacy API compatibility only
  griffith_merit_excluded_programme: "" | "yes" | "no";
  griffith_vc_excluded_programme: "" | "yes" | "no";
  griffith_vc_programme_code: string;
  griffith_vc_programme_route: string;
  griffith_vc_delivery_mode: string;
  griffith_vc_au_nz_citizenship: "" | "yes" | "no";
  griffith_offer_by_deadline: "" | "yes" | "no";
  griffith_commencement_intake: "" | "2025-T3" | "2026-T1" | "2026-T2" | "2026-T3" | "2027-T1" | "2027-T2" | "2027-T3";
  griffith_new_commencing_student: "" | "yes" | "no";
  bristol_has_applied_to_eligible_programme: "" | "yes" | "no";
  bristol_overseas_fee: "" | "yes" | "no";
  bristol_meets_entry: "" | "yes" | "no";
  bristol_ug_met_ucas_offer_by_aug31: "" | "yes" | "no";
  bristol_offer_by_2027_04_08: "" | "yes" | "no";
  bristol_multiple_offers: "" | "yes" | "no";
  bristol_selected_offer: "" | "yes" | "no";
  bristol_september_2027_entry: "" | "yes" | "no";
  unsw_international_student: "" | "yes" | "no";
  unsw_scientia_offer_oct2026: "" | "yes" | "no";
  unsw_scientia_pending_year12_uac: "" | "yes" | "no";
  unsw_scientia_t1_2027_route: "" | "yes" | "no";
  unsw_isa_statement_500: "" | "yes" | "no";
  unsw_isa_admission_offer: "" | "yes" | "no";
  unsw_isa_new_route: "" | "yes" | "no";
  unsw_isa_eligible_country: "" | "yes" | "no";
  unsw_isa_not_current_student: "" | "yes" | "no";
  unsw_isa_completed_undergrad_to_postgrad: "" | "yes" | "no";
  unsw_isa_tuition_payable: "" | "yes" | "no";

  unsw_isa_2026_27_start: "" | "yes" | "no";
  bristol_firm_ucas: "" | "yes" | "no";
  bristol_in_person: "" | "yes" | "no";
  bristol_external_full_tuition: "" | "yes" | "no";
  oxford_new_degree_funding_deadline: "" | "yes" | "no";
  oxford_has_deferred_graduate_offer: "" | "yes" | "no";
  oxford_is_continuing_same_degree: "" | "yes" | "no";
  is_monash_merit_international_student: "" | "yes" | "no";
  has_monash_merit_unconditional_offer: "" | "yes" | "no";
  is_monash_merit_australian_campus: "" | "yes" | "no";
  is_monash_merit_current_student: "" | "yes" | "no";
  is_monash_merit_australian_year12_student: "" | "yes" | "no";
  is_monash_merit_md_commencing: "" | "yes" | "no";
  is_monash_merit_pathway_programme: "" | "yes" | "no";
  is_monash_merit_transfer_applicant: "" | "yes" | "no";
  is_monash_merit_full_time_long_term_staff: "" | "yes" | "no";
  is_deakin_excellence_new_international_student: "" | "yes" | "no";
  meets_deakin_excellence_programme_entry_requirements: "" | "yes" | "no";
  is_deakin_excellence_health_quota_programme: "" | "yes" | "no";
  is_deakin_excellence_resident_in_home_country: "" | "yes" | "no";
  is_deakin_new_international_student: "" | "yes" | "no";
  meets_deakin_programme_entry_requirements: "" | "yes" | "no";
  is_deakin_excluded_health_programme: "" | "yes" | "no";
  has_accepted_deakin_scholarship_terms: "" | "yes" | "no";
  is_deakin_resident_in_india: "" | "yes" | "no";
  gpa: string;
  gpa_scale: string;
  gpa_minimum_passing_grade: string;
  gpa_education_level: "" | "secondary" | "university";
  gpa_study_completed: "" | "completed_degree" | "full_time_year" | "other";
  budget_usd: string;
};

type ApplicationCalendarStatus = {
  status: "open" | "closed" | "upcoming" | "unknown";
  as_of_date: string;
  calendar_timezone?: string;
  precision?: "calendar_date_only";
  application_mode?: "automatic_consideration" | "admission_linked_statement" | "separate_application";
  opening_time?: string | null;
  deadline_time?: string | null;
  note?: string;
  source_reviewed_on?: string;
  rounds?: {id: string; audience: string; status: "open" | "closed" | "upcoming" | "unknown"; opens_on: string | null; closes_on: string | null}[];
  cycle: string | null;
  opens_on: string | null;
  closes_on: string | null;
  source_url: string | null;
  reason: string;
  separate_from_eligibility: true;
  verified_round?: string | null;
  verified_round_status?: "open" | "closed" | "upcoming" | "unknown" | null;
  published_other_round?: {
    round: string;
    published_deadline_day_month: string;
    cycle_year_verified: boolean;
    status: "unknown";
    source_id: string;
    source_url: string;
  } | null;
};

type EvaluationItem = {
  target_id: string;

  // Backend returns "admission", not "program".
  target_type: "admission" | "scholarship";

  status: EligibilityStatus;
  reason?: string;
  evaluation_performed: boolean;
  reasoning_engine?: string;
  conditions: EligibilityCondition[];
  evidence_audit?: EvidenceAudit;
  availability_checked?: boolean;
  application_status_detail?: ApplicationCalendarStatus;
  bounded_initial_scheme_eligibility?: BoundedInitialScreen;
};

// Narrow, source-reviewed prerequisite checks. NEVER replace overall scholarship status.
type BoundedInitialScreen = {
  scholarship_id: string;
  selected_programme_id?: string;
  declared_minimum_preview?: NonNullable<DashboardAssessment["boundedInitial"]>["declared_minimum_preview"];
  status: "eligible" | "ineligible" | "unknown";
  evaluation_performed: boolean;
  reasoning_engine: string;
  entry_cycle?: string;
  release_type?: string;
  conditions?: EligibilityCondition[];
  catalog_wide_release: false;
  overall_catalog_scholarship_eligibility: "unknown";
  application_timing?: { status: string; reasoning_engine: string; official_deadline_date?: string; official_source_url?: string; conditions?: EligibilityCondition[]; reason?: string; automatic_consideration?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[] } };
    language_score_preview?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[]; official_source_url?: string; notice?: string; reason?: string };
  notice?: string;
  reason?: string;
};

type EvaluationResponse = {
  overall_status: EligibilityStatus;
  reasoning_engine?: string;
  results: EvaluationItem[];
  note?: string;
};

// Staged criteria are a separate, non-authoritative preview. These results
// MUST NOT be merged into Assessment.status or eligibility rankings.
type StagedUnresolvedInput = {
  field: string;
  input_state: string;
  is_applicability_prerequisite?: boolean;
};

type StagedScholarshipPreview = {
  nus_computing_admission_preview?: DashboardStagedScholarshipPreview["nus_computing_admission_preview"];
  published_initial_policy_assessment?: {
    scope: "reviewed_public_initial_applicant_conditions_only";
    status: "meets_published_initial_conditions" | "fails_published_initial_conditions" | "insufficient_applicant_information";
    prolog_status: EligibilityStatus;
    reasoning_engine: "swi_prolog";
    checked_requirement_count: number;
    award_selection_verified: false;
    overall_scholarship_eligibility: "unknown";
    notice: string;
  } | null;
  scholarship_id: string;
  status: string;
  staged_requirement_count: number;
  staged_requirements_result?: {
    reasoning_engine?: string;
    status?: EligibilityStatus;
    conditions?: EligibilityCondition[];
  } | null;
  unresolved_staged_inputs?: StagedUnresolvedInput[] | null;
  unresolved_mandatory_requirements?: string[];
  overall_scholarship_eligibility: "unknown";
  eligibility_automation_activated: false;
};

// UI question sequencing only; the SWI-Prolog tree remains the source of truth.
// Remove the ambassador leaf and require all *other* staged Maastricht
// requirements to be satisfied before asking for a future commitment.
// Missing/unsupported Prolog results must never unlock this prompt.
function maastrichtPrerequisitesMet(conditions: EligibilityCondition[]): boolean {
  const ambassador = "has_maastricht_2027_ambassador_commitment";
  function containsAmbassador(node: EligibilityCondition): boolean {
    return node.field === ambassador || Boolean(node.children?.some(containsAmbassador));
  }
  if (!conditions.some(containsAmbassador)) return false;
  function statusWithoutAmbassador(condition: EligibilityCondition): EligibilityStatus | null {
    if (condition.field === ambassador) return null;
    const children = condition.children;
    if (!children?.length) return condition.status;
    // Groups unrelated to the ambassador retain their SWI-Prolog verdict.
    if (!containsAmbassador(condition)) return condition.status;
    const remaining = children.map(statusWithoutAmbassador).filter(
      (status): status is EligibilityStatus => status !== null
    );
    if (!remaining.length) return null;
    switch (condition.operator) {
      case "all":
        return remaining.includes("violated") ? "violated" : remaining.includes("unknown") ? "unknown" : "satisfied";
      case "any":
        return remaining.includes("satisfied") ? "satisfied" : remaining.includes("unknown") ? "unknown" : "violated";
      case "not":
        return remaining[0] === "satisfied" ? "violated" : remaining[0] === "violated" ? "satisfied" : "unknown";
      case "at_least": {
        const required = condition.count ?? condition.minimum ?? condition.k;
        if (typeof required !== "number") return "unknown";
        const satisfied = remaining.filter((value) => value === "satisfied").length;
        const possible = remaining.filter((value) => value !== "violated").length;
        return satisfied >= required ? "satisfied" : possible < required ? "violated" : "unknown";
      }
      default:
        return "unknown";
    }
  }
  const statuses = conditions.map(statusWithoutAmbassador).filter(
    (status): status is EligibilityStatus => status !== null
  );
  return statuses.length > 0 && statuses.every((status) => status === "satisfied");
}

type StagedComparisonResponse = {
  scope: string;
  catalog_count: number;
  selected_count: number;
  results: StagedScholarshipPreview[];
  overall_scholarship_eligibility: "unknown";
  eligibility_automation_activated: false;
};

type Assessment = {
  id: string;
  type: "program" | "scholarship";
  name: string;
  subtitle: string;
  status: EligibilityStatus;
  reason: string;
  conditions: EligibilityCondition[];
  evaluationPerformed: boolean;
  reasoningEngine?: string;
  geographyUncertain?: boolean;
  evidenceAudit?: EvidenceAudit;
  sourceIds?: string[];
  boundedInitial?: BoundedInitialScreen;
  applicationStatus?: ApplicationCalendarStatus;
  error?: string;
};

// ==========================================================
// 3. DEFAULT PROFILE
// ==========================================================

const EMPTY_PROFILE: ProfileForm = {
  nationality: "Vietnam",
  previous_field_of_study: "",
  target_field_of_study: "",
  target_degree_level: "",
  study_mode: "",
  nus_scitech_programme_name: "",
  nus_scitech_asian_citizen: "",
  deakin_programme_code: "",
  nus_transfer_status: "",
  nus_undergraduate_application: "",
  nus_melbourne_dvm_route: "",
  griffith_international_fee_paying: "",
  griffith_meets_entry_requirements: "",
  griffith_excluded_programme: "",
  griffith_merit_excluded_programme: "",
  griffith_vc_excluded_programme: "",
  griffith_vc_programme_code: "",
  griffith_vc_programme_route: "",
  griffith_vc_delivery_mode: "",
  griffith_vc_au_nz_citizenship: "",
  griffith_offer_by_deadline: "",
  griffith_commencement_intake: "",
  griffith_new_commencing_student: "",
  bristol_has_applied_to_eligible_programme: "",
  bristol_overseas_fee: "",
  bristol_meets_entry: "",
  bristol_ug_met_ucas_offer_by_aug31: "",
  bristol_offer_by_2027_04_08: "",
  bristol_multiple_offers: "",
  bristol_selected_offer: "",
  bristol_september_2027_entry: "",
  is_gks_u_born_after_2002_03_01: "",
  maastricht_2027_programme: "",
  is_maastricht_2027_non_excluded_nationality: "",
  has_maastricht_2027_no_excluded_dual_citizenship: "",
  is_maastricht_2027_participating_full_time_master: "",
  has_maastricht_2027_no_dutch_degree_enrolment: "",
  maastricht_date_of_birth: "",
  has_maastricht_2027_ambassador_commitment: "",
  has_maastricht_2027_met_specific_programme_admission_requirements: "",
  is_guiprs_2027_non_domestic_student: "",
  has_guiprs_2027_eligible_hdr_enrolment: "",
  has_guiprs_2027_honours_2a_or_equivalent: "",
  has_guiprs_2027_within_two_applications_five_years: "",
  has_guprs_2027_eligible_hdr_entry_or_enrolment: "",
  has_guprs_2027_first_class_honours: "",
  has_guprs_2027_significant_research_masters: "",
  has_guprs_2027_dean_approved_equivalent_research: "",
  has_guprs_2027_no_same_or_higher_degree_conflict: "",
  has_guprs_2027_prior_candidature_within_limit: "",
  has_guprs_2027_no_prior_candidature_credit_request: "",
  has_guprs_2027_no_previous_equivalent_award: "",
  has_guprs_2027_previous_award_exception: "",
  has_guprs_2027_prior_award_transfer_application: "",
  has_guprs_2027_prior_award_for_lower_degree: "",
  has_guprs_2027_prior_award_terminated_within_six_months: "",
  has_guprs_2027_no_recent_australia_award: "",
  has_guprs_2027_dfat_approval: "",
  has_guprs_2027_within_two_applications_five_years: "",


  has_gks_u_2027_non_korean_applicant_citizenship: "",
  has_gks_u_2027_invited_citizenship_for_selected_route: "",
  has_gks_u_2027_officially_confirmed_uic_route: "",

  has_gks_u_non_korean_parent_citizenship: "",
  has_gks_u_eligible_previous_education_by_2026_12_31: "",
  has_no_gks_u_prior_bachelors_degree: "",
  has_no_gks_u_korean_secondary_or_associate_education: "",
  has_no_gks_u_prior_korean_gov_degree_scholarship: "",
  jasso_official_prior_year_grade_coefficient: "",
  jasso_eju_japanese_language_score: "",
  is_jasso_grade_equivalence_officially_confirmed: "",
  is_jasso_language_exempt_preparatory_route: "",
  has_jasso_jlpt_n2_or_higher: "",
  has_jasso_recognized_japanese_level: "",
  has_jasso_english_cefr_b2_or_higher: "",
  jasso_non_tuition_monthly_allowance_jpy: "",
  is_jasso_privately_financed: "",
  has_jasso_student_residence_status: "",
  is_jasso_eligible_enrollment_route: "",
  has_no_jasso_incompatible_scholarship: "",
  has_no_jasso_exchange_support: "",
  jasso_japan_supporter_income_compliant_or_absent: "",
  unsw_international_student: "",
  unsw_isa_2026_27_start: "",
  unsw_isa_new_route: "",
  unsw_isa_eligible_country: "",
  unsw_isa_not_current_student: "",
  unsw_isa_completed_undergrad_to_postgrad: "",
  unsw_isa_tuition_payable: "",
  unsw_isa_admission_offer: "",
  unsw_isa_statement_500: "",
  unsw_scientia_t1_2027_route: "",
  unsw_scientia_offer_oct2026: "",
  unsw_scientia_pending_year12_uac: "",
  bristol_firm_ucas: "",
  bristol_in_person: "",
  bristol_external_full_tuition: "",
  oxford_new_degree_funding_deadline: "",
  oxford_has_deferred_graduate_offer: "",
  oxford_is_continuing_same_degree: "",
  is_monash_merit_international_student: "",
  has_monash_merit_unconditional_offer: "",
  is_monash_merit_australian_campus: "",
  is_monash_merit_current_student: "",
  is_monash_merit_australian_year12_student: "",
  is_monash_merit_md_commencing: "",
  is_monash_merit_pathway_programme: "",
  is_monash_merit_transfer_applicant: "",
  is_monash_merit_full_time_long_term_staff: "",
  is_deakin_excellence_new_international_student: "",
  meets_deakin_excellence_programme_entry_requirements: "",
  is_deakin_excellence_health_quota_programme: "",
  is_deakin_excellence_resident_in_home_country: "",
  is_deakin_new_international_student: "",
  meets_deakin_programme_entry_requirements: "",
  is_deakin_excluded_health_programme: "",
  has_accepted_deakin_scholarship_terms: "",
  is_deakin_resident_in_india: "",
  gpa: "",
  gpa_scale: "4.0",
  gpa_minimum_passing_grade: "",
  gpa_education_level: "",
  gpa_study_completed: "",
  budget_usd: "",
};

const SAMPLE_PROFILE: ProfileForm = {
  nationality: "Vietnam",
  previous_field_of_study: "software_engineering",
  target_field_of_study: "artificial_intelligence",
  target_degree_level: "master",
  study_mode: "",
  nus_scitech_programme_name: "",
  nus_scitech_asian_citizen: "",
  deakin_programme_code: "",
  nus_transfer_status: "",
  nus_undergraduate_application: "",
  nus_melbourne_dvm_route: "",
  griffith_international_fee_paying: "",
  griffith_meets_entry_requirements: "",
  griffith_excluded_programme: "",
  griffith_merit_excluded_programme: "",
  griffith_vc_excluded_programme: "",
  griffith_vc_programme_code: "",
  griffith_vc_programme_route: "",
  griffith_vc_delivery_mode: "",
  griffith_vc_au_nz_citizenship: "",
  griffith_offer_by_deadline: "",
  griffith_commencement_intake: "",
  griffith_new_commencing_student: "",
  bristol_has_applied_to_eligible_programme: "",
  bristol_overseas_fee: "",
  bristol_meets_entry: "",
  bristol_ug_met_ucas_offer_by_aug31: "",
  bristol_offer_by_2027_04_08: "",
  bristol_multiple_offers: "",
  bristol_selected_offer: "",
  bristol_september_2027_entry: "",
  is_gks_u_born_after_2002_03_01: "",
  maastricht_2027_programme: "",
  is_maastricht_2027_non_excluded_nationality: "",
  has_maastricht_2027_no_excluded_dual_citizenship: "",
  is_maastricht_2027_participating_full_time_master: "",
  has_maastricht_2027_no_dutch_degree_enrolment: "",
  maastricht_date_of_birth: "",
  has_maastricht_2027_ambassador_commitment: "",
  has_maastricht_2027_met_specific_programme_admission_requirements: "",
  is_guiprs_2027_non_domestic_student: "",
  has_guiprs_2027_eligible_hdr_enrolment: "",
  has_guiprs_2027_honours_2a_or_equivalent: "",
  has_guiprs_2027_within_two_applications_five_years: "",
  has_guprs_2027_eligible_hdr_entry_or_enrolment: "",
  has_guprs_2027_first_class_honours: "",
  has_guprs_2027_significant_research_masters: "",
  has_guprs_2027_dean_approved_equivalent_research: "",
  has_guprs_2027_no_same_or_higher_degree_conflict: "",
  has_guprs_2027_prior_candidature_within_limit: "",
  has_guprs_2027_no_prior_candidature_credit_request: "",
  has_guprs_2027_no_previous_equivalent_award: "",
  has_guprs_2027_previous_award_exception: "",
  has_guprs_2027_prior_award_transfer_application: "",
  has_guprs_2027_prior_award_for_lower_degree: "",
  has_guprs_2027_prior_award_terminated_within_six_months: "",
  has_guprs_2027_no_recent_australia_award: "",
  has_guprs_2027_dfat_approval: "",
  has_guprs_2027_within_two_applications_five_years: "",


  has_gks_u_2027_non_korean_applicant_citizenship: "",
  has_gks_u_2027_invited_citizenship_for_selected_route: "",
  has_gks_u_2027_officially_confirmed_uic_route: "",

  has_gks_u_non_korean_parent_citizenship: "",
  has_gks_u_eligible_previous_education_by_2026_12_31: "",
  has_no_gks_u_prior_bachelors_degree: "",
  has_no_gks_u_korean_secondary_or_associate_education: "",
  has_no_gks_u_prior_korean_gov_degree_scholarship: "",
  jasso_official_prior_year_grade_coefficient: "",
  jasso_eju_japanese_language_score: "",
  is_jasso_grade_equivalence_officially_confirmed: "",
  is_jasso_language_exempt_preparatory_route: "",
  has_jasso_jlpt_n2_or_higher: "",
  has_jasso_recognized_japanese_level: "",
  has_jasso_english_cefr_b2_or_higher: "",
  jasso_non_tuition_monthly_allowance_jpy: "",
  is_jasso_privately_financed: "",
  has_jasso_student_residence_status: "",
  is_jasso_eligible_enrollment_route: "",
  has_no_jasso_incompatible_scholarship: "",
  has_no_jasso_exchange_support: "",
  jasso_japan_supporter_income_compliant_or_absent: "",
  unsw_international_student: "",
  unsw_isa_2026_27_start: "",
  unsw_isa_new_route: "",
  unsw_isa_eligible_country: "",
  unsw_isa_not_current_student: "",
  unsw_isa_completed_undergrad_to_postgrad: "",
  unsw_isa_tuition_payable: "",
  unsw_isa_admission_offer: "",
  unsw_isa_statement_500: "",
  unsw_scientia_t1_2027_route: "",
  unsw_scientia_offer_oct2026: "",
  unsw_scientia_pending_year12_uac: "",
  bristol_firm_ucas: "",
  bristol_in_person: "",
  bristol_external_full_tuition: "",
  oxford_new_degree_funding_deadline: "",
  oxford_has_deferred_graduate_offer: "",
  oxford_is_continuing_same_degree: "",
  is_monash_merit_international_student: "",
  has_monash_merit_unconditional_offer: "",
  is_monash_merit_australian_campus: "",
  is_monash_merit_current_student: "",
  is_monash_merit_australian_year12_student: "",
  is_monash_merit_md_commencing: "",
  is_monash_merit_pathway_programme: "",
  is_monash_merit_transfer_applicant: "",
  is_monash_merit_full_time_long_term_staff: "",
  is_deakin_excellence_new_international_student: "",
  meets_deakin_excellence_programme_entry_requirements: "",
  is_deakin_excellence_health_quota_programme: "",
  is_deakin_excellence_resident_in_home_country: "",
  is_deakin_new_international_student: "",
  meets_deakin_programme_entry_requirements: "",
  is_deakin_excluded_health_programme: "",
  has_accepted_deakin_scholarship_terms: "",
  is_deakin_resident_in_india: "",
  gpa: "3.6",
  gpa_scale: "4.0",
  gpa_minimum_passing_grade: "",
  gpa_education_level: "",
  gpa_study_completed: "",
  budget_usd: "15000",
};

const STATUS_LABELS: Record<EligibilityStatus, string> = {
  satisfied: "Requirements Satisfied",
  violated: "Requirements Not Met",
  unknown: "More Information Needed",
};

// The bounded SWI-Prolog screen reports eligible/ineligible/unknown,
// independently of the overall scholarship satisfied/violated/unknown status.
const BOUNDED_STATUS_LABELS: Record<BoundedInitialScreen["status"], string> = {
  eligible: "Initial Prerequisites Satisfied (Limited Scope)",
  ineligible: "Initial Prerequisites Not Met (Limited Scope)",
  unknown: "More Information Needed (Limited Scope)",
};

const STATUS_ORDER: Record<EligibilityStatus, number> = {
  satisfied: 0,
  unknown: 1,
  violated: 2,
};

// ==========================================================
// 4. HELPERS
// ==========================================================

function toOptionalNumber(value: string): number | null {
  if (!value.trim()) return null;

  const number = Number(
    value.trim().replace(",", ".")
  );

  return Number.isFinite(number) ? number : null;
}

function isInvalidNumber(value: string): boolean {
  return (
    value.trim() !== "" &&
    toOptionalNumber(value) === null
  );
}

function displayDegree(value?: string): string {
  switch (value) {
    case "bachelor":
      return "Bachelor's";
    case "master":
      return "Master's";
    case "research_master":
      return "Research Master";
    case "phd":
      return "PhD";
    default:
      return value || "Not specified";
  }
}

function normalizeStatus(
  value: unknown
): EligibilityStatus {
  if (value === "satisfied" || value === "violated") {
    return value;
  }
  // The batch screening API uses canonical user-facing status names, but
  // these may only be passed here after validating SWI-Prolog provenance.
  if (value === "eligible") return "satisfied";
  if (value === "ineligible") return "violated";

  return "unknown";
}

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : "Unexpected error.";
}

function removeLocalIds<T extends { id: string }>(
  items: T[]
): Array<Omit<T, "id">> {
  return items.map((item) => {
    const { id: _localId, ...data } = item;
    void _localId;
    return data;
  });
}

function statusCount(
  items: Assessment[],
  status: EligibilityStatus
): number {
  return items.filter(
    (item) => item.status === status
  ).length;
}

function qualificationYearIsValid(value: string): boolean {
  if (!value.trim()) return true;

  const year = Number(value);

  return (
    Number.isInteger(year) &&
    year >= 1950 &&
    year <= new Date().getFullYear()
  );
}

function getQualificationError(
  languages: LanguageCertificate[],
  academics: AcademicTest[]
): string | null {
  for (const item of languages) {
    // Partial reports are allowed: Prolog will expose unknown operands.
    if (!qualificationYearIsValid(item.test_year)) {
      return (
        `Please enter a valid test year for ` +
        `${item.certificate}.`
      );
    }

    if (item.score.trim() && (
      item.certificate === "IELTS Academic" ||
      item.certificate === "IELTS Academic One Skill Retake" ||
      item.certificate === "IELTS General Training"
    )) {
      const score = toOptionalNumber(item.score);

      if (
        score === null ||
        score < 0 ||
        score > 9 ||
        score * 2 !== Math.round(score * 2)
      ) {
        return (
          "IELTS overall must be between 0 and 9 " +
          "in 0.5-band increments."
        );
      }
    }
  }

  for (const item of academics) {
    // GRE/SAT sections and other partial reports can be assessed independently.
    if (!qualificationYearIsValid(item.test_year)) {
      return `Please enter a valid test year for ${item.exam}.`;
    }

    if (item.score.trim() && item.exam === "SAT") {
      const score = toOptionalNumber(item.score);

      if (
        score === null ||
        !Number.isInteger(score) ||
        score < 400 ||
        score > 1600 ||
        score % 10 !== 0
      ) {
        return (
          "SAT total score must be between 400 and 1600, " +
          "in increments of 10."
        );
      }
    }

    if (item.score.trim() && item.exam === "ACT") {
      const score = toOptionalNumber(item.score);

      if (
        score === null ||
        !Number.isInteger(score) ||
        score < 1 ||
        score > 36
      ) {
        return "ACT composite score must be between 1 and 36.";
      }
    }
  }

  return null;
}

function getLegacyIelts(
  certificates: LanguageCertificate[]
): number | null {
  // Only IELTS Academic can populate the legacy field.
  // Other language/academic tests are never converted.
  const record = certificates.find(
    (item) =>
      item.certificate === "IELTS Academic" &&
      item.score.trim() !== ""
  );

  return record
    ? toOptionalNumber(record.score)
    : null;
}

// ==========================================================
// 5. API
// ==========================================================

async function fetchJson<T>(
  path: string,
  signal: AbortSignal
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(
      `${API_URL}${path}`,
      { signal }
    );
  } catch (caught) {
    if (signal.aborted) throw caught;

    throw new Error(
      `Cannot connect to ${path}. Check FastAPI and CORS.`
    );
  }

  if (!response.ok) {
    throw new Error(
      `${path} returned HTTP ${response.status}`
    );
  }

  return (await response.json()) as T;
}

type FocusedScreeningResponse = {
  scope: "focused_15_verified_scholarship_eligibility";
  screened_count: number;
  final_submission_ids: string[];
  evaluated_count: number;
  results: EvaluationItem[];
};

async function screenFocusedScholarships(
  applicant: Record<string, unknown>
): Promise<FocusedScreeningResponse> {
  const response = await fetch(`${API_URL}/api/verified/screen-mvp-scholarships`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ profile: applicant }),
  });
  if (!response.ok) throw new Error(`Scholarship screening failed: HTTP ${response.status}`);
  const data: FocusedScreeningResponse = await response.json();
  if (data.scope !== "focused_15_verified_scholarship_eligibility" ||
      data.screened_count !== 15 || !Array.isArray(data.results) ||
      data.results.length !== 15 ||
      !Array.isArray(data.final_submission_ids) || data.final_submission_ids.length !== 10 ||
      new Set(data.final_submission_ids).size !== 10 ||
      data.final_submission_ids.some(id => !data.results.some(item => item.target_id === id)) ||
      new Set(data.results.map(item => item.target_id)).size !== 15 ||
      data.results.some(item => item.target_type !== "scholarship" ||
        !["eligible", "ineligible", "conditional", "unknown"].includes(item.status) ||
        (item.evaluation_performed === true &&
         (item.reasoning_engine !== "swi_prolog" ||
          item.evidence_audit?.evidence_status !== "ready")) ||
        (item.evaluation_performed !== true && item.status !== "unknown"))) {
    throw new Error("Scholarship screening response failed evidence/Prolog validation");
  }
  assertFinalScreeningIntegrity(data);
  return data;
}

async function evaluateTargetApi(
  applicant: Record<string, unknown>,
  programId: string | null,
  scholarshipId: string | null
): Promise<EvaluationResponse> {
  const response = await fetch(
    `${API_URL}/api/verified/evaluate-profile`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        profile: applicant,
        program_id: programId,
        scholarship_id: scholarshipId,
      }),
    }
  );

  let data: unknown;

  try {
    data = await response.json();
  } catch {
    throw new Error(
      `Invalid evaluation API response: HTTP ${response.status}`
    );
  }

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;

    if (
      data &&
      typeof data === "object" &&
      "detail" in data
    ) {
      detail = JSON.stringify(data.detail);
    }

    throw new Error(detail);
  }

  if (
    !data ||
    typeof data !== "object" ||
    !("results" in data) ||
    !Array.isArray(data.results)
  ) {
    throw new Error(
      "Unexpected profile evaluation response."
    );
  }

  return data as EvaluationResponse;
}

async function compareStagedScholarships(
  applicant: Record<string, unknown>,
  expectedIds: string[]
): Promise<Record<string, StagedScholarshipPreview>> {
  const response = await fetch(`${API_URL}/api/verified/staged-profile-comparison`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ profile: applicant }),
  });
  if (!response.ok) {
    throw new Error(`Staged SWI-Prolog preview unavailable (HTTP ${response.status})`);
  }
  const data: StagedComparisonResponse = await response.json();
  // Fail closed if the server's preview accidentally changes its meaning.
  if (data.scope !== "staged_subset_only_NOT_overall_eligibility" ||
      data.eligibility_automation_activated !== false ||
      data.overall_scholarship_eligibility !== "unknown" ||
      !Array.isArray(data.results) || data.catalog_count !== expectedIds.length ||
      data.selected_count !== data.results.length ||
      data.results.length !== data.catalog_count) {
    throw new Error("Staged preview response failed its safety contract");
  }
  const byId: Record<string, StagedScholarshipPreview> = {};
  const expected = new Set(expectedIds);
  if (expected.size !== expectedIds.length) {
    throw new Error("Duplicate scholarship IDs in loaded catalog");
  }
  for (const entry of data.results) {
    if (!entry || typeof entry.scholarship_id !== "string" ||
        !expected.has(entry.scholarship_id) ||
        Object.prototype.hasOwnProperty.call(byId, entry.scholarship_id) ||
        entry.eligibility_automation_activated !== false ||
        entry.overall_scholarship_eligibility !== "unknown") {
      throw new Error("Invalid or duplicate staged preview result");
    }
    // A claim labelled as evaluated must actually originate from SWI-Prolog.
    if (entry.status === "partial_prolog_preview" &&
        (entry.staged_requirements_result?.reasoning_engine !== "swi_prolog" ||
         !Array.isArray(entry.staged_requirements_result.conditions))) {
      throw new Error("Staged preview lacks SWI-Prolog evidence");
    }
    const publicAssessment = entry.published_initial_policy_assessment;
    if (publicAssessment != null && (
      entry.status !== "partial_prolog_preview" ||
      publicAssessment.scope !== "reviewed_public_initial_applicant_conditions_only" ||
      publicAssessment.reasoning_engine !== "swi_prolog" ||
      publicAssessment.prolog_status !== entry.staged_requirements_result?.status ||
      publicAssessment.award_selection_verified !== false ||
      publicAssessment.overall_scholarship_eligibility !== "unknown" ||
      publicAssessment.checked_requirement_count !== entry.staged_requirement_count ||
      !({satisfied: "meets_published_initial_conditions", violated: "fails_published_initial_conditions", unknown: "insufficient_applicant_information"} as Record<string, string>)[publicAssessment.prolog_status] ||
      publicAssessment.status !== ({satisfied: "meets_published_initial_conditions", violated: "fails_published_initial_conditions", unknown: "insufficient_applicant_information"} as Record<string, string>)[publicAssessment.prolog_status]
    )) {
      throw new Error("Published initial policy assessment failed its SWI-Prolog safety contract");
    }
    byId[entry.scholarship_id] = entry;
  }
  return byId;
}

function findEvaluationItem(
  response: EvaluationResponse,
  targetId: string,
  type: "admission" | "scholarship"
): EvaluationItem | undefined {
  return response.results.find(
    (item) =>
      item.target_id === targetId &&
      item.target_type === type
  );
}

function assessmentStatus(
  item: EvaluationItem | undefined
): EligibilityStatus {
  if (!item || item.evaluation_performed !== true) return "unknown";
  if (item.evidence_audit?.evidence_status !== "ready") return "unknown";
  return normalizeStatus(item.status);
}

// ==========================================================
// 6. EVALUATE PROGRAMS AND SCHOLARSHIPS
// ==========================================================

async function assessProgram(
  applicant: Record<string, unknown>,
  program: Program
): Promise<Assessment> {
  const base = {
    id: program.id,
    name: program.program_name ?? program.id,
    subtitle: [
      program.university,
      program.country,
      displayDegree(program.degree_level),
    ]
      .filter(Boolean)
      .join(" · "),
    type: "program" as const,
  };

  try {
    const response = await evaluateTargetApi(
      applicant,
      program.id,
      null
    );

    // FIX: Backend returns "admission".
    const item = findEvaluationItem(
      response,
      program.id,
      "admission"
    );

    const evaluated = item?.evaluation_performed === true &&
      item?.reasoning_engine === "swi_prolog" && item?.evidence_audit?.evidence_status === "ready";

    return {
      ...base,
      status: evaluated ? assessmentStatus(item) : "unknown",
      evaluationPerformed: evaluated,
      reasoningEngine: item?.reasoning_engine,
      evidenceAudit: item?.evidence_audit,
      sourceIds: [
        ...(program.source_ids ?? []),
        ...(program.verification?.source_id ? [program.verification.source_id] : []),
      ],
      reason: !evaluated
        ? item?.reason || "Documented admission requirements have not been verified for automated evaluation."
        : item?.reason || "See evaluated admission requirements below.",
      conditions: evaluated ? item?.conditions ?? [] : [],
    };
  } catch (caught) {
    return {
      ...base,
      status: "unknown",
      evaluationPerformed: false,
      reason: "Program evaluation could not be completed.",
      conditions: [],
      error: errorMessage(caught),
    };
  }
}

async function evaluateInBatches<T, R>(
  items: T[],
  evaluator: (item: T) => Promise<R>,
  batchSize = 4
): Promise<R[]> {
  const results: R[] = [];

  for (
    let index = 0;
    index < items.length;
    index += batchSize
  ) {
    const batch = items.slice(index, index + batchSize);

    const evaluated = await Promise.all(
      batch.map(evaluator)
    );

    results.push(...evaluated);
  }

  return results;
}

// ==========================================================
// 7. RESULTS
// ==========================================================

function ResultCard({
  item,
  sourceRegistry,
  onAddCoursework,
}: {
  item: Assessment;
  sourceRegistry: Record<string, EvidenceSource>;
  onAddCoursework: () => void;
}) {
  const hasConditions =
    item.evaluationPerformed &&
    item.conditions.length > 0;

  return (
    <article className="result-item">
      <div className="result-heading">
        <strong>{item.name}</strong>

        <span
          className={`status-tag ${item.status}`}
        >
          {STATUS_LABELS[item.status]}
        </span>
      </div>

      <p className="helper-text">
        {item.subtitle}
      </p>

      <p>{item.reason}</p>

      {item.geographyUncertain && (
        <p className="helper-text">
          Destination eligibility is provisional and
          must be verified independently.
        </p>
      )}

      {item.error && (
        <p
          className="error-message"
          role="alert"
        >
          {item.error}
        </p>
      )}

      {hasVerifiedCourseworkGap(item) && (
        <div className="profile-completeness-notice">
          <strong>Additional academic information needed</strong>
          <p>This opportunity has a verified coursework prerequisite.
          Add relevant completed courses to reassess this requirement.</p>
          <button type="button" className="hero-secondary-btn"
            onClick={onAddCoursework}>Add relevant courses</button>
        </div>
      )}

      <EvidenceAuditPanel
        audit={item.evidenceAudit}
        evaluationPerformed={item.evaluationPerformed}
        sourceIds={item.sourceIds}
        sourceRegistry={sourceRegistry}
      />

      {hasConditions ? (
        <EligibilityTree
          title={
            item.type === "program"
              ? "Admission Requirements"
              : "Scholarship Eligibility Requirements"
          }
          conditions={item.conditions}
        />
      ) : (
        <div className="profile-completeness-notice">
          <strong>
            Detailed Eligibility Assessment Unavailable
          </strong>

          <p>
            This opportunity does not yet have a
            complete evaluated rule set. ScholarPath
            cannot confirm eligibility from the
            available information.
          </p>
        </div>
      )}

      {item.boundedInitial && (
        <section className="profile-completeness-notice" aria-label="Verified limited-scope prerequisite assessment">
          <strong>Research scholarship — limited initial prerequisites</strong>
          <p>Prolog prerequisite result: <strong>{BOUNDED_STATUS_LABELS[item.boundedInitial.status]}</strong>
            {item.boundedInitial.entry_cycle ? ` · Entry cycle ${item.boundedInitial.entry_cycle}` : ""}
          </p>
          <p className="helper-text">The overall scholarship result above remains UNKNOWN. This
            limited check does not verify admission, funding entitlement or award selection.</p>
          {item.boundedInitial.evaluation_performed && item.boundedInitial.conditions?.length ? (
            <EligibilityTree title="Verified initial prerequisites (SWI-Prolog only)"
              conditions={item.boundedInitial.conditions}/>
          ) : (
            <p className="helper-text">Select the reviewed course and provide the required facts
              to run this limited Prolog assessment. Missing or out-of-scope facts stay UNKNOWN.</p>
          )}
        </section>
      )}

      {item.evaluationPerformed &&
        item.reasoningEngine && (
          <p className="helper-text">
            Reasoning engine:{" "}
            {item.reasoningEngine}
          </p>
        )}
    </article>
  );
}

function ResultSection({
  step,
  title,
  description,
  items,
  sourceRegistry,
  onAddCoursework,
}: {
  step: string;
  title: string;
  description: string;
  items: Assessment[];
  sourceRegistry: Record<string, EvidenceSource>;
  onAddCoursework: () => void;
}) {
  return (
    <>
      <div className="section-heading second-heading">
        <span className="step">{step}</span>

        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
      </div>

      <div className="program-discovery-summary">
        <strong>{items.length}</strong>

        <span>
          opportunities screened ·{" "}
          {statusCount(items, "satisfied")} satisfied ·{" "}
          {statusCount(items, "unknown")} unknown ·{" "}
          {statusCount(items, "violated")} not met
        </span>
      </div>

      {items.length === 0 && (
        <p className="academic-no-results">
          No recorded opportunities match these filters.
        </p>
      )}

      {items.map((item) => (
        <ResultCard
          key={`${item.type}-${item.id}`}
          item={item}
          sourceRegistry={sourceRegistry}
          onAddCoursework={onAddCoursework}
        />
      ))}
    </>
  );
}

// ==========================================================
// 8. MAIN APPLICATION
// ==========================================================

export default function App() {
  const [programs, setPrograms] =
    useState<Program[]>([]);

  const [programmeFitById, setProgrammeFitById] =
    useState<Record<string, ProgrammeFitState>>({});
  const [programmeStudyModeById, setProgrammeStudyModeById] =
    useState<Record<string, string>>({});
  const [programmeFitLoading, setProgrammeFitLoading] = useState(false);
  const [programmeFitError, setProgrammeFitError] = useState("");
  const [programmeFitCheckedField, setProgrammeFitCheckedField] = useState("");
  const [analyzedProgrammeRows, setAnalyzedProgrammeRows] = useState<ProgrammeDiscoveryRow[]>([]);
  const [analyzedProgrammeError, setAnalyzedProgrammeError] = useState("");

  // Keep the primary discovery/preview scope independent of the reference catalog.
  const [scholarships, setScholarships] =
    useState<Scholarship[]>([]);
  const [fullCatalogScholarships, setFullCatalogScholarships] =
    useState<Scholarship[]>([]);

  const [evidenceSources, setEvidenceSources] =
    useState<EvidenceSource[]>([]);

  const [academicFields, setAcademicFields] =
    useState<AcademicField[]>([]);

  const [catalogLoading, setCatalogLoading] =
    useState(true);

  const [apiReady, setApiReady] =
    useState(false);

  const [catalogError, setCatalogError] =
    useState("");

  const [profile, setProfile] =
    useState<ProfileForm>({
      ...EMPTY_PROFILE,
    });

  // Selected research route and self-reported official facts for the five
  // bounded Prolog screens. Empty answers mean UNKNOWN, never false.
  const [researchScope, setResearchScope] = useState<Record<string, string>>({});
  function updateResearchScope(key: string, value: string) {
    setResearchScope(previous => ({...previous, [key]: value}));
    clearEvaluation();
  }

  const [academicHistory, setAcademicHistory] =
    useState<AcademicDegreeRecord[]>([]);

  const [coursework, setCoursework] =
    useState<AcademicCourseRecord[]>([]);

  const [courseworkComplete, setCourseworkComplete] =
    useState(false);

  const [papers, setPapers] =
    useState<ResearchPaper[]>([]);

  const [
    researchExperiences,
    setResearchExperiences,
  ] = useState<ResearchExperienceRecord[]>([]);

  const [
    researchProposal,
    setResearchProposal,
  ] = useState<ResearchProposalData>({
    ...EMPTY_RESEARCH_PROPOSAL,
  });

  const [
    languageCertificates,
    setLanguageCertificates,
  ] = useState<LanguageCertificate[]>([]);

  const [
    academicTests,
    setAcademicTests,
  ] = useState<AcademicTest[]>([]);

  const [
    selectedCountries,
    setSelectedCountries,
  ] = useState<string[]>([]);

  const [programId, setProgramId] =
    useState("");

  const [
    programResults,
    setProgramResults,
  ] = useState<Assessment[]>([]);

  const [
    scholarshipResults,
    setScholarshipResults,
  ] = useState<Assessment[]>([]);

  const [focusedScholarshipIds, setFocusedScholarshipIds] = useState<string[]>([]);

  const [stagedPreviews, setStagedPreviews] =
    useState<Record<string, StagedScholarshipPreview>>({});
  const [stagedPreviewError, setStagedPreviewError] = useState("");
  const [analyzedProfile, setAnalyzedProfile] =
    useState<Record<string, unknown> | null>(null);

  const [requestedRouteAward,setRequestedRouteAward]=useState<string|null>(null);
  const [programmeSelections, setProgrammeSelections] = useState<Record<string, string>>({});
  const [programmeContexts, setProgrammeContexts] = useState<Record<string, Record<string,string>>>({});
  const [demoProfile, setDemoProfile] = useState(false);
  const [hasEvaluated, setHasEvaluated] =
    useState(false);

  // Source-backed, scholarship-specific questions appear only when requested
  // from a detail panel after an initial profile analysis.
  const [maastrichtFollowUpOpen, setMaastrichtFollowUpOpen] = useState(false);
  const [maastrichtCommitmentUnlocked, setMaastrichtCommitmentUnlocked] = useState(false);
  const [bristolFollowUpOpen, setBristolFollowUpOpen] = useState(false);
  const [oxfordFollowUpOpen, setOxfordFollowUpOpen] = useState(false);

  // New visitors start in Profile; never show a fabricated matching result.
  const [view, setView] = useState<ScholarPathView>("profile");
  const [policyFocus, setPolicyFocus] = useState<{ group: string } | null>(null);
  const [profileFactFocus, setProfileFactFocus] = useState<string | null>(null);
  useEffect(() => {
    if (view !== "profile" || !profileFactFocus) return;
    const frame = requestAnimationFrame(() => {
      const ids: Record<string,string> = { nationality: "profile-nationality", degree_level: "profile-degree", is_full_time_study: "profile-study-load", gpa: "profile-gpa", gpa_scale: "profile-gpa", gpa_qualification_type: "profile-gpa-details", gpa_minimum_passing_grade: "profile-gpa-details", ielts: "profile-qualifications", toefl: "profile-qualifications", language_certificates: "profile-qualifications", research_papers: "profile-research", academic_history: "profile-academic-history", academic_tests: "profile-qualifications" };
      const target = document.getElementById(ids[profileFactFocus] ?? "profile-section");
      if (target) { if (target instanceof HTMLDetailsElement) target.open = true; target.scrollIntoView({block:"center",behavior:"instant"}); target.focus({preventScroll:true}); }
      setProfileFactFocus(null);
    });
    return () => cancelAnimationFrame(frame);
  }, [view, profileFactFocus]);
  useEffect(() => {
    if (view !== "profile" || !policyFocus) return;
    const frame = requestAnimationFrame(() => {
      const outer = document.getElementById("profile-policy-questions") as HTMLDetailsElement | null;
      const group = document.getElementById(`policy-${policyFocus.group}`) as HTMLDetailsElement | null;
      if (outer) outer.open = true;
      if (group) {
        group.open = true;
        const reference = group.closest("#policy-reference") as HTMLDetailsElement | null;
        if (reference) reference.open = true;
      }
      (group ?? outer)?.scrollIntoView({ block: "start", behavior: "instant" });
      setPolicyFocus(null);
    });
    return () => cancelAnimationFrame(frame);
  }, [view, policyFocus]);


  function navigate(next: ScholarPathView, fromCompletedAnalysis = false) {
    // Do not display matching pages before a profile analysis.
    if (!fromCompletedAnalysis && !hasEvaluated &&
        (next === "scholarships" || next === "saved" || next === "programs")) {
      next = "profile";
    }
    setView(next);
    window.history.replaceState(
      null,
      "",
      next === "home"
        ? window.location.pathname + window.location.search
        : `#${next}`
    );
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  useEffect(() => {
    function sync() {
      const next = window.location.hash.slice(1);
      const allowed: ScholarPathView[] = [
        "home", "scholarships", "saved", "programs", "profile", "results",
      ];
      if (allowed.includes(next as ScholarPathView)) {
        const requiresAnalysis = ["scholarships", "saved", "programs"].includes(next);
        setView(requiresAnalysis && !hasEvaluated ? "profile" : next as ScholarPathView);
      } else {
        setView("profile");
      }
    }
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, [hasEvaluated]);

  const [analyzing, setAnalyzing] =
    useState(false);

  const [error, setError] = useState("");

  const [sampleLoaded, setSampleLoaded] =
    useState(false);

  const profileRef =
    useRef<HTMLElement | null>(null);

  const resultsRef =
    useRef<HTMLElement | null>(null);

  const analysisVersionRef = useRef(0);

  const analysisLockRef = useRef(false);

  // ========================================================
  // 9. LOAD CATALOG
  // ========================================================

  useEffect(() => {
    const controller = new AbortController();

    async function loadData() {
      setCatalogLoading(true);
      setCatalogError("");
      setApiReady(false);

      const responses = await Promise.allSettled([
        fetchJson<{ status: string }>(
          "/api/health",
          controller.signal
        ),
        fetchJson<{ programs: Program[] }>(
          "/api/verified/programs",
          controller.signal
        ),
        fetchJson<{ scholarships: Scholarship[] }>(
          "/api/verified/scholarships?scope=mvp",
          controller.signal
        ),
        fetchJson<{ total: number; scholarships: Scholarship[] }>(
          "/api/verified/scholarships?scope=all",
          controller.signal
        ),
        fetchJson<{ fields: AcademicField[] }>(
          "/api/academic-fields",
          controller.signal
        ),
        fetchJson<{ sources: EvidenceSource[] }>(
          "/api/verified/sources",
          controller.signal
        ),
      ]);

      if (controller.signal.aborted) return;

      const [
        healthResult,
        programResult,
        scholarshipResult,
        fullCatalogResult,
        fieldResult,
        sourceResult,
      ] = responses;

      const problems: string[] = [];

      if (healthResult.status === "fulfilled") {
        setApiReady(
          healthResult.value.status === "ok"
        );
      } else {
        problems.push(
          `Health: ${errorMessage(healthResult.reason)}`
        );
      }

      if (programResult.status === "fulfilled") {
        setPrograms(
          Array.isArray(programResult.value.programs)
            ? programResult.value.programs
            : []
        );
      } else {
        setPrograms([]);
        problems.push(
          `Programs: ${errorMessage(programResult.reason)}`
        );
      }

      if (scholarshipResult.status === "fulfilled") {
        setScholarships(
          Array.isArray(
            scholarshipResult.value.scholarships
          )
            ? scholarshipResult.value.scholarships
            : []
        );
      } else {
        setScholarships([]);
        problems.push(
          `Scholarships: ${errorMessage(
            scholarshipResult.reason
          )}`
        );
      }

      if (fullCatalogResult.status === "fulfilled") {
        const { total, scholarships: records } = fullCatalogResult.value;
        const primary = scholarshipResult.status === "fulfilled" ? scholarshipResult.value.scholarships : [];
        const ids = new Set(Array.isArray(records) ? records.map(record => record.id) : []);
        // Do not silently label a partial or inconsistent response "Full catalog".
        if (Array.isArray(records) && records.length > 0 && records.length === total &&
            ids.size === total && Array.isArray(primary) && primary.every(record => ids.has(record.id))) {
          setFullCatalogScholarships(records);
        } else {
          setFullCatalogScholarships([]);
          problems.push("Full scholarship catalog: incomplete or inconsistent response.");
        }
      } else {
        setFullCatalogScholarships([]);
        problems.push(`Full scholarship catalog: ${errorMessage(fullCatalogResult.reason)}`);
      }

      if (fieldResult.status === "fulfilled") {
        setAcademicFields(
          Array.isArray(fieldResult.value.fields)
            ? fieldResult.value.fields
            : []
        );
      } else {
        setAcademicFields([]);
        problems.push(
          `Academic Fields: ${errorMessage(
            fieldResult.reason
          )}`
        );
      }

      if (sourceResult.status === "fulfilled") {
        setEvidenceSources(Array.isArray(sourceResult.value.sources) ? sourceResult.value.sources : []);
      } else {
        setEvidenceSources([]);
        // Eligibility assessment remains available if source links cannot load.
        // The evidence gate itself is enforced by the backend.
      }

      setCatalogError(problems.join(" | "));
      setCatalogLoading(false);
    }

    void loadData();

    return () => controller.abort();
  }, []);

  // ========================================================
  // 10. DISCOVERY
  // ========================================================

  const availableCountries = useMemo(() => {
    const catalogCountries = [
      ...programs
        .map((program) => program.country)
        .filter(
          (country): country is string =>
            Boolean(country)
        ),

      ...scholarships.flatMap((scholarship) => [
        ...(scholarship.countries ?? []),
        ...(scholarship.country
          ? [scholarship.country]
          : []),
      ]),
    ];

    const countries = new Map<string, string>();

    for (const country of [
      ...DEFAULT_COUNTRIES,
      ...catalogCountries,
    ]) {
      const normalized = normalizeCountry(country);

      if (
        normalized &&
        !isGeographicScopeLabel(country)
      ) {
        countries.set(normalized, country);
      }
    }

    return Array.from(countries.values()).sort(
      (a, b) => a.localeCompare(b)
    );
  }, [programs, scholarships]);

  // Request the existing Batch 223 SWI-Prolog decision endpoint. JavaScript
  // must never infer cross-field matches using name/keyword heuristics.
  useEffect(() => {
    const field = profile.target_field_of_study;
    const degree = profile.target_degree_level;
    if (!field || field === "other" || !apiReady || catalogError) {
      setProgrammeFitById({});
      setProgrammeStudyModeById({});
      setProgrammeFitCheckedField("");
      setProgrammeFitLoading(false);
      setProgrammeFitError("");
      return;
    }
    const controller = new AbortController();
    setProgrammeFitById({});
    setProgrammeStudyModeById({});
    setProgrammeFitCheckedField("");
    setProgrammeFitLoading(true);
    setProgrammeFitError("");
    const params = new URLSearchParams({ target_field: field });
    if (degree) params.set("degree_level", degree);
    if (profile.study_mode) params.set("study_mode", profile.study_mode);
    fetchJson<ProgrammeFitShortlist>(
      `/api/verified/programme-field-matches?${params.toString()}`,
      controller.signal,
    ).then((response) => {
      if (controller.signal.aborted) return;
      const fit: Record<string, ProgrammeFitState> = {};
      const studyModes: Record<string, string> = {};
      for (const result of response.programmes) {
        if (result.study_mode_discovery) studyModes[result.programme_id] = result.study_mode_discovery;
        if (["direct_match", "interdisciplinary_match", "not_matched", "unknown"].includes(result.programme_fit)) {
          fit[result.programme_id] = result.programme_fit;
        }
      }
      setProgrammeFitById(fit);
      setProgrammeStudyModeById(studyModes);
      setProgrammeFitCheckedField(field);
    }).catch((err: unknown) => {
      if (controller.signal.aborted) return;
      setProgrammeFitError(`Programme field fit unavailable: ${errorMessage(err)}. All programmes remain visible as unverified.`);
    }).finally(() => {
      if (!controller.signal.aborted) setProgrammeFitLoading(false);
    });
    return () => controller.abort();
  }, [apiReady, catalogError, profile.target_field_of_study, profile.target_degree_level, profile.study_mode, programs]);

  const visiblePrograms = useMemo(() => {
    // Degree/country are user-controlled filters, not eligibility conclusions.
    // A programme rated UNKNOWN is retained: missing source evidence cannot be
    // silently treated as an exclusion.
    return programs.filter((program) =>
      (!profile.target_degree_level || program.degree_level === profile.target_degree_level) &&
      countryMatches(program.country, selectedCountries)
    ).sort((a, b) => {
      const priority: Record<ProgrammeFitState, number> = {
        direct_match: 0, interdisciplinary_match: 1, unknown: 2, not_matched: 3,
      };
      const active = programmeFitCheckedField === profile.target_field_of_study;
      const aFit = active ? programmeFitById[a.id] ?? "unknown" : "unknown";
      const bFit = active ? programmeFitById[b.id] ?? "unknown" : "unknown";
      return priority[aFit] - priority[bFit];
    });
  }, [programs, selectedCountries, profile.target_degree_level, profile.target_field_of_study,
      programmeFitById, programmeFitCheckedField]);

  const programmeFitLabel = (programId: string) => {
    if (!profile.target_field_of_study || profile.target_field_of_study === "other") return "Not assessed";
    if (programmeFitError) return "Fit unknown — check evidence";
    if (programmeFitLoading || programmeFitCheckedField !== profile.target_field_of_study) return "Checking Prolog fit";
    const fit = programmeFitById[programId] ?? "unknown";
    return {
      direct_match: "Direct IT/field match",
      interdisciplinary_match: "Verified interdisciplinary match",
      not_matched: "Not matched (reviewed scope)",
      unknown: "Fit unknown — check evidence",
    }[fit];
  };

  const visibleScholarships = useMemo(() => {
    return scholarships.filter(
      (scholarship) =>
        scholarshipCountryMatches(
          scholarship,
          selectedCountries
        ) &&
        scholarshipDegreeMatches(
          scholarship,
          profile.target_degree_level
        )
    );
  }, [
    scholarships,
    selectedCountries,
    profile.target_degree_level,
  ]);

  const selectedProgram = programs.find(
    (program) => program.id === programId
  );

  const selectedProgramCountry =
    selectedProgram?.country ?? "";

  const isGermanProgram =
    normalizeCountry(selectedProgramCountry) ===
    "germany";

  const selectedField = academicFields.find(
    (field) =>
      field.id === profile.target_field_of_study
  );

  const programDestinations = new Set(
    programs
      .map((program) => program.country)
      .filter(Boolean)
  ).size;

  const uncertainGeographyCount =
    visibleScholarships.filter((scholarship) =>
      scholarshipGeographyUncertain(
        scholarship,
        selectedCountries
      )
    ).length;

  // ========================================================
  // 11. PROFILE GUIDANCE
  // ========================================================

  const profileSuggestions = useMemo(() => {
    const suggestions: string[] = [];

    if (!profile.target_degree_level) {
      suggestions.push(
        "Select a specific degree level for more focused screening."
      );
    }

    if (!profile.gpa.trim()) {
      suggestions.push(
        "Add your GPA if it is available."
      );
    }

    if (
      !profile.target_field_of_study ||
      profile.target_field_of_study === "other"
    ) {
      suggestions.push(
        "Choose a target academic field if you have one."
      );
    }

    if (languageCertificates.length === 0) {
      suggestions.push(
        "Add language qualifications if you have them. This is optional."
      );
    }

    return suggestions;
  }, [
    profile.target_degree_level,
    profile.gpa,
    profile.target_field_of_study,
    languageCertificates.length,
  ]);

  // ========================================================
  // 12. INVALIDATE OLD RESULTS
  // ========================================================

  function clearEvaluation() {
    setMaastrichtCommitmentUnlocked(false);
    analysisVersionRef.current += 1;
    setProgramResults([]);
    setAnalyzedProgrammeRows([]);
    setAnalyzedProgrammeError("");
    setScholarshipResults([]);
    setFocusedScholarshipIds([]);
    setStagedPreviews({});
    setAnalyzedProfile(null);
    setStagedPreviewError("");
    setHasEvaluated(false);
    setError("");
  }

  function updateProfile(
    key: keyof ProfileForm,
    value: string
  ) {
    setProfile((previous) => ({
      ...previous,
      [key]: value,
      ...(key === "gpa_education_level" && value !== previous.gpa_education_level ? { gpa_study_completed: "" as const } : {}),
    }));

    // Keep the final commitment visible long enough to answer it; all other
    // profile edits invalidate the prerequisite screening and relock it.
    const retainCommitmentPrompt = key === "has_maastricht_2027_ambassador_commitment" && maastrichtCommitmentUnlocked;
    clearEvaluation();
    if (retainCommitmentPrompt) setMaastrichtCommitmentUnlocked(true);
    setSampleLoaded(false);
  }

  function updateDegree(value: string) {
    setProfile((previous) => ({
      ...previous,
      target_degree_level: value,
    }));

    setProgramId("");
    setResearchScope({});
    clearEvaluation();
    setSampleLoaded(false);
  }

  function updateGpaScale(value: string) {
    setProfile((previous) => ({
      ...previous,
      gpa_scale: value,
      gpa: "",
      gpa_minimum_passing_grade: "",
    }));

    clearEvaluation();
    setSampleLoaded(false);
  }

  function updateSelectedCountries(countries: string[]) {
    setSelectedCountries(countries);
    setProgramId("");
    clearEvaluation();
    setSampleLoaded(false);
  }

  // ========================================================
  // 13. RESET AND SAMPLE
  // ========================================================

  function resetAll() {
    setProgrammeSelections({}); setProgrammeContexts({}); setRequestedRouteAward(null);
    setDemoProfile(false);
    setMaastrichtFollowUpOpen(false);
    setBristolFollowUpOpen(false);
    setOxfordFollowUpOpen(false);
    setResearchScope({});
    setPolicyFocus(null);
    setProfile({ ...EMPTY_PROFILE });
    setAcademicHistory([]);
    setCoursework([]);
    setCourseworkComplete(false);
    setPapers([]);
    setResearchExperiences([]);
    setResearchProposal({
      ...EMPTY_RESEARCH_PROPOSAL,
    });
    setLanguageCertificates([]);
    setAcademicTests([]);
    setSelectedCountries([]);
    setProgramId("");
    setSampleLoaded(false);
    clearEvaluation();
  }

  function trySampleProfile(monashDemo = false, alternative?: keyof typeof EXTRA_DEMOS) {
    if (alternative && !window.confirm("Load a fictional test profile? This replaces the current profile and research records.")) return;
    if (monashDemo && !window.confirm("Load a fictional Monash test profile? This replaces the current profile and research records.")) return;
    setProgrammeSelections({}); setProgrammeContexts({}); setRequestedRouteAward(null);
    setDemoProfile(monashDemo || Boolean(alternative));
    setMaastrichtFollowUpOpen(false);
    setBristolFollowUpOpen(false);
    setOxfordFollowUpOpen(false);
    setResearchScope({});
    setPolicyFocus(null);
    setProfile(monashDemo ? {
      ...EMPTY_PROFILE, nationality: "Vietnam", target_degree_level: "bachelor", study_mode: "full_time",
      gpa: "3.5", gpa_scale: "4.0", budget_usd: "0",
      is_monash_merit_international_student: "yes", has_monash_merit_unconditional_offer: "yes",
      is_monash_merit_australian_campus: "yes", is_monash_merit_current_student: "no",
      is_monash_merit_australian_year12_student: "no", is_monash_merit_md_commencing: "no",
      is_monash_merit_pathway_programme: "no", is_monash_merit_transfer_applicant: "no",
      is_monash_merit_full_time_long_term_staff: "no",
    } : { ...SAMPLE_PROFILE });
    if (alternative) setProfile({ ...EMPTY_PROFILE, nationality: "Vietnam", gpa: "3.5", gpa_scale: "4.0", budget_usd: "15000", ...EXTRA_DEMOS[alternative] });
    setAcademicHistory([]);
    setCoursework([]);
    setCourseworkComplete(false);
    setPapers([]);
    setResearchExperiences([]);
    setResearchProposal({
      ...EMPTY_RESEARCH_PROPOSAL,
    });

    setLanguageCertificates(monashDemo || alternative ? [] : [
      {
        id: "sample-ielts",
        certificate: "IELTS Academic",
        score: "7.0",
        test_year: "2026",
      },
    ]);

    setAcademicTests([]);
    setSelectedCountries(monashDemo || alternative ? ["Australia"] : []);
    setProgramId("");
    setSampleLoaded(true);
    clearEvaluation();
    navigate("profile");

  }

  // ========================================================
  // 14. ANALYZE PROFILE
  // ========================================================

  async function analyzeProfile(
    event?: FormEvent<HTMLFormElement>,
    profileForAnalysis: ProfileForm = profile
  ) {
    event?.preventDefault();
    const profile = profileForAnalysis;

    if (analysisLockRef.current) return;

    clearEvaluation();

    if (!apiReady || catalogError) {
      setError(
        "ScholarPath could not load its backend catalogs."
      );
      return;
    }

    if (
      isInvalidNumber(profile.gpa) ||
      isInvalidNumber(profile.budget_usd)
    ) {
      setError(
        "Please enter a valid GPA and annual budget."
      );
      return;
    }

    const qualificationError = getQualificationError(
      languageCertificates,
      academicTests
    );

    if (qualificationError) {
      setError(qualificationError);
      return;
    }

    const gpa = toOptionalNumber(profile.gpa);

    const budget = toOptionalNumber(
      profile.budget_usd
    );

    if (
      gpa !== null &&
      (gpa < 0 ||
        gpa > Number(profile.gpa_scale))
    ) {
      setError(
        "GPA must be within the selected grading scale."
      );
      return;
    }

    if (budget !== null && budget < 0) {
      setError(
        "Annual budget cannot be negative."
      );
      return;
    }

    if (
      visiblePrograms.length === 0 &&
      visibleScholarships.length === 0
    ) {
      setError(
        "No recorded opportunities match the selected filters."
      );
      return;
    }

    const incompleteDegree = academicHistory.some(
      (degree) => !degree.degree_level.trim()
    );

    const incompleteCourse = coursework.some(
      (course) =>
        !course.course_id.trim() ||
        !course.subject_code.trim() ||
        !course.credits.trim() ||
        !Number.isFinite(Number(course.credits)) ||
        Number(course.credits) < 0
    );

    const duplicateCourseIds = new Set(
      coursework.map((course) => course.course_id.trim())
    ).size !== coursework.length;

    if (
      incompleteDegree ||
      incompleteCourse ||
      duplicateCourseIds
    ) {
      setError(
        "Complete every academic record and use unique course IDs."
      );
      return;
    }

    const applicant: Record<string, unknown> = {
      nationality:
        profile.nationality.trim() || null,

      previous_field_of_study:
        profile.previous_field_of_study || null,

      target_field_of_study:
        profile.target_field_of_study || null,

      degree_level:
        profile.target_degree_level || null,

      // Declared intended mode, never inferred from degree level.
      // The actual eligibility comparison remains in SWI-Prolog.
      study_mode: profile.study_mode || null,
      is_full_time_study:
        profile.study_mode === "" ? null : profile.study_mode === "full_time",
      // Exact NUS programme name is optional; no inference from generic
      // CS/AI discovery fields. SWI-Prolog evaluates source-scoped rules.
      nus_scitech_programme_name:
        profile.nus_scitech_programme_name.trim() || null,
      is_nus_scitech_asian_citizen:
        profile.nus_scitech_asian_citizen === "" ? null : profile.nus_scitech_asian_citizen === "yes",
      // These are optional, declared facts. Unknown is never coerced to false.
      // The existing source-scoped NUS rules are evaluated only by Prolog.
      is_applying_to_nus_undergraduate_admission:
        profile.nus_undergraduate_application === ""
          ? null : profile.nus_undergraduate_application === "yes",
      is_transfer_applicant: profile.nus_transfer_status === ""
        ? null : profile.nus_transfer_status === "yes",
      is_nus_melbourne_dvm_concurrent_route:
        profile.nus_melbourne_dvm_route === ""
          ? null : profile.nus_melbourne_dvm_route === "yes",

      // Optional Griffith facts: these are self-reported and never turn
      // partial staged requirements into final scholarship eligibility.
      // Institution-scoped declarations: Bristol facts must never leak into Griffith.
      is_international_fee_paying: profile.griffith_international_fee_paying === ""
        ? null : profile.griffith_international_fee_paying === "yes",
      meets_programme_entry_requirements: profile.griffith_meets_entry_requirements === ""
        ? null : profile.griffith_meets_entry_requirements === "yes",
      institutional_claims: {
        monash_merit: {
          is_monash_merit_international_student: profile.is_monash_merit_international_student === "" ? null : profile.is_monash_merit_international_student === "yes",
          has_monash_merit_unconditional_offer: profile.has_monash_merit_unconditional_offer === "" ? null : profile.has_monash_merit_unconditional_offer === "yes",
          is_monash_merit_australian_campus: profile.is_monash_merit_australian_campus === "" ? null : profile.is_monash_merit_australian_campus === "yes",
          is_monash_merit_current_student: profile.is_monash_merit_current_student === "" ? null : profile.is_monash_merit_current_student === "yes",
          is_monash_merit_australian_year12_student: profile.is_monash_merit_australian_year12_student === "" ? null : profile.is_monash_merit_australian_year12_student === "yes",
          is_monash_merit_md_commencing: profile.is_monash_merit_md_commencing === "" ? null : profile.is_monash_merit_md_commencing === "yes",
          is_monash_merit_pathway_programme: profile.is_monash_merit_pathway_programme === "" ? null : profile.is_monash_merit_pathway_programme === "yes",
          is_monash_merit_transfer_applicant: profile.is_monash_merit_transfer_applicant === "" ? null : profile.is_monash_merit_transfer_applicant === "yes",
          is_monash_merit_full_time_long_term_staff: profile.is_monash_merit_full_time_long_term_staff === "" ? null : profile.is_monash_merit_full_time_long_term_staff === "yes",
        },
        deakin_excellence: {
          is_deakin_excellence_new_international_student: profile.is_deakin_excellence_new_international_student === "" ? null : profile.is_deakin_excellence_new_international_student === "yes",
          meets_deakin_excellence_programme_entry_requirements: profile.meets_deakin_excellence_programme_entry_requirements === "" ? null : profile.meets_deakin_excellence_programme_entry_requirements === "yes",
          is_deakin_excellence_health_quota_programme: profile.is_deakin_excellence_health_quota_programme === "" ? null : profile.is_deakin_excellence_health_quota_programme === "yes",
          is_deakin_excellence_resident_in_home_country: profile.is_deakin_excellence_resident_in_home_country === "" ? null : profile.is_deakin_excellence_resident_in_home_country === "yes",
        },
        deakin_20_merit: {
          deakin_programme_code: profile.deakin_programme_code.trim() || null,
          is_deakin_new_international_student: profile.is_deakin_new_international_student === "" ? null : profile.is_deakin_new_international_student === "yes",
          meets_deakin_programme_entry_requirements: profile.meets_deakin_programme_entry_requirements === "" ? null : profile.meets_deakin_programme_entry_requirements === "yes",
          is_deakin_excluded_health_programme: profile.is_deakin_excluded_health_programme === "" ? null : profile.is_deakin_excluded_health_programme === "yes",
          has_accepted_deakin_scholarship_terms: profile.has_accepted_deakin_scholarship_terms === "" ? null : profile.has_accepted_deakin_scholarship_terms === "yes",
          is_deakin_resident_in_india: profile.is_deakin_resident_in_india === "" ? null : profile.is_deakin_resident_in_india === "yes",
        },
        maastricht_2027: {
          maastricht_2027_programme: profile.maastricht_2027_programme || null,
          is_maastricht_2027_non_excluded_nationality: profile.is_maastricht_2027_non_excluded_nationality === "" ? null : profile.is_maastricht_2027_non_excluded_nationality === "yes",
          has_maastricht_2027_no_excluded_dual_citizenship: profile.has_maastricht_2027_no_excluded_dual_citizenship === "" ? null : profile.has_maastricht_2027_no_excluded_dual_citizenship === "yes",
          is_maastricht_2027_participating_full_time_master: profile.is_maastricht_2027_participating_full_time_master === "" ? null : profile.is_maastricht_2027_participating_full_time_master === "yes",
          has_maastricht_2027_no_dutch_degree_enrolment: profile.has_maastricht_2027_no_dutch_degree_enrolment === "" ? null : profile.has_maastricht_2027_no_dutch_degree_enrolment === "yes",
          date_of_birth: profile.maastricht_date_of_birth || null,
          has_maastricht_2027_ambassador_commitment: profile.has_maastricht_2027_ambassador_commitment === "" ? null : profile.has_maastricht_2027_ambassador_commitment === "yes",
          has_maastricht_2027_met_specific_programme_admission_requirements: profile.has_maastricht_2027_met_specific_programme_admission_requirements === "" ? null : profile.has_maastricht_2027_met_specific_programme_admission_requirements === "yes",
        },
        griffith_guiprs: {
          is_guiprs_2027_non_domestic_student: profile.is_guiprs_2027_non_domestic_student === "" ? null : profile.is_guiprs_2027_non_domestic_student === "yes",
          has_guiprs_2027_eligible_hdr_enrolment: profile.has_guiprs_2027_eligible_hdr_enrolment === "" ? null : profile.has_guiprs_2027_eligible_hdr_enrolment === "yes",
          has_guiprs_2027_honours_2a_or_equivalent: profile.has_guiprs_2027_honours_2a_or_equivalent === "" ? null : profile.has_guiprs_2027_honours_2a_or_equivalent === "yes",
          has_guiprs_2027_within_two_applications_five_years: profile.has_guiprs_2027_within_two_applications_five_years === "" ? null : profile.has_guiprs_2027_within_two_applications_five_years === "yes",
        },
        griffith_guprs: {
          has_guprs_2027_eligible_hdr_entry_or_enrolment: profile.has_guprs_2027_eligible_hdr_entry_or_enrolment === "" ? null : profile.has_guprs_2027_eligible_hdr_entry_or_enrolment === "yes",
          has_guprs_2027_first_class_honours: profile.has_guprs_2027_first_class_honours === "" ? null : profile.has_guprs_2027_first_class_honours === "yes",
          has_guprs_2027_significant_research_masters: profile.has_guprs_2027_significant_research_masters === "" ? null : profile.has_guprs_2027_significant_research_masters === "yes",
          has_guprs_2027_dean_approved_equivalent_research: profile.has_guprs_2027_dean_approved_equivalent_research === "" ? null : profile.has_guprs_2027_dean_approved_equivalent_research === "yes",
          has_guprs_2027_no_same_or_higher_degree_conflict: profile.has_guprs_2027_no_same_or_higher_degree_conflict === "" ? null : profile.has_guprs_2027_no_same_or_higher_degree_conflict === "yes",
          has_guprs_2027_prior_candidature_within_limit: profile.has_guprs_2027_prior_candidature_within_limit === "" ? null : profile.has_guprs_2027_prior_candidature_within_limit === "yes",
          has_guprs_2027_no_prior_candidature_credit_request: profile.has_guprs_2027_no_prior_candidature_credit_request === "" ? null : profile.has_guprs_2027_no_prior_candidature_credit_request === "yes",
          has_guprs_2027_no_previous_equivalent_award: profile.has_guprs_2027_no_previous_equivalent_award === "" ? null : profile.has_guprs_2027_no_previous_equivalent_award === "yes",
          has_guprs_2027_previous_award_exception: profile.has_guprs_2027_previous_award_exception === "" ? null : profile.has_guprs_2027_previous_award_exception === "yes",
          has_guprs_2027_prior_award_transfer_application: profile.has_guprs_2027_prior_award_transfer_application === "" ? null : profile.has_guprs_2027_prior_award_transfer_application === "yes",
          has_guprs_2027_prior_award_for_lower_degree: profile.has_guprs_2027_prior_award_for_lower_degree === "" ? null : profile.has_guprs_2027_prior_award_for_lower_degree === "yes",
          has_guprs_2027_prior_award_terminated_within_six_months: profile.has_guprs_2027_prior_award_terminated_within_six_months === "" ? null : profile.has_guprs_2027_prior_award_terminated_within_six_months === "yes",
          has_guprs_2027_no_recent_australia_award: profile.has_guprs_2027_no_recent_australia_award === "" ? null : profile.has_guprs_2027_no_recent_australia_award === "yes",
          has_guprs_2027_dfat_approval: profile.has_guprs_2027_dfat_approval === "" ? null : profile.has_guprs_2027_dfat_approval === "yes",
          has_guprs_2027_within_two_applications_five_years: profile.has_guprs_2027_within_two_applications_five_years === "" ? null : profile.has_guprs_2027_within_two_applications_five_years === "yes",

        },
        gks_u_2027: {
          is_gks_u_born_after_2002_03_01: profile.is_gks_u_born_after_2002_03_01 === "" ? null : profile.is_gks_u_born_after_2002_03_01 === "yes",
          has_gks_u_2027_non_korean_applicant_citizenship: profile.has_gks_u_2027_non_korean_applicant_citizenship === "" ? null : profile.has_gks_u_2027_non_korean_applicant_citizenship === "yes",
          has_gks_u_2027_invited_citizenship_for_selected_route: profile.has_gks_u_2027_invited_citizenship_for_selected_route === "" ? null : profile.has_gks_u_2027_invited_citizenship_for_selected_route === "yes",
          has_gks_u_2027_officially_confirmed_uic_route: profile.has_gks_u_2027_officially_confirmed_uic_route === "" ? null : profile.has_gks_u_2027_officially_confirmed_uic_route === "yes",

          has_gks_u_non_korean_parent_citizenship: profile.has_gks_u_non_korean_parent_citizenship === "" ? null : profile.has_gks_u_non_korean_parent_citizenship === "yes",
          has_gks_u_eligible_previous_education_by_2026_12_31: profile.has_gks_u_eligible_previous_education_by_2026_12_31 === "" ? null : profile.has_gks_u_eligible_previous_education_by_2026_12_31 === "yes",
          has_no_gks_u_prior_bachelors_degree: profile.has_no_gks_u_prior_bachelors_degree === "" ? null : profile.has_no_gks_u_prior_bachelors_degree === "yes",
          has_no_gks_u_korean_secondary_or_associate_education: profile.has_no_gks_u_korean_secondary_or_associate_education === "" ? null : profile.has_no_gks_u_korean_secondary_or_associate_education === "yes",
          has_no_gks_u_prior_korean_gov_degree_scholarship: profile.has_no_gks_u_prior_korean_gov_degree_scholarship === "" ? null : profile.has_no_gks_u_prior_korean_gov_degree_scholarship === "yes",
        },
        jasso: {
          jasso_official_prior_year_grade_coefficient:
            /^\d+(?:\.\d+)?$/.test(profile.jasso_official_prior_year_grade_coefficient.trim())
              ? Number(profile.jasso_official_prior_year_grade_coefficient) : null,
          jasso_eju_japanese_language_score:
            /^\d+$/.test(profile.jasso_eju_japanese_language_score.trim())
              ? Number(profile.jasso_eju_japanese_language_score) : null,
          is_jasso_grade_equivalence_officially_confirmed: profile.is_jasso_grade_equivalence_officially_confirmed === "" ? null : profile.is_jasso_grade_equivalence_officially_confirmed === "yes",
          is_jasso_language_exempt_preparatory_route: profile.is_jasso_language_exempt_preparatory_route === "" ? null : profile.is_jasso_language_exempt_preparatory_route === "yes",
          has_jasso_jlpt_n2_or_higher: profile.has_jasso_jlpt_n2_or_higher === "" ? null : profile.has_jasso_jlpt_n2_or_higher === "yes",
          has_jasso_recognized_japanese_level: profile.has_jasso_recognized_japanese_level === "" ? null : profile.has_jasso_recognized_japanese_level === "yes",
          has_jasso_english_cefr_b2_or_higher: profile.has_jasso_english_cefr_b2_or_higher === "" ? null : profile.has_jasso_english_cefr_b2_or_higher === "yes",

          is_jasso_privately_financed: profile.is_jasso_privately_financed === "" ? null : profile.is_jasso_privately_financed === "yes",
          has_jasso_student_residence_status: profile.has_jasso_student_residence_status === "" ? null : profile.has_jasso_student_residence_status === "yes",
          is_jasso_eligible_enrollment_route: profile.is_jasso_eligible_enrollment_route === "" ? null : profile.is_jasso_eligible_enrollment_route === "yes",
          has_no_jasso_incompatible_scholarship: profile.has_no_jasso_incompatible_scholarship === "" ? null : profile.has_no_jasso_incompatible_scholarship === "yes",
          has_no_jasso_exchange_support: profile.has_no_jasso_exchange_support === "" ? null : profile.has_no_jasso_exchange_support === "yes",
          jasso_japan_supporter_income_compliant_or_absent: profile.jasso_japan_supporter_income_compliant_or_absent === "" ? null : profile.jasso_japan_supporter_income_compliant_or_absent === "yes",
          jasso_non_tuition_monthly_allowance_jpy:
            /^\d+$/.test(profile.jasso_non_tuition_monthly_allowance_jpy.trim())
              ? Number(profile.jasso_non_tuition_monthly_allowance_jpy) : null,
        },

        unsw: {
          is_unsw_international_student: profile.unsw_international_student === "" ? null : profile.unsw_international_student === "yes",
          is_unsw_isa_eligible_2026_2027_start: profile.unsw_isa_2026_27_start === "" ? null : profile.unsw_isa_2026_27_start === "yes",
          is_unsw_isa_new_eligible_study_route: profile.unsw_isa_new_route === "" ? null : profile.unsw_isa_new_route === "yes",
          has_unsw_isa_eligible_country_citizenship: profile.unsw_isa_eligible_country === "" ? null : profile.unsw_isa_eligible_country === "yes",
          is_unsw_isa_not_current_student: profile.unsw_isa_not_current_student === "" ? null : profile.unsw_isa_not_current_student === "yes",
          has_unsw_isa_completed_undergrad_to_postgrad: profile.unsw_isa_completed_undergrad_to_postgrad === "" ? null : profile.unsw_isa_completed_undergrad_to_postgrad === "yes",
          has_unsw_isa_tuition_payable_to_unsw: profile.unsw_isa_tuition_payable === "" ? null : profile.unsw_isa_tuition_payable === "yes",
          has_unsw_isa_qualifying_admission_offer: profile.unsw_isa_admission_offer === "" ? null : profile.unsw_isa_admission_offer === "yes",
          has_unsw_isa_personal_statement_within_500_words: profile.unsw_isa_statement_500 === "" ? null : profile.unsw_isa_statement_500 === "yes",
          is_unsw_scientia_term1_2027_eligible_route: profile.unsw_scientia_t1_2027_route === "" ? null : profile.unsw_scientia_t1_2027_route === "yes",
          has_unsw_scientia_offer_by_2026_10_30: profile.unsw_scientia_offer_oct2026 === "" ? null : profile.unsw_scientia_offer_oct2026 === "yes",
          is_unsw_scientia_pending_year12_or_uac_applicant: profile.unsw_scientia_pending_year12_uac === "" ? null : profile.unsw_scientia_pending_year12_uac === "yes",
        },
        griffith: {
          griffith_international_academic_merit: profile.griffith_merit_excluded_programme === ""
            ? null : profile.griffith_merit_excluded_programme === "yes",
          griffith_vice_chancellor_international: profile.griffith_vc_excluded_programme === ""
            ? null : profile.griffith_vc_excluded_programme === "yes",
          griffith_vc_programme_code: profile.griffith_vc_programme_code.trim() || null,
          griffith_vc_programme_route: profile.griffith_vc_programme_route || null,
          griffith_vc_delivery_mode: profile.griffith_vc_delivery_mode || null,
          has_griffith_vc_au_nz_citizenship: profile.griffith_vc_au_nz_citizenship === ""
            ? null : profile.griffith_vc_au_nz_citizenship === "yes",
        },
        bristol: {
          is_international_fee_paying: profile.bristol_overseas_fee === ""
            ? null : profile.bristol_overseas_fee === "yes",
          meets_programme_entry_requirements: profile.bristol_meets_entry === ""
            ? null : profile.bristol_meets_entry === "yes",
          has_bristol_2027_ug_met_ucas_offer_conditions_by_aug31: profile.bristol_ug_met_ucas_offer_by_aug31 === "" ? null : profile.bristol_ug_met_ucas_offer_by_aug31 === "yes",
          has_bristol_offer_by_2027_04_08: profile.bristol_offer_by_2027_04_08 === ""
            ? null : profile.bristol_offer_by_2027_04_08 === "yes",
          has_multiple_bristol_study_offers: profile.bristol_multiple_offers === "" ? null : profile.bristol_multiple_offers === "yes",
          has_selected_one_bristol_offer_for_scholarship: profile.bristol_selected_offer === "" ? null : profile.bristol_selected_offer === "yes",
          is_bristol_september_2027_entry: profile.bristol_september_2027_entry === ""
            ? null : profile.bristol_september_2027_entry === "yes",
          is_bristol_firm_ucas_choice: profile.bristol_firm_ucas === ""
            ? null : profile.bristol_firm_ucas === "yes",
          is_bristol_in_person_programme: profile.bristol_in_person === ""
            ? null : profile.bristol_in_person === "yes",
          has_bristol_external_full_tuition_funding: profile.bristol_external_full_tuition === ""
            ? null : profile.bristol_external_full_tuition === "yes",
        },
        oxford: {
          has_applied_to_oxford_new_degree_by_course_funding_deadline:
            profile.oxford_new_degree_funding_deadline === ""
              ? null : profile.oxford_new_degree_funding_deadline === "yes",
        },
      },
      has_applied_to_eligible_programme: profile.bristol_has_applied_to_eligible_programme === ""
        ? null : profile.bristol_has_applied_to_eligible_programme === "yes",
      // Oxford course-specific deadline; not inferred from the current date.
      // Application state belongs to the Oxford institution only.
      has_deferred_graduate_offer: profile.oxford_has_deferred_graduate_offer === ""
        ? null : profile.oxford_has_deferred_graduate_offer === "yes",
      is_continuing_same_degree: profile.oxford_is_continuing_same_degree === ""
        ? null : profile.oxford_is_continuing_same_degree === "yes",
      // Deprecated shared assertion deliberately NOT sent by this UI.
      // Excluded-course evidence is specific to each Griffith award.
      has_programme_offer_by_deadline: profile.griffith_offer_by_deadline === ""
        ? null : profile.griffith_offer_by_deadline === "yes",
      griffith_commencement_intake: profile.griffith_commencement_intake || null,
      is_new_commencing_student: profile.griffith_new_commencing_student === ""
        ? null : profile.griffith_new_commencing_student === "yes",

      gpa,
      gpa_scale: profile.gpa_scale,
      gpa_minimum_passing_grade: profile.gpa_minimum_passing_grade.trim()
        ? Number(profile.gpa_minimum_passing_grade) : null,
      gpa_qualification_type: officialGpaQualification(profile.gpa_education_level, profile.gpa_study_completed),
      budget_usd: budget,

      // Compatibility with existing IELTS rules.
      ielts: getLegacyIelts(languageCertificates),

      // Structured qualifications used in Module 11A.
      language_certificates:
        removeLocalIds(languageCertificates).map(
          (item) => ({
            ...item,
            score: item.score.trim(),
            test_year: item.test_year
              ? Number(item.test_year)
              : null,
          })
        ),

      academic_tests:
        removeLocalIds(academicTests).map(
          (item) => ({
            ...item,
            score: item.score.trim(),
            test_year: item.test_year
              ? Number(item.test_year)
              : null,
          })
        ),

      academic_history: removeLocalIds(
        academicHistory
      ).map((degree) => ({
        ...degree,
        completion_date:
          degree.status === "completed"
            ? degree.completion_date || null
            : null,
      })),

      coursework: removeLocalIds(
        coursework
      ).map((course) => ({
        ...course,
        credits: Number(course.credits),
        grade: course.grade?.trim() ? Number(course.grade) : null,
        grade_scale: course.grade_scale?.trim() ? Number(course.grade_scale) : null,
      })),

      coursework_complete: courseworkComplete,

      research_papers: removeLocalIds(papers),

      research_experiences:
        removeLocalIds(researchExperiences),

      research_proposal: researchProposal.status
        ? { ...researchProposal }
        : null,
    };

    // Only a user-selected, verified programme can unlock a bounded policy.
    // No university, equivalence, grade or award is inferred from a field label.
    if (researchScope.programme) {
      const route = researchScope.programme;
      const tri = (key: string) => researchScope[key] === "yes" ? true :
        researchScope[key] === "no" ? false : null;
      applicant.selected_verified_programme_id = route;
      applicant.research_entry_cycle = researchScope.cycle || null;
      applicant.nus_entry_cycle = researchScope.cycle || null;
      applicant.oxford_entry_cycle = researchScope.cycle || null;
      applicant.preferred_course_code = researchScope.oxford_course || null;
      applicant.research_study_mode = researchScope.mode || null;
      applicant.is_international_student = tri("international_student");
      applicant.research_campus = researchScope.campus || null;
      if (route === "monash_it_mphil_3337_2027") {
        applicant.is_monash_mgs_research_at_australian_campus = researchScope.campus === "Australia" ? true : null;
      }
      applicant.is_currently_enrolled_research = tri("current");
      applicant.is_deferred_research = tri("deferred");
      applicant.meets_monash_mgs_english_proficiency = tri("monash_english");
      applicant.has_applied_for_melbourne_research_degree = tri("melbourne_applied");
      applicant.meets_melbourne_research_course_entry_requirements = tri("melbourne_entry");
      applicant.has_relevant_bachelor_or_master_degree = tri("nus_relevant_degree");
      applicant.prior_degree_english_medium = tri("nus_english_medium");
      applicant.has_nus_research_upper_honours_or_equivalent = tri("nus_honours");
      applicant.has_nus_asean_official_upper_honours_or_equivalent = tri("nus_asean_honours");
      applicant.has_deferred_graduate_offer = tri("oxford_deferred_offer");
      applicant.is_continuing_same_degree = tri("oxford_continuing");
      applicant.oxford_application_submitted_at = researchScope.oxford_submitted_at || null;
      if (route.startsWith("melbourne_")) {
        applicant.melbourne_scholarship_round = researchScope.melbourne_round || null;
        applicant.melbourne_application_complete_date = researchScope.melbourne_complete_date || null;
      } else if (route.startsWith("monash_")) {
        applicant.monash_joint_award_role = researchScope.monash_joint_role || null;
        applicant.monash_proposed_commencement_date = researchScope.monash_commencement || null;
        applicant.monash_scholarship_round = researchScope.monash_round || null;
        applicant.monash_application_submitted_date = researchScope.monash_submitted_date || null;
        applicant.monash_elp_prior_study_route = researchScope.monash_elp_prior_study_route || null;
        applicant.monash_elp_prior_study_fte_years = researchScope.monash_elp_prior_study_fte_years || null;
        applicant.monash_elp_prior_study_completed_date = researchScope.monash_elp_prior_study_completed_date || null;
        for (const key of ["monash_elp_prior_study_completed", "monash_elp_prior_study_english", "monash_elp_first_language_english"]) applicant[key] = tri(key);
        applicant.monash_prior_degree_type = researchScope.monash_prior_degree_type || null;
        applicant.monash_prior_degree_years = researchScope.monash_prior_degree_years || null;
        applicant.monash_prior_research_fte_year_fraction = researchScope.monash_prior_research_fte_year_fraction || null;
        applicant.monash_prior_honours_equivalence = researchScope.monash_prior_honours_equivalence || null;
        for (const key of ["monash_prior_relevant_discipline", "monash_prior_research_project", "monash_grc_equivalence_confirmed"]) applicant[key] = tri(key);
      }
    }

    const version = analysisVersionRef.current;

    analysisLockRef.current = true;
    setAnalyzing(true);

    try {
      // Snapshot programme discovery for the exact analyzed preferences; never
      // reuse a live response from an earlier field/degree/mode selection.
      const fitParams = new URLSearchParams();
      if (profile.target_field_of_study && profile.target_field_of_study !== "other") fitParams.set("target_field", profile.target_field_of_study);
      if (profile.target_degree_level) fitParams.set("degree_level", profile.target_degree_level);
      if (profile.study_mode) fitParams.set("study_mode", profile.study_mode);
      const fitController = new AbortController();
      const [assessedPrograms, discovery] = await Promise.all([
        evaluateInBatches(visiblePrograms, program => assessProgram(applicant, program)),
        fetchJson<ProgrammeFitShortlist>(`/api/verified/programme-field-matches?${fitParams.toString()}`, fitController.signal)
          .then(response => ({rows: response.programmes, error: ""}))
          .catch((err: unknown) => ({rows: [] as ProgrammeDiscoveryRow[], error: errorMessage(err)})),
      ]);

      if (analysisVersionRef.current !== version) {
        return;
      }

      // One evidence-gated screening request for the 15 MVP scholarships.
      // The backend alone owns this curated scope; SWI-Prolog alone judges
      // eligibility, and unreviewed entries remain UNKNOWN.
      // The programme catalog uses legacy "master"; released scholarship rules
      // use the explicit coursework route. Preserve the selected meaning, not a verdict.
      const scholarshipApplicant = { ...applicant, degree_level: profile.target_degree_level === "master" ? "master_coursework" : applicant.degree_level };
      const focusedScreen = await screenFocusedScholarships(scholarshipApplicant);
      const resultById = new Map(focusedScreen.results.map(item => [item.target_id, item]));
      const focusedIds = focusedScreen.final_submission_ids; // final ten; all fifteen retained for reference
      if (focusedIds.some(id => !scholarships.some(s => s.id === id))) {
        throw new Error("Catalog and final Prolog screening do not agree. Reload ScholarPath before analyzing again.");
      }
      const assessedScholarships: Assessment[] = scholarships
        .filter(scholarship => resultById.has(scholarship.id))
        .map(scholarship => {
          const item = resultById.get(scholarship.id)!;
          const geographyUncertain = scholarshipGeographyUncertain(scholarship, selectedCountries);
          const evaluated = item.evaluation_performed === true &&
            item.reasoning_engine === "swi_prolog" &&
            item.evidence_audit?.evidence_status === "ready";
          const bounded = item.bounded_initial_scheme_eligibility;
          // Bounded policy cannot override the unreleased catalog-wide verdict.
          if (bounded && (bounded.scholarship_id !== scholarship.id ||
              bounded.catalog_wide_release !== false ||
              bounded.overall_catalog_scholarship_eligibility !== "unknown" ||
              item.status !== "unknown" || evaluated ||
              !["eligible", "ineligible", "unknown"].includes(bounded.status) ||
              (bounded.evaluation_performed && bounded.reasoning_engine !== "swi_prolog") ||
              (!bounded.evaluation_performed && bounded.status !== "unknown"))) {
            throw new Error(`Unsafe bounded scholarship response for ${scholarship.id}`);
          }
          return {
            id: scholarship.id,
            name: scholarship.name ?? scholarship.id,
            subtitle: [scholarship.provider, scholarship.country, scholarship.funding_type]
              .filter(Boolean).join(" · "),
            type: "scholarship" as const,
            geographyUncertain,
            status: geographyUncertain ? "unknown" as const : assessmentStatus(item),
            evaluationPerformed: evaluated,
            reasoningEngine: item.reasoning_engine,
            evidenceAudit: item.evidence_audit,
            boundedInitial: !geographyUncertain ? bounded : undefined,
            applicationStatus: item.application_status_detail,
            sourceIds: [
              ...(scholarship.source_ids ?? []),
              ...(scholarship.verification?.source_id ? [scholarship.verification.source_id] : []),
            ],
            reason: geographyUncertain
              ? "Destination coverage needs verification; no eligibility conclusion can be made."
              : item.reason || (evaluated
                ? "See the SWI-Prolog explanation."
                : "Scholarship policy has not passed the evidence release gate."),
            conditions: evaluated ? item.conditions ?? [] : [],
          };
        });

      if (analysisVersionRef.current !== version) {
        return;
      }

      assessedPrograms.sort(
        (a, b) =>
          STATUS_ORDER[a.status] -
          STATUS_ORDER[b.status]
      );

      // Existing full-eligibility screening remains authoritative for status.
      // The staged preview is supplementary, and failures do not turn into
      // positive or negative eligibility decisions.
      let staged: Record<string, StagedScholarshipPreview> = {};
      let previewError = "";
      try {
        staged = await compareStagedScholarships(
          scholarshipApplicant, scholarships.map((scholarship) => scholarship.id)
        );
      } catch (caught) {
        previewError = errorMessage(caught);
      }
      if (analysisVersionRef.current !== version) return;

      assessedScholarships.sort(
        (a, b) =>
          STATUS_ORDER[a.status] -
          STATUS_ORDER[b.status]
      );

      setProgramResults(assessedPrograms);
      setAnalyzedProgrammeRows(discovery.rows.filter(row => assessedPrograms.some(p => p.id === row.programme_id)));
      setAnalyzedProgrammeError(discovery.error);
      setScholarshipResults(assessedScholarships);
      setFocusedScholarshipIds(focusedIds);
      setStagedPreviews(staged);
      setAnalyzedProfile(scholarshipApplicant);
      setStagedPreviewError(previewError);
      setHasEvaluated(true);
      // Matching results remain in state for scholarship detail panels.
      navigate("scholarships", true);
    } catch (caught) {
      if (analysisVersionRef.current === version) {
        setError(errorMessage(caught));
      }
    } finally {
      analysisLockRef.current = false;
      setAnalyzing(false);
    }
  }

  async function applyScholarshipAnswers(id: string, answers: Record<string, Answer>) {
    if (analysisLockRef.current || !hasEvaluated || !focusedScholarshipIds.includes(id)) return;
    const result = scholarshipResults.find(row => row.id === id);
    if (!result?.evaluationPerformed || result.reasoningEngine !== "swi_prolog" || result.evidenceAudit?.evidence_status !== "ready" || result.geographyUncertain || result.error) return;
    const next = { ...profile };
    for (const [field, value] of Object.entries(answers)) {
      const key = inlineFieldFor(id, field);
      if (!key || !Object.hasOwn(EMPTY_PROFILE, key) || !["yes", "no", ""].includes(value)) return;
      Object.assign(next, { [key]: value });
    }
    setProfile(next);
    setSampleLoaded(false);
    // Reuse the same authoritative profile-wide evaluation and invalidate stale outcomes.
    await analyzeProfile(undefined, next);
  }

  // ========================================================
  // 15. RESULT SUMMARY
  // ========================================================

  const [courseworkFocusToken, setCourseworkFocusToken] = useState(0);

  function openRelevantCourses() {
    setCourseworkFocusToken((n) => n + 1);
    navigate("profile");
  }

  const allResults = [
    ...programResults,
    ...scholarshipResults,
  ];

  function containsMissingCoursework(
    conditions: EligibilityCondition[]
  ): boolean {
    return conditions.some((condition) => {
      if (
        condition.field === "completed_subject_credits" &&
        condition.status === "unknown" &&
        (condition.actual === null ||
          condition.actual === undefined)
      ) {
        return true;
      }

      return containsMissingCoursework(
        condition.children ?? []
      );
    });
  }

  const courseworkRequested = allResults.some(
    (item) =>
      item.evaluationPerformed &&
      item.evidenceAudit?.evidence_status === "ready" &&
      containsMissingCoursework(item.conditions)
  );

  const screeningTotal = allResults.length;

  const determinateCount = allResults.filter(
    (item) => item.status !== "unknown"
  ).length;

  const unknownCount =
    screeningTotal - determinateCount;

  // ========================================================
  // 16. RENDER
  // ========================================================

  return (
    <AppLayout
      view={view}
      onNavigate={navigate}
      hasResults={hasEvaluated}
      apiConnected={apiReady && !catalogError}
      profile={{
        nationality: profile.nationality,
        degree: profile.target_degree_level === "master" ? "Coursework Master's" : profile.target_degree_level,
        field: selectedField?.name || profile.target_field_of_study,
        gpa: profile.gpa,
        gpaScale: profile.gpa_scale,
        language: languageCertificates.length
          ? languageCertificates.map(item => `${item.certificate}: ${item.score}`).join(", ")
          : "",
        papers: papers.length,
        budget: profile.budget_usd,
        destinations: selectedCountries,
      }}
    >
      <section className="sp-scholarship-content" aria-label="Scholarship workspace">
        <ScholarshipDashboard
          scholarships={hasEvaluated ? fullCatalogScholarships : visibleScholarships}
          results={scholarshipResults}
          focusedScholarshipIds={focusedScholarshipIds}
          comparisonCandidateIds={visibleScholarships.map((scholarship) => scholarship.id)}
          stagedPreviews={stagedPreviews}
          stagedPreviewError={stagedPreviewError}
          analyzedProfile={analyzedProfile}
          requestedRouteAward={requestedRouteAward}
          onRouteOpened={()=>setRequestedRouteAward(null)}
          programmeSelections={programmeSelections}
          programmeContexts={programmeContexts}
          onSelectProgramme={(id,code)=>setProgrammeSelections(old=>({...old,[id]:code}))}
          onProgrammeContext={(code,context)=>setProgrammeContexts(old=>({...old,[code]:context}))}
          sources={evidenceSources}
          degree={profile.target_degree_level}
          hasResults={hasEvaluated}
          savedOnly={view === "saved"}
          demoProfile={demoProfile}
          onApplyAnswers={applyScholarshipAnswers}
          onEditProfileFact={field => { setProfileFactFocus(field); navigate("profile"); }}
          analysisBusy={analyzing}
          analysisError={error}
          onHome={() => navigate("home")}
          onProfile={() => navigate("profile")}
          onAddCoursework={openRelevantCourses}
          onResults={() => navigate("results")}
          onPrograms={() => navigate("programs")}
          onReviewPolicy={(group) => {
            if (!hasEvaluated) return;
            setPolicyFocus({ group });
            navigate("profile");
          }}
          onReviewMaastricht={() => {
            if (!hasEvaluated) return;
            // Maastricht is released for preliminary scholarship eligibility.
            // Read the evidence-gated SWI-Prolog assessment, not staged preview.
            const maastrichtAssessment = scholarshipResults.find(
              (result) => result.id === "maastricht_nl_high_potential_scholarship"
            );
            setMaastrichtCommitmentUnlocked(Boolean(
              maastrichtAssessment?.evaluationPerformed === true &&
              maastrichtAssessment.reasoningEngine === "swi_prolog" &&
              Array.isArray(maastrichtAssessment.conditions) &&
              maastrichtPrerequisitesMet(maastrichtAssessment.conditions)
            ));
            setMaastrichtFollowUpOpen(true);
            setPolicyFocus({ group: "maastricht" });
            navigate("profile");
          }}
          onReviewBristol={() => {
            if (!hasEvaluated) return;
            setBristolFollowUpOpen(true);
            setPolicyFocus({ group: "bristol" });
            navigate("profile");
          }}
          onReviewOxford={() => {
            if (!hasEvaluated) return;
            setOxfordFollowUpOpen(true);
            setPolicyFocus({ group: "oxford" });
            navigate("profile");
          }}
        />
      </section>
      <div className="sp-classic-content">

      {/* HEADER */}

      <header className="site-header">
        <div className="brand">
          <span className="brand-mark">S</span>
          <span>ScholarPath</span>
        </div>

        <div className="header-actions">
          <span
            className={`system-indicator ${
              apiReady && !catalogError ? "ready" : ""
            }`}
          >
            <span className="status-dot" />

            {catalogLoading
              ? "Checking Connection"
              : apiReady && !catalogError
                ? "API Connected"
                : "API Unavailable"}
          </span>

          <button
            type="button"
            className="reset-button"
            onClick={resetAll}
          >
            Reset All
          </button>
        </div>
      </header>

      <main className="container">
        {view === "profile" && (
          <div className="sp-page-heading"><div><p className="sp-eyebrow">STUDENT WORKSPACE</p><h1>My Profile</h1><p>Update your academic, language, research and financial information.</p></div><button className="sp-action-button" type="submit" form="scholarpath-analysis-form" disabled={analyzing || !apiReady || Boolean(catalogError)}>{analyzing ? "Analyzing..." : "Analyze My Profile"}</button></div>
        )}
        {view === "programs" && <div className="sp-page-heading"><div><p className="sp-eyebrow">ACADEMIC DISCOVERY</p><h1>Explore Programs</h1><p>Recorded university programs, including self-funded study paths. Availability is not checked.</p></div><button type="button" className="sp-action-button" onClick={() => navigate("profile")}>Edit profile / re-analyze</button></div>}
        {view === "programs" && !hasEvaluated && <div className="panel sp-empty-state"><p>Your profile has changed. Analyze it again before viewing programme recommendations.</p><button type="button" className="sp-action-button" onClick={() => navigate("profile")}>Go to My Profile</button></div>}
        {view === "programs" && hasEvaluated && analyzedProfile && <ProgrammeDecisionPanel
          programs={programResults} discovery={analyzedProgrammeRows} discoveryError={analyzedProgrammeError}
          scholarships={scholarships} scholarshipResults={scholarshipResults} profile={analyzedProfile}
          stagedPreviews={stagedPreviews} onScholarships={() => navigate("scholarships")}
          finalIds={focusedScholarshipIds} candidateIds={visibleScholarships.map(s=>s.id)}
          onChooseRoute={(id,code)=>{setProgrammeSelections(old=>({...old,[id]:code})); setRequestedRouteAward(id); navigate("scholarships");}}
        />}
        {view === "results" && <div className="sp-page-heading"><div><p className="sp-eyebrow">SWI-PROLOG REASONING</p><h1>My Results</h1><p>Evidence-based admission and scholarship screening, with auditable explanations.</p></div></div>}
        {view === "results" && !hasEvaluated && <div className="panel sp-empty-state"><h2>No evaluation yet</h2><p>Complete your profile and run Analyze My Profile to see Prolog-based results.</p><button type="button" className="sp-action-button" onClick={() => navigate("profile")}>Go to My Profile</button></div>}

        {/* HERO */}

        <section className="hero hero-light">
          <div className="hero-content">
            <span className="hero-eyebrow">
              DISCOVER · EVALUATE · PLAN
            </span>

            <h1>
              Find the right study abroad program
              and funding for you.
            </h1>

            <p>
              Explore international degrees and
              scholarships tailored to your goals,
              with clear, evidence-based eligibility
              insights.
            </p>

            <div className="hero-actions">
              <button
                type="button"
                className="hero-primary-btn"
                onClick={() => navigate("scholarships")}
              >
                Explore Scholarships
              </button>

              <button
                type="button"
                className="hero-primary-btn"
                onClick={() => navigate("programs")}
              >
                Explore Programs
              </button>

              <button
                type="button"
                className="hero-secondary-btn"
                onClick={() => trySampleProfile()}
              >
                Try Sample Profile
              </button>
            </div>

            <div className="hero-features">
              <span>
                Transparent eligibility reasoning
              </span>

              <span>
                International opportunities
              </span>
            </div>
          </div>

          <aside className="program-snapshot">
            <div className="snapshot-topline">
              <span className="snapshot-label">
                STUDY ABROAD OVERVIEW
              </span>
            </div>

            <div
              className="snapshot-icon"
              aria-hidden="true"
            >
              🌍
            </div>

            <h3>Your Global Study Journey</h3>

            <p className="snapshot-university">
              Explore university programs and scholarship
              opportunities across destinations.
            </p>

            <div className="snapshot-divider" />

            <div className="snapshot-detail">
              <span>Recorded Programs</span>

              <strong>
                {catalogLoading
                  ? "..."
                  : programs.length}
              </strong>
            </div>

            <div className="snapshot-detail">
              <span>Recorded Scholarships</span>

              <strong>
                {catalogLoading
                  ? "..."
                  : scholarships.length}
              </strong>
            </div>

            <div className="snapshot-detail">
              <span>Program Destinations</span>

              <strong>
                {catalogLoading
                  ? "..."
                  : programDestinations}
              </strong>
            </div>

            <div className="snapshot-footnote">
              Catalog counts do not represent every
              worldwide opportunity or eligibility.
            </div>
          </aside>
        </section>

        {catalogError && (
          <div
            className="error-message"
            role="alert"
          >
            Catalog loading error: {catalogError}
          </div>
        )}

        {/* MAIN FORM */}

        <form id="scholarpath-analysis-form" className="sp-legacy-form" onSubmit={analyzeProfile} onInvalidCapture={(event) => {
          let node = (event.target as HTMLElement).parentElement;
          while (node) {
            if (node instanceof HTMLDetailsElement) node.open = true;
            node = node.parentElement;
          }
        }}>
          <div className="workspace redesigned-workspace">
            {/* ACADEMIC PROFILE */}

            <section
              className="panel profile-panel"
              id="profile-section"
              ref={profileRef}
            >
              <div className="section-heading">
                <span className="step">01</span>

                <div>
                  <h2>Build Your Academic Profile</h2>

                  <p>
                    Tell us about your academic
                    background, qualifications and
                    research experience.
                  </p>
                </div>
              </div>


              <details className="sp-profile-disclosure sp-demo-tools">
                <summary>Demo &amp; testing<span>Optional · fictional example</span></summary>
                <p>Load a fictional test profile for one degree level, then Analyze. Change a reviewed fact to test the real SWI-Prolog result. This replaces your profile, not the rules.</p><div className="sp-demo-grid">
                <button type="button" className="sp-action-button" onClick={() => trySampleProfile(true)}>Load Monash demo profile</button>
                <button type="button" className="sp-action-button" onClick={() => trySampleProfile(false, "coursework")}>Coursework · UNSW Scientia</button>
                <button type="button" className="sp-action-button" onClick={() => trySampleProfile(false, "research")}>Research · Griffith GUIPRS</button></div>
              </details>
              {demoProfile && <div className="sample-notice">Fictional test profile. Editing these facts tests the rules; they are not genuine applicant declarations. Reset All to start a real profile.</div>}
              {sampleLoaded && !demoProfile && (
                <div className="sample-notice">
                  A sample student profile has been loaded.
                  Replace these values with your actual
                  information before using the results.
                </div>
              )}

              <div className="sp-guided-steps"><span><b>1</b> Enter your profile</span><span><b>2</b> Analyze with Prolog</span><span><b>3</b> Open an award to fill missing facts</span></div>
              <label>
                Nationality

                <input
                  type="text"
                  id="profile-nationality"
                  value={profile.nationality}
                  onChange={(event) =>
                    updateProfile(
                      "nationality",
                      event.target.value
                    )
                  }
                  placeholder="e.g. Vietnam"
                />
              </label>

              <label>
                Target Degree Level

                <select
                  id="profile-degree"
                  value={profile.target_degree_level}
                  onChange={(event) =>
                    updateDegree(event.target.value)
                  }
                >
                  <option value="">
                    All degree levels
                  </option>

                  <option value="bachelor">
                    Bachelor's
                  </option>

                  <option value="master">
                    Coursework Master's
                  </option>

                  <option value="research_master">Research Master</option>
                  <option value="phd">
                    PhD
                  </option>
                </select>
              </label>

              <label>
                Intended Study Load

                <select
                  id="profile-study-load"
                  value={profile.study_mode}
                  onChange={(event) =>
                    updateProfile(
                      "study_mode",
                      event.target.value as ProfileForm["study_mode"]
                    )
                  }
                >
                  <option value="">Not specified</option>
                  <option value="full_time">Full-time</option>
                  <option value="part_time">Part-time</option>
                </select>
              </label>

              <DestinationPreferences availableCountries={availableCountries} selectedCountries={selectedCountries} onChange={updateSelectedCountries}/>

              <div id="profile-academic-history" tabIndex={-1}><AcademicBackground
                fields={academicFields}
                academicHistory={academicHistory}
                coursework={coursework}
                courseworkComplete={courseworkComplete}
                courseworkRequested={courseworkRequested}
                courseworkFocusToken={courseworkFocusToken}

                onAcademicHistoryChange={(items) => {
                  setAcademicHistory(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}

                onCourseworkChange={(items) => {
                  setCoursework(items);
                  setCourseworkComplete(false);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}

                onCourseworkCompleteChange={(value) => {
                  setCourseworkComplete(value);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
                previousField={
                  profile.previous_field_of_study
                }
                targetField={
                  profile.target_field_of_study
                }
                loading={catalogLoading}
                onPreviousFieldChange={(value) =>
                  updateProfile(
                    "previous_field_of_study",
                    value
                  )
                }
                onTargetFieldChange={(value) => {
                  updateProfile(
                    "target_field_of_study",
                    value
                  );

                  setProgramId("");
                }}
              /></div>

              <div className="field-grid">
                <label>
                  GPA

                  <input
                    type="number"
                    min="0"
                    max={Number(profile.gpa_scale)}
                    step="0.01"
                    id="profile-gpa"
                    value={profile.gpa}
                    onChange={(event) =>
                      updateProfile(
                        "gpa",
                        event.target.value
                      )
                    }
                    placeholder="Enter GPA"
                  />
                </label>

                <div className="form-field">
                  <span className="field-label">
                    GPA Scale
                  </span>

                  <div
                    className="segmented-control"
                    role="group"
                    aria-label="GPA Scale"
                  >
                    {["4.0", "10.0", "100"].map((scale) => (
                      <button
                        key={scale}
                        type="button"
                        className={
                          profile.gpa_scale === scale
                            ? "active"
                            : ""
                        }
                        aria-pressed={
                          profile.gpa_scale === scale
                        }
                        onClick={() =>
                          updateGpaScale(scale)
                        }
                      >
                        {scale}
                      </button>
                    ))}
                  </div>
                </div>

                <GpaScalePreview grade={profile.gpa} scale={profile.gpa_scale}/>
                {["4.0", "10.0", "100"].includes(profile.gpa_scale) && (
                  <details className="sp-profile-disclosure sp-advanced-gpa" id="profile-gpa-details">
                    <summary>GPA details (optional)<span>For official grade comparisons</span></summary>
                    <label>
                      Education level of your GPA
                      <select
                        aria-label="Education level of your GPA"
                        value={profile.gpa_education_level}
                        onChange={(event) => updateProfile("gpa_education_level", event.target.value)}
                      >
                        <option value="">Not specified</option>
                        <option value="secondary">High school</option>
                        <option value="university">College / University</option>
                      </select>
                    </label>
                    {profile.gpa_education_level === "university" && <label>
                      University study completed
                      <select
                        aria-label="University study completed"
                        value={profile.gpa_study_completed}
                        onChange={(event) => updateProfile("gpa_study_completed", event.target.value)}
                      >
                        <option value="">Not sure / not specified</option>
                        {GPA_STUDY_OPTIONS.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
                      </select>
                    </label>}
                    <label>
                      Minimum passing grade (optional)
                      <input
                        aria-label="Minimum passing grade (optional)"
                        type="number"
                        min="0"
                        max={Number(profile.gpa_scale)}
                        step="0.01"
                        value={profile.gpa_minimum_passing_grade}
                        onChange={(event) => updateProfile("gpa_minimum_passing_grade", event.target.value)}
                        placeholder="Leave blank if unknown"
                      />
                    </label>
                    <p className="field-hint">Enter your institution's minimum passing grade on the same scale as your GPA, not your scholarship target. Leave unknown details blank.</p>
                  </details>
                )}

                <label>
                  Annual Budget (USD)

                  <input
                    type="number"
                    min="0"
                    step="100"
                    value={profile.budget_usd}
                    onChange={(event) =>
                      updateProfile(
                        "budget_usd",
                        event.target.value
                      )
                    }
                    placeholder="e.g. 15000"
                  />
                </label>
              </div>

              <div className="budget-suggestions">
                <span>Quick select:</span>

                {[
                  { label: "$0", value: "0" },
                  { label: "$15,000", value: "15000" },
                  { label: "$30,000", value: "30000" },
                ].map((option) => (
                  <button
                    type="button"
                    key={option.value}
                    className={
                      profile.budget_usd === option.value
                        ? "budget-chip active"
                        : "budget-chip"
                    }
                    onClick={() =>
                      updateProfile(
                        "budget_usd",
                        option.value
                      )
                    }
                  >
                    {option.label}
                  </button>
                ))}
              </div>

              <div id="profile-qualifications" tabIndex={-1}><Qualifications
                languageCertificates={
                  languageCertificates
                }
                academicTests={academicTests}
                onLanguageChange={(items) => {
                  setLanguageCertificates(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
                onAcademicChange={(items) => {
                  setAcademicTests(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              /></div>

              {isGermanProgram && <details className="sp-profile-disclosure">
                <summary>German programme grade conversion<span>Optional · official grading reference</span></summary>
                <div className="sp-policy-fields">
                <GermanGradeConversion
                  country={selectedProgramCountry}
                  grade={profile.gpa}
                  maximumGrade={profile.gpa_scale}
                />
                </div>
              </details>}

              <details id="profile-research" className="sp-profile-disclosure">
                <summary>Research experience, publications &amp; proposal<span>Optional · especially for research degrees</span></summary>
                <div className="sp-policy-fields">
              <ResearchExperience
                experiences={researchExperiences}
                onChange={(items) => {
                  setResearchExperiences(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              />

              <ResearchPapers
                papers={papers}
                onChange={(items) => {
                  setPapers(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              />

              <ResearchProposal
                proposal={researchProposal}
                onChange={(value) => {
                  setResearchProposal(value);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              />
                </div>
              </details>

              <details className="sp-profile-disclosure" id="profile-optional-programme">
                <summary>Specific programme (optional)<span>Only if you already know the course</span></summary>
                <div className="sp-policy-fields">
              <label>
                University Program (Optional)

                <select
                  value={programId}
                  onChange={(event) => {
                    setProgramId(event.target.value);
                    clearEvaluation();
                  }}
                >
                  <option value="">
                    Automatic screening — All matching programs
                  </option>

                  {visiblePrograms.map((program) => (
                    <option
                      value={program.id}
                      key={program.id}
                    >
                      {program.program_name ??
                        "Unnamed Program"}
                      {" — "}
                      {program.university ??
                        "Unknown University"}
                      {" · "}{programmeFitLabel(program.id)}
                    </option>
                  ))}
                </select>
              </label>

              <p className="helper-text">
                Selecting a program is optional.
                Automatic screening still covers
                all matching programs.
              </p>

              {selectedProgram && (
                <div className="selected-summary">
                  <strong>
                    {selectedProgram.program_name ??
                      selectedProgram.id}
                  </strong>

                  <span>
                    {[
                      selectedProgram.university,
                      selectedProgram.country,
                      displayDegree(
                        selectedProgram.degree_level
                      ),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                  <span>Programme relevance: {programmeFitLabel(selectedProgram.id)}. Admission and scholarship eligibility are assessed separately.</span>
                  <span>Funding pathways: self-funded study remains an option to assess separately (subject to university admission and actual costs). A scholarship is not required to keep this programme discoverable.</span>
                  {profile.study_mode && <span>Requested study mode ({profile.study_mode === "full_time" ? "full-time" : "part-time"}): {studyModeDiscoveryLabel(programmeStudyModeById[selectedProgram.id])}.</span>}
                  {selectedProgram.study_mode_options?.length ? (
                    <div className="helper-text">
                      <strong>Published study options:</strong>{" "}
                      {selectedProgram.study_mode_options.map(mode =>
                        `${mode === "full_time" ? "Full-time" : "Part-time"} (${selectedProgram.study_mode_evidence?.indicative_duration_by_mode?.[mode] ?? "duration not confirmed"})`
                      ).join(" · ")}
                      {selectedProgram.study_mode_evidence?.source_url && (
                        <> · <a href={selectedProgram.study_mode_evidence.source_url} target="_blank" rel="noreferrer">Official course source</a></>
                      )}
                      <span>{selectedProgram.study_mode_evidence?.availability_note}</span>
                      <span>{selectedProgram.programme_discovery_funding_notice}</span>
                    </div>
                  ) : null}
                </div>
              )}

                </div>
              </details>
              <details className="sp-profile-disclosure" id="profile-policy-questions">
                <summary>Additional scholarship questions<span>Optional · answer only for relevant awards</span></summary>
                <div className="sp-policy-fields">
                  <p className="helper-text">Start with your general profile and Analyze. If a scholarship needs more information, open its Eligibility tab and answer the relevant questions. Unanswered facts remain unknown. Do not guess.</p>
              {visibleScholarships.some((scholarship) => scholarship.id === "monash_international_merit_undergraduate") &&
                (profile.target_degree_level === "" || profile.target_degree_level === "bachelor") && (
                <details className="sp-policy-group" id="policy-monash">
                  <summary>Monash International Merit</summary>
                  <div className="sp-policy-fields">
                  <span className="helper-text">Monash International Merit — optional official policy declarations. SWI-Prolog decides the reviewed conditions; academic competition and final award selection are separate.</span>
                  {([
                    ["is_monash_merit_international_student", "International student status"],
                    ["has_monash_merit_unconditional_offer", "Received a full Monash course offer with no conditions"],
                    ["is_monash_merit_australian_campus", "Intending to enrol at a Monash campus in Australia"],
                    ["is_monash_merit_current_student", "Currently a Monash student"],
                    ["is_monash_merit_australian_year12_student", "Currently studying Australian Year 12"],
                    ["is_monash_merit_md_commencing", "Commencing Bachelor of Medical Science and Doctor of Medicine (MD)"],
                    ["is_monash_merit_pathway_programme", "In a Monash pathway programme / Monash College / Foundation Year"],
                    ["is_monash_merit_transfer_applicant", "Transferring from another Monash campus or from another Australian university"],
                    ["is_monash_merit_full_time_long_term_staff", "Employed full-time by Monash on a continuing contract or a fixed-term contract of 12 months or longer (2027 coursework terms §5.8)"],
                  ] as const).map(([field, label]) => (
                    <label key={field}>Monash Merit: {label}
                      <select value={profile[field]}
                        onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Unknown / not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  ))}
                </div>
                </details>
              )}

              {visibleScholarships.some((scholarship) => scholarship.id === "deakin_international_excellence") &&
                (profile.target_degree_level === "" || profile.target_degree_level === "bachelor" || profile.target_degree_level === "master") && (
                <details className="sp-policy-group" id="policy-deakin">
                  <summary>Deakin International Excellence</summary>
                  <div className="sp-policy-fields">
                  <span className="helper-text">Deakin Excellence — optional scholarship-specific declarations. First choose your degree and nationality. These answers are passed to SWI-Prolog; this form does not decide eligibility.</span>
                  {([
                    ["is_deakin_excellence_new_international_student", "New international student enrolling in a Deakin degree"],
                    ["meets_deakin_excellence_programme_entry_requirements", "Meet chosen Deakin degree admission and English language requirements"],
                    ["is_deakin_excellence_health_quota_programme", "Enrolling in a Health quota programme (excluded)"],
                  ] as const).map(([field, label]) => (
                    <label key={field}>Deakin Excellence: {label}
                      <select value={profile[field]}
                        onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Unknown / not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  ))}
                  {(["bangladesh", "bhutan", "india", "mauritius", "myanmar", "nepal"].includes(profile.nationality.trim().toLowerCase()) || !profile.nationality.trim()) && (
                    <label>Deakin Excellence: Resident in country of citizenship (required for six specified nationalities)
                      <select value={profile.is_deakin_excellence_resident_in_home_country}
                        onChange={(event) => updateProfile("is_deakin_excellence_resident_in_home_country", event.target.value as ProfileForm["is_deakin_excellence_resident_in_home_country"])}>
                        <option value="">Unknown / not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  )}
                  <span className="helper-text">Use the officially issued previous-study percentage on GPA scale 100. Do not multiply or guess a conversion from 4.0/10.0. An unverified equivalent remains unknown in Prolog. This is a partial policy preview, not an award decision.</span>
                </div>
                </details>
              )}
              {visibleScholarships.some((scholarship) =>
                ["griffith_international_academic_merit", "griffith_vice_chancellor_international"].includes(scholarship.id)
              ) && (
                <details className="sp-policy-group" id="policy-griffith-coursework">
                  <summary>Griffith undergraduate / coursework awards</summary>
                  <div className="sp-policy-fields">
                  {([
                    ["griffith_international_fee_paying", "International Fee Paying status"],
                    ["griffith_meets_entry_requirements", "Meet chosen Griffith programme academic and English entry requirements"],
                  ] as const).map(([field, label]) => (
                    <label key={field}>
                      Griffith: {label} (optional)
                      <select value={profile[field]}
                        onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Not verified / not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  ))}
                  {([
                    ["griffith_merit_excluded_programme", "Academic Merit: programme excluded under the Academic Merit terms"],
                    ["griffith_vc_excluded_programme", "Vice Chancellor: programme excluded under the Vice Chancellor terms"],
                  ] as const).map(([field, label]) => (
                    <label key={field}>
                      Griffith: {label} (optional; check the award's official exclusions)
                      <select value={profile[field]}
                        onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Unknown / not verified for this award</option>
                        <option value="yes">Yes, excluded</option>
                        <option value="no">No, not excluded</option>
                      </select>
                    </label>
                  ))}
                  <label>
                    Griffith: Planned commencement intake (optional)
                    <select value={profile.griffith_commencement_intake}
                      onChange={(event) => updateProfile("griffith_commencement_intake", event.target.value as ProfileForm["griffith_commencement_intake"])}>
                      <option value="">Not specified</option>
                      {(["2025-T3", "2026-T1", "2026-T2", "2026-T3", "2027-T1", "2027-T2", "2027-T3"] as const).map((intake) => (
                        <option key={intake} value={intake}>{intake}</option>
                      ))}
                    </select>
                    <span className="helper-text">Academic Merit accepts T3 2025 and 2026–27; Vice Chancellor accepts only 2026–27. Historical intakes remain valid for simulations.</span>
                  </label>
                  {visibleScholarships.some((scholarship) => scholarship.id === "griffith_vice_chancellor_international" || scholarship.id === "griffith_international_academic_merit") && (
                    <>
                      <label>
                        Griffith: Exact offered programme code (e.g. 5158; optional)
                        <input value={profile.griffith_vc_programme_code}
                          onChange={(event) => updateProfile("griffith_vc_programme_code", event.target.value)}
                          placeholder="Official programme code" />
                      </label>
                      <label>
                        Griffith: Official programme category (optional)
                        <select value={profile.griffith_vc_programme_route}
                          onChange={(event) => updateProfile("griffith_vc_programme_route", event.target.value)}>
                          <option value="">Unknown / not verified</option>
                          <option value="undergraduate_coursework">Undergraduate degree</option>
                          <option value="postgraduate_coursework">Postgraduate coursework degree</option>
                          <option value="higher_degree_research">Higher Degree Research (excluded)</option>
                          <option value="non_award">Non-award (excluded)</option>
                          <option value="study_abroad">Study Abroad (excluded)</option>
                          <option value="diploma">Diploma (excluded)</option>
                          <option value="masters_qualifying">Masters Qualifying (excluded)</option>
                          <option value="geli_english">Griffith English Language Institute (excluded)</option>
                        </select>
                      </label>
                      <label>
                        Griffith: Official course delivery format (optional)
                        <select value={profile.griffith_vc_delivery_mode}
                          onChange={(event) => updateProfile("griffith_vc_delivery_mode", event.target.value)}>
                          <option value="">Unknown / not verified</option>
                          <option value="on_campus_full_time">On-campus full-time</option>
                          <option value="online">Online (VC excludes; Merit must be checked separately)</option>
                          <option value="part_time_only">Only offered part-time (excluded)</option>
                          <option value="partner_delivered">Delivered through partner (excluded)</option>
                        </select>
                      </label>
                      <span className="helper-text">Programme code/route applies to both Griffith awards, but each has its own official exclusion list. Unknown or unlisted codes never prove eligibility.</span>
                    </>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "griffith_vice_chancellor_international") && (
                    <label>
                      Griffith Vice Chancellor: Do you hold Australian or New Zealand citizenship, including a second citizenship? (optional)
                      <select value={profile.griffith_vc_au_nz_citizenship}
                        onChange={(event) => updateProfile("griffith_vc_au_nz_citizenship", event.target.value as ProfileForm["griffith_vc_au_nz_citizenship"])}>
                        <option value="">Not verified / not specified</option>
                        <option value="yes">Yes — hold AU/NZ citizenship</option>
                        <option value="no">No — neither citizenship held</option>
                      </select>
                    </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "griffith_vice_chancellor_international") && (
                    <label>
                      Griffith Vice Chancellor: New commencing student (optional)
                      <select value={profile.griffith_new_commencing_student}
                        onChange={(event) => updateProfile("griffith_new_commencing_student", event.target.value as ProfileForm["griffith_new_commencing_student"])}>
                        <option value="">Not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "griffith_vice_chancellor_international") && (
                    <label>
                      Griffith Vice Chancellor: programme offer received by scholarship closing date (optional)
                      <select value={profile.griffith_offer_by_deadline}
                        onChange={(event) => updateProfile("griffith_offer_by_deadline", event.target.value as ProfileForm["griffith_offer_by_deadline"])}>
                        <option value="">Not verified / not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  )}
                  <span className="helper-text">
                    Compare your official Griffith programme and fee status before selecting Yes or No.
                    These declarations inform SWI-Prolog staged checks, not a final scholarship decision.
                  </span>
                </div>
                </details>
              )}

              {maastrichtFollowUpOpen && (
                <details className="sp-policy-group" id="policy-maastricht">
                  <summary>Maastricht NL-High Potential</summary>
                  <div className="sp-policy-fields">
                  <div className="sp-follow-up-heading">
                    <strong>Maastricht 2027/28 — follow-up after screening</strong>
                    <button type="button" onClick={() => setMaastrichtFollowUpOpen(false)}>Close follow-up</button>
                  </div>
                  <p className="helper-text">After changing these answers, select Analyze My Profile again. Previous screening results are cleared; missing facts remain UNKNOWN, and Maastricht supports provisional SWI-Prolog eligibility screening; this does not verify programme admission or guarantee an award.</p>
                  <span className="helper-text">Maastricht follow-up (opened after the initial analysis): optional applicant facts for preliminary Prolog matching. Declare citizenship, participating programme, Dutch study history and age on 1 September 2027; no document upload. Missing answers stay UNKNOWN.</span>
                  <label>Maastricht 2027/28 participating Master programme (optional)
                    <select value={profile.maastricht_2027_programme} onChange={(event) => updateProfile("maastricht_2027_programme", event.target.value)}>
                      <option value="">Not specified / programme not selected</option>
                      <option value="__not_listed__">My programme is not on the official 2027/28 list</option>
                      {maastricht2027Programmes.map((name) => <option key={name} value={name}>{name}</option>)}
                    </select>
                  </label>
                  <span className="helper-text">Official Maastricht 2027/28 programme list. Only the selected exact programme is checked by SWI-Prolog. A programme not listed is not covered by this scholarship for this cycle; unknown selections remain UNKNOWN.</span>
                  {([
                    { field: "is_maastricht_2027_non_excluded_nationality", label: "Nationality outside EU/EEA, Switzerland and Surinam" },
                    { field: "has_maastricht_2027_no_excluded_dual_citizenship", label: "No EU/EEA/Swiss dual citizenship" },
                    { field: "is_maastricht_2027_participating_full_time_master", label: "Applied to the participating full-time Maastricht programme for 2027/28" },
                    { field: "has_maastricht_2027_no_dutch_degree_enrolment", label: "Never enrolled in a Dutch degree-seeking higher education programme (exchange does not count)" },
                    { field: "has_maastricht_2027_met_specific_programme_admission_requirements", label: "Meet the specific admission requirements of the selected Maastricht master programme (check official programme page)" },
                  ] as const).map(({field, label}) => (
                    <label key={field}>{label} (optional)
                      <select value={profile[field]} onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                      </select>
                    </label>
                  ))}
                  <label>Date of birth (optional)
                    <input type="date" max="2027-09-01" value={profile.maastricht_date_of_birth}
                      onChange={(event) => updateProfile("maastricht_date_of_birth", event.target.value)} />
                    <span className="helper-text">SWI-Prolog checks the age limit for 1 September 2027. Leave blank if unknown; no proof is requested.</span>
                  </label>
                  {maastrichtCommitmentUnlocked ? (
                    <label>Maastricht scholarship ambassador commitment (optional)
                      <span className="helper-text">Your other Maastricht scholarship conditions were satisfied by SWI-Prolog during the most recent screening. This is the final contextual commitment check, not an admission or scholarship award.</span>
                      <select value={profile.has_maastricht_2027_ambassador_commitment}
                        onChange={(event) => updateProfile("has_maastricht_2027_ambassador_commitment", event.target.value as ProfileForm["has_maastricht_2027_ambassador_commitment"])}>
                        <option value="">Not specified</option>
                        <option value="yes">Yes — willing to serve and share my experience</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  ) : (
                    <p className="helper-text" role="status">Ambassador commitment is asked only after a fresh SWI-Prolog screening confirms all other Maastricht scholarship requirements. Complete the relevant programme and applicant facts, then Analyze My Profile again. If a mandatory condition is violated, this question is not required.</p>
                  )}
                </div>
                </details>
              )}

              {visibleScholarships.some((scholarship) => scholarship.id === "griffith_guiprs" || scholarship.id === "griffith_guprs") && (
                <details className="sp-policy-group" id="policy-griffith-research">
                  <summary>Griffith research scholarships — GUIPRS / GUPRS</summary>
                  <div className="sp-policy-fields">
                  <span className="helper-text">2027 Griffith research scholarships: GUIPRS is a tuition offset; GUPRS is a living stipend. Screening applies ONLY to the published standard 2027 scholarship conditions. Strategic/project-specific or packaged award variants may have different eligibility and are NOT confirmed. Applicant facts are self-reported, not admission approval or an automatic funding combination; leave unknown facts blank. A completed Australian AQF Level 8 Honours record, or a completed Griffith Master with comparable GPA, examined research grade and research duration, is evaluated by Prolog for the relevant qualification clause. Leave the corresponding declaration blank if those facts are already entered; other equivalence routes remain for review. No document upload is required.</span>
                  {([
                    { field: "is_guiprs_2027_non_domestic_student", label: "GUIPRS: applicant is not an Australian domestic student", awardId: "griffith_guiprs" },
                    { field: "has_guiprs_2027_eligible_hdr_enrolment", label: "GUIPRS: eligible Griffith HDR study commenced or planned", awardId: "griffith_guiprs" },
                    { field: "has_guiprs_2027_honours_2a_or_equivalent", label: "GUIPRS: Honours 2A or equivalent (leave blank for reviewed Australian Honours / Griffith Master facts)", awardId: "griffith_guiprs" },
                    { field: "has_guiprs_2027_within_two_applications_five_years", label: "GUIPRS: this submission is within the maximum of two scholarship applications in five years", awardId: "griffith_guiprs" },
                    { field: "has_guprs_2027_eligible_hdr_entry_or_enrolment", label: "GUPRS: HDR entry requirements met or enrolled in eligible HDR", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_first_class_honours", label: "GUPRS: first-class honours qualification (leave blank if Australian Honours is already entered above)", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_significant_research_masters", label: "GUPRS: Masters with substantial research component (leave blank for reviewed Griffith Master facts)", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_dean_approved_equivalent_research", label: "GUPRS: officially Dean-approved equivalent research record", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_no_same_or_higher_degree_conflict", label: "GUPRS (PhD applicants): no completed doctoral-level degree", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_no_prior_candidature_credit_request", label: "GUPRS: NOT seeking recognition of prior research candidature", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_prior_candidature_within_limit", label: "GUPRS: prior candidature within the permitted 12-month limit when credit is requested", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_no_previous_equivalent_award", label: "GUPRS: no previously held same/equivalent scholarship", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_prior_award_terminated_within_six_months", label: "GUPRS: prior equivalent award was terminated within six months of payments commencing", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_prior_award_for_lower_degree", label: "GUPRS: prior equivalent award was for a lower degree than the degree now sought", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_prior_award_transfer_application", label: "GUPRS: applicant is applying to transfer the previous equivalent scholarship", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_no_recent_australia_award", label: "GUPRS: no Australia Award in the preceding two years", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_dfat_approval", label: "GUPRS: DFAT approval for the recent Australia Award exception", awardId: "griffith_guprs" },
                    { field: "has_guprs_2027_within_two_applications_five_years", label: "GUPRS: this submission is within the maximum of two scholarship applications in five years", awardId: "griffith_guprs" },

                  ] as const).filter((item) => visibleScholarships.some((scholarship) => scholarship.id === item.awardId)).map(({field, label}) => (
                    <label key={field}>{label} (optional)
                      <select value={profile[field]} onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                      </select>
                    </label>
                  ))}
                </div>
                </details>
              )}

              {bristolFollowUpOpen && (
                <details className="sp-policy-group" id="policy-bristol">
                  <summary>Bristol Think Big</summary>
                  <div className="sp-policy-fields">
                  <div className="sp-follow-up-heading">
                    <strong>Bristol Think Big 2027/28 — follow-up after screening</strong>
                    <button type="button" onClick={() => setBristolFollowUpOpen(false)}>Close follow-up</button>
                  </div>
                  <p className="helper-text">These are optional applicant facts for source-reviewed staged Prolog rules. An offer is not required before applying for the scholarship, but is required by 8 April 2027. After changing a value, select Analyze My Profile again; Bristol initial eligibility is assessed through the verified SWI-Prolog service; admission facts still require confirmation and no award is guaranteed.</p>
                  {([
                    ["bristol_has_applied_to_eligible_programme", "Applied to an eligible in-person Bristol programme"],
                    ["bristol_overseas_fee", "Overseas fee-paying status at Bristol"],
                    ["bristol_meets_entry", "Meet the Bristol offer's entry requirements"],
                    ["bristol_offer_by_2027_04_08", "Received a Bristol course offer before 8 April 2027"],
                    ["bristol_multiple_offers", "Received more than one Bristol study offer"],
                    ["bristol_september_2027_entry", "Starting in September 2027 (not deferred)"],
                    ["bristol_firm_ucas", "Bristol is firm UCAS choice (Bachelor only)"],
                    ["bristol_ug_met_ucas_offer_by_aug31", "Bachelor only: met UCAS offer entry conditions before 31 August 2027"],
                    ["bristol_in_person", "Programme is delivered in person (not online-only)"],
                    ["bristol_external_full_tuition", "External scholarship or sponsor already covers 100% of tuition fees"],
                  ] as const).map(([field, label]) => (
                    <label key={field}>Bristol Think Big 2027/28: {label} (optional)
                      <select value={profile[field]} onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  ))}
                  {profile.bristol_multiple_offers === "yes" && (
                    <label>Bristol Think Big 2027/28: Chosen one study offer for scholarship application by the required deadline (optional)
                      <select value={profile.bristol_selected_offer} onChange={(event) => updateProfile("bristol_selected_offer", event.target.value as ProfileForm["bristol_selected_offer"])}>
                        <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                      </select>
                    </label>
                  )}
                </div>
                </details>
              )}
              {visibleScholarships.some((scholarship) =>
                ["unsw_international_student_award", "unsw_international_scientia_coursework"].includes(scholarship.id)
              ) && (
                <details className="sp-policy-group" id="policy-unsw">
                  <summary>UNSW International Student Award / Scientia</summary>
                  <div className="sp-policy-fields">
                  <label>UNSW: international student under official policy (optional)
                    <select value={profile.unsw_international_student} onChange={(event) => updateProfile("unsw_international_student", event.target.value as ProfileForm["unsw_international_student"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>International Student Award: commencing studies in 2026 or 2027 (optional)
                    <select value={profile.unsw_isa_2026_27_start} onChange={(event) => updateProfile("unsw_isa_2026_27_start", event.target.value as ProfileForm["unsw_isa_2026_27_start"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>ISA: citizenship confirmed in official Attachment A eligible-country list (optional)
                    <select value={profile.unsw_isa_eligible_country} onChange={(event) => updateProfile("unsw_isa_eligible_country", event.target.value as ProfileForm["unsw_isa_eligible_country"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>ISA: not currently a UNSW student (optional)
                    <select value={profile.unsw_isa_not_current_student} onChange={(event) => updateProfile("unsw_isa_not_current_student", event.target.value as ProfileForm["unsw_isa_not_current_student"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>ISA: completed UNSW undergraduate and commencing a new postgraduate degree (exception) (optional)
                    <select value={profile.unsw_isa_completed_undergrad_to_postgrad} onChange={(event) => updateProfile("unsw_isa_completed_undergrad_to_postgrad", event.target.value as ProfileForm["unsw_isa_completed_undergrad_to_postgrad"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>ISA: tuition fees for this coursework degree payable to UNSW (optional)
                    <select value={profile.unsw_isa_tuition_payable} onChange={(event) => updateProfile("unsw_isa_tuition_payable", event.target.value as ProfileForm["unsw_isa_tuition_payable"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>International Student Award: new eligible UNSW on-campus coursework route (all exclusions checked) (optional)
                    <select value={profile.unsw_isa_new_route} onChange={(event) => updateProfile("unsw_isa_new_route", event.target.value as ProfileForm["unsw_isa_new_route"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>International Student Award: received qualifying UNSW admission offer (optional)
                    <select value={profile.unsw_isa_admission_offer} onChange={(event) => updateProfile("unsw_isa_admission_offer", event.target.value as ProfileForm["unsw_isa_admission_offer"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_student_award") && (
                  <label>International Student Award: submitted personal statement of 500 words or fewer (optional)
                    <select value={profile.unsw_isa_statement_500} onChange={(event) => updateProfile("unsw_isa_statement_500", event.target.value as ProfileForm["unsw_isa_statement_500"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_scientia_coursework") && (
                  <label>International Scientia: eligible on-campus course starting Term 1 2027, excluding Online/Canberra (optional)
                    <select value={profile.unsw_scientia_t1_2027_route} onChange={(event) => updateProfile("unsw_scientia_t1_2027_route", event.target.value as ProfileForm["unsw_scientia_t1_2027_route"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_scientia_coursework") && (
                  <label>International Scientia: qualifying offer received by 30 Oct 2026 (optional)
                    <select value={profile.unsw_scientia_offer_oct2026} onChange={(event) => updateProfile("unsw_scientia_offer_oct2026", event.target.value as ProfileForm["unsw_scientia_offer_oct2026"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  {visibleScholarships.some((scholarship) => scholarship.id === "unsw_international_scientia_coursework") && (
                  <label>Scientia T1 2027: pending Year 12 results or UAC International application by 30 Oct 2026 (optional)
                    <select value={profile.unsw_scientia_pending_year12_uac} onChange={(event) => updateProfile("unsw_scientia_pending_year12_uac", event.target.value as ProfileForm["unsw_scientia_pending_year12_uac"])}>
                      <option value="">Not specified</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </label>
                  )}
                  <span className="helper-text">UNSW award conditions are cycle and programme specific. A Yes answer is a self-declaration, not an official offer or award decision. Only reviewed initial conditions for the applicable cycle are assessed; admission and award selection are separate.</span>
                </div>
                </details>
              )}


                  <details className="sp-policy-group" id="policy-reference">
                    <summary>Advanced — reference catalog and limited research routes (optional)</summary>
                    <div className="sp-policy-fields">
                    <p className="helper-text">Optional reference-only information. These routes are outside the ten released initial scholarship policies and do not establish overall eligibility.</p>
              {["phd", "research_master"].includes(profile.target_degree_level) && (
                <fieldset className="profile-completeness-notice">
                  <legend>Research scholarship — verified initial route (optional)</legend>
                  <p className="helper-text">Only five Research scholarships have a limited-route
                    Prolog screen. Choose the actual course and answer only officially established
                    facts. Unanswered items remain UNKNOWN; these are not admission or award decisions.</p>
                  <label>Reviewed research programme
                    <select value={researchScope.programme || ""}
                      onChange={e => {
                        setResearchScope({programme: e.target.value});
                        clearEvaluation();
                      }}>
                      <option value="">No specific reviewed programme</option>
                      {profile.target_degree_level === "research_master" ? <>
                        <option value="monash_it_mphil_3337_2027">Monash — MPhil Information Technology (2027)</option>
                        <option value="melbourne_engineering_it_mphil_2027">Melbourne — MPhil Engineering &amp; IT (2027)</option>
                      </> : <>
                      <option value="nus_computing_phd_computer_science_2026_27">NUS Computing — PhD Computer Science (2026/27)</option>
                      <option value="nus_computing_phd_information_systems_2026_27">NUS Computing — PhD Information Systems (2026/27)</option>
                      <option value="monash_it_phd_0190_2027">Monash — PhD Information Technology (2027)</option>
                      <option value="melbourne_engineering_it_phd_2027">Melbourne — PhD Engineering &amp; IT (2027)</option>
                      <option value="oxford_clarendon_2027_28">Oxford Clarendon — choose one verified course below</option>
                      </>}
                    </select>
                  </label>
                  {researchScope.programme && <>
                    <label>Entry cycle
                      <select value={researchScope.cycle || ""} onChange={e => updateResearchScope("cycle", e.target.value)}>
                        <option value="">Not specified</option><option value="2026/27">2026/27</option>
                        <option value="2027">2027</option><option value="2027/28">2027/28</option>
                      </select>
                    </label>
                    {researchScope.programme.startsWith("nus_") && ([
                      ["international_student", "International applicant (NUS admission)"],
                      ["nus_relevant_degree", "Relevant bachelor’s or master’s degree (NUS admission)"],
                      ["nus_english_medium", "Previous university’s main medium of instruction was English"],
                      ["nus_honours", "NUS Research: official upper honours or equivalent confirmed"],
                      ["nus_asean_honours", "NUS ASEAN: official upper honours or equivalent confirmed"],
                    ] as const).map(([key, desc]) => (
                      <label key={key}>{desc}
                        <select value={researchScope[key] || ""} onChange={e => updateResearchScope(key, e.target.value)}>
                          <option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option>
                        </select>
                      </label>
                    ))}
                    {(researchScope.programme.startsWith("monash_") || researchScope.programme.startsWith("melbourne_")) && <>
                      <label>International student status (self-declared; do not infer from nationality)
                        <select value={researchScope.international_student || ""} onChange={e => updateResearchScope("international_student", e.target.value)}>
                          <option value="">Unknown</option><option value="yes">International</option><option value="no">Domestic / not international</option>
                        </select>
                      </label>
                      <label>Research study mode
                        <select value={researchScope.mode || ""} onChange={e => updateResearchScope("mode", e.target.value)}>
                          <option value="">Unknown</option><option value="full_time">Full-time</option><option value="part_time">Part-time</option>
                        </select>
                      </label>
                      <p className="helper-text">The bounded Research scholarship Prolog assessment covers only the verified full-time route. Check the selected course for published study modes. Choosing part-time does not make the programme unavailable or prove scholarship ineligibility: review the programme under Explore Programs, and check funding separately. The programme remains discoverable even when scholarship eligibility is unknown.</p>
                      <label>Selected campus
                        <select value={researchScope.campus || ""} onChange={e => updateResearchScope("campus", e.target.value)}>
                          <option value="">Unknown</option>
                          {researchScope.programme === "monash_it_mphil_3337_2027" ? <option value="Australia">Australian campus (confirmed for my course)</option> : researchScope.programme.startsWith("monash_") ? <option value="Clayton">Monash Clayton</option> : <option value="Parkville">Melbourne Parkville</option>}
                        </select>
                      </label>
                      {([
                        ["current", "Currently enrolled in research programme"],
                        ["deferred", "Deferred research entry"],
                        ["monash_english", "Monash: English proficiency officially confirmed"],
                        ["melbourne_applied", "Melbourne: submitted research degree application"],
                        ["melbourne_entry", "Melbourne: course entry requirements officially confirmed"],
                      ] as const).filter(([key]) => researchScope.programme.startsWith("monash_")
                        ? !key.startsWith("melbourne_") : !key.startsWith("monash_")).map(([key, desc]) => (
                        <label key={key}>{desc}
                          <select value={researchScope[key] || ""} onChange={e => updateResearchScope(key, e.target.value)}>
                            <option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option>
                          </select>
                        </label>
                      ))}
                    </>}
                    {researchScope.programme.startsWith("melbourne_") && <>
                      <label>2027 FEIT scholarship round (optional)
                        <select value={researchScope.melbourne_round || ""} onChange={e => updateResearchScope("melbourne_round", e.target.value)}>
                          <option value="">Not selected</option>
                          <option value="1">Round 1 — Jan–Jun 2027</option><option value="2">Round 2 — Jan–Jun 2027</option>
                          <option value="3">Round 3 — Jul–Dec 2027</option><option value="4">Round 4 — Jul–Dec 2027</option>
                        </select>
                      </label>
                      <label>Date complete admission application was received (optional)
                        <input type="date" value={researchScope.melbourne_complete_date || ""} onChange={e => updateResearchScope("melbourne_complete_date", e.target.value)}/>
                      </label>
                    </>}
                    {researchScope.programme.startsWith("monash_") && <>
                      <label>Joint award home institution (only if you are applying for a joint award)
                        <select value={researchScope.monash_joint_role || ""} onChange={e => updateResearchScope("monash_joint_role", e.target.value)}>
                          <option value="">Not declared / standalone programme</option><option value="monash_home">Monash is my home institution</option><option value="monash_host">Monash is my host institution</option><option value="unknown">Joint award, home institution unknown</option>
                        </select>
                      </label>
                      <label>Proposed 2027 commencement date (for English test validity)
                        <input type="date" min="2027-01-01" max="2027-12-31" value={researchScope.monash_commencement || ""} onChange={e => updateResearchScope("monash_commencement", e.target.value)}/>
                      </label>
                      <details>
                        <summary>Alternative English pathway (optional)</summary>
                        <p className="helper-text">Only select a route that describes your actual completed studies or Monash English Program. The university may require further evidence. <a href="https://www.monash.edu/graduate-research/study/apply/english-language-proficiency-requirements-for-admission" target="_blank" rel="noopener noreferrer">Official pathways and approved countries</a>.</p>
                        <label>Prior English study route<select value={researchScope.monash_elp_prior_study_route || ""} onChange={e => updateResearchScope("monash_elp_prior_study_route", e.target.value)}>
                          <option value="">Not selected</option><option value="monash_qualification">Formal Monash tertiary qualification (Australia, Malaysia or Indonesia)</option><option value="approved_country_study">Tertiary study in a Monash-approved English-speaking country</option><option value="recognised_english_only_institution">Other institution recognised by Monash as English-only</option><option value="first_language_approved_country">From an approved English-speaking country, first language English</option><option value="monash_english_standard">Monash English Program — Standard (IT)</option>
                        </select></label>
                        {researchScope.monash_elp_prior_study_route && <>
                          {([ ["monash_elp_prior_study_completed", researchScope.monash_elp_prior_study_route === "monash_english_standard" ? "Successfully completed Monash English Standard" : "Successfully completed tertiary study"], ...(researchScope.monash_elp_prior_study_route === "monash_english_standard" ? [] : [["monash_elp_prior_study_english", "Study taught and assessed entirely in English"]]), ...(researchScope.monash_elp_prior_study_route === "first_language_approved_country" ? [["monash_elp_first_language_english", "English is my first language"]] : []) ]).map(([key, label]) => <label key={key}>{label}<select value={researchScope[key] || ""} onChange={e => updateResearchScope(key, e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label>)}
                          {researchScope.monash_elp_prior_study_route !== "first_language_approved_country" && <>
                            {researchScope.monash_elp_prior_study_route !== "monash_english_standard" && <label>Full-time study duration (years)<input type="number" min="0" step="0.5" value={researchScope.monash_elp_prior_study_fte_years || ""} onChange={e => updateResearchScope("monash_elp_prior_study_fte_years", e.target.value)}/></label>}
                            <label>Completion date<input type="date" value={researchScope.monash_elp_prior_study_completed_date || ""} onChange={e => updateResearchScope("monash_elp_prior_study_completed_date", e.target.value)}/></label>
                            <p className="helper-text">{researchScope.monash_elp_prior_study_route === "monash_english_standard" ? "The proposed commencement and application dates already entered are reused." : "The existing application submission date below is reused to check the completion window. Leave unknown if not yet submitted."}</p>
                          </>}
                        </>}
                        <p className="helper-text">Institutional recognition and scholarship consideration require separate confirmation. An admission-only conditional English offer is not a scholarship offer. No document upload is needed for this preliminary assessment.</p>
                      </details>
                      <p>Optional standard academic qualification check (one prior qualification; do not convert your GPA to Australian honours yourself).</p>
                      <label>Prior completed qualification type
                        <select value={researchScope.monash_prior_degree_type || ""} onChange={e => updateResearchScope("monash_prior_degree_type", e.target.value)}>
                          <option value="">Unknown</option><option value="bachelor">Bachelor</option><option value="master">Master</option><option value="other">Other</option>
                        </select>
                      </label>
                      {researchScope.monash_prior_degree_type === "bachelor" && <label>Prior Bachelor duration (years)<input type="number" min="0" step="0.5" value={researchScope.monash_prior_degree_years || ""} onChange={e => updateResearchScope("monash_prior_degree_years", e.target.value)}/></label>}
                      {researchScope.monash_prior_degree_type === "master" && <label>Research component (fraction of ONE full-time year, e.g. 0.25)<input type="number" min="0" step="0.01" value={researchScope.monash_prior_research_fte_year_fraction || ""} onChange={e => updateResearchScope("monash_prior_research_fte_year_fraction", e.target.value)}/></label>}
                      <label>Known Australian honours grade or assessed equivalent
                        <select value={researchScope.monash_prior_honours_equivalence || ""} onChange={e => updateResearchScope("monash_prior_honours_equivalence", e.target.value)}>
                          <option value="">Unknown / not assessed</option><option value="H1">H1</option><option value="H2A">H2A</option><option value="H2B_65_plus">H2B, mark 65 or above</option><option value="below_H2B_65">Below H2B 65</option>
                        </select>
                      </label>
                      {([ ["monash_prior_relevant_discipline", "Prior qualification in relevant discipline"], ["monash_prior_research_project", "Prior qualification includes research thesis/project"], ["monash_grc_equivalence_confirmed", "GRC has confirmed an alternative equivalent qualification/experience"] ] as const).map(([key, label]) => <label key={key}>{label}<select value={researchScope[key] || ""} onChange={e => updateResearchScope(key, e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label>)}
                      <label>Monash international application round (optional)
                        <select value={researchScope.monash_round || ""} onChange={e => updateResearchScope("monash_round", e.target.value)}>
                          <option value="">Not selected</option><option value="international_round_1">R1 — 2027</option>
                          <option value="international_round_3">R3 — year not confirmed</option>
                        </select>
                      </label>
                      <label>Scholarship application submission date (optional)
                        <input type="date" value={researchScope.monash_submitted_date || ""} onChange={e => updateResearchScope("monash_submitted_date", e.target.value)}/>
                      </label>
                    </>}
                    {researchScope.programme === "oxford_clarendon_2027_28" && <>
                      <label>Official reviewed Oxford course code
                        <select value={researchScope.oxford_course || ""} onChange={e => updateResearchScope("oxford_course", e.target.value)}>
                          <option value="">Not selected</option>
                          {(["RD_CN1", "TM_MF1", "TM_FB1", "RD_SJ1"] as const).map(code => <option key={code} value={code}>{code}</option>)}
                        </select>
                      </label>
                      {([ ["oxford_deferred_offer", "Have a deferred graduate offer"],
                           ["oxford_continuing", "Continuing the same degree"] ] as const).map(([key, desc]) => (
                        <label key={key}>{desc}
                          <select value={researchScope[key] || ""} onChange={e => updateResearchScope(key, e.target.value)}>
                            <option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option>
                          </select>
                        </label>
                      ))}
                      <label>Oxford application submission time (ISO 8601, if known)
                        <input type="text" value={researchScope.oxford_submitted_at || ""}
                          onChange={e => updateResearchScope("oxford_submitted_at", e.target.value)}
                          placeholder="2026-12-01T10:00:00Z" />
                      </label>
                    </>}
                  </>}
                </fieldset>
              )}

              {visibleScholarships.some((scholarship) => scholarship.id === "deakin_international_20_merit") && (
                <details className="sp-policy-group" id="policy-deakin20">
                  <summary>Deakin 20% Merit (reference)</summary>
                  <div className="sp-policy-fields">
                  <label>Deakin 20% Merit: Exact Deakin course code (optional)
                    <input type="text" value={profile.deakin_programme_code}
                      onChange={(event) => updateProfile("deakin_programme_code", event.target.value)}
                      placeholder="e.g. H309" />
                    <span className="helper-text">Official excluded course codes are recognised. Unlisted codes are NOT assumed eligible.</span>
                  </label>
                  {([
                    ["is_deakin_new_international_student", "New international student enrolling in a Deakin degree"],
                    ["meets_deakin_programme_entry_requirements", "Meet admission AND English requirements of selected Deakin program"],
                    ["is_deakin_excluded_health_programme", "Selected programme is on the excluded Health program list"],
                    ["has_accepted_deakin_scholarship_terms", "Accepted Deakin scholarship terms"],
                    ["is_deakin_resident_in_india", "Currently reside in India (exception only for Indian citizens)"],
                  ] as const).map(([field, label]) => (
                    <label key={field}>
                      Deakin 20% Merit: {label} (optional)
                      <select value={profile[field]}
                        onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Unknown / not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  ))}
                  <span className="helper-text">Use the GPA scale 100 only for an officially reported percentage. Do not convert 4.0/10.0 scores into percentages by multiplication. Admissions and eligible programme checks remain separate.</span>
                </div>
                </details>
              )}
              {visibleScholarships.some((scholarship) => scholarship.id === "gks_undergraduate") && (
                <details className="sp-policy-group" id="policy-gks">
                  <summary>GKS undergraduate (reference)</summary>
                  <div className="sp-policy-fields">
                  <span className="helper-text">2027 GKS-U: optional applicant attestations from NIIED pages 7–8. Nationality invitation lists, route exceptions and full policy remain under review. Do not infer from GPA or degree alone.</span>
                  <label>Applicant has no Korean citizenship, including Korean dual nationality (optional)
                    <select value={profile.has_gks_u_2027_non_korean_applicant_citizenship} onChange={(event) => updateProfile("has_gks_u_2027_non_korean_applicant_citizenship", event.target.value as ProfileForm["has_gks_u_2027_non_korean_applicant_citizenship"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>Applicant citizenship is invited by NIIED for chosen non-UIC route in 2027 (optional)
                    <select value={profile.has_gks_u_2027_invited_citizenship_for_selected_route} onChange={(event) => updateProfile("has_gks_u_2027_invited_citizenship_for_selected_route", event.target.value as ProfileForm["has_gks_u_2027_invited_citizenship_for_selected_route"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>Applicant has verified an eligible University Track UIC university and department in the 2027 files (optional)
                    <select value={profile.has_gks_u_2027_officially_confirmed_uic_route} onChange={(event) => updateProfile("has_gks_u_2027_officially_confirmed_uic_route", event.target.value as ProfileForm["has_gks_u_2027_officially_confirmed_uic_route"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>GKS-U: Born after 1 March 2002 (optional)
                    <select value={profile.is_gks_u_born_after_2002_03_01} onChange={(event) => updateProfile("is_gks_u_born_after_2002_03_01", event.target.value as ProfileForm["is_gks_u_born_after_2002_03_01"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>GKS-U: Parent or guardian citizenship meets the non-Korean requirement (optional)
                    <select value={profile.has_gks_u_non_korean_parent_citizenship} onChange={(event) => updateProfile("has_gks_u_non_korean_parent_citizenship", event.target.value as ProfileForm["has_gks_u_non_korean_parent_citizenship"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>GKS-U: Eligible previous education completed by 31 December 2026 (optional)
                    <select value={profile.has_gks_u_eligible_previous_education_by_2026_12_31} onChange={(event) => updateProfile("has_gks_u_eligible_previous_education_by_2026_12_31", event.target.value as ProfileForm["has_gks_u_eligible_previous_education_by_2026_12_31"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>GKS-U: No previous Bachelor degree (optional)
                    <select value={profile.has_no_gks_u_prior_bachelors_degree} onChange={(event) => updateProfile("has_no_gks_u_prior_bachelors_degree", event.target.value as ProfileForm["has_no_gks_u_prior_bachelors_degree"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>GKS-U: No excluded Korean secondary or associate-level education (optional)
                    <select value={profile.has_no_gks_u_korean_secondary_or_associate_education} onChange={(event) => updateProfile("has_no_gks_u_korean_secondary_or_associate_education", event.target.value as ProfileForm["has_no_gks_u_korean_secondary_or_associate_education"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>GKS-U: No excluded prior Korean government degree scholarship (optional)
                    <select value={profile.has_no_gks_u_prior_korean_gov_degree_scholarship} onChange={(event) => updateProfile("has_no_gks_u_prior_korean_gov_degree_scholarship", event.target.value as ProfileForm["has_no_gks_u_prior_korean_gov_degree_scholarship"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                </div>
                </details>
              )}

              {visibleScholarships.some((scholarship) => scholarship.id === "jasso_honors") && (
                <details className="sp-policy-group" id="policy-jasso">
                  <summary>JASSO Honors (reference)</summary>
                  <div className="sp-policy-fields">
                  <span className="helper-text">JASSO Honors (general conditions): answer only for your actual Japanese institution and funding route. School-specific annual grade and language exceptions remain under review.</span>
                  <span className="helper-text">JASSO grade coefficient uses the official JASSO method (not GPA out of 4). Language choices are alternatives; do not infer CEFR from IELTS without an approved equivalence.</span>
                  <label>JASSO prior-year grade coefficient (official JASSO scale, optional)
                    <input type="number" min="0" max="3" step="0.01" value={profile.jasso_official_prior_year_grade_coefficient}
                      onChange={(event) => updateProfile("jasso_official_prior_year_grade_coefficient", event.target.value)} placeholder="Not specified" />
                  </label>
                  <label>JASSO EJU Japanese score (optional)
                    <input type="number" min="0" max="400" step="1" value={profile.jasso_eju_japanese_language_score}
                      onChange={(event) => updateProfile("jasso_eju_japanese_language_score", event.target.value)} placeholder="Not specified" />
                  </label>
                  <label>JASSO: Institution has officially confirmed JASSO-equivalent prior-year grades (not your GPA/4.0) (optional)
                    <select value={profile.is_jasso_grade_equivalence_officially_confirmed} onChange={(event) => updateProfile("is_jasso_grade_equivalence_officially_confirmed", event.target.value as ProfileForm["is_jasso_grade_equivalence_officially_confirmed"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: Enrolled in a preparatory/Japanese language course exempt from language proof (optional)
                    <select value={profile.is_jasso_language_exempt_preparatory_route} onChange={(event) => updateProfile("is_jasso_language_exempt_preparatory_route", event.target.value as ProfileForm["is_jasso_language_exempt_preparatory_route"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: Passed JLPT N2 or higher (optional)
                    <select value={profile.has_jasso_jlpt_n2_or_higher} onChange={(event) => updateProfile("has_jasso_jlpt_n2_or_higher", event.target.value as ProfileForm["has_jasso_jlpt_n2_or_higher"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: Japanese level expressly recognized by JASSO (optional)
                    <select value={profile.has_jasso_recognized_japanese_level} onChange={(event) => updateProfile("has_jasso_recognized_japanese_level", event.target.value as ProfileForm["has_jasso_recognized_japanese_level"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: Has an English certificate confirmed CEFR B2 or higher (optional)
                    <select value={profile.has_jasso_english_cefr_b2_or_higher} onChange={(event) => updateProfile("has_jasso_english_cefr_b2_or_higher", event.target.value as ProfileForm["has_jasso_english_cefr_b2_or_higher"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: is jasso privately financed (optional)
                    <select value={profile.is_jasso_privately_financed} onChange={(event) => updateProfile("is_jasso_privately_financed", event.target.value as ProfileForm["is_jasso_privately_financed"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: has jasso student residence status (optional)
                    <select value={profile.has_jasso_student_residence_status} onChange={(event) => updateProfile("has_jasso_student_residence_status", event.target.value as ProfileForm["has_jasso_student_residence_status"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: is jasso eligible enrollment route (optional)
                    <select value={profile.is_jasso_eligible_enrollment_route} onChange={(event) => updateProfile("is_jasso_eligible_enrollment_route", event.target.value as ProfileForm["is_jasso_eligible_enrollment_route"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: has no jasso incompatible scholarship (optional)
                    <select value={profile.has_no_jasso_incompatible_scholarship} onChange={(event) => updateProfile("has_no_jasso_incompatible_scholarship", event.target.value as ProfileForm["has_no_jasso_incompatible_scholarship"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: has no jasso exchange support (optional)
                    <select value={profile.has_no_jasso_exchange_support} onChange={(event) => updateProfile("has_no_jasso_exchange_support", event.target.value as ProfileForm["has_no_jasso_exchange_support"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: jasso japan supporter income compliant or absent (optional)
                    <select value={profile.jasso_japan_supporter_income_compliant_or_absent} onChange={(event) => updateProfile("jasso_japan_supporter_income_compliant_or_absent", event.target.value as ProfileForm["jasso_japan_supporter_income_compliant_or_absent"])}>
                      <option value="">Not specified</option><option value="yes">Yes</option><option value="no">No</option>
                    </select>
                  </label>
                  <label>JASSO: average non-tuition allowance received (JPY/month, optional)
                    <input type="number" min="0" step="1" value={profile.jasso_non_tuition_monthly_allowance_jpy}
                      onChange={(event) => updateProfile("jasso_non_tuition_monthly_allowance_jpy", event.target.value)} placeholder="Not specified" />
                  </label>
                </div>
                </details>
              )}

              {oxfordFollowUpOpen && (
                <details className="sp-policy-group" id="policy-oxford">
                  <summary>Oxford Clarendon (reference)</summary>
                  <div className="sp-policy-fields">
                  <div className="sp-follow-up-heading">
                    <strong>Oxford Clarendon — follow-up after screening</strong>
                    <button type="button" onClick={() => setOxfordFollowUpOpen(false)}>Close follow-up</button>
                  </div>
                  <p className="helper-text">Optional Oxford-specific facts are checked only within the relevant source scope. Missing data stays UNKNOWN. Re-run Analyze My Profile after changing any value; Clarendon has not passed full release review.</p>
                  {([
                    ["oxford_has_deferred_graduate_offer", "Hold a deferred graduate offer"],
                    ["oxford_is_continuing_same_degree", "Continue the same Oxford degree next year"],
                    ["oxford_new_degree_funding_deadline", "Applied for a new Oxford degree by its December/January course funding deadline"],
                  ] as const).map(([field, label]) => (
                    <label key={field}>Oxford Clarendon: {label} (optional)
                      <select value={profile[field]} onChange={(event) => updateProfile(field, event.target.value as ProfileForm[typeof field])}>
                        <option value="">Not specified</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </label>
                  ))}
                </div>
                </details>
              )}

<details className="sp-policy-group"><summary>NUS undergraduate awards (reference)</summary><div className="sp-policy-fields">              {profile.target_degree_level === "bachelor" &&
                visibleScholarships.some((scholarship) =>
                  ["nus_international_undergraduate", "nus_asean_undergraduate",
                   "nus_science_technology_undergraduate"].includes(scholarship.id)
                ) && (
                  <>
                  <label>
                    Applying for admission to a NUS undergraduate programme (optional)
                    <select
                      value={profile.nus_undergraduate_application}
                      onChange={(event) => updateProfile("nus_undergraduate_application",
                        event.target.value as ProfileForm["nus_undergraduate_application"])}
                    >
                      <option value="">Not specified</option>
                      <option value="yes">Yes — applying for NUS undergraduate admission</option>
                      <option value="no">No — not applying to NUS undergraduate admission</option>
                    </select>
                    <span className="helper-text">Applying is not an admission offer or scholarship award. The MOE Tuition Grant is a separate award-acceptance requirement.</span>
                  </label>
                  <label>
                    NUS transfer applicant (optional)
                    <select
                      value={profile.nus_transfer_status}
                      onChange={(event) => updateProfile("nus_transfer_status",
                        event.target.value as ProfileForm["nus_transfer_status"])}
                    >
                      <option value="">Not specified</option>
                      <option value="no">No — freshman applicant</option>
                      <option value="yes">Yes — transfer applicant</option>
                    </select>
                  </label>
                  </>
                )}

              {profile.target_degree_level === "bachelor" &&
                visibleScholarships.some((scholarship) =>
                  ["nus_international_undergraduate", "nus_asean_undergraduate"].includes(scholarship.id)
                ) && (
                  <label>
                    NUS BSc–Melbourne DVM concurrent programme (optional)
                    <select
                      value={profile.nus_melbourne_dvm_route}
                      onChange={(event) => updateProfile("nus_melbourne_dvm_route",
                        event.target.value as ProfileForm["nus_melbourne_dvm_route"])}
                    >
                      <option value="">Not specified</option>
                      <option value="no">No</option>
                      <option value="yes">Yes</option>
                    </select>
                  </label>
                )}

              {profile.target_degree_level === "bachelor" &&
                visibleScholarships.some(
                  (scholarship) =>
                    scholarship.id === "nus_science_technology_undergraduate"
                ) && (
                  <>
                  <label>NUS Science &amp; Technology: citizen of an Asian country or region (excluding Singapore)
                    <select value={profile.nus_scitech_asian_citizen}
                      onChange={(event) => updateProfile("nus_scitech_asian_citizen", event.target.value as ProfileForm["nus_scitech_asian_citizen"])}>
                      <option value="">Not confirmed</option>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                    <span className="helper-text">Self-declared geographic citizenship; this does not override the separate Singapore exclusion or establish final scholarship eligibility.</span>
                  </label>
                  <label>
                    NUS Science &amp; Technology programme (optional)

                    <input
                      type="text"
                      list="nus-scitech-programme-suggestions"
                      value={profile.nus_scitech_programme_name}
                      onChange={(event) =>
                        updateProfile(
                          "nus_scitech_programme_name",
                          event.target.value
                        )
                      }
                      placeholder="Exact NUS programme, e.g. Computer Science"
                    />
                    <datalist id="nus-scitech-programme-suggestions">
                      <option value="Artificial Intelligence" />
                      <option value="Computer Science" />
                      <option value="Information Security" />
                      <option value="Computer Engineering" />
                      <option value="Data Science and Analytics" />
                      <option value="Pharmaceutical Science" />
                      <option value="Pharmacy" />
                    </datalist>
                    <span className="helper-text">
                      Use the official NUS programme title. Unrecognised names
                      stay unknown; Pharmacy and Pharmaceutical Science differ.
                      This field does not determine scholarship eligibility by itself.
                    </span>
                  </label>
                  </>
                )}

</div>
                  </details>
                    </div>
                  </details>
                </div>
              </details>
              <div className="sp-profile-bottom-action">
                <p>Ready to explore? You can analyze with the information you have.</p>
                <button type="submit" className="sp-action-button" disabled={analyzing || !apiReady || Boolean(catalogError)}>{analyzing ? "Analyzing..." : "Analyze profile"}</button>
              </div>
            </section>

            {/* DISCOVERY */}

            <section
              className="panel catalog-panel"
              id="opportunities-section"
            >
              <div className="section-heading">
                <span className="step">02</span>

                <div>
                  <h2>Discover Programs</h2>

                  <p>
                    Explore programs across your
                    preferred destinations and
                    academic fields.
                  </p>
                </div>
              </div>


              <p className="helper-text">
                {selectedCountries.length === 0
                  ? "All recorded destinations are included."
                  : `${selectedCountries.length} preferred destination(s) selected.`}
              </p>

              <div className="program-discovery-summary">
                <strong>
                  {catalogLoading
                    ? "..."
                    : visiblePrograms.length}
                </strong>

                <span>
                  recorded programs match the
                  current filters
                </span>
              </div>

              {selectedField &&
                profile.target_field_of_study !==
                  "other" && (
                  <p className="academic-filter-caption">
                    Target field:{" "}
                    <strong>
                      {selectedField.name}
                    </strong>
                  </p>
                )}

              {programmeFitLoading && profile.target_field_of_study && (
                <p className="helper-text" role="status">Checking programme relevance using SWI-Prolog…</p>
              )}
              {programmeFitError && (
                <p className="helper-text" role="status">{programmeFitError}</p>
              )}
              {profile.target_field_of_study && !programmeFitLoading && !programmeFitError &&
                programmeFitCheckedField === profile.target_field_of_study && (
                  <p className="helper-text">Prolog programme relevance is separate from admission and scholarship eligibility. Unknown options remain visible.</p>
                )}

              {visiblePrograms.length === 0 &&
                !catalogLoading &&
                !catalogError && (
                  <p className="academic-no-results">
                    No recorded university programs
                    match these filters. This does
                    not imply that no opportunities
                    exist worldwide.
                  </p>
                )}

              {/* SCHOLARSHIP DISCOVERY */}

              <div className="section-heading second-heading">
                <span className="step">03</span>

                <div>
                  <h2>Explore Scholarships</h2>

                  <p>
                    Screen recorded funding
                    opportunities independently
                    from university admission.
                  </p>
                </div>
              </div>

              <div className="program-discovery-summary">
                <strong>
                  {catalogLoading
                    ? "..."
                    : visibleScholarships.length}
                </strong>

                <span>
                  recorded scholarships match
                  destination and degree preferences
                </span>
              </div>

              {uncertainGeographyCount > 0 && (
                <p className="helper-text">
                  {uncertainGeographyCount} scholarship
                  candidate(s) have geographical coverage
                  that requires further verification.
                </p>
              )}

              {visibleScholarships.length === 0 &&
                !catalogLoading &&
                !catalogError && (
                  <p className="academic-no-results">
                    No recorded scholarships match
                    the selected filters.
                  </p>
                )}

              {visibleScholarships.length > 0 && (
                <div className="selected-summary">
                  <strong>
                    Automatic Scholarship Screening
                  </strong>

                  <span>
                    No individual scholarship selection
                    is required. All matching recorded
                    scholarships are screened.
                  </span>
                </div>
              )}

              <p className="helper-text">
                Scholarship eligibility is separate
                from program admission. Scholarship
                funding for a specific university
                program must be verified independently.
              </p>

              <button
                type="button"
                className="hero-secondary-btn"
                onClick={() => navigate("scholarships")}
              >
                Open Scholarship Dashboard →
              </button>

              {/* PROFILE GUIDANCE */}

              {profileSuggestions.length > 0 && (
                <div
                  className="profile-completeness-notice"
                  role="status"
                >
                  <strong>
                    Improve Your Profile Assessment
                  </strong>

                  <p>
                    You can explore opportunities
                    with your current profile.
                    Additional information can improve
                    screening when an opportunity
                    has verified rules.
                  </p>

                  <p>Suggested information:</p>

                  <ul>
                    {profileSuggestions.map((message) => (
                      <li key={message}>
                        {message}
                      </li>
                    ))}
                  </ul>

                  <p>
                    These suggestions are optional.
                    Missing information is not
                    automatically a failed requirement.
                  </p>
                </div>
              )}

              <button
                type="submit"
                className="analyze-button"
                disabled={
                  analyzing ||
                  catalogLoading ||
                  !apiReady ||
                  Boolean(catalogError)
                }
              >
                {analyzing
                  ? "Analyzing Your Opportunities..."
                  : "Analyze My Profile"}
              </button>

              <p className="research-note">
                ScholarPath evaluates only supported,
                verified requirements. Missing
                criteria are reported as Unknown.
              </p>
            </section>
          </div>
        </form>

        {error && (
          <div
            className="error-message"
            role="alert"
          >
            {error}
          </div>
        )}

        {/* EXPLAINABLE RESULTS */}

        {hasEvaluated && (
          <section
            className="panel results-panel"
            id="results-section"
            ref={resultsRef}
          >
            <div className="section-heading">
              <span className="step">04</span>

              <div>
                <h2>
                  Opportunity Screening Results
                </h2>

                <p>
                  Admission and scholarship screening
                  using available verified rules.
                </p>
              </div>
            </div>

            <div className="program-discovery-summary">
              <strong>
                {screeningTotal}
              </strong>

              <span>
                opportunities screened ·{" "}
                {determinateCount} determinate results ·{" "}
                {unknownCount} unknown
              </span>
            </div>

            <p className="helper-text">
              An opportunity is marked Satisfied
              only when its recorded, complete
              verified requirement set has been
              evaluated successfully. This does
              not guarantee admission or funding.
            </p>

            <ResultSection
              step="05"
              title="University Program Results"
              description="Admission checks for recorded programs."
              items={programResults}
              onAddCoursework={openRelevantCourses}
              sourceRegistry={Object.fromEntries(
                evidenceSources.map((source) => [
                  source.id,
                  source,
                ])
              )}
            />

            <ResultSection
              step="06"
              title="Scholarship Screening Results"
              description="Independent funding opportunity checks."
              items={scholarshipResults}
              onAddCoursework={openRelevantCourses}
              sourceRegistry={Object.fromEntries(evidenceSources.map(source => [source.id, source]))}
            />

            <div className="sp-results-action">
              <button className="hero-primary-btn" type="button" onClick={() => navigate("scholarships")}>Explore scholarships and evidence →</button>
            </div>

            <p className="disclaimer">
              Results are limited to ScholarPath's
              recorded knowledge base. Satisfied
              conditions do not guarantee admission
              or scholarship funding. Historical
              requirements are retained; current
              application availability is not assessed.
            </p>
          </section>
        )}

        <footer>
          ScholarPath · Study Abroad Decision Support
          <br />
          Always verify recorded admission requirements
          and language qualifications with official sources.
          Current application availability is not assessed.
        </footer>
      </main>
      </div>
    </AppLayout>
  );
}
