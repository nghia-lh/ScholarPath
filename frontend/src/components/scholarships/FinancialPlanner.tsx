import { useState, type FormEvent } from "react";

const API_URL = "http://127.0.0.1:8000";
type Component = "all" | "tuition" | "living" | "travel" | "insurance" | "other";
type FundingStatus = "awarded" | "prospective";
type FundingInput = {
  id: string;
  amount: string;
  status: FundingStatus;
  component: Component;
};
type Scenario = {
  remaining_gap: string;
  remaining_after_awards: string;
  personal_budget_used: string;
  awards: Array<{ id: string; applied: string; unused: string }>;
};
type FundingResult = {
  currency: string;
  total_cost: string;
  omitted_cost_components: string[];
  stacking_assumption: string;
  current_awards_user_reported: Scenario;
  hypothetical_including_prospective_awards: Scenario;
  warnings: string[];
};

const COMPONENTS: Component[] = ["all", "tuition", "living", "travel", "insurance", "other"];
const COST_COMPONENTS = COMPONENTS.filter((item) => item !== "all");
const TUITION_ONLY = new Set([
  "bristol_think_big_scholarship",
  "bristol_think_big_research_masters",
  "griffith_international_academic_merit",
  "griffith_vice_chancellor_international",
]);
const RESEARCH_COMPONENTS: Record<string, Component> = {
  monash_graduate_scholarship: "living",
  monash_international_tuition_scholarship: "tuition",
  griffith_guprs: "living",
  griffith_guiprs: "tuition",
};
export const officialComponent = (id: string): Component | null =>
  RESEARCH_COMPONENTS[id] ?? (TUITION_ONLY.has(id) ? "tuition" : null);
const EMPTY_COSTS = { tuition: "", living: "", travel: "", insurance: "", other: "" };

