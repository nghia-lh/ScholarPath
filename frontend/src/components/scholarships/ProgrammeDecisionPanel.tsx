import { useEffect, useState } from "react";
import EligibilityTree from "../EligibilityTree";
import DecisionComparison, { type CatalogChoice } from "./DecisionComparison";
import { annualProfileBudget, comparisonTier, fieldAlignmentUtility, rankedProgrammeIds, reviewedFieldFit, suggestedProgrammeIds, reviewedTuitionPolicy, reviewedFundingOptions, reviewedProgrammeCombination, scopedReleasedRoutes, type ReleasedRoute, type FundingMetadata, type ComparisonAssessment, type LimitedAdmission, type ProgrammeDiscoveryRow } from "../../utils/profileComparison";

type ProgrammeAssessment = ComparisonAssessment & { name: string; subtitle: string; reason: string; conditions: NonNullable<LimitedAdmission["conditions"]> };
type ScholarshipAssessment = ComparisonAssessment & { boundedInitial?: { scholarship_id: string; selected_programme_id?: string; catalog_wide_release: false; overall_catalog_scholarship_eligibility: "unknown"; evaluation_performed: boolean; reasoning_engine: string; declared_minimum_preview?: LimitedAdmission } };
type NusPreview = LimitedAdmission & { selected_programme_id?: string; scope?: string; overall_admission_eligibility?: string; overall_scholarship_eligibility?: string; admission_automation_activated?: boolean };
type Props = {
  programs: ProgrammeAssessment[];
  discovery: ProgrammeDiscoveryRow[];
  discoveryError: string;
  scholarships: { id: string; name?: string; funding_details?: FundingMetadata }[];
  scholarshipResults: ScholarshipAssessment[];
  profile: Record<string, unknown>;
  stagedPreviews: Record<string, { nus_computing_admission_preview?: NusPreview | null }>;
  onScholarships: () => void;
  finalIds: string[];
  candidateIds: string[];
  onChooseRoute: (id:string,code:string)=>void;
};
const fieldLabel = { direct_match: "Direct field match", interdisciplinary_match: "Reviewed interdisciplinary match", unknown: "Field relevance unknown / not assessed", not_matched: "Reviewed non-match" };
const assessmentLabel = (row?: ComparisonAssessment) => row ? ({ met: "Reviewed requirements met", not_met: "Reviewed requirements not met", review: "Unknown / needs review" })[comparisonTier(row)] : "Not evaluated";
function safeUrl(value?: string | null) { try { const url = new URL(value ?? ""); return url.protocol === "https:" ? url.href : null; } catch { return null; } }
function reviewedComponent(value?: LimitedAdmission): value is LimitedAdmission & {conditions: NonNullable<LimitedAdmission["conditions"]>} {
  return value?.reasoning_engine === "swi_prolog" && ["satisfied", "violated", "unknown"].includes(value.status) && Array.isArray(value.conditions) && value.conditions.length > 0;
}

