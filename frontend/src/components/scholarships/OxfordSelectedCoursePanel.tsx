import { useRef, useState, type FormEvent } from "react";

/** One actual student-chosen 2027/28 Oxford course, not a what-if scenario. */
const COURSE_OPTIONS = [
  { code: "RD_CN1", title: "DPhil Computer Science", degree: "phd", deadline: "2 Dec 2026" },
  { code: "TM_MF1", title: "MSc Advanced Computer Science", degree: "master_coursework", deadline: "6 Jan 2027" },
  { code: "TM_FB1", title: "MSc Social Data Science", degree: "master_coursework", deadline: "7 Jan 2027" },
  { code: "RD_SJ1", title: "DPhil Information, Communication and the Social Sciences", degree: "phd", deadline: "7 Jan 2027" },
] as const;

type Answer = "" | "yes" | "no";
type UnknownFact = { field: string; input_state: string; condition_status: string };
type ConditionalFunding = {
  scope: "if_clarendon_awarded_full_time_2027_28_selected_course";
  award_confirmed: false;
  funding_award_outcome: "not_evaluated";
  course_fees: "full_coverage_if_awarded";
  course_fee_status: "home_and_overseas";
  living_costs: "annual_grant_at_least_ukri_minimum_if_awarded";
  living_grant_amount_gbp_2027_28: null;
  living_grant_amount_verified_for_2027_28: false;
  duration: "normally_period_of_course_fee_liability";
  continuation_charges: "not_covered";
  award_selection: "not_evaluated";
  official_source_url: string;
};
type Assessment = {
  conditional_funding?: ConditionalFunding | null;
  initial_conditions_status: "satisfied" | "violated" | "unknown";
  overall_scholarship_eligibility: "unknown";
  admission_eligibility: "not_evaluated";
  award_selection: "not_evaluated";
  reasoning_engine?: string;
  reason?: string;
  selected_course_code?: string;
  entry_cycle?: string;
  course_title?: string;
  course_funding_deadline?: string;
  prolog_unresolved_inputs?: UnknownFact[];
};

const FOLLOW_UP_LABELS: Record<string, string> = {
  degree_level: "Target degree level",
  has_deferred_graduate_offer: "Whether you hold a deferred Oxford graduate offer",
  is_continuing_same_degree: "Whether you are continuing the same Oxford degree",
  oxford_application_submitted_at: "Actual application submission date/time",
};

function booleanAnswer(value: Answer): boolean | null {
  return value === "" ? null : value === "yes";
}

