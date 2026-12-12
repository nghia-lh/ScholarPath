import { useState } from "react";
import EligibilityTree, { type EligibilityCondition } from "../EligibilityTree";
import { IELTS_SKILLS, profileScenario, uniqueIelts, type ScenarioField } from "../../utils/profileComparison";

type ResultRow = {
  scholarship_id: string; scope: string; reasoning_engine: string;
  baseline_prolog_status: string; scenario_prolog_status: string; eligibility_changed: boolean;
  baseline_conditions: EligibilityCondition[]; scenario_conditions: EligibilityCondition[];
  availability_checked: boolean; award_selection_guaranteed: boolean;
};
type ScenarioResult = { scope: string; reasoning_engine: string; scholarship_ids: string[]; results: ResultRow[]; changed_count: number; availability_checked: boolean; award_selection_guaranteed: boolean };
const STATUS: Record<string, string> = { satisfied: "Requirements met", violated: "Requirements not met", unknown: "Unknown / needs review" };

/** Independent of scholarship selection. Both snapshots evaluated by the existing Prolog service. */
export default function ProfileWhatIf({ profile, ids, names, expanded }: { profile: Record<string, unknown>; ids: string[]; names: Record<string, string>; expanded?: boolean }) {
  const [field, setField] = useState<ScenarioField>("gpa");
  const [value, setValue] = useState(String(profile.gpa ?? ""));
  const [skills, setSkills] = useState<Record<string, string>>({});
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const ielts = uniqueIelts(profile);
  function selectField(next: ScenarioField) {
    setField(next); setResult(null); setError("");
    setValue(next === "gpa" ? String(profile.gpa ?? "") : next === "ielts" ? String(ielts?.score ?? "") : profile.is_full_time_study == null ? "unknown" : String(profile.is_full_time_study));
    setSkills(Object.fromEntries(IELTS_SKILLS.map(k => [k, String(ielts?.[k] ?? "")])));
  }
  async function run() {
    setResult(null); setError(""); setBusy(true);
    try {
      const scenario = profileScenario(profile, field, value, skills);
      const response = await fetch("http://127.0.0.1:8000/api/verified/final-mvp-what-if", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({baseline: profile, scenario})});
      const data: ScenarioResult & {detail?: string} = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : `What-if failed (HTTP ${response.status})`);
      if (data.scope !== "final_10_published_initial_eligibility_what_if_NOT_award_selection" || data.reasoning_engine !== "swi_prolog" || data.availability_checked !== false || data.award_selection_guaranteed !== false || !Array.isArray(data.scholarship_ids) || JSON.stringify(data.scholarship_ids) !== JSON.stringify(ids) || !Array.isArray(data.results) || data.results.length !== ids.length || data.results.some((r,i) => r.scholarship_id !== ids[i] || r.scope !== "released_published_initial_eligibility_NOT_award_selection" || r.reasoning_engine !== "swi_prolog" || !Object.hasOwn(STATUS,r.baseline_prolog_status) || !Object.hasOwn(STATUS,r.scenario_prolog_status) || r.eligibility_changed !== (r.baseline_prolog_status !== r.scenario_prolog_status) || r.award_selection_guaranteed !== false || r.availability_checked !== false || !Array.isArray(r.baseline_conditions) || !r.baseline_conditions.length || !Array.isArray(r.scenario_conditions) || !r.scenario_conditions.length) || data.changed_count !== data.results.filter(r => r.eligibility_changed).length) throw new Error("Incomplete or unsafe SWI-Prolog comparison response.");
      setResult(data);
    } catch (e) { setError(e instanceof Error ? e.message : "What-if unavailable"); }
    finally { setBusy(false); }
  }
  return <details open={expanded} className="spd-screening-summary" aria-label="Profile-wide What-if">
    <summary><strong>What-if — all 10 released scholarships</strong></summary>
    <p className="spd-muted">Simulate a change without editing your actual profile. Both profiles are evaluated by SWI-Prolog; the table includes all ten final policies (including other degrees/destinations). It is not a recommendation list or an award prediction.</p>
    <fieldset disabled={busy} style={{border:0,padding:0}}>
      <label>Change profile fact <select value={field} onChange={e => selectField(e.target.value as ScenarioField)}><option value="gpa">GPA (same grading scale)</option><option value="ielts" disabled={!ielts}>IELTS Academic (one existing certificate)</option><option value="is_full_time_study">Study load</option></select></label>
      {field === "is_full_time_study" ? <label>Scenario <select value={value} onChange={e => {setValue(e.target.value);setResult(null);}}><option value="true">Full-time</option><option value="false">Part-time</option><option value="unknown">Unknown</option></select></label> : <label>{field === "gpa" ? "Scenario GPA" : "Scenario IELTS overall"} <input type="number" min="0" max={field === "gpa" ? String(profile.gpa_scale ?? "") : "9"} step={field === "gpa" ? "0.01" : "0.5"} value={value} onChange={e => {setValue(e.target.value);setResult(null);}}/></label>}
      {field === "ielts" && <div style={{display:"flex",flexWrap:"wrap",gap:8}}>{IELTS_SKILLS.map(k => <label key={k}>{k} <input type="number" min="0" max="9" step="0.5" value={skills[k] ?? ""} onChange={e => {setSkills(old => ({...old,[k]:e.target.value}));setResult(null);}}/></label>)}<p className="spd-muted">Unknown skill scores may remain blank. This is hypothetical, not a newly issued certificate; the recorded test type and dates stay unchanged.</p></div>}
      <button type="button" onClick={() => void run()} disabled={busy}>{busy ? "Running Prolog comparisons…" : "Run profile What-if"}</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
    {result && <div aria-live="polite"><p><strong>{result.changed_count} of {ids.length}</strong> initial eligibility statuses changed.</p>
      {result.results.map(row => <details key={row.scholarship_id}><summary>{names[row.scholarship_id] ?? row.scholarship_id}: {STATUS[row.baseline_prolog_status]} → {STATUS[row.scenario_prolog_status]}</summary><p>Review the original and scenario rule trees to identify unmet or unknown requirements. An unmet branch inside a satisfied OR group is not a mandatory improvement target.</p><EligibilityTree title="Analyzed profile" conditions={row.baseline_conditions}/><EligibilityTree title="Hypothetical profile" conditions={row.scenario_conditions}/></details>)}
    </div>}
  </details>;
}
