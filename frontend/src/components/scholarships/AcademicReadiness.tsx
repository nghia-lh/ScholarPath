import { useEffect, useState } from "react";
import EligibilityTree, { type EligibilityCondition } from "../EligibilityTree";
import GpaScalePreview from "../GpaScalePreview";
import { previewCourse, scoreRows, hasDeclaredEntryMet } from "../../utils/readinessPresentation";

type Component = { status: string; reasoning_engine: string; conditions: EligibilityCondition[] };
type Result = {
  available_courses: {code: string; name: string; secondary_entry?: {year:number;routes:string[];source_id:string;source_url:string}|null}[];
  research_counts: Record<string, number> | null;
  research_selection_source_url: string | null;
  english_evidence_required_at_application: boolean | null;
  programme_code?: string;
  programme_route_status?: string;
  requested_programme_code?: string | null;
  ielts_academic_reference?: {thresholds:Record<string,number>;source_ids:string[];scope:string};
  programme_source_url?: string;
  language_policy_source_url?: string;
  language_score_component: Component;
  standard_dated_score_component?: Component;
  alternative_english_component?: Component;
  reviewed_english_pathways?: Component;
  academic_entry_component?: Component;
  academic_entry_grade_component?: Component;
  country_entry_guidance?: {url:string;note:string};
  subject_prerequisite_component?: Component;
  subject_prerequisite_source_url?: string;
  standard_window?: {earliest_test_date: string | null; latest_test_date: string | null; source_url: string};
  alternative_english_source_url?: string;
  academic_entry_source_url?: string;
  academic_entry_cycle?: string;
  academic_entry_scope?: string;
  research_selection_factors?: string[];
  maastricht_gre_score_component?: Component;
  maastricht_gre_source_url?: string;
  maastricht_academic_scope?: string;
  research_qualification_label?: string;
  profile_context_conflicts?: string[];
  language_report_conflicts?: {report_index:number;reason:string}[];
  derived_language_facts?: {report_index:number;field:string;value:number;basis:string}[];
  derived_secondary_entry_route?: string;
  programme_entry_review?: {unmet_components:string[];unknown_components:string[];full_admission_status:string};
  research_inventory?: {papers: Record<string,unknown>[] | null; experience: Record<string,unknown>[] | null; proposal: Record<string,unknown> | null};
  research_equivalence_source_url?: string;
  research_qualification_component?: Component;
  research_standard_pathways?: Component;
  programme_next_steps?: {component:string;status:string;action:string;scope:string;conditions?:EligibilityCondition[]}[];
  programme_guidance?: {name: string; url: string; cycle: string; notes: string[]};
};
const research = new Set(["griffith_guiprs", "griffith_guprs"]);
const directGpa = new Set(["griffith_vice_chancellor_international", "griffith_international_academic_merit", "deakin_international_excellence", "maastricht_nl_high_potential_scholarship"]);
const entryRequirement = new Set(["griffith_vice_chancellor_international", "griffith_international_academic_merit", "deakin_international_excellence", "bristol_think_big_scholarship", "maastricht_nl_high_potential_scholarship"]);
function ComponentResult({title, component}: {title: string; component?: Component}) {
  if (!component || component.reasoning_engine !== "swi_prolog") return <p>{title}: Unknown / not evaluated.</p>;
  const status = component.status === "satisfied" ? "Met (reviewed component)" : component.status === "violated" ? "Not met (reviewed component)" : "Unknown";
  return <><p><strong>{title}: {status}</strong> (SWI-Prolog)</p><EligibilityTree title={title} conditions={component.conditions}/></>;
}
const deakinCountries = ["Antigua and Barbuda", "Australia", "Bahamas", "Barbados", "Belize", "Botswana", "Canada", "Fiji", "Gambia", "Guyana", "Ireland", "Jamaica", "Kenya", "Kiribati", "Lesotho", "Liberia", "Malawi", "Mauritius", "New Zealand", "Nigeria", "Papua New Guinea", "Samoa", "Sierra Leone", "Singapore", "Solomon Islands", "South Africa", "St Kitts and Nevis", "St Lucia", "Tanzania", "Tonga", "Trinidad and Tobago", "Uganda", "United Kingdom", "United States of America", "Zambia", "Zimbabwe"];
const tri = (value: string) => value === "yes" ? true : value === "no" ? false : null;
export function encodeProgrammeContext(context: Record<string,string>) {
  return {...context, prior_degree_cs_related: tri(context.prior_degree_cs_related ?? ""),
    moi_taught_examined_english: tri(context.moi_taught_examined_english ?? ""),
    moi_award_year: context.moi_award_year ? Number(context.moi_award_year) : null};
}
const secondaryLabels: Record<string,string> = {vietnam:"Vietnam high school diploma",ib:"Final IB Diploma",sat:"SAT",act:"ACT"};
const EMPTY_CONTEXT: Record<string,string> = {};
const scoreStatus: Record<string,string> = {satisfied:"Met",violated:"Not met",unknown:"Needs review"};
const scoreValue = (v:unknown) => v == null || v === "" ? "Not provided" : String(v);
const labels: Record<string, string> = { satisfied: "Score thresholds met", violated: "Score thresholds not met", unknown: "Insufficient comparable scores" };

