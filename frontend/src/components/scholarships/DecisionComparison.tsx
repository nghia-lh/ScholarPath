import { useState, type FormEvent } from "react";

import { officialComponent } from "./FinancialPlanner";
import { tuitionScenarioAmount, type TuitionPolicy } from "../../utils/profileComparison";

export type CatalogChoice = { id: string; name: string; eligibility: string; fieldAlignmentScore?: string; fundingId?: string; tuitionPolicy?: TuitionPolicy };
type Option = { id: string; catalogId: string; awardStatus: "awarded" | "prospective"; tuition: string; living: string; travel: string; insurance: string; other: string; academicFit: string; prospective: string; awardId: string; component: string; useTuitionPolicy?: boolean; };
type Ranked = { id: string; rank: number; score: number; remaining_gap: string; financial_score: number; academic_score: number | null; };
type Response = {
  ranking_mode?: "financial_only" | "mcdm";
  currency: string;
  alternatives: { id: string; omitted_cost_components: string[] }[];
  rankings_current_awards: Record<string, Ranked[]>;
  rankings_hypothetical_prospective: Record<string, Ranked[]>;
  sensitivity_current_awards: { academic_weight: number; winner_ids: string[] }[];
  sensitivity_winner_changes: boolean;
  sensitivity_hypothetical_prospective: { academic_weight: number; winner_ids: string[] }[];
  sensitivity_hypothetical_winner_changes: boolean;
  same_declared_cost_scope: boolean;
  complete_declared_cost_scope: boolean;
  pareto_current_awards: string[];
  pareto_hypothetical_prospective: string[];
  warnings: string[];
};
const initial = (id: string, catalogId = ""): Option => ({ id, catalogId, awardStatus: "prospective", tuition: "", living: "", travel: "", insurance: "", other: "", academicFit: "", prospective: "", awardId: catalogId, component: officialComponent(catalogId) ?? "tuition" });