export default function OxfordSelectedCoursePanel() {
  const [courseCode, setCourseCode] = useState<string>(COURSE_OPTIONS[0].code);
  const [submission, setSubmission] = useState("");
  const [deferred, setDeferred] = useState<Answer>("");
  const [continuing, setContinuing] = useState<Answer>("");
  const [result, setResult] = useState<Assessment | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const requestSequence = useRef(0);
  function invalidate() { requestSequence.current += 1; setResult(null); setError(""); setLoading(false); }
  const chosen = COURSE_OPTIONS.find((option) => option.code === courseCode) ?? COURSE_OPTIONS[0];

  async function assess(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const requestId = ++requestSequence.current;
    setResult(null);
    setError("");
    setLoading(true);
    try {
      // The date is an actual applicant-provided timestamp, NEVER the current date.
      const submittedAt = submission ? new Date(submission).toISOString() : null;
      const response = await fetch("http://127.0.0.1:8000/api/verified/oxford-selected-course-initial", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ profile: {
          oxford_entry_cycle: "2027/28",
          preferred_course_code: courseCode,
          degree_level: chosen.degree,
          oxford_application_submitted_at: submittedAt,
          has_deferred_graduate_offer: booleanAnswer(deferred),
          is_continuing_same_degree: booleanAnswer(continuing),
        } }),
      });
      if (!response.ok) throw new Error(response.status === 503
        ? "SWI-Prolog is unavailable. No substitute eligibility decision was made."
        : `Oxford assessment unavailable (HTTP ${response.status}).`);
      const body: Assessment = await response.json();
      if (body.selected_course_code !== courseCode
          || body.entry_cycle !== "2027/28"
          || body.overall_scholarship_eligibility !== "unknown"
          || body.admission_eligibility !== "not_evaluated"
          || body.award_selection !== "not_evaluated"
          || !["satisfied", "violated", "unknown"].includes(body.initial_conditions_status)
          || (body.conditional_funding && (body.conditional_funding.award_confirmed !== false
            || body.conditional_funding.funding_award_outcome !== "not_evaluated"
            || body.conditional_funding.living_grant_amount_gbp_2027_28 !== null
            || body.conditional_funding.living_grant_amount_verified_for_2027_28 !== false
            || body.conditional_funding.course_fees !== "full_coverage_if_awarded"
            || body.conditional_funding.award_selection !== "not_evaluated"
            || body.conditional_funding.scope !== "if_clarendon_awarded_full_time_2027_28_selected_course"))
          || (body.initial_conditions_status !== "unknown" && body.reasoning_engine !== "swi_prolog")) {
        throw new Error("Unexpected assessment scope: scholarship eligibility remains unpublished.");
      }
      if (requestSequence.current === requestId) setResult(body);
    } catch (cause) {
      if (requestSequence.current === requestId) setError(cause instanceof Error ? cause.message : "Oxford assessment failed.");
    } finally {
      if (requestSequence.current === requestId) setLoading(false);
    }
  }

  const inputStyle = { width: "100%", marginTop: 5, padding: "8px", borderRadius: 6 };
  return (
    <div className="spd-unverified" aria-label="Oxford selected-course Prolog screening" data-testid="oxford-selected-course-panel">
      <strong>Oxford 2027/28 — selected-course screening</strong>
      <p>Evaluate one course's published initial conditions using SWI-Prolog. This is not admission, overall Clarendon eligibility or a scholarship award.</p>
      <form onSubmit={assess}>
        <label>Actual chosen course
          <select style={inputStyle} value={courseCode} onChange={(event) => { setCourseCode(event.target.value); invalidate(); }}>
            {COURSE_OPTIONS.map((course) => <option key={course.code} value={course.code}>{course.title}</option>)}
          </select>
        </label>
        <p>Verified funding deadline: <strong>{chosen.deadline}, 12:00 UK time</strong>. Historical deadline closure alone does not imply ineligibility.</p>
        <label>Actual application submission (your local time; leave empty if unknown)
          <input type="datetime-local" style={inputStyle} value={submission} onChange={(event) => {setSubmission(event.target.value); invalidate();}} />
        </label>
        <label>Do you hold a deferred Oxford graduate offer?
          <select style={inputStyle} value={deferred} onChange={(event) => {setDeferred(event.target.value as Answer); invalidate();}}>
            <option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option>
          </select>
        </label>
        <label>Are you continuing the same Oxford degree next year?
          <select style={inputStyle} value={continuing} onChange={(event) => {setContinuing(event.target.value as Answer); invalidate();}}>
            <option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option>
          </select>
        </label>
        <button type="submit" className="spd-detail-button" disabled={loading} style={{marginTop: 12}}>
          {loading ? "Evaluating with Prolog…" : "Evaluate selected course"}
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && <div aria-live="polite" data-testid="oxford-selected-course-result">
        <p><strong>Verified initial conditions:</strong> {result.initial_conditions_status.toUpperCase()}</p>
        <p><strong>Overall scholarship eligibility:</strong> UNKNOWN (not released)</p>
        <p><strong>Admission / award selection:</strong> Not evaluated</p>
        {result.conditional_funding && <section aria-label="Clarendon conditional funding, not an award" style={{borderTop: "1px solid currentColor", marginTop: 12}}>
          <p><strong>Funding if awarded (NOT guaranteed)</strong></p>
          <p>Course fees: fully covered for Home and Overseas fee statuses.</p>
          <p>Living grant: at least the applicable UKRI minimum for a full-time award holder; the 2027/28 amount is not confirmed here.</p>
          <p>Duration: normally the period of fee liability. Continuation charges are not covered; any extension is discretionary.</p>
          <p><strong>Scholarship award: Not evaluated.</strong> These are published award benefits, not money already offered to you.</p>
          <p><a href={result.conditional_funding.official_source_url} target="_blank" rel="noreferrer">Official Oxford funding terms</a></p>
        </section>}
        {result.initial_conditions_status !== "unknown" && <p>Reasoning engine: SWI-Prolog</p>}
        {result.prolog_unresolved_inputs?.length ? <div>
          <strong>Provide these missing facts:</strong>
          <ul>{result.prolog_unresolved_inputs.map((item) =>
            <li key={item.field}>{FOLLOW_UP_LABELS[item.field] ?? item.field}: {item.input_state.replaceAll("_", " ")}</li>
          )}</ul>
        </div> : null}
        <p>Sources: <a href="https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants" target="_blank" rel="noreferrer">Oxford Clarendon official guidance</a>.</p>
      </div>}
    </div>
  );
}