/** One profile-first workspace. No local eligibility inference or automatic award. */
export default function ProgrammeDecisionPanel({ programs, discovery, discoveryError, scholarships, scholarshipResults, profile, stagedPreviews, onScholarships, finalIds, candidateIds, onChooseRoute }: Props) {
  const [routes,setRoutes]=useState<ReleasedRoute[]>([]);
  const [routeError,setRouteError]=useState("");
  useEffect(()=>{const controller=new AbortController();setRouteError("");
    fetch("http://127.0.0.1:8000/api/verified/released-programme-routes",{signal:controller.signal}).then(r=>{if(!r.ok)throw new Error("Route index unavailable");return r.json();}).then(data=>{
      if(data.scope!=="final_10_candidate_programme_routes"||!Array.isArray(data.routes)||!Array.isArray(data.scholarship_ids)||JSON.stringify(data.scholarship_ids)!==JSON.stringify(finalIds))throw new Error("Route scope mismatch");
      if(!controller.signal.aborted)setRoutes(data.routes);
    }).catch(e=>{if(!controller.signal.aborted){setRoutes([]);setRouteError(String(e));}});return ()=>controller.abort();},[finalIds]);
  const byId = new Map(programs.map(row => [row.id, row]));
  const discoveryById = new Map(discovery.map(row => [row.programme_id, row]));
  const awardResults = new Map(scholarshipResults.map(row => [row.id, row]));
  const awardNames = new Map(scholarships.map(row => [row.id, row.name || row.id]));
  const awardMetadata = new Map(scholarships.map(row => [row.id, row.funding_details]));
  const releasedRoutes = scopedReleasedRoutes(routes, profile.degree_level, finalIds, candidateIds);
  const releasedCatalog: CatalogChoice[] = releasedRoutes.flatMap(r=>[
    {id:`released:${r.code}:self`,name:`${r.name} · self-funded`,eligibility:"Full admission unknown",tuitionReference:r.tuition_reference ?? undefined},
    ...r.scholarship_ids.map(id=>({id:`released:${r.code}:${id}`,name:`${r.name} · ${awardNames.get(id)??id} (prospective)`,eligibility:`Full admission unknown; scholarship: ${assessmentLabel(awardResults.get(id))}`,fundingId:id,tuitionPolicy:reviewedTuitionPolicy(awardMetadata.get(id)),fundingOptions:reviewedFundingOptions(id,r.degree,awardMetadata.get(id)),tuitionReference:r.tuition_reference ?? undefined})),
    ...(() => { const combination=reviewedProgrammeCombination(r,awardMetadata); return combination ? [{id:`released:${r.code}:combined`,name:`${r.name} · ${combination==='griffith_2027'?'GUIPRS + GUPRS':'Scientia partial + ISA'} (2027 hypothetical)`,eligibility:`Full admission unknown; separately assessed awards: ${r.scholarship_ids.map(id=>`${awardNames.get(id)??id}: ${assessmentLabel(awardResults.get(id))}`).join('; ')}`,combination,tuitionReference:r.tuition_reference?.cycle==='2027'?r.tuition_reference:undefined}] : []; })()
  ]);
  // One self-funded option per route. Funding alternatives remain explicit user selections.
  const releasedSuggested = releasedRoutes.slice(0,3).map(r=>`released:${r.code}:self`);
  const sorted = rankedProgrammeIds(programs, discovery);
  const suggested = suggestedProgrammeIds(programs, discovery);
  const catalog: CatalogChoice[] = [];
  for (const id of sorted) {
    const row = byId.get(id)!;
    const info = discoveryById.get(id);
    const fieldAlignmentScore = fieldAlignmentUtility(info);
    catalog.push({ id, name: `${row.name} · ${row.subtitle} · self-funded`, eligibility: assessmentLabel(row), fieldAlignmentScore });
    for (const link of info?.candidate_scholarship_links ?? []) {
      if (link.stage !== "potential_consideration_only" || link.guaranteed !== false || !awardNames.has(link.scholarship_id)) continue;
      catalog.push({ id: `${id}:${link.scholarship_id}`, name: `${row.name} · ${awardNames.get(link.scholarship_id)} (prospective)`, eligibility: `Admission: ${assessmentLabel(row)}; scholarship: ${assessmentLabel(awardResults.get(link.scholarship_id))}`, fieldAlignmentScore, fundingId: link.scholarship_id, tuitionPolicy: reviewedTuitionPolicy(awardMetadata.get(link.scholarship_id)) });
    }
  }
  // A selected programme is needed for existing route-specific previews. Do not
  // silently reuse applicant-specific declarations for another course.
  const nus = stagedPreviews.nus_research_scholarship?.nus_computing_admission_preview ?? stagedPreviews.nus_asean_research_scholarship?.nus_computing_admission_preview;
  const monash = awardResults.get("monash_graduate_scholarship")?.boundedInitial;
  return <section className="panel" aria-label="Profile-based programme decisions">
    <h2>Programme routes for the 10 released scholarship policies</h2>
    <p>Candidate links only, not admission decisions. The same route index powers the scholarship readiness panel. Field fit and full admission remain unassessed for these routes unless explicitly reviewed.</p>
    {routeError && <p role="alert">{routeError}</p>}
    {releasedRoutes.map(r=><article key={r.code} className="result-item"><strong>{r.name}</strong><p>{safeUrl(r.programme_url)&&<a href={r.programme_url} target="_blank" rel="noopener noreferrer">Official programme page</a>}</p>{r.tuition_reference&&<p>Published indicative tuition: {r.tuition_reference.currency} {r.tuition_reference.amount.toLocaleString()} ({r.tuition_reference.period}, {r.tuition_reference.cycle}; {r.tuition_reference.fee_category}). <a href={r.tuition_reference.source_url} target="_blank" rel="noopener noreferrer">Official fee reference</a>. No currency conversion.</p>}{r.scholarship_ids.filter(id=>finalIds.includes(id)&&candidateIds.includes(id)).map(id=><div key={id}><p>{awardNames.get(id)??id}: {assessmentLabel(awardResults.get(id))}. Full admission: Unknown.</p><button type="button" onClick={()=>onChooseRoute(id,r.code)}>Review this scholarship route</button></div>)}</article>)}
    {releasedCatalog.length > 0 && <details open><summary><strong>Compare released programme and funding pathways</strong></summary><p>Compare self-funded study with a prospective scholarship for the same reviewed programme. Each option is a scenario, not an admission or award decision. Select the matching currency before using published tuition.</p><DecisionComparison key={JSON.stringify(releasedSuggested)} programmeMode suggestedIds={releasedSuggested} catalog={releasedCatalog} annualBudgetUsd={annualProfileBudget(profile.budget_usd)}/></details>}
    <details><summary>Other recorded programmes (reference / self-funded discovery)</summary>
    <h2>Recorded programme reference</h2>
    <p className="helper-text">{programs.length} recorded programmes match your degree and destination filters. Reviewed field matches appear first; unknown options remain visible. Field relevance, admission and funding are independent. No offer or current availability is confirmed.</p>
    {discoveryError && <p role="status">Programme discovery evidence unavailable: {discoveryError}. Field fit is unknown.</p>}
    {programs.length === 0 && <p>No recorded programme matches these preferences. This does not rule out other universities or self-funded opportunities outside the catalog.</p>}
    {sorted.map(id => {
      const row = byId.get(id)!;
      const info = discoveryById.get(id);
      const url = safeUrl(info?.official_programme_url);
      const modeUrl = safeUrl(info?.study_mode_source_url);
      const selected = profile.selected_verified_programme_id === id;
      const nusReviewed = selected && nus?.selected_programme_id === id && nus.scope === "NUS_Computing_PhD_reviewed_initial_admission_conditions_ONLY" && nus.overall_admission_eligibility === "unknown" && nus.overall_scholarship_eligibility === "unknown" && nus.admission_automation_activated === false && reviewedComponent(nus);
      const monashReviewed = selected && monash?.selected_programme_id === id && monash.scholarship_id === "monash_graduate_scholarship" && monash.catalog_wide_release === false && monash.overall_catalog_scholarship_eligibility === "unknown" && monash.evaluation_performed === true && monash.reasoning_engine === "swi_prolog" && reviewedComponent(monash.declared_minimum_preview);
      return <article key={id} className="result-item">
        <div className="result-heading"><strong>{row.name}</strong><span>{fieldLabel[reviewedFieldFit(info)]}</span></div>
        <p className="helper-text">{row.subtitle}</p>
        <p><strong>Admission:</strong> {assessmentLabel(row)}</p><p>{row.reason}</p>
        {row.error && <p role="status">Admission evaluation unavailable: {row.error}</p>}
        {url && <p><a href={url} target="_blank" rel="noopener noreferrer">Official programme page</a></p>}
        {info?.study_mode_discovery && info.study_mode_discovery !== "not_requested" && <p>Requested study mode: {info.study_mode_discovery === "published_option" ? "Published option" : info.study_mode_discovery === "not_documented_on_reviewed_page" ? "Not documented on reviewed page; check with the university" : "Unknown"}. {modeUrl && <a href={modeUrl} target="_blank" rel="noopener noreferrer">Study-mode source</a>}</p>}
        {row.evaluationPerformed && row.reasoningEngine === "swi_prolog" && row.evidenceAudit?.evidence_status === "ready" && row.conditions.length > 0 && <details><summary>Admission explanation (SWI-Prolog)</summary><EligibilityTree title="Admission requirements" conditions={row.conditions}/></details>}
        {nusReviewed && nus?.conditions && <details><summary>NUS reviewed admission subset — {nus.status}</summary><p>Overall admission remains unknown.</p><EligibilityTree title="NUS initial admission prerequisites" conditions={nus.conditions}/>{safeUrl(nus.official_source_url) && <a href={nus.official_source_url} target="_blank" rel="noopener noreferrer">Official admission requirements</a>}</details>}
        {monashReviewed && monash?.declared_minimum_preview?.conditions && <details><summary>Monash academic and English components — {monash.declared_minimum_preview.status}</summary><p>Overall admission and scholarship eligibility remain unknown.</p><EligibilityTree title="Monash declared minimum components" conditions={monash.declared_minimum_preview.conditions}/></details>}
        <p><strong>Self-funded:</strong> available to consider; admission and affordability are not confirmed.</p>
        {(info?.candidate_scholarship_links ?? []).filter(link => link.stage === "potential_consideration_only" && link.guaranteed === false && awardNames.has(link.scholarship_id)).map(link => <p key={link.scholarship_id}><strong>Potential scholarship:</strong> {awardNames.get(link.scholarship_id)} · {assessmentLabel(awardResults.get(link.scholarship_id))}. Funding not guaranteed.</p>)}
      </article>;
    })}
    {programs.length > 0 && <details><summary><strong>Compare reference programmes (exploratory only)</strong></summary><DecisionComparison programmeMode suggestedIds={suggested} catalog={catalog} annualBudgetUsd={annualProfileBudget(profile.budget_usd)}/></details>}
    </details>
    <button type="button" className="sp-action-button" onClick={onScholarships}>View scholarship recommendations →</button>
  </section>;
}
