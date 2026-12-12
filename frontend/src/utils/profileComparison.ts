/** Presentation-only shortlist. Never evaluate or promote scholarship eligibility. */
export type ComparisonAssessment = {
  id: string;
  status: string;
  evaluationPerformed: boolean;
  reasoningEngine?: string;
  evidenceAudit?: { evidence_status?: string };
  geographyUncertain?: boolean;
  error?: string;
};

export function comparisonTier(row: ComparisonAssessment): "met" | "review" | "not_met" {
  if (!row.evaluationPerformed || row.reasoningEngine !== "swi_prolog" ||
      row.evidenceAudit?.evidence_status !== "ready" || row.geographyUncertain || row.error) return "review";
  if (row.status === "satisfied") return "met";
  if (row.status === "violated") return "not_met";
  return "review";
}

/** Only analyzed IDs matching discovery preferences; reviewed positives first.
 * Preserve backend result order within each group. No claim of academic ranking. */
export function profileComparisonIds(rows: ComparisonAssessment[], candidateIds: string[], focusedIds: string[]): string[] {
  const candidates = new Set(candidateIds);
  const focused = new Set(focusedIds);
  const seen = new Set<string>();
  const matched: string[] = [];
  const provisional: string[] = [];
  for (const row of rows) {
    if (!candidates.has(row.id) || !focused.has(row.id) || seen.has(row.id)) continue;
    seen.add(row.id);
    const tier = comparisonTier(row);
    if (tier === "met") matched.push(row.id);
    else if (tier === "review") provisional.push(row.id);
  }
  return [...matched, ...provisional].slice(0, 3);
}

export function annualProfileBudget(value: unknown): string {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 ? String(value) : "";
}

/** Snapshot returned by the existing programme discovery endpoint. */
export type ProgrammeDiscoveryRow = {
  programme_id: string;
  programme_fit: "direct_match" | "interdisciplinary_match" | "not_matched" | "unknown";
  reasoning_engine?: string;
  field_source_ids?: string[];
  official_programme_source_id?: string | null;
  official_programme_url?: string | null;
  study_mode_discovery?: "published_option" | "not_documented_on_reviewed_page" | "unknown" | "not_requested";
  study_mode_source_url?: string | null;
  candidate_scholarship_links?: Array<{ scholarship_id: string; source_id: string; stage: string; guaranteed: boolean }>;
};

export type LimitedAdmission = {
  status: string;
  reasoning_engine?: string | null;
  conditions?: import("../components/EligibilityTree").EligibilityCondition[];
  official_source_url?: string;
  notice?: string;
};

/** Preserve only actual SWI-Prolog field-fit conclusions with a source binding.
 * These are discovery facts, not admission or award verdicts. */
export function reviewedFieldFit(row?: ProgrammeDiscoveryRow): ProgrammeDiscoveryRow["programme_fit"] {
  if (row?.reasoning_engine !== "swi_prolog" || !row.field_source_ids?.length) return "unknown";
  return ["direct_match", "interdisciplinary_match", "not_matched"].includes(row.programme_fit) ? row.programme_fit : "unknown";
}

/** Explicit binary preference utility: both reviewed types of match are equally
 * acceptable. Unknown remains unset. This is not a measured academic score. */
export function fieldAlignmentUtility(row?: ProgrammeDiscoveryRow): string {
  const fit = reviewedFieldFit(row);
  return fit === "direct_match" || fit === "interdisciplinary_match" ? "100" : fit === "not_matched" ? "0" : "";
}

export function rankedProgrammeIds(programs: ComparisonAssessment[], discovery: ProgrammeDiscoveryRow[]): string[] {
  const fit = new Map(discovery.map(row => [row.programme_id, reviewedFieldFit(row)]));
  const priority = { direct_match: 0, interdisciplinary_match: 0, unknown: 1, not_matched: 2 };
  return [...programs].sort((a, b) => priority[fit.get(a.id) ?? "unknown"] - priority[fit.get(b.id) ?? "unknown"] || a.id.localeCompare(b.id)).map(row => row.id);
}