/** Subjective MCDM only. SWI-Prolog retains exclusive authority over eligibility. */
export default function DecisionComparison({ suggestedIds, catalog, annualBudgetUsd, programmeMode = false }: { suggestedIds: string[]; catalog: CatalogChoice[]; annualBudgetUsd: string; programmeMode?: boolean }) {
  const fromCatalog = (id: string): Option => {
    const choice = catalog.find(c => c.id === id);
    const row = initial(id, id);
    if (!programmeMode) return row;
    const awardId = choice?.fundingId ?? "";
    return { ...row, academicFit: choice?.fieldAlignmentScore ?? "", awardId, component: officialComponent(awardId) ?? "tuition" };
  };
  const seedOptions = () => {
    const options = suggestedIds.map(fromCatalog);
    while (options.length < 2) options.push(initial(`alternative-${options.length + 1}`));
    return options;
  };
  const [items, setItems] = useState<Option[]>(seedOptions);
  const [currency, setCurrency] = useState("USD");
  const [budget, setBudget] = useState(annualBudgetUsd);
  const [weight, setWeight] = useState("0.5");
  const [result, setResult] = useState<Response | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [view, setView] = useState<"current" | "hypothetical">("current");
  const update = (index: number, patch: Partial<Option>) => { setItems((prior) => prior.map((o, i) => i === index ? { ...o, ...patch } : o)); setResult(null); };
  const catalogById = new Map(catalog.map((item) => [item.id, item]));
  const amountFor = (o: Option) => {
    const policy = catalogById.get(o.catalogId)?.tuitionPolicy;
    return o.useTuitionPolicy && policy ? tuitionScenarioAmount(o.tuition, policy) : o.prospective;
  };
  const financialOnly = items.some(o => o.academicFit.trim() === "");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (budget.trim() === "") { setError("Enter your annual budget, or 0 if known to be zero."); return; }
    if (items.some(o => o.useTuitionPolicy && amountFor(o) === "")) { setError("Enter a valid annual tuition amount for every published tuition scenario."); return; }
    setLoading(true); setResult(null); setError("");
    try {
      const response = await fetch("http://127.0.0.1:8000/api/verified/decision-comparison", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ currency, personal_budget: budget, ranking_mode: financialOnly ? "financial_only" : "mcdm", weights: { academic: financialOnly ? 0 : weight },
          options: items.map((o) => ({ id: o.id.trim(), academic_fit: o.academicFit.trim() === "" ? null : o.academicFit,
            costs: Object.fromEntries((["tuition", "living", "travel", "insurance", "other"] as const).filter((k) => o[k].trim() !== "").map((k) => [k, o[k]])),
            funding: amountFor(o) !== "" ? [{ id: o.awardId.trim(), amount: amountFor(o),
              component: o.useTuitionPolicy ? "tuition" : o.component, status: o.useTuitionPolicy ? "prospective" : o.awardStatus }] : [] })) }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Comparison failed");
      setResult(data as Response);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Comparison unavailable"); }
    finally { setLoading(false); }
  }
  const sensitivity = result && (view === "current" ? result.sensitivity_current_awards : result.sensitivity_hypothetical_prospective);
  const winnerChanges = result && (view === "current" ? result.sensitivity_winner_changes : result.sensitivity_hypothetical_winner_changes);
  return <section aria-label="Multi-criteria decision comparison" style={{ borderTop: "1px solid var(--border-color, #555)", marginTop: 20, paddingTop: 16 }}>
    <h3>Compare alternatives — financial, academic &amp; balanced</h3>
    <p className="spd-muted">Exploratory ranking only. Use one year of costs, funding and budget in the same currency. Leave unknown costs blank and enter 0 only for known zero costs. {programmeMode ? "The field-alignment utility is a decision preference, not a verified admission score." : "Academic fit (0–100) is your judgment, not a verified admission score."} Scholarship eligibility must be checked separately through SWI-Prolog.</p>
    {programmeMode ? <p className="spd-muted">Programme comparison uses an optional field-alignment rubric: a source-reviewed SWI-Prolog direct or interdisciplinary match starts at 100, an explicitly reviewed non-match at 0, and unknown stays blank. These are planning utilities, not academic admission scores. You may override a score as a subjective assumption. Costs remain explicit scenario inputs; published tuition percentages, where available, can be applied as hypothetical funding. Self-funded is the default.</p> : <p className="spd-muted">{suggestedIds.length ? "Automatically shortlisted from Analyze Profile: reviewed requirements met first, then options needing review. This is not an award prediction or academic ranking." : "No non-rejected candidates matching your discovery preferences were found in the analyzed scope. You can explore custom or self-funded alternatives."} Only up to three suggested scholarships are prefilled. Costs remain your inputs; reviewed tuition percentages can be applied as a hypothetical scenario. Leave academic fit blank to compute financial-only rankings without invented scores.</p>}
    <form onSubmit={submit}>
      <fieldset disabled={loading} style={{border: 0, padding: 0, margin: 0}}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
        <label>Currency <input required maxLength={3} minLength={3} value={currency} onChange={(e) => { setCurrency(e.target.value.toUpperCase()); setBudget(""); setItems(xs => xs.map(o => ({...o, tuition: "", living: "", travel: "", insurance: "", other: "", prospective: ""}))); setResult(null); }}/></label>
        <label>Annual personal budget <input required type="number" min="0" step="0.01" value={budget} onChange={(e) => { setBudget(e.target.value); setResult(null); }}/></label>
        <label>Academic weight (0 to 1) <input disabled={financialOnly} type="number" min="0" max="1" step="0.05" value={weight} onChange={(e) => { setWeight(e.target.value); setResult(null); }}/></label>
      </div>
      <p className="spd-muted">Initial USD budget comes from your analyzed profile if provided. Changing currency clears monetary inputs; there is no automatic currency conversion.</p>
      <button type="button" onClick={() => { setItems(seedOptions()); setCurrency("USD"); setBudget(annualBudgetUsd); setResult(null); setError(""); }}>Reset to profile suggestions</button>
      {items.map((o, i) => <fieldset key={i} style={{ marginTop: 10, padding: 10, border: "1px solid var(--border-color, #555)" }}>
        <legend>Alternative {i + 1}</legend>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
          <label>{programmeMode ? "Catalogue programme / pathway (optional)" : "Catalog scholarship (optional)"} <select value={o.catalogId} onChange={(e) => {
            const id = e.target.value;
            update(i, id ? fromCatalog(id) : initial(`alternative-${i+1}`));
          }}><option value="">Custom / self-funded alternative</option>{catalog.map((item) => <option key={item.id} value={item.id}>{item.name} — {item.eligibility}</option>)}</select></label>
          {o.catalogId && <p className="spd-muted">Profile assessment: {catalogById.get(o.catalogId)?.eligibility ?? "Not evaluated"}. This does not certify an award.</p>}
          {o.catalogId && <p><strong>{catalogById.get(o.catalogId)?.name}</strong></p>}
          <label>Scenario ID / name <input required aria-label={`Alternative ${i+1} name`} value={o.id} onChange={(e) => update(i, { id: e.target.value })}/></label>
          {(["tuition", "living", "travel", "insurance", "other"] as const).map((field) => <label key={field}>{field} cost
            <input type="number" min="0" step="0.01" aria-label={`Alternative ${i+1} ${field}`} value={o[field]} onChange={(e) => update(i, { [field]: e.target.value })}/>
          </label>)}
          <label>{programmeMode ? "Field-alignment utility (0–100; editable)" : "Academic fit (0–100)"} <input type="number" min="0" max="100" step="0.1" placeholder="Unknown" value={o.academicFit} onChange={(e) => update(i, { academicFit: e.target.value })}/></label>
          {catalogById.get(o.catalogId)?.tuitionPolicy && <div><label><input type="checkbox" checked={!!o.useTuitionPolicy} onChange={e => update(i, {useTuitionPolicy:e.target.checked, prospective:"", awardStatus:"prospective", awardId:catalogById.get(o.catalogId)?.fundingId ?? o.catalogId, component:"tuition"})}/> Use published {catalogById.get(o.catalogId)?.tuitionPolicy?.percent}% tuition coverage as a hypothetical scenario (I confirm the programme and cycle match)</label><p className="spd-muted">{catalogById.get(o.catalogId)?.tuitionPolicy?.scope} · Sources: {catalogById.get(o.catalogId)?.tuitionPolicy?.sourceIds.join(", ")}. No stipend, award or eligibility is inferred.</p></div>}
          <label>Funding amount (optional) <input type="number" min="0" step="0.01" readOnly={!!o.useTuitionPolicy} value={amountFor(o)} onChange={(e) => update(i, { prospective: e.target.value })}/></label>
          {o.useTuitionPolicy && <p>Prospective tuition only; recalculates when tuition changes.</p>}
          {!o.useTuitionPolicy && o.prospective && <><label>Funding status <select value={o.awardStatus} onChange={(e) => update(i, { awardStatus: e.target.value as Option["awardStatus"] })}><option value="prospective">Prospective — hypothetical</option><option value="awarded">Awarded — user reported</option></select></label><label>Funding source ID <input required value={o.awardId} onChange={(e) => update(i, { awardId: e.target.value, component: officialComponent(e.target.value.trim()) ?? "tuition" })}/></label><label>Funding component <select value={o.component} disabled={officialComponent(o.awardId.trim()) !== null} onChange={(e) => update(i, { component: e.target.value })}>{["tuition", "living", "travel", "insurance", "other", "all"].map((c) => <option key={c} value={c}>{c}</option>)}</select></label></>}
        </div>
        {items.length > 2 && <button type="button" onClick={() => { setItems((xs) => xs.filter((_, n) => n !== i)); setResult(null); }}>Remove alternative</button>}
      </fieldset>)}
      <button type="button" disabled={items.length >= 20} onClick={() => { setItems((xs) => { let n = xs.length + 1; while (xs.some((o) => o.id === `alternative-${n}`)) n++; return [...xs, initial(`alternative-${n}`)]; }); setResult(null); }}>+ Add alternative</button>{" "}
      {financialOnly && <p className="spd-muted">Academic fit is missing for at least one option: only financial rankings will be shown. Enter all academic utilities to enable balanced ranking and weight sensitivity.</p>}
      <button type="submit" disabled={loading}>{loading ? "Comparing…" : "Compare & analyze sensitivity"}</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <div aria-live="polite">
      <p><strong>Rankings are not eligibility decisions.</strong> Financial score reflects the share of costs covered under your scenario, and academic fit is {programmeMode ? "a planning utility (reviewed field-match rubric or your override), not an admission score" : "user-entered"}.</p>
      {result.alternatives.filter((a) => a.omitted_cost_components.length > 0).map((a) => <p key={a.id} role="status">{a.id}: partial estimate — unknown costs: {a.omitted_cost_components.join(", ")}. Ranking is provisional.</p>)}
      {!result.same_declared_cost_scope && <p role="status"><strong>Different cost scopes:</strong> do not interpret these rankings as a like-for-like financial comparison.</p>}
      <label>Funding scenario <select value={view} onChange={(e) => setView(e.target.value as typeof view)}>
        <option value="current">Current — user-reported awarded funding only</option>
        <option value="hypothetical">Hypothetical — including prospective funding</option>
      </select></label>
      {(result.ranking_mode === "financial_only" ? ["financial"] : ["financial", "academic", "balanced", "custom"]).map((key) => <div key={key} style={{ marginTop: 12 }}>
        <h4>{key[0].toUpperCase()+key.slice(1)} ranking</h4>
        <ol>{(view === "current" ? result.rankings_current_awards : result.rankings_hypothetical_prospective)[key].map((r) => <li key={r.id}>
          <strong>{catalogById.get(items.find((o) => o.id.trim() === r.id)?.catalogId ?? "")?.name ?? r.id}</strong>{(() => { const choice = catalogById.get(items.find((o) => o.id.trim() === r.id)?.catalogId ?? ""); return choice ? ` (${choice.eligibility})` : ""; })()}: {r.score.toFixed(2)}/100 · gap {r.remaining_gap} {result.currency} · financial {r.financial_score.toFixed(2)} · academic {r.academic_score === null ? "not scored" : r.academic_score.toFixed(2)}
        </li>)}</ol>
      </div>)}
      {result.ranking_mode !== "financial_only" && <>
      <h4>Non-dominated alternatives (Pareto frontier)</h4>
      <p>{(view === "current" ? result.pareto_current_awards : result.pareto_hypothetical_prospective).join(", ")}. An option is omitted only when another has at least as high user-rated academic fit and no greater funding gap, with one strictly better dimension.</p>
      <h4>Sensitivity — {view === "current" ? "current funding" : "hypothetical funding"}</h4>
      <p>{winnerChanges ? "The preferred alternative changes as the academic weight changes." : "The leading alternative stays the same across the tested weights."}</p>
      <div style={{ overflowX: "auto" }}><table><thead><tr><th>Academic weight</th><th>Leading option(s)</th></tr></thead><tbody>
        {sensitivity?.map((point) => <tr key={point.academic_weight}><td>{point.academic_weight.toFixed(1)}</td><td>{point.winner_ids.join(", ")}</td></tr>)}
      </tbody></table></div>
      </>}
      <ul>{result.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
    </div>}
  </section>;
}