/** Displays actual Prolog output; never changes the initial scholarship badge. */
export default function AcademicReadiness({ id, profile, onProfile, course, contexts, onSelect, onContext, awardConditions = [] }: { id: string; profile: Record<string, unknown>; onProfile: (field: string) => void; course:string; contexts:Record<string,Record<string,string>>; onSelect:(code:string)=>void; onContext:(code:string,context:Record<string,string>)=>void; awardConditions?:EligibilityCondition[] }) {
  const context = contexts[course] ?? EMPTY_CONTEXT;
  const [choices, setChoices] = useState<Result["available_courses"]>([]);
  const secondaryEntry = choices.find(r=>r.code===course)?.secondary_entry;
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [example, setExample] = useState("");
  const [error, setError] = useState("");
  const isResearch = research.has(id);
  const certs = Array.isArray(profile.language_certificates) ? profile.language_certificates.filter((x): x is Record<string, unknown> => !!x && typeof x === "object" && typeof x.certificate === "string") : [];
  const papers = Array.isArray(profile.research_papers) ? profile.research_papers : null;
  useEffect(() => {
    const controller = new AbortController();
    setBusy(true); setError(""); setResult(null); setExample("");
    async function run() {
      try {
        async function assess(code:string, facts:Record<string,string>):Promise<Result> {
          const response = await fetch("http://127.0.0.1:8000/api/verified/scholarship-academic-readiness", { signal: controller.signal, method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ scholarship_id: id, profile, course_code: code || null, context: encodeProgrammeContext(facts) }) });
          if (!response.ok) throw new Error(`Readiness service unavailable (${response.status})`);
          return await response.json();
        }
        const data = await assess(course, context);
        if (controller.signal.aborted) return;
        setChoices(data.available_courses);
        if (course && !data.available_courses.some(r=>r.code===course)) { onSelect(""); return; }
        const candidate = previewCourse(course,data.available_courses);
        // Read-only example: no mutation of profile, course choice or award facts.
        const evaluated = candidate ? await assess(candidate, EMPTY_CONTEXT) : data;
        if (!controller.signal.aborted) { setResult(evaluated); setExample(candidate && evaluated.programme_code===candidate ? candidate : ""); }
      } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Readiness could not be evaluated"); }
      finally { if (!controller.signal.aborted) setBusy(false); }
    }
    void run();
    return () => controller.abort();
  }, [id, profile, course, context]);
  const rows = result?.language_score_component.reasoning_engine === "swi_prolog" ? scoreRows(result.language_score_component.conditions) : [];
  const declaredEntryMet = hasDeclaredEntryMet(awardConditions);
  const update = (field: string, value: string) => {onContext(course,{...context,[field]:value});};
  return <section className="spd-note spd-academic-readiness" aria-label="Academic profile usage and readiness">
    <strong>Academic profile &amp; application readiness</strong>
    <p>All assessments use your self-reported facts and official policy. No document upload or authenticity verification is required here. Initial scholarship eligibility, programme admission and competitive selection are separate. Missing relevant facts or unreviewed requirements remain Unknown.</p>
    <div className="spd-readiness-item"><strong>Academic GPA</strong><p>{profile.gpa == null || profile.gpa === "" ? "Not provided" : `${String(profile.gpa)} / ${String(profile.gpa_scale ?? "unknown scale")}`}. {directGpa.has(id) ? "This award has a reviewed GPA rule. See the Prolog condition tree and official equivalence below." : "No separate numeric GPA cutoff is evaluated in the reviewed initial award tree. Academic merit or qualification requirements may still apply."}</p><GpaScalePreview grade={String(profile.gpa ?? "")} scale={String(profile.gpa_scale ?? "")}/><button type="button" className="sp-guided-link" onClick={()=>onProfile("gpa")}>Edit GPA →</button></div>
    <div className="spd-readiness-item"><strong>English proficiency</strong><p>{certs.length ? certs.map(c=>`${String(c.certificate)}: ${c.score == null || c.score === "" ? "score missing" : String(c.score)}`).join(" · ") : "No language certificate declared"}. {entryRequirement.has(id) ? "The award tree checks programme-entry facts; it does not independently validate your certificate against the selected programme." : "A certificate score is not directly compared in the reviewed initial award tree. Admission or another accepted English pathway may still be required."}</p><button type="button" className="sp-guided-link" onClick={()=>onProfile("language_certificates")}>Edit language certificates →</button></div>
    <div className="spd-readiness-item"><strong>Research publications</strong><p>{papers === null ? "Publication list not provided." : `${papers.length} self-reported record(s).`} {isResearch ? "See the source-backed research selection factors below." : "No mandatory publication-count rule in this reviewed initial award tree; not scored as a competitive advantage without award-specific evidence."}</p>{isResearch && <button type="button" className="sp-guided-link" onClick={()=>onProfile("research_papers")}>Edit research publications →</button>}</div>
    {result && choices.length === 0 && <p>No reviewed programme assessment route for this award and degree selection. English readiness: Unknown. Consult the official programme for accepted pathways.</p>}
    {<div className="spd-readiness-item">
      <strong>Reviewed programme assessment</strong>
      <p>Your saved certificate scores are reused automatically. Select the exact programme for a confirmed programme-specific assessment. Where there is only one reviewed score route, an example is shown automatically. Scores alone do not establish admission.</p>
      {(choices.length > 0 || course) && <label>Programme <select value={course} disabled={busy} onChange={e=>{onSelect(e.target.value);setResult(null);setError("");}}><option value="">Not selected / another programme</option>{choices.map(({code,name}) => <option key={code} value={code}>{name}</option>)}</select></label>}
      {course && <div className="spd-readiness-item">
        <strong>Programme-specific facts (optional)</strong>
        <p>Enter the actual intended start date, not today's date. Facts are retained in this session for this exact programme and reused in What-if. They do not establish admission or change the initial award verdict.</p>
        {course !== "maastricht_hdt" && <label>Intended start date <input type="date" value={context.commencement_date ?? ""} onChange={e=>update("commencement_date",e.target.value)}/></label>}
        {secondaryEntry && <div><p>Reviewed secondary score policy: {secondaryEntry.year}{course === "1534" ? " (historical guide only)" : ""}. Choose a route and a matching commencement year. Other routes remain unassessed.</p><label>Secondary entry route <select value={context.secondary_entry_route ?? ""} onChange={e=>update("secondary_entry_route",e.target.value)}><option value="">Unknown / other route</option>{secondaryEntry.routes.map(r=><option key={r} value={r}>{secondaryLabels[r]}</option>)}</select></label><button type="button" className="sp-guided-link" onClick={()=>onProfile("academic_history")}>Edit high-school qualification →</button><button type="button" className="sp-guided-link" onClick={()=>onProfile("academic_tests")}>Edit SAT / ACT →</button></div>}
        {course.startsWith("unsw_") && <label>UNSW term <select value={context.unsw_term ?? ""} onChange={e=>update("unsw_term",e.target.value)}><option value="">Unknown</option><option value="1">Term 1</option><option value="2">Term 2</option><option value="3">Term 3</option></select></label>}
        {course === "deakin_mit" && <label>Country awarding the completed bachelor degree recorded in your profile <select value={context.bachelor_award_country ?? ""} onChange={e=>update("bachelor_award_country", e.target.value)}><option value="">Unknown</option>{deakinCountries.map(country=><option key={country}>{country}</option>)}<option>Other country</option></select></label>}
        {course === "bristol_cs_conversion" && <>
          <label>Was your prior degree in Computer Science or a related subject? <select value={context.prior_degree_cs_related ?? ""} onChange={e=>update("prior_degree_cs_related",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label>
          <p>Alternative Profile E English-medium study route for September 2027. An official medium-of-instruction letter may be required; no document upload here.</p>
          <label>Awarded qualification <select value={context.moi_degree_kind ?? ""} onChange={e=>update("moi_degree_kind",e.target.value)}><option value="">Unknown</option><option value="bachelor">Bachelor</option><option value="master">Master</option></select></label>
          <label>Award year <input type="number" min="1900" max="2027" value={context.moi_award_year ?? ""} onChange={e=>update("moi_award_year",e.target.value)}/></label>
          <label>Full-time study years (excluding study abroad) <input type="number" min="0" step="0.5" value={context.moi_full_time_years ?? ""} onChange={e=>update("moi_full_time_years",e.target.value)}/></label>
          <label>Fully taught and examined in English? <select value={context.moi_taught_examined_english ?? ""} onChange={e=>update("moi_taught_examined_english",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label>
        </>}
      </div>}
      {busy && <p role="status">Checking academic readiness…</p>}
      {error && <p role="alert">{error}. No readiness conclusion was computed.</p>}
      {result && <div aria-live="polite">
        {result.programme_route_status === "degree_missing_or_outside_route" && <p role="status">Selected programme is outside the declared degree scope. No programme verdict was computed.</p>}
        {result.programme_route_status === "route_evidence_unavailable" && <p role="status">Reviewed programme evidence is unavailable. No programme verdict was computed.</p>}
        {result.programme_route_status === "programme_identity_unresolved" && <p role="status">The exact programme identity is unresolved. Review your programme declaration.</p>}

        {result.programme_guidance && <div><strong>{result.programme_guidance.name} — {result.programme_guidance.cycle}</strong>{result.programme_guidance.notes.map(note=><p key={note}>{note}</p>)}<a href={result.programme_guidance.url} target="_blank" rel="noopener noreferrer">Official programme requirements and language questionnaire</a></div>}
        {result.maastricht_gre_score_component && <div><ComponentResult title="Maastricht GRE General score component (if required)" component={result.maastricht_gre_score_component}/><p>GRE applies to specific prior-education routes only. This is not an admission decision; edit GRE section scores in Academic tests.</p><a href={result.maastricht_gre_source_url} target="_blank" rel="noopener noreferrer">Official FHML GRE requirements</a></div>}
        {result.maastricht_academic_scope && !course && <><p>{result.maastricht_academic_scope}</p><ComponentResult title="Maastricht reviewed academic-skills route" component={result.academic_entry_component}/></>}
        {!!result.language_report_conflicts?.length && <p role="alert">Conflicting language report(s): {result.language_report_conflicts.map(r=>`report ${r.report_index}: ${r.reason === "IELTS_overall_band_mismatch" ? "IELTS overall is inconsistent with the reported bands" : "TOEFL total is inconsistent with the reported sections"}`).join("; ")}. Conflicting scores are not used. Edit your self-reported scores; no supporting document is required.</p>}
        {!!result.derived_language_facts?.length && <p role="status">Reused declared section scores: {result.derived_language_facts.map(f=>`report ${f.report_index}: ${f.value} (${f.basis === "IELTS_same_report_rounded_mean" ? "IELTS rounded mean" : "TOEFL section sum"})`).join("; ")}. No new certificate is created.</p>}
        {result.derived_secondary_entry_route && <p role="status">Reused your declared secondary qualification: {secondaryLabels[result.derived_secondary_entry_route] ?? result.derived_secondary_entry_route}. The commencement date must still match the reviewed cycle.</p>}
        {course && declaredEntryMet && !!result.programme_entry_review?.unmet_components.length && <p role="alert">Your programme-entry declaration is Yes, but reviewed components need attention: {result.programme_entry_review.unmet_components.map(k=>k.replaceAll("_"," ")).join(", ")}. This may reflect an alternative route or inconsistent input; it is not an automatic scholarship rejection.</p>}
        {result.profile_context_conflicts && result.profile_context_conflicts.length>0 && <p role="alert">Conflicting qualification facts: {result.profile_context_conflicts.join(", ")}. Edit the academic profile or the programme facts. Conflicting values are not used.</p>}
        {result.research_inventory && <details><summary>Self-reported research information (not scored)</summary>{([['Publications',result.research_inventory.papers],['Research experience',result.research_inventory.experience]] as const).map(([label,rows])=><div key={label}><strong>{label}</strong>{rows?.length ? <ul>{rows.map((r,i)=><li key={i}>{Object.entries(r).filter(([,v])=>v!=="").map(([k,v])=>`${k.replaceAll("_"," ")}: ${String(v)}`).join(" · ")}</li>)}</ul>:<p>{rows===null?"Unknown":"None declared"}</p>}</div>)}<strong>Research proposal</strong><p>{result.research_inventory.proposal ? Object.entries(result.research_inventory.proposal).map(([k,v])=>`${k.replaceAll("_"," ")}: ${String(v)}`).join(" · "):"Not declared"}</p></details>}
        {result.research_qualification_component && <ComponentResult title={`Griffith ${result.research_qualification_label ?? "Class IIA"} master’s grade component only`} component={result.research_qualification_component}/>}
        {result.research_standard_pathways && <><ComponentResult title="Reviewed standard research qualification pathways" component={result.research_standard_pathways}/><p>Direct Australian Honours or the usual completed Griffith Master route: the same positive Prolog qualification fact is reused for the relevant scholarship clause. Other institutions, shorter or ungraded research components and discretionary equivalence remain for university review. This does not establish HDR admission or an award. No evidence upload needed.</p></>}
        {result.research_equivalence_source_url && <a href={result.research_equivalence_source_url} target="_blank" rel="noopener noreferrer">Official HDR equivalent qualification policy</a>}
        {result.research_selection_factors && result.research_selection_source_url && <div><strong>Competitive selection — documented research factors</strong><ul>{result.research_selection_factors.map(factor=><li key={factor}>{factor}</li>)}</ul><p>{result.research_counts == null ? "Research output details missing or inconsistent. Complete your profile if available." : result.research_counts.research_papers_published_count > 0 ? "Published outputs declared: potentially relevant evidence of research potential. The panel assesses relevance, quality and contribution." : result.research_counts.research_papers_accepted_count > 0 ? "Accepted outputs declared: potentially relevant; not counted as published." : "No accepted or published outputs declared. This alone does not fail the reviewed eligibility tree. Other research evidence may be considered."} No automatic competitive score or award prediction.</p><button type="button" className="sp-guided-link" onClick={()=>onProfile("research_papers")}>Review research outputs →</button></div>}
        {result.english_evidence_required_at_application && <p><strong>Application requirement:</strong> Griffith requires evidence of English proficiency when applying for a research scholarship. Provide this to the university when applying; it is not an upload requirement in ScholarPath.</p>}
        {result.research_selection_source_url && <a href={result.research_selection_source_url} target="_blank" rel="noopener noreferrer">Official research selection and English evidence guidance</a>}
        {isResearch && <p>{result.research_counts ? `${result.research_counts.research_papers_declared_count} declared · ${result.research_counts.research_papers_accepted_count} accepted or published · ${result.research_counts.research_papers_published_count} published. Counts are self-reported, not a competitive ranking.` : "Research record incomplete, duplicated or not provided; counts unknown."}</p>}
        {example && <p role="status"><strong>Automatic example: {choices.find(r=>r.code===example)?.name ?? example}</strong>. No programme has been selected. <button type="button" className="sp-guided-link" onClick={()=>onSelect(example)}>Select this programme →</button></p>}
        {result.language_score_component.reasoning_engine === "swi_prolog" ? <>
          <p><strong>Supported certificate score component: {labels[result.language_score_component.status] ?? "Unknown"}</strong> (SWI-Prolog)</p>
          {rows.length > 0 ? <div style={{overflowX:"auto"}}><table style={{width:"100%",textAlign:"left",fontSize:"0.85rem"}} aria-label="Certificate score comparison"><thead><tr><th>Certificate / skill</th><th>Your score</th><th>Minimum</th><th>Result</th></tr></thead><tbody>{rows.map((row,i)=><tr key={`${row.field}-${i}`}><td>{row.certificate ?? row.field}</td><td>{scoreValue(row.actual)}</td><td>{scoreValue(row.expected)}</td><td><strong>{scoreStatus[row.status] ?? "Needs review"}</strong></td></tr>)}</tbody></table><p>Each report is evaluated separately. Missing individual scores are not failures and are never copied from the overall score.</p></div> : <p>No comparable certificate report has been declared for this route. Add a report or review another accepted English pathway.</p>}
          {!rows.some(r=>r.certificate?.startsWith("IELTS Academic")) && result.ielts_academic_reference && <p><strong>IELTS Academic reference only:</strong> {Object.entries(result.ielts_academic_reference.thresholds).map(([k,v])=>`${k==="score"?"Overall":k} ${v}`).join(" · ")}. No IELTS Academic score comparison was established.</p>}
          <button type="button" className="sp-guided-link" onClick={()=>onProfile("language_certificates")}>Add or edit certificate scores →</button>
          <details><summary>View full certificate rule explanation (SWI-Prolog)</summary><EligibilityTree title="Reviewed certificate score requirements" conditions={result.language_score_component.conditions}/></details>
        </> : <p>Programme score component: Unknown (select a reviewed numeric route, where available).</p>}
        {declaredEntryMet && <p role="status"><strong>Programme entry is marked Yes by your declaration, not established by the score check.</strong> {result.language_score_component.status!=="satisfied" ? "The reviewed certificate score route is incomplete or not met. " : "Meeting a score threshold alone does not establish entry. "}Keep Yes only if you independently know that all academic and English entry conditions are satisfied, including any accepted alternative pathway. Otherwise change that answer to Unknown and re-evaluate with Prolog.</p>}
        {course && <div className="spd-readiness-item">
          <strong>Reviewed admission readiness components</strong>
          {result.standard_window && <p>Standard reviewed test window: {result.standard_window.earliest_test_date ?? "Unknown"} – {result.standard_window.latest_test_date ?? "Unknown"}. <a href={result.standard_window.source_url} target="_blank" rel="noopener noreferrer">Official timing policy</a></p>}
          <ComponentResult title="Reviewed test score, timing and applicable format component" component={result.standard_dated_score_component}/>
          <ComponentResult title="Reviewed alternative English route" component={result.alternative_english_component}/>
          <ComponentResult title="Reviewed English pathways (partial OR)" component={result.reviewed_english_pathways}/>
          {result.maastricht_academic_scope && <p>{result.maastricht_academic_scope}</p>}
          {result.academic_entry_cycle && <p>Published entry-score cycle: {result.academic_entry_cycle}.</p>}{result.academic_entry_scope && <p>{result.academic_entry_scope}</p>}<ComponentResult title="Reviewed academic entry component" component={result.academic_entry_component}/>
          {result.academic_entry_grade_component && <ComponentResult title="Typical prior UK degree classification (not a rejection decision)" component={result.academic_entry_grade_component}/>}
          {result.country_entry_guidance && <p>{result.country_entry_guidance.note} <a href={result.country_entry_guidance.url} target="_blank" rel="noopener noreferrer">Official country guidance</a></p>}
          {result.subject_prerequisite_component && <ComponentResult title="Reviewed subject prerequisite (IB Mathematics)" component={result.subject_prerequisite_component}/>}
          {result.subject_prerequisite_source_url && <a href={result.subject_prerequisite_source_url} target="_blank" rel="noopener noreferrer">Official subject prerequisites</a>}
          {result.alternative_english_source_url && <a href={result.alternative_english_source_url} target="_blank" rel="noopener noreferrer">Official alternative English route policy</a>}
          {result.academic_entry_source_url && <a href={result.academic_entry_source_url} target="_blank" rel="noopener noreferrer">Official academic entry requirements</a>}
          <p>These components assess declared facts only. Other routes, unreviewed test delivery modes, institutional equivalence and full admission may still need review. Document authentication is outside ScholarPath.</p>
        </div>}
        {result.programme_source_url && <a href={result.programme_source_url} target="_blank" rel="noopener noreferrer">Official programme English requirements</a>}
        {result.language_policy_source_url && <a href={result.language_policy_source_url} target="_blank" rel="noopener noreferrer">Official English language policy</a>}
        {result.language_score_component.status === "violated" && result.reviewed_english_pathways?.status !== "satisfied" && <p role="status"><strong>Review needed:</strong> The supported certificate reports do not meet this programme's score route. The initial scholarship result does not establish English eligibility. Another accepted pathway may exist.</p>}
        {result.programme_next_steps && <details open><summary><strong>Next steps — selected programme</strong></summary><ol>{result.programme_next_steps.map(step=><li key={step.component}>{step.action} ({step.status === "violated" ? "reviewed component not met" : "needs review"}){step.conditions?.length ? <details><summary>Conditions and alternatives from Prolog</summary><EligibilityTree title={step.action} conditions={step.conditions}/></details>:null}</li>)}</ol><p>Planning guidance, not an application guarantee. Other pathways may exist.</p></details>}
        <p>A reviewed component can be Met on declared facts alone. Full English eligibility, admission and award selection are separate conclusions. This check does not change the initial scholarship verdict.</p>
      </div>}
    </div>}
  </section>;
}