export function suggestedProgrammeIds(programs: ComparisonAssessment[], discovery: ProgrammeDiscoveryRow[]): string[] {
  const rows = new Map(programs.map(row => [row.id, row]));
  const fits = new Map(discovery.map(row => [row.programme_id, row]));
  return rankedProgrammeIds(programs, discovery).filter(id => comparisonTier(rows.get(id)!) !== "not_met" && reviewedFieldFit(fits.get(id)) !== "not_matched").slice(0, 3);
}

/** Profile-wide what-if changes facts only; never calculate an eligibility verdict. */
export type ScenarioField = "gpa" | "ielts" | "is_full_time_study";
export const IELTS_SKILLS = ["reading", "listening", "speaking", "writing"] as const;
export function uniqueIelts(profile: Record<string, unknown>): Record<string, unknown> | undefined {
  const records = Array.isArray(profile.language_certificates) ? profile.language_certificates.filter((r): r is Record<string, unknown> => !!r && typeof r === "object" && !Array.isArray(r) && r.certificate === "IELTS Academic") : [];
  return records.length === 1 ? records[0] : undefined;
}
function halfBand(value: string): number {
  const n = value.trim() === "" ? NaN : Number(value);
  if (!Number.isFinite(n) || n < 0 || n > 9 || !Number.isInteger(n * 2)) throw new Error("IELTS bands must be between 0 and 9 in half-band steps.");
  return n;
}
export function profileScenario(profile: Record<string, unknown>, field: ScenarioField, value: string, skills: Record<string, string> = {}): Record<string, unknown> {
  let scenario: Record<string, unknown>;
  if (field === "gpa") {
    const scale = Number(profile.gpa_scale), gpa = value.trim() === "" ? null : Number(value);
    if (!Number.isFinite(scale) || scale <= 0 || (gpa !== null && (!Number.isFinite(gpa) || gpa < 0 || gpa > scale))) throw new Error("Enter a GPA within the existing grading scale.");
    scenario = {...profile, gpa};
  } else if (field === "is_full_time_study") {
    if (!["true", "false", "unknown"].includes(value)) throw new Error("Choose a study-load scenario.");
    scenario = {...profile, is_full_time_study: value === "unknown" ? null : value === "true"};
    // Change the linked structured study mode too, without inventing a mode for unknown.
    if ("study_mode" in profile) scenario.study_mode = value === "unknown" ? null : value === "true" ? "full_time" : "part_time";
  } else {
    const record = uniqueIelts(profile);
    if (!record) throw new Error("Add exactly one IELTS Academic certificate in your profile first. No certificate or test date is invented.");
    const overall = halfBand(value);
    const next: Record<string, unknown> = {...record, score: String(overall)};
    const bands: number[] = [];
    for (const skill of IELTS_SKILLS) {
      const input = skills[skill] ?? String(record[skill] ?? "");
      if (input.trim() !== "") { const band = halfBand(input); bands.push(band); next[skill] = String(band); }
      else next[skill] = "";
    }
    if (bands.length === 4 && Math.round(bands.reduce((a,b) => a+b, 0) / 2) / 2 !== overall) throw new Error("Overall must match the rounded average of the four skills.");
    scenario = {...profile, ielts: overall, language_certificates: (profile.language_certificates as Record<string, unknown>[]).map(r => r === record ? next : r)};
  }
  if (JSON.stringify(scenario) === JSON.stringify(profile)) throw new Error("Change at least one fact in the analyzed profile.");
  return scenario;
}

/** A published single tuition percentage, not a fixed grant or an award option.
 * Use only for a user-confirmed matching policy/cycle as hypothetical funding. */
