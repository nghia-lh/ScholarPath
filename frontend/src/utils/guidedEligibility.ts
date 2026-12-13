// Presentation-only allowlist of existing applicant fields. No eligibility rules or thresholds.
export type Answer = "yes" | "no" | "";
export const INLINE_FIELDS: Readonly<Record<string, Readonly<Record<string,string>>>> = {
  "monash_international_merit_undergraduate": {
    "is_monash_merit_international_student": "is_monash_merit_international_student",
    "has_monash_merit_unconditional_offer": "has_monash_merit_unconditional_offer",
    "is_monash_merit_australian_campus": "is_monash_merit_australian_campus",
    "is_monash_merit_current_student": "is_monash_merit_current_student",
    "is_monash_merit_australian_year12_student": "is_monash_merit_australian_year12_student",
    "is_monash_merit_md_commencing": "is_monash_merit_md_commencing",
    "is_monash_merit_pathway_programme": "is_monash_merit_pathway_programme",
    "is_monash_merit_transfer_applicant": "is_monash_merit_transfer_applicant",
    "is_monash_merit_full_time_long_term_staff": "is_monash_merit_full_time_long_term_staff"
  },
  "deakin_international_excellence": {
    "is_deakin_excellence_new_international_student": "is_deakin_excellence_new_international_student",
    "meets_deakin_excellence_programme_entry_requirements": "meets_deakin_excellence_programme_entry_requirements",
    "is_deakin_excellence_health_quota_programme": "is_deakin_excellence_health_quota_programme",
    "is_deakin_excellence_resident_in_home_country": "is_deakin_excellence_resident_in_home_country"
  },
  "griffith_guiprs": {
    "is_guiprs_2027_non_domestic_student": "is_guiprs_2027_non_domestic_student",
    "has_guiprs_2027_eligible_hdr_enrolment": "has_guiprs_2027_eligible_hdr_enrolment",
    "has_guiprs_2027_honours_2a_or_equivalent": "has_guiprs_2027_honours_2a_or_equivalent",
    "has_guiprs_2027_within_two_applications_five_years": "has_guiprs_2027_within_two_applications_five_years"
  },
  "griffith_guprs": {
    "has_guprs_2027_eligible_hdr_entry_or_enrolment": "has_guprs_2027_eligible_hdr_entry_or_enrolment",
    "has_guprs_2027_first_class_honours": "has_guprs_2027_first_class_honours",
    "has_guprs_2027_significant_research_masters": "has_guprs_2027_significant_research_masters",
    "has_guprs_2027_dean_approved_equivalent_research": "has_guprs_2027_dean_approved_equivalent_research",
    "has_guprs_2027_no_same_or_higher_degree_conflict": "has_guprs_2027_no_same_or_higher_degree_conflict",
    "has_guprs_2027_prior_candidature_within_limit": "has_guprs_2027_prior_candidature_within_limit",
    "has_guprs_2027_no_prior_candidature_credit_request": "has_guprs_2027_no_prior_candidature_credit_request",
    "has_guprs_2027_no_previous_equivalent_award": "has_guprs_2027_no_previous_equivalent_award",
    "has_guprs_2027_prior_award_transfer_application": "has_guprs_2027_prior_award_transfer_application",
    "has_guprs_2027_prior_award_for_lower_degree": "has_guprs_2027_prior_award_for_lower_degree",
    "has_guprs_2027_prior_award_terminated_within_six_months": "has_guprs_2027_prior_award_terminated_within_six_months",
    "has_guprs_2027_no_recent_australia_award": "has_guprs_2027_no_recent_australia_award",
    "has_guprs_2027_dfat_approval": "has_guprs_2027_dfat_approval",
    "has_guprs_2027_within_two_applications_five_years": "has_guprs_2027_within_two_applications_five_years"
  },
  "unsw_international_student_award": {
    "is_unsw_international_student": "unsw_international_student",
    "is_unsw_isa_eligible_2026_2027_start": "unsw_isa_2026_27_start",
    "is_unsw_isa_new_eligible_study_route": "unsw_isa_new_route",
    "has_unsw_isa_eligible_country_citizenship": "unsw_isa_eligible_country",
    "is_unsw_isa_not_current_student": "unsw_isa_not_current_student",
    "has_unsw_isa_completed_undergrad_to_postgrad": "unsw_isa_completed_undergrad_to_postgrad",
    "has_unsw_isa_tuition_payable_to_unsw": "unsw_isa_tuition_payable",
    "has_unsw_isa_qualifying_admission_offer": "unsw_isa_admission_offer",
    "has_unsw_isa_personal_statement_within_500_words": "unsw_isa_statement_500"
  },
  "unsw_international_scientia_coursework": {
    "is_unsw_international_student": "unsw_international_student",
    "is_unsw_scientia_term1_2027_eligible_route": "unsw_scientia_t1_2027_route",
    "has_unsw_scientia_offer_by_2026_10_30": "unsw_scientia_offer_oct2026",
    "is_unsw_scientia_pending_year12_or_uac_applicant": "unsw_scientia_pending_year12_uac"
  },
  "griffith_international_academic_merit": {
    "is_international_fee_paying": "griffith_international_fee_paying",
    "meets_programme_entry_requirements": "griffith_meets_entry_requirements"
  },
  "griffith_vice_chancellor_international": {
    "has_griffith_vc_au_nz_citizenship": "griffith_vc_au_nz_citizenship",
    "is_international_fee_paying": "griffith_international_fee_paying",
    "meets_programme_entry_requirements": "griffith_meets_entry_requirements",
    "has_programme_offer_by_deadline": "griffith_offer_by_deadline",
    "is_new_commencing_student": "griffith_new_commencing_student"
  }
};
export function inlineFieldFor(id: string, field: string): string | undefined {
  const map = Object.hasOwn(INLINE_FIELDS,id) ? INLINE_FIELDS[id] : undefined;
  return map && Object.hasOwn(map,field) ? map[field] : undefined;
}
export function answerValue(actual: unknown): Answer { return actual === true ? "yes" : actual === false ? "no" : ""; }
export type ProgressNode = {status?: unknown; operator?: string; children?: ProgressNode[]};
// Counts returned top-level checks only. Never calculate an eligibility verdict or count failed alternatives as mandatory failures.
export function rootProgress(nodes: ProgressNode[]) {
  const rows = nodes.flatMap(n => n.operator === "all" && n.children?.length ? n.children : [n]);
  return {total:rows.length, met:rows.filter(n=>n.status==="satisfied").length, failed:rows.filter(n=>n.status==="violated").length, unknown:rows.filter(n=>n.status!=="satisfied" && n.status!=="violated").length};
}
export const EXTRA_DEMOS = {
  coursework: {target_degree_level:"master", study_mode:"full_time", unsw_international_student:"yes", unsw_scientia_t1_2027_route:"yes", unsw_scientia_offer_oct2026:"yes", unsw_scientia_pending_year12_uac:"no"},
  research: {target_degree_level:"research_master", study_mode:"full_time", is_guiprs_2027_non_domestic_student:"yes", has_guiprs_2027_eligible_hdr_enrolment:"yes", has_guiprs_2027_honours_2a_or_equivalent:"yes", has_guiprs_2027_within_two_applications_five_years:"yes"},
} as const;

/** Select editable branches from the returned Prolog proof, not a new inference.
 * The full tree stays visible. A resolved OR/cardinality group needs no extra facts;
 * a conditional obligation is editable only when its applicability is established. */
export function guidedLeaves<T extends {field:string; status?:unknown; operator?:string; applicability?:string; children?:T[]}>(row:T):T[] {
  if (!row.children?.length) return [row];
  if (row.operator === "conditional") {
    if (row.children.length !== 2) return [];
    return row.applicability === "applies" ? row.children.flatMap(guidedLeaves) : guidedLeaves(row.children[0]);
  }
  if ((row.operator === "any" || row.operator === "at_least") && row.status === "satisfied") return [];
  return row.children.flatMap(guidedLeaves);
}
