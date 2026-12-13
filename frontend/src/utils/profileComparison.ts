/** Presentation-only shortlist. Never evaluate or promote scholarship eligibility. */
export type ComparisonAssessment = {
  id: string;
  status: string;
  evaluationPerformed: boolean;
  reasoningEngine?: string;
  evidenceAudit?: { evidence_status?: string };
  geographyUncertain?: boolean;
  programmeReviewRequired?: boolean;
  error?: string;
};

export function comparisonTier(row: ComparisonAssessment): "met" | "review" | "not_met" {
  if (!row.evaluationPerformed || row.reasoningEngine !== "swi_prolog" ||
      row.evidenceAudit?.evidence_status !== "ready" || row.geographyUncertain || row.error) return "review";
  if (row.status === "satisfied") return row.programmeReviewRequired ? "review" : "met";
  if (row.status === "violated") return "not_met";
  return "review";
}

/** Presentation tier only. Never derive admission or scholarship eligibility from partial routes. */
export function programmeNeedsReview(result: unknown, course: string, award: string): boolean {
  if (!result || typeof result !== "object") return true;
  const r = result as Record<string, unknown>;
  if (r.programme_code !== course || r.scholarship_id !== award || r.scholarship_verdict_changed !== false || r.overall_admission_eligibility !== "unknown") return true;
  if (Array.isArray(r.profile_context_conflicts) && r.profile_context_conflicts.length) return true;
  const academic = r.academic_entry_component as Record<string,unknown>|undefined;
  const research = (r.research_standard_pathways ?? r.research_qualification_component) as Record<string,unknown>|undefined;
  const met = (c:Record<string,unknown>|undefined) => c?.reasoning_engine === "swi_prolog" && c.status === "satisfied";
  // Require a completed reviewed academic assessment (or research route).
  // Empty/unexecuted components are never equivalent to a passed check.
  if (!met(academic) && !met(research)) return true;
  if (academic?.reasoning_engine === "swi_prolog" && !met(academic)) return true;
  const keys = ["academic_entry_grade_component", "subject_prerequisite_component", r.research_standard_pathways ? "research_standard_pathways" : "research_qualification_component"];
  const reviewed = keys.map(k=>r[k]).filter(c=>c && typeof c === "object") as Record<string,unknown>[];
  if (reviewed.some(c=>!met(c))) return true;
  // Do not mistake a failed test route for failure of another accepted pathway.
  const english = r.reviewed_english_pathways as Record<string,unknown>|undefined;
  return !(english?.reasoning_engine === "swi_prolog" && english.status === "satisfied");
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
    if (!row.evaluationPerformed || row.reasoningEngine !== "swi_prolog" || row.evidenceAudit?.evidence_status !== "ready" || row.geographyUncertain || row.error || !["satisfied", "violated", "unknown"].includes(row.status)) continue;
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
export type ScenarioField = "research_publication" | "gpa" | "ielts" | "is_full_time_study" | "gre" | "secondary" | "degree_grade" | "language_report" | "admission_offer" | "griffith_intake";
// These are existing source-scoped offer facts, not inferred admission decisions.
export const OFFER_SCENARIOS = [
  {key:"has_monash_merit_unconditional_offer",scope:"monash_merit",label:"Monash — unconditional course offer"},
  {key:"has_unsw_isa_qualifying_admission_offer",scope:"unsw",label:"UNSW ISA — qualifying admission offer"},
  {key:"has_unsw_scientia_offer_by_2026_10_30",scope:"unsw",label:"UNSW Scientia — qualifying offer by 30 October 2026"},
  {key:"has_bristol_offer_by_2027_04_08",scope:"bristol",label:"Bristol — course offer before 8 April 2027"},
  {key:"has_programme_offer_by_deadline",scope:null,label:"Griffith — offer by applicable scholarship deadline"},
] as const;
export const GRIFFITH_INTAKES = ["2025-T3","2026-T1","2026-T2","2026-T3","2027-T1","2027-T2","2027-T3"] as const;
export const IELTS_SKILLS = ["reading", "listening", "speaking", "writing"] as const;
export function uniqueIelts(profile: Record<string, unknown>): Record<string, unknown> | undefined {
  const records = Array.isArray(profile.language_certificates) ? profile.language_certificates.filter((r): r is Record<string, unknown> => !!r && typeof r === "object" && !Array.isArray(r) && r.certificate === "IELTS Academic") : [];
  return records.length === 1 ? records[0] : undefined;
}
/** Same scoped programme fact as the backend; do not infer from target field. */
export function maastrichtProgrammeFact(profile: Record<string, unknown>): string | undefined {
  const text = (v: unknown) => typeof v === "string" && v.trim() ? v.trim() : undefined;
  const claims = profile.institutional_claims;
  if (claims != null && (typeof claims !== "object" || Array.isArray(claims))) return undefined;
  const scoped = (claims as Record<string,unknown> | null | undefined)?.maastricht_2027;
  const flat = profile.maastricht_2027_programme;
  if (scoped != null) {
    if (typeof scoped !== "object" || Array.isArray(scoped)) return undefined;
    const value = text((scoped as Record<string, unknown>).maastricht_2027_programme);
    if (flat != null && flat !== "" && (!value || text(flat) !== value)) return undefined;
    return value;
  }
  return text(flat); // legacy readiness preview only
}
export const GRE_SKILLS = ["verbal", "quantitative", "analytical_writing"] as const;
export function uniqueGre(profile: Record<string, unknown>): Record<string, unknown> | undefined {
  const records = Array.isArray(profile.academic_tests) ? profile.academic_tests.filter((r): r is Record<string, unknown> => !!r && typeof r === "object" && !Array.isArray(r) && r.exam === "GRE General") : [];
  return records.length === 1 ? records[0] : undefined;
}
export const SECONDARY_FIELDS = ["vn_grade12_all_average", "vn_deakin_diploma_score", "vn_griffith_four_subject_average", "ib_diploma_points", "ib_math_grade", "ib_english_grade"] as const;
export function uniqueSecondary(profile: Record<string, unknown>): Record<string, unknown> | undefined {
  const rows = Array.isArray(profile.academic_history) ? profile.academic_history.filter((r): r is Record<string,unknown> => !!r && typeof r === "object" && !Array.isArray(r) && r.degree_level === "high_school") : [];
  return rows.length === 1 ? rows[0] : undefined;
}
export function scenarioRecords(profile: Record<string,unknown>, key: "academic_history" | "language_certificates") {
  const rows = profile[key];
  return Array.isArray(rows) ? rows.flatMap((r,i)=>r && typeof r === "object" && !Array.isArray(r) ? [{index:i,record:r as Record<string,unknown>}] : []) : [];
}
export function degreeGradeOptions(profile: Record<string,unknown>) {
  return scenarioRecords(profile,"academic_history").filter(({record:r})=>r.status==="completed" && ["bachelor","master","research_master"].includes(String(r.degree_level)) && (Number(r.gpa_scale)>0 || Number(r.thesis_grade_scale)>0 || r.unsw_comparable_wam!==undefined));
}
export function languageReportOptions(profile: Record<string,unknown>) {
  return scenarioRecords(profile,"language_certificates").filter(({record:r})=>["PTE Academic","TOEFL iBT"].includes(String(r.certificate)));
}
export function languageReportScale(record: Record<string,unknown>): {max:number;skillMax:number;min:number;step:number} | undefined {
  if (record.certificate === "PTE Academic") return {max:90,skillMax:90,min:10,step:1};
  if (record.certificate !== "TOEFL iBT") return;
  if (![undefined, null, "", "global", "australia_120"].includes(record.toefl_variant as string | null | undefined)) return;
  const day=String(record.test_date ?? "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !Number.isFinite(Date.parse(day)) || new Date(day).toISOString().slice(0,10)!==day || (record.test_year != null && record.test_year !== "" && String(record.test_year)!==day.slice(0,4))) return;
  return record.toefl_variant === "australia_120" || day < "2026-01-21" ? {max:120,skillMax:30,min:0,step:1} : {max:6,skillMax:6,min:1,step:0.5};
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
  } else if (field === "admission_offer") {
    const offer = OFFER_SCENARIOS.find(o=>o.key===value);
    const answer = skills.offer_value;
    if (!offer || !["true","false","unknown"].includes(answer)) throw new Error("Choose a reviewed offer fact and an explicit hypothetical answer.");
    const fact = answer === "unknown" ? null : answer === "true";
    if (offer.scope === null) {
      if (fact !== null && !GRIFFITH_INTAKES.some(i=>i===profile.griffith_commencement_intake)) throw new Error("Declare the applicable Griffith intake before simulating its deadline-specific offer.");
      scenario = {...profile,[offer.key]:fact};
    } else {
      const claims = profile.institutional_claims;
      if (claims != null && (typeof claims !== "object" || Array.isArray(claims))) throw new Error("Resolve invalid institutional claims first.");
      const all = (claims ?? {}) as Record<string,unknown>;
      const scoped = all[offer.scope];
      if (scoped != null && (typeof scoped !== "object" || Array.isArray(scoped))) throw new Error("Resolve invalid offer scope first.");
      scenario = {...profile,institutional_claims:{...all,[offer.scope]:{...(scoped as Record<string,unknown> ?? {}),[offer.key]:fact}}};
    }
  } else if (field === "research_publication") {
    if (!["phd", "research_master"].includes(String(profile.degree_level))) throw new Error("Select a research degree in the analyzed profile first.");
    const status = skills.publication_status;
    if (!["submitted", "under_review", "accepted", "published", "preprint"].includes(status)) throw new Error("Choose a hypothetical publication status.");
    const records = profile.research_papers;
    if (!Array.isArray(records)) throw new Error("Declare your existing publication list (including an explicit empty list) first.");
    if (value === "new") {
      const title = (skills.publication_title ?? "").trim();
      if (!title || records.some(r=>r && typeof r === "object" && typeof r.title === "string" && r.title.trim().replace(/\s+/g," ").toLowerCase()===title.replace(/\s+/g," ").toLowerCase())) throw new Error("Enter a distinct hypothetical publication title.");
      scenario = {...profile,research_papers:[...records,{title,status}]};
    } else {
      if (!/^(0|[1-9]\d*)$/.test(value)) throw new Error("Select an existing publication or a new hypothetical record.");
      const index = Number(value), record = records[index];
      if (!record || typeof record !== "object" || Array.isArray(record) || typeof record.title !== "string" || !record.title.trim()) throw new Error("Select a valid existing publication.");
      scenario = {...profile,research_papers:records.map((r,i)=>i===index?{...r,status}:r)};
    }
  } else if (field === "griffith_intake") {
    if (value !== "unknown" && !GRIFFITH_INTAKES.some(i=>i===value)) throw new Error("Choose a reviewed Griffith intake or Unknown.");
    const intake = value === "unknown" ? null : value;
    if ((profile.griffith_commencement_intake ?? null) === intake) throw new Error("Choose a different intake.");
    // A previous deadline-specific offer is not proof for a different intake.
    scenario = {...profile,griffith_commencement_intake:intake,has_programme_offer_by_deadline:null};
  } else if (field === "secondary") {
    const record = uniqueSecondary(profile);
    if (!record) throw new Error("Declare exactly one high-school qualification first.");
    const key = SECONDARY_FIELDS.find(k => k === value);
    if (!key || (key.startsWith("ib_") ? record.secondary_qualification !== "ib_diploma" : record.secondary_qualification !== "vietnam_diploma")) throw new Error("Select a score matching the declared qualification.");
    const raw = skills[key] ?? "";
    const score = raw.trim() === "" ? null : Number(raw);
    const ib = key.startsWith("ib_");
    const subject = key === "ib_math_grade" || key === "ib_english_grade";
    if (subject && !record[key.replace("_grade", "_subject")]) throw new Error("Declare the IB subject first.");
    if (score !== null && (!Number.isFinite(score) || score < (subject ? 1 : 0) || score > (subject ? 7 : ib ? 45 : 10) || (ib && !Number.isInteger(score)))) throw new Error("Enter a valid score on the published scale.");
    scenario = {...profile, academic_history: (profile.academic_history as Record<string,unknown>[]).map(r => r === record ? {...r, [key]: score === null ? "" : String(score)} : r)};
  } else if (field === "degree_grade") {
    const picked = degreeGradeOptions(profile).find(x=>String(x.index)===value);
    if (!picked) throw new Error("Select a completed qualification with a declared grading scale.");
    const key = skills.grade_field;
    if (!["gpa","thesis_grade","unsw_comparable_wam"].includes(key)) throw new Error("Choose a grade component.");
    if (key === "unsw_comparable_wam" && !picked.record.unsw_wam_basis) throw new Error("Declare a comparable WAM basis first.");
    const scale = key === "unsw_comparable_wam" ? 100 : Number(picked.record[key+"_scale"]);
    const raw = skills.grade_value ?? "";
    const score = raw.trim() === "" ? null : Number(raw);
    if (!Number.isFinite(scale) || scale <= 0 || (score !== null && (!Number.isFinite(score) || score < 0 || score > scale))) throw new Error("Enter a score on the existing scale.");
    const next = {...picked.record,[key]:score===null?"":String(score)};
    scenario = {...profile,academic_history:(profile.academic_history as unknown[]).map((r,i)=>i===picked.index?next:r)};
  } else if (field === "language_report") {
    const picked = languageReportOptions(profile).find(x=>String(x.index)===value);
    if (!picked) throw new Error("Select an existing PTE or TOEFL report.");
    const scale = languageReportScale(picked.record);
    if (!scale) throw new Error("Provide a consistent TOEFL test date and scale in your profile first.");
    const next:Record<string,unknown>={...picked.record};
    for (const key of ["score",...IELTS_SKILLS]) {
      const raw = skills[key] ?? String(picked.record[key] ?? "");
      const score=raw.trim()===""?null:Number(raw);
      if (score!==null && (!Number.isFinite(score)||score<scale.min||score>(key==="score"?scale.max:scale.skillMax)||!Number.isInteger(score/scale.step))) throw new Error("Enter a valid score on this report's original scale.");
      next[key]=score===null?"":String(score);
    }
    if (picked.record.certificate === "TOEFL iBT" && scale.max===120 && next.score!=="") {
      const known=IELTS_SKILLS.filter(k=>next[k]!=="");
      const low=known.reduce((sum,k)=>sum+Number(next[k]),0);
      if (Number(next.score)<low || Number(next.score)>low+30*(4-known.length)) throw new Error("TOEFL total is inconsistent with the declared section scores.");
    }
    scenario={...profile,language_certificates:(profile.language_certificates as unknown[]).map((r,i)=>i===picked.index?next:r)};
  } else if (field === "gre") {
    const record = uniqueGre(profile);
    if (!record) throw new Error("Add exactly one GRE General report first.");
    const next: Record<string, unknown> = {...record};
    for (const skill of GRE_SKILLS) {
      const raw = skills[skill] ?? String(record[skill] ?? "");
      const n = raw.trim() === "" ? null : Number(raw);
      const writing = skill === "analytical_writing";
      if (n !== null && (!Number.isFinite(n) || n < (writing ? 0 : 130) || n > (writing ? 6 : 170) || !Number.isInteger(n * (writing ? 2 : 1)))) throw new Error("Enter valid GRE section scores.");
      next[skill] = n === null ? "" : String(n);
    }
    next.score = next.verbal !== "" && next.quantitative !== "" ? String(Number(next.verbal) + Number(next.quantitative)) : "";
    scenario = {...profile, academic_tests: (profile.academic_tests as Record<string, unknown>[]).map(r => r === record ? next : r)};
  } else if (field === "ielts") {
    const record = uniqueIelts(profile);
    if (!record) throw new Error("Add exactly one IELTS Academic certificate in your profile first. No certificate or test date is invented.");
    const overall = value.trim() === "" ? null : halfBand(value);
    const next: Record<string, unknown> = {...record, score: overall === null ? "" : String(overall)};
    const bands: number[] = [];
    for (const skill of IELTS_SKILLS) {
      const input = skills[skill] ?? String(record[skill] ?? "");
      if (input.trim() !== "") { const band = halfBand(input); bands.push(band); next[skill] = String(band); }
      else next[skill] = "";
    }
    const sum = bands.reduce((a,b)=>a+b,0);
    if (overall !== null && (overall < Math.round(sum/2)/2 || overall > Math.round((sum+9*(4-bands.length))/2)/2)) throw new Error("Overall is inconsistent with the declared skill scores.");
    scenario = {...profile, ielts: overall, language_certificates: (profile.language_certificates as Record<string, unknown>[]).map(r => r === record ? next : r)};
  }
  else { throw new Error("Unsupported scenario fact type."); }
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
  fixed_award?: {amount?:number;currency?:string;frequency?:string;awarded_from_year?:number;maximum_total_amount?:number};
  stipend?: {
    currency?: string;
    frequency?: string;
    part_time_rate_percent_of_full_time?: number;
    rates?: Array<{degree?: string; amount?: number; rate_year?: number; study_load?: string}>;
  };
  award_options?: Array<{ option_id?: string; route?: string; fixed_tuition_contribution?: { amount?: number; currency?: string; frequency?: string }; tuition?: { coverage?: string; percent?: number } }>;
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

/** Arithmetic on comparable, sourced Prolog leaves only. Not an eligibility or improvement recommendation. */
export function academicThresholdMargins(conditions: import("../components/EligibilityTree").EligibilityCondition[]): {label:string; actual:number; minimum:number; difference:number}[] {
  const margins: {label:string; actual:number; minimum:number; difference:number}[] = [];
  function walk(row: import("../components/EligibilityTree").EligibilityCondition) {
    if (row.applicability === "not_applicable" || row.applicability === "unknown") return;
    if (row.children?.length) { row.children.forEach(walk); return; }
    if (row.operator !== "minimum" || !["satisfied", "violated"].includes(row.status) || !row.source_ids?.length || !(["gpa", "secondary_entry_score", "ib_math_grade", "unsw_wam", "hdt_relevant_additional_ects"].includes(row.field) || /^griffith_(master|standard)_\d+_(gpa|thesis_grade|research_component_cp|research_component_fte_semesters)$/.test(row.field) || /^monash_prior_\d+_(ib_english_grade|english_years)$/.test(row.field) || /^gre_report_\d+_(verbal|quantitative|analytical_writing)$/.test(row.field) || /^language_report_\d+_(score|listening|reading|writing|speaking)$/.test(row.field))) return;
    if (row.actual_is_lower_bound === true) return; // a subtotal is not an exact sensitivity margin
    if (typeof row.actual !== "number" || typeof row.expected !== "number" || !Number.isFinite(row.actual) || !Number.isFinite(row.expected)) return;
    margins.push({label:row.certificate || row.field, actual:row.actual, minimum:row.expected, difference:Number((row.actual-row.expected).toFixed(6))});
  }
  conditions.forEach(walk); return margins;
}

/** Published price references are never automatically applied to a user's budget. */
export type ProgrammeTuitionReference = { amount:number; currency:string; period:string; cycle:string; fee_category:string; source_id:string; source_url:string };
export type ReleasedRoute = {code:string;name:string;degree:string;scholarship_ids:string[];programme_url:string;scope:string;funding_guaranteed:boolean;score_route:boolean;tuition_reference?:ProgrammeTuitionReference|null};
export function scopedReleasedRoutes(routes: ReleasedRoute[], degree:unknown, finalIds:string[], candidateIds:string[]): ReleasedRoute[] {
  const allowed=new Set(finalIds.filter(id=>candidateIds.includes(id)));
  return routes.filter(r=>r.degree===degree && r.scope==='candidate_only' && r.funding_guaranteed===false && r.scholarship_ids.some(id=>allowed.has(id)))
    .map(r=>({...r,scholarship_ids:r.scholarship_ids.filter(id=>allowed.has(id))}));
}
export function publishedTuitionInput(ref:ProgrammeTuitionReference|undefined|null,currency:string):string {
  if(!ref || ref.currency!==currency || !ref.source_id || !ref.source_url.startsWith('https://') || !ref.cycle || !ref.period || !ref.fee_category || !Number.isSafeInteger(ref.amount) || ref.amount<=0) return '';
  return String(ref.amount);
}

/** Separate funding variants, never add alternative offers together. */
export type PublishedFundingOption = { id:string; label:string; amount?:number; currency?:string; percent?:number; component:'tuition'|'living'|'unspecified'; livingAmount?:number; scope:string; sourceIds:string[] };
export function reviewedFundingOptions(id:string,degree:unknown,details?:FundingMetadata):PublishedFundingOption[] {
  if (!details?.policy_scope || !details.source_ids?.length) return [];
  const meta={scope:details.policy_scope,sourceIds:details.source_ids};
  if(id==='monash_international_merit_undergraduate' && degree==='bachelor' && details.review_status==='official_amounts_2026_onward_and_pre2026_verified_award_not_guaranteed' && details.source_ids.includes('src_monash_international_merit_undergraduate')) {
    const grant=details.fixed_award;
    // Published amount, not a tuition waiver or an inferred allocation policy.
    return grant?.amount===15000 && grant.currency==='AUD' && grant.frequency==='annual' && grant.awarded_from_year===2026 && grant.maximum_total_amount===75000 ? [{...meta,id:'monash_merit_2026_annual',label:'AUD 15,000 per 48 credit points (award from 2026; allocation assumption required)',amount:15000,currency:'AUD',component:'unspecified'}] : [];
  }
  if(id==='griffith_guprs' && (degree==='phd'||degree==='research_master') && details.review_status==='verified_components_not_exhaustive' && details.stipend?.currency==='AUD' && details.stipend.frequency==='annual') {
    const rate=details.stipend.rates?.find(r=>r.degree===degree&&r.rate_year===2027&&r.study_load==='full_time'&&r.amount===38500);
    return rate?[{...meta,id:'guprs_2027_full_time',label:'AUD 38,500 living stipend · 2027 full-time year',amount:38500,currency:'AUD',component:'living'}]:[];
  }
  if(id==='maastricht_nl_high_potential_scholarship' && degree==='master_coursework' && details.review_status==='verified_components_not_exhaustive' && details.tuition?.coverage==='full_waiver' && details.tuition.percent===100 && details.stipend?.currency==='EUR' && details.stipend.frequency==='once') {
    const one=details.stipend.rates?.find(r=>r.degree==='one_year_master_13_months'&&r.amount===20150), two=details.stipend.rates?.find(r=>r.degree==='two_year_master_25_months'&&r.amount===38750);
    // Official totals correspond to EUR 1,550 per month; use only 12 months
    // in this annual comparison, not the 13/25-month total.
    return one&&two?[{...meta,id:'maastricht_2027_annual_package',label:'Full tuition + EUR 18,600 living (12 covered months; 2027/28)',currency:'EUR',percent:100,component:'tuition',livingAmount:18600}]:[];
  }
  if(id==='bristol_think_big_scholarship' && details.review_status==='verified_components_not_exhaustive') {
    const route=degree==='bachelor'?'undergraduate':degree==='master_coursework'?'postgraduate':null;
    if(!route)return [];
    return (details.award_options??[]).flatMap(o=>{const f=o.fixed_tuition_contribution;return o.route===route && o.option_id && f?.currency==='GBP' && typeof f.amount==='number' && Number.isSafeInteger(f.amount)&&f.amount>0 && f.frequency===(route==='undergraduate'?'annual':'once')?[{...meta,id:o.option_id,label:`GBP ${f.amount.toLocaleString()} tuition (${f.frequency==='once'?'first year only':'annual'})`,amount:f.amount,currency:'GBP',component:'tuition' as const}]:[];});
  }
  if(id==='unsw_international_scientia_coursework' && degree==='master_coursework' && details.review_status==='verified_funding_terms_variant_depends_on_award_offer') {
    return (details.award_options??[]).flatMap<PublishedFundingOption>(o=>o.option_id==='full_tuition' && o.tuition?.coverage==='full_waiver' && o.tuition.percent===100?[{...meta,id:o.option_id,label:'Full tuition (alternative offer)',percent:100,component:'tuition'}]:o.option_id==='annual_20000_aud'&&o.fixed_tuition_contribution?.amount===20000&&o.fixed_tuition_contribution.currency==='AUD'&&o.fixed_tuition_contribution.frequency==='annual'?[{...meta,id:o.option_id,label:'AUD 20,000 annual tuition (alternative offer)',amount:20000,currency:'AUD',component:'tuition'}]:[]);
  }
  return [];
}
export function publishedFundingAmount(option:PublishedFundingOption|undefined,currency:string,tuition:string):string {
  if(!option || (option.currency && option.currency!==currency))return '';
  if(option.percent!==undefined)return tuitionScenarioAmount(tuition,{percent:option.percent,scope:option.scope,sourceIds:option.sourceIds});
  return option.currency===currency && typeof option.amount==='number' && Number.isSafeInteger(option.amount)&&option.amount>0?String(option.amount):'';
}

/** A published annual package is one award, not two stackable awards. */
export function publishedFundingComponents(option:PublishedFundingOption|undefined,currency:string,tuition:string):{tuition:string;living:string}|undefined {
  if(!option || option.id!=='maastricht_2027_annual_package' || option.currency!=='EUR' || currency!=='EUR' || option.percent!==100 || option.livingAmount!==18600) return undefined;
  const fee=publishedFundingAmount(option,currency,tuition);
  return fee!==''?{tuition:fee,living:String(option.livingAmount)}:undefined;
}

/** Application-planning optimization, NOT an eligibility calculation. The
 * inputs are already evaluated Prolog tiers and self-reported application
 * expenses. Maximize the number of reviewed-met choices, then total choices,
 * then minimize expense. Never sum tuition costs of alternative study paths. */
export type PortfolioCandidate = { id:string; name:string; tier:'met'|'review'|'not_met'; cost:string };
function centsInput(value:string):bigint|null {
  if(!/^\d+(?:\.\d{1,2})?$/.test(value)||Number(value)>1e12)return null;
  const [whole,fraction='']=value.split('.');return BigInt(whole)*100n+BigInt(fraction.padEnd(2,'0'));
}
export function planApplicationPortfolio(rows:PortfolioCandidate[], budget:string, maxApplications:number, includeReview:boolean) {
  const limit=centsInput(budget);
  if(limit===null || !Number.isInteger(maxApplications)||maxApplications<1||maxApplications>10||rows.length>10||new Set(rows.map(r=>r.id)).size!==rows.length)throw new Error('Enter a valid application budget and limit (1–10), with distinct released awards.');
  const eligible=rows.filter(r=>r.tier==='met'||(includeReview&&r.tier==='review'));
  const costs=eligible.map(r=>centsInput(r.cost));
  const excludedUnknown=eligible.filter((_,i)=>costs[i]===null).map(r=>r.id);
  const candidates=eligible.flatMap((r,i)=>costs[i]===null?[]:[{...r,cents:costs[i]!}]).sort((a,b)=>a.id.localeCompare(b.id));
  let best:{ids:string[];met:number;cost:bigint}={ids:[],met:0,cost:0n};
  for(let mask=1;mask<(1<<candidates.length);mask++) {
    const picked=candidates.filter((_,i)=>mask&(1<<i));
    if(picked.length>maxApplications)continue;
    const cost=picked.reduce((sum,r)=>sum+r.cents,0n);if(cost>limit)continue;
    const met=picked.filter(r=>r.tier==='met').length;
    if(met>best.met || (met===best.met&&(picked.length>best.ids.length || (picked.length===best.ids.length&&cost<best.cost))))best={ids:picked.map(r=>r.id),met,cost};
  }
  const money=(v:bigint)=>`${v/100n}.${String(v%100n).padStart(2,'0')}`;
  return {ids:best.ids,reviewedMetCount:best.met,totalCost:money(best.cost),remainingBudget:money(limit-best.cost),excludedUnknown};
}


/** Existing reviewed combination rules, not new eligibility or automatic awards.
 * The published Scientia record is Term 1 2027; do not reuse it for 2026. */
export type ReviewedCombination = 'griffith_2027' | 'unsw_2027';
export function reviewedProgrammeCombination(route: ReleasedRoute, metadata: Map<string,FundingMetadata|undefined>): ReviewedCombination | undefined {
  const has = (...ids:string[]) => ids.every(id=>route.scholarship_ids.includes(id));
  if(route.scope !== 'candidate_only' || route.funding_guaranteed !== false) return undefined;
  if(['6001','5001'].includes(route.code) && ['phd','research_master'].includes(route.degree) && has('griffith_guiprs','griffith_guprs')) {
    const fee=reviewedTuitionPolicy(metadata.get('griffith_guiprs'));
    const stipend=reviewedFundingOptions('griffith_guprs',route.degree,metadata.get('griffith_guprs'));
    if(fee?.percent===100 && fee.sourceIds.includes('src_griffith_guiprs') && fee.scope.includes('2027') && stipend.some(x=>x.id==='guprs_2027_full_time' && x.sourceIds.includes('src_griffith_guprs'))) return 'griffith_2027';
  }
  if(route.code==='unsw_mit' && route.degree==='master_coursework' && has('unsw_international_student_award','unsw_international_scientia_coursework')) {
    const isa=reviewedTuitionPolicy(metadata.get('unsw_international_student_award'));
    const scientia=reviewedFundingOptions('unsw_international_scientia_coursework',route.degree,metadata.get('unsw_international_scientia_coursework'));
    if(isa?.percent===20 && isa.scope.includes('2027') && isa.sourceIds.includes('src_unsw_international_student_award') && scientia.some(x=>x.id==='annual_20000_aud' && x.scope.includes('2027') && x.sourceIds.includes('src_unsw_international_scientia_coursework'))) return 'unsw_2027';
  }
  return undefined;
}
export function reviewedCombinationPayload(kind: ReviewedCombination|undefined,currency:string,tuition:string,confirmed:boolean) {
  const cents=centsInput(tuition);
  if(!confirmed || currency!=='AUD' || cents===null || cents<=0n) return undefined;
  if(kind==='griffith_2027') return {stacking_assumption:'assume_permitted',griffith_standard_cycle:'2027',funding:[{id:'griffith_guiprs',amount:tuition,component:'tuition',status:'prospective'},{id:'griffith_guprs',amount:'38500',component:'living',status:'prospective'}]};
  if(kind==='unsw_2027' && cents>2000000n) return {stacking_assumption:'assume_permitted',unsw_isa_cycle:'2027',funding:[{id:'unsw_international_scientia_coursework',amount:'20000',component:'tuition',status:'prospective'},{id:'unsw_international_student_award',amount:tuitionScenarioAmount(tuition,{percent:20,scope:'2027',sourceIds:['src_unsw_international_student_award']}),component:'tuition',status:'prospective'}]};
  return undefined;
}

/** A comparison belongs to the analysed catalogue and budget snapshot.
 * Eligibility label changes alone do not change its financial operands.
 * Reset only when substantive scope/metadata changes, not on each render. */
export function decisionScopeKey<T extends {id:string;eligibility:string}>(catalog:T[], annualBudgetUsd:string, programmeMode:boolean) {
  const operands=catalog.map(({eligibility,...row})=>row).sort((a,b)=>a.id.localeCompare(b.id));
  return JSON.stringify([operands,annualBudgetUsd,programmeMode]);
}

/** A policy excluded by the evidence gate is not a Prolog UNKNOWN verdict. */
export type WhatIfComparisonRow = {
  scholarship_id: string; scope: string; reasoning_engine: string;
  baseline_prolog_status: string | null; scenario_prolog_status: string | null;
  baseline_scope_exclusion?: string | null; scenario_scope_exclusion?: string | null;
  comparison_performed?: boolean; eligibility_changed: boolean;
  baseline_conditions: import("../components/EligibilityTree").EligibilityCondition[];
  scenario_conditions: import("../components/EligibilityTree").EligibilityCondition[];
  availability_checked: boolean; award_selection_guaranteed: boolean;
};
export function validWhatIfComparisonRow(row: WhatIfComparisonRow, id: string): boolean {
  if (row.scholarship_id !== id || row.scope !== "released_published_initial_eligibility_NOT_award_selection" || row.availability_checked !== false || row.award_selection_guaranteed !== false) return false;
  const statuses = new Set(["satisfied", "violated", "unknown"]);
  const exclusions = new Set(["out_of_reviewed_degree_route_scope", "out_of_reviewed_application_cycle_scope", "out_of_reviewed_scholarship_policy_scope"]);
  const sides = [[row.baseline_prolog_status, row.baseline_conditions, row.baseline_scope_exclusion], [row.scenario_prolog_status, row.scenario_conditions, row.scenario_scope_exclusion]];
  const evaluated = sides.map(([status, conditions, exclusion]) => typeof status === "string" && statuses.has(status) && Array.isArray(conditions) && conditions.length > 0 && exclusion == null);
  if (row.comparison_performed !== false) return row.reasoning_engine === "swi_prolog" && evaluated.every(Boolean) && row.eligibility_changed === (row.baseline_prolog_status !== row.scenario_prolog_status);
  if (row.eligibility_changed !== false || evaluated.every(Boolean)) return false;
  return row.reasoning_engine === (evaluated.some(Boolean) ? "mixed" : "not_evaluated") && sides.every(([status, conditions, exclusion], i) => evaluated[i] || (status === null && Array.isArray(conditions) && conditions.length === 0 && typeof exclusion === "string" && exclusions.has(exclusion)));
}

export type ScenarioEdit = {field:ScenarioField; value:string; skills:Record<string,string>};
/** Compose independent edits in a single counterfactual, retaining the baseline. */
export function composeProfileScenario(profile:Record<string,unknown>, edits:ScenarioEdit[]) {
  if (!edits.length || edits.length > 7 || new Set(edits.map(e=>e.field)).size !== edits.length) throw new Error("Choose one to seven distinct scenario fact types.");
  let result = profile;
  // Intake invalidates the old deadline claim; an explicitly queued new offer
  // is applied afterwards irrespective of the order in which edits were added.
  const ordered = [...edits.filter(e=>e.field==="griffith_intake"), ...edits.filter(e=>e.field!=="griffith_intake")];
  for (const edit of ordered) result = profileScenario(result, edit.field, edit.value, edit.skills);
  return result;
}

type ComparedCondition = import("../components/EligibilityTree").EligibilityCondition;
export type ConditionDelta = {path:string; baseline:ComparedCondition; scenario:ComparedCondition};
/** Compare only aligned returned proof nodes. Never recompute a status. */
export function conditionDeltas(before:ComparedCondition[], after:ComparedCondition[]):ConditionDelta[] | null {
  const result:ConditionDelta[] = [];
  const identity=(r:ComparedCondition)=>JSON.stringify([r.field,r.operator??null,r.certificate??null]);
  const payload=(r:ComparedCondition)=>JSON.stringify([r.status,r.applicability??null,r.actual??null,r.expected??null,r.actual_is_lower_bound??false,r.observed_lower_bound??null,r.source_ids??[],r.profile_input_field??null]);
  function visit(a:ComparedCondition[], b:ComparedCondition[], parent:string):boolean {
    if(a.length!==b.length) return false;
    for(let i=0;i<a.length;i++) {
      const x=a[i],y=b[i],path=parent?`${parent}.${i+1}`:String(i+1);
      if(!x||!y||identity(x)!==identity(y)) return false;
      if(payload(x)!==payload(y)) result.push({path,baseline:x,scenario:y});
      if(!visit(x.children??[],y.children??[],path)) return false;
    }
    return true;
  }
  return visit(before,after,"")?result:null;
}