export type TuitionPolicy = { percent: number; scope: string; sourceIds: string[] };
/** Shared catalog funding shape used by App, dashboard and programme comparison. */
export type FundingMetadata = {
  coverage_class?: string;
  policy_scope?: string;
  review_status?: string;
  source_ids?: string[];
  tuition?: { coverage?: string; percent?: number };
  stipend?: {
    currency?: string;
    frequency?: string;
    part_time_rate_percent_of_full_time?: number;
    rates?: Array<{degree?: string; amount?: number; rate_year?: number; study_load?: string}>;
  };
  award_options?: Array<{ option_id?: string; route?: string; fixed_tuition_contribution?: { amount?: number; currency?: string; frequency?: string } }>;
  award_duration?: {
    research_master_years_max?: number;
    phd_years_max?: number;
    phd_extension_months?: string;
    continuation_condition?: string;
    undergraduate_years_max?: number;
    postgraduate_years_max?: number;
    coverage?: string;
  };
  living_support?: {coverage?: string};
  limitations?: string[];
};
export function reviewedTuitionPolicy(details?: FundingMetadata): TuitionPolicy | undefined {
  const percent = details?.tuition?.percent;
  if (!details || !["verified_funding_terms_not_full_eligibility", "verified_components_not_exhaustive"].includes(details.review_status ?? "") || !details.policy_scope || !details.source_ids?.length || details.award_options?.length || !["percentage_reduction", "percentage_contribution", "full_waiver"].includes(details.tuition?.coverage ?? "") || typeof percent !== "number" || !Number.isInteger(percent) || percent <= 0 || percent > 100) return undefined;
  return {percent, scope: details.policy_scope, sourceIds: details.source_ids};
}
export function tuitionScenarioAmount(tuition: string, policy: TuitionPolicy): string {
  // Exact cents, no invented tuition or currency conversion.
  if (!/^\d+(?:\.\d{1,2})?$/.test(tuition) || Number(tuition) > 1e12) return "";
  const [whole, fraction = ""] = tuition.split(".");
  const cents = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));
  const amount = (cents * BigInt(policy.percent) + 50n) / 100n;
  return `${amount / 100n}.${String(amount % 100n).padStart(2,"0")}`;
}

/** Verify the final analyzed scope before the UI can present it as completed.
 * A release flag alone cannot substitute for an executed Prolog evaluation. */
export function assertFinalScreeningIntegrity(data: {
  final_submission_ids: string[];
  evaluated_count: number;
  results: Array<{target_id: string; status: string; evaluation_performed: boolean;
    reasoning_engine?: string; evidence_audit?: {evidence_status?: string};
    conditions?: unknown[]; bounded_initial_scheme_eligibility?: unknown}>;
}): void {
  const ids = new Set(data.final_submission_ids);
  const finalRows = data.results.filter(row => ids.has(row.target_id));
  const scopedUnknown = new Set(["out_of_reviewed_degree_route_scope", "out_of_reviewed_application_cycle_scope", "out_of_reviewed_scholarship_policy_scope"]);
  const validFinal = (row: typeof finalRows[number]) => row.bounded_initial_scheme_eligibility == null && (
    row.evaluation_performed === true ? row.reasoning_engine === "swi_prolog" &&
      row.evidence_audit?.evidence_status === "ready" && Array.isArray(row.conditions) && row.conditions.length > 0 :
      row.status === "unknown" && row.reasoning_engine === "not_evaluated" &&
      scopedUnknown.has(row.evidence_audit?.evidence_status ?? "") && Array.isArray(row.conditions) && row.conditions.length === 0);
  if (ids.size !== 10 || finalRows.length !== 10 || new Set(finalRows.map(row => row.target_id)).size !== 10 ||
      data.evaluated_count !== finalRows.filter(row => row.evaluation_performed === true).length ||
      finalRows.some(row => !validFinal(row)) || data.results.some(row => !ids.has(row.target_id) &&
        (row.evaluation_performed === true || row.status !== "unknown"))) {
    throw new Error("Final screening incomplete: released policies need evidence-ready SWI-Prolog results or an explicit out-of-scope UNKNOWN. Reference policies cannot become final verdicts.");
  }
}