/** Arithmetic only. Never grants eligibility or funding. */
export default function FinancialPlanner({ scholarshipId, annualBudgetUsd = "" }: { scholarshipId: string; annualBudgetUsd?: string }) {
  const [currency, setCurrency] = useState("USD");
  const [costs, setCosts] = useState(EMPTY_COSTS);
  const [budget, setBudget] = useState(annualBudgetUsd);
  const [funding, setFunding] = useState<FundingInput[]>([
    { id: scholarshipId, amount: "", status: "prospective", component: officialComponent(scholarshipId) ?? "all" },
  ]);
  const [stacking, setStacking] = useState<"unverified" | "assume_permitted">("unverified");
  const [result, setResult] = useState<FundingResult | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  function updateFunding(index: number, patch: Partial<FundingInput>) {
    setFunding((items) => items.map((item, i) => i === index ? { ...item, ...patch } : item));
    setResult(null);
  }

  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (budget.trim() === "") { setError("Enter your annual budget, or 0 if known to be zero."); return; }
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const entries = funding.filter((offer) => offer.amount.trim() !== "");
      const response = await fetch(`${API_URL}/api/verified/financial-feasibility`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          currency,
          costs: Object.fromEntries(Object.entries(costs).filter(([, value]) => value.trim() !== "")),
          personal_budget: budget,
          funding: entries.map((offer) => ({
            ...offer, amount: offer.amount,
          })),
          stacking_assumption: stacking,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not calculate finances");
      setResult(data as FundingResult);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Financial calculation unavailable");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section aria-label="Financial feasibility calculator" style={{ borderTop: "1px solid var(--border-color, #555)", paddingTop: 16, marginTop: 18 }}>
      <h3>Financial feasibility — user-entered scenario</h3>
      <p className="spd-muted">Enter costs and funding amounts for the <strong>same one-year study period and currency</strong>. Leave unknown costs blank; enter 0 only for a known zero cost. The initial USD annual budget uses the analyzed profile if available. Changing currency clears monetary inputs; there is no automatic currency conversion. Figures are not inferred from scholarship descriptions. Awarded means you report having received an award; ScholarPath does not verify it.</p>
      <form onSubmit={calculate}>
        <fieldset disabled={loading} style={{border: 0, padding: 0, margin: 0}}>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: 10 }}>
          <label>Currency (ISO)
            <input aria-label="Currency" required maxLength={3} minLength={3} value={currency} onChange={(e) => { setCurrency(e.target.value.toUpperCase()); setCosts(EMPTY_COSTS); setBudget(""); setFunding(xs => xs.map(o => ({...o, amount: ""}))); setResult(null); }} />
          </label>
          {COST_COMPONENTS.map((component) => (
            <label key={component}>{component[0].toUpperCase() + component.slice(1)} cost
              <input type="number" min="0" step="0.01" placeholder="Unknown" value={costs[component as keyof typeof costs]}
                onChange={(e) => { setCosts((old) => ({ ...old, [component]: e.target.value })); setResult(null); }}/>
            </label>
          ))}
          <label>Annual personal budget
            <input required type="number" min="0" step="0.01" placeholder="0" value={budget}
              onChange={(e) => { setBudget(e.target.value); setResult(null); }}/>
          </label>
        </div>
        <h4>Possible funding sources</h4>
        {funding.map((offer, index) => (
          <div key={index} style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
            <label>Source name / ID
              <input aria-label={`Source ${index + 1} ID`} value={offer.id} onChange={(e) => updateFunding(index, { id: e.target.value, component: officialComponent(e.target.value) ?? "all" })}/>
            </label>
            <label>Amount
              <input aria-label={`Source ${index + 1} amount`} type="number" min="0" step="0.01" placeholder="Not entered"
                value={offer.amount} onChange={(e) => updateFunding(index, { amount: e.target.value })}/>
            </label>
            <label>Status
              <select value={offer.status} onChange={(e) => updateFunding(index, { status: e.target.value as FundingStatus })}>
                <option value="prospective">Prospective — hypothetical only</option>
                <option value="awarded">Awarded — user reported</option>
              </select>
            </label>
            <label>May pay
              <select value={offer.component} onChange={(e) => updateFunding(index, { component: e.target.value as Component })} disabled={officialComponent(offer.id) !== null}>
                {COMPONENTS.map((item) => <option key={item} value={item}>{item === "all" ? "Any cost (assumed)" : item}</option>)}
              </select>
            </label>
            {funding.length > 1 && <button type="button" onClick={() => { setFunding((items) => items.filter((_, i) => i !== index)); setResult(null); }}>Remove</button>}
          </div>
        ))}
        <button type="button" disabled={funding.length >= 30} onClick={() => { setFunding((items) => { let n = items.length + 1; while (items.some(item => item.id.trim() === `other-source-${n}`)) n++; return [...items, { id: `other-source-${n}`, amount: "", status: "prospective", component: "all" }]; }); setResult(null); }}>+ Add funding source</button>
        <label style={{ display: "block", marginTop: 12 }}>Award combination policy
          <select value={stacking} onChange={(e) => { setStacking(e.target.value as typeof stacking); setResult(null); }}>
            <option value="unverified">Unknown: count at most one award</option>
            <option value="assume_permitted">What-if only: assume stacking permitted (not verified)</option>
          </select>
        </label>
        <p className="spd-muted">Scholarships may prohibit combining awards. Griffith GUPRS is a living-cost stipend and does not pay tuition; GUIPRS is a tuition fee offset and does not provide a living stipend (its ancillary insurance/fee benefits are described separately). Enter amounts for the same declared study period. Griffith Academic Merit, Vice Chancellor, and Bristol Think Big are tuition-only; Bristol does not permit combining University-funded tuition discounts; official Academic Merit terms do not allow adding the 20% benefit on top of a higher Griffith award. NUS Science & Technology prohibits concurrent awards; NUS International and ASEAN require prior university approval. The MOE Tuition Grant is a separate requirement for receiving these NUS scholarships. The second option is hypothetical for other unverified combinations, not official permission.</p>
        <button type="submit" disabled={loading}>{loading ? "Calculating…" : "Calculate funding gap"}</button>
        </fieldset>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && (
        <div aria-live="polite">
          <p><strong>Declared cost total:</strong> {result.total_cost} {result.currency}</p>
          {result.omitted_cost_components.length > 0 && <p role="status">Partial estimate — unknown costs: {result.omitted_cost_components.join(", ")}. Gaps below exclude them.</p>}
          <p><strong>Gap using only user-reported awarded funding:</strong> {result.current_awards_user_reported.remaining_gap} {result.currency}</p>
          <p><strong>Hypothetical gap including prospective funding:</strong> {result.hypothetical_including_prospective_awards.remaining_gap} {result.currency}</p>
          <p className="spd-muted">This is financial arithmetic on your declared amounts, not a Prolog eligibility result, admission decision, or guaranteed scholarship.</p>
          <ul>{result.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
        </div>
      )}
    </section>
  );
}
