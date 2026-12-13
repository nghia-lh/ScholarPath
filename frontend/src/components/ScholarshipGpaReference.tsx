import { useEffect, useMemo, useState } from "react";
import GpaScalePreview from "./GpaScalePreview";

type CatalogItem = {
  id: string;
  name: string;
  country: string | null;
  has_reviewed_gpa_reference: boolean;
  reviewed_cycles: string[];
  reference_status: string;
};
type CatalogResponse = { catalog_count: number; scholarships: CatalogItem[] };
type GpaResult = {
  scholarship_id: string;
  scholarship_name?: string;
  status: string;
  original_gpa: number;
  original_scale: number;
  converted_gpa: number | null;
  eligibility_status: null;
  original_scale_threshold?: number;
  target_minimum_gpa?: number;
  target_gpa_scale?: number;
  academic_cycle?: string | null;
  available_cycles?: string[];
  available_pass_marks?: number[];
  reference_previews?: {academic_cycle:string;qualification_type:string;source_url:string;target_minimum_gpa:number;target_gpa_scale:number;rows:{scale:number;pass_mark:number;minimum_gpa:number}[]}[];
  source_url?: string | null;
  method?: string;
  note: string;
};
type Props = { grade: string; maximumGrade: string; fixedScholarshipId?: string; initialPassMark?: string; initialQualification?: string; initialIntake?: string; onEditGpaDetails?: () => void };
const API = "http://127.0.0.1:8000";

export default function ScholarshipGpaReference({ grade, maximumGrade, fixedScholarshipId, initialPassMark = "", initialQualification = "", initialIntake = "", onEditGpaDetails }: Props) {
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [catalogError, setCatalogError] = useState("");
  const [chosenId, setScholarshipId] = useState("");
  const scholarshipId = fixedScholarshipId || chosenId;
  const [passMark, setPassMark] = useState(initialPassMark);
  const [qualification, setQualification] = useState(initialQualification);
  const [cycle, setCycle] = useState("");
  // In scholarship results use the analyzed facts, not a second editable profile.
  const actualPassMark = fixedScholarshipId ? initialPassMark : passMark;
  const actualQualification = fixedScholarshipId ? initialQualification : qualification;
  const actualCycle = fixedScholarshipId === "griffith_international_academic_merit" && initialIntake ?
    (/^(2026|2027)-T[123]$/.test(initialIntake) ? "2026-2027" : "unreviewed_intake") : cycle;
  const [result, setResult] = useState<GpaResult | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API}/api/grades/scholarships`, { signal: controller.signal })
      .then(async (r) => {
        if (!r.ok) throw new Error("Cannot load scholarship GPA registry");
        return (await r.json()) as CatalogResponse;
      })
      .then((data) => { if (!controller.signal.aborted) setCatalog(data.scholarships); })
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setCatalogError(e instanceof Error ? e.message : "Catalog unavailable");
      });
    return () => controller.abort();
  }, []);

  const selected = useMemo(() => catalog.find((item) => item.id === scholarshipId), [catalog, scholarshipId]);
  useEffect(() => { setResult(null); }, [maximumGrade, scholarshipId, qualification]);
  useEffect(() => { setCycle(""); }, [scholarshipId]);

  useEffect(() => {
    const gpa = Number(grade);
    const scale = Number(maximumGrade);
    if (!scholarshipId || grade.trim() === "" || ![4, 10, 100].includes(scale) ||
      !Number.isFinite(gpa) || gpa < 0 || gpa > scale) {
      setResult(null); setLoading(false); setError(""); return;
    }
    const controller = new AbortController();
    setLoading(true); setResult(null); setError("");
    fetch(`${API}/api/grades/scholarship-reference`, {
      method: "POST", signal: controller.signal,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scholarship_id: scholarshipId,
        original_gpa: gpa,
        original_scale: scale,
        minimum_passing_grade: actualPassMark === "" ? null : Number(actualPassMark),
        qualification_type: actualQualification || null,
        academic_cycle: actualCycle || null,
      }),
    })
      .then(async (r) => {
        if (!r.ok) throw new Error("GPA reference request failed");
        return (await r.json()) as GpaResult;
      })
      .then((data) => { if (!controller.signal.aborted) setResult(data); })
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Reference unavailable");
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [grade, maximumGrade, scholarshipId, actualQualification, actualPassMark, actualCycle]);

  return (
    <section aria-label="Scholarship GPA comparison" style={{ border: "1px solid var(--border-color, #596273)", borderRadius: 12, padding: 16, marginTop: 12 }}>
      <h3 style={{ marginTop: 0 }}>Scholarship GPA comparison</h3>
      <p style={{ fontSize: 13, opacity: 0.85 }}>
        Your recorded GPA is reused. An official equivalence is shown only where a verified reference exists; this lookup does not decide eligibility.
      </p>
      {catalogError && <p role="alert">{catalogError}</p>}
      {!fixedScholarshipId && <label style={{ display: "block", marginBottom: 12 }}>
        <span style={{ display: "block" }}>Scholarship ({catalog.length} available)</span>
        <select value={scholarshipId} onChange={(e) => setScholarshipId(e.target.value)}>
          <option value="">Select scholarship</option>
          {catalog.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name} — {item.country || "Multiple countries"}{item.has_reviewed_gpa_reference ? " (official GPA reference)" : " (review needed)"}
            </option>
          ))}
        </select>
      </label>}
      {selected && (
        <>
          <p style={{ fontSize: 13 }}>
            <strong>Reference coverage:</strong>{" "}
            {selected.has_reviewed_gpa_reference ? "Official comparison available for specific qualifications/cycles" : "Not yet verified for this scholarship"}
          </p>
          {!fixedScholarshipId && <>
          <label style={{ display: "block", marginBottom: 12 }}>
            <span style={{ display: "block" }}>Education and study completed</span>
            <select value={qualification} onChange={(e) => setQualification(e.target.value)}>
              <option value="">Not specified / other study</option>
              <option value="tertiary">College / university — recognised Bachelor or higher, or at least one recognised full-time graded year</option>
              <option value="secondary">High school</option>
            </select>
          </label>
          {selected.reviewed_cycles.length > 0 && (
            <label style={{ display: "block", marginBottom: 12 }}>
              <span style={{ display: "block" }}>Scholarship cycle</span>
              <select value={cycle} onChange={(e) => setCycle(e.target.value)}>
                <option value="">Automatically use sole reviewed cycle</option>
                {selected.reviewed_cycles.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </label>
          )}
          <label style={{ display: "block", marginBottom: 12 }}>
            <span style={{ display: "block" }}>Minimum passing grade in your institution</span>
            <input type="number" min="0" max={maximumGrade} step="any" value={passMark}
              placeholder="Leave blank if unknown" onChange={(e) => setPassMark(e.target.value)} />
            <small style={{ display: "block", opacity: 0.8 }}>Use your official grading policy, not a guessed pass mark.</small>
          </label>
          </>}
          <p><strong>Original GPA:</strong> {grade || "Not provided"}/{maximumGrade}</p>
          <GpaScalePreview grade={grade} scale={maximumGrade}/>
          {fixedScholarshipId && selected.has_reviewed_gpa_reference && <p style={{ fontSize: 13 }}>
            Recorded study basis: {actualQualification === "tertiary" ? "College / university (recognised completed study)" : actualQualification === "secondary" ? "High school" : "Not established"} · Minimum passing grade: {actualPassMark || "Not specified"}.
            {initialIntake ? ` Intake: ${initialIntake}.` : " No intake specified; any displayed table is a reference only."}
          </p>}
          {selected.id === "griffith_international_academic_merit" && selected.has_reviewed_gpa_reference && <p style={{ fontSize: 13 }}>
            Griffith's official table applies to a recognised completed Bachelor's degree or higher, or at least one year of recognised full-time graded tertiary study. It publishes equivalent minimum grades, not a conversion formula.
          </p>}
          {selected.has_reviewed_gpa_reference && (!actualQualification || actualPassMark === "") && <p>
            The official comparison may need more information about your studies or grading scale. Leave unknown facts blank.
            {fixedScholarshipId && onEditGpaDetails && <> <button type="button" onClick={onEditGpaDetails}>Edit GPA details in My Profile</button></>}
          </p>}
          {![4,10,100].includes(Number(maximumGrade)) && <p>This reference tool covers the 4.0, 10.0 and 100 scales only. Direct Prolog checks on other recorded scales are separate.</p>}
          {loading && <p role="status">Checking source-backed GPA reference…</p>}
          {error && <p role="alert">{error}</p>}
          {result && <div aria-live="polite">
            {result.status === "official_threshold_available" ? (
              <p><strong>Official equivalent threshold:</strong> {result.original_scale_threshold}/{maximumGrade}
                {" ↔ "}{result.target_minimum_gpa}/{result.target_gpa_scale} (scholarship threshold).
              </p>
            ) : result.converted_gpa !== null ? (
              <p><strong>Official converted GPA:</strong> {result.converted_gpa}/{result.target_gpa_scale}</p>
            ) : (
              <p><strong>Official equivalence not established:</strong> {result.note}</p>
            )}
            {result.reference_previews?.map((preview,i)=><div key={i}>
              <p><strong>Conditional reference — {preview.qualification_type}, {preview.academic_cycle}</strong>. Published minimum grades for the stated study basis.</p>
              {preview.rows.length>0 && <table aria-label="Published conditional GPA thresholds"><thead><tr><th>Official pass mark</th><th>Minimum on original scale</th><th>Target threshold</th></tr></thead><tbody>{preview.rows.map(row=><tr key={row.pass_mark}><td>{row.pass_mark}/{row.scale}</td><td>{row.minimum_gpa}/{row.scale}</td><td>{preview.target_minimum_gpa}/{preview.target_gpa_scale}</td></tr>)}</tbody></table>}
              <a href={preview.source_url} target="_blank" rel="noopener noreferrer">Official reference table</a>
            </div>)}
            {result.available_pass_marks && result.available_pass_marks.length > 0 && (
              <p style={{ fontSize: 13 }}>Published pass marks: {result.available_pass_marks.join(", ")}</p>
            )}
            {result.status === "official_threshold_available" && <p style={{ fontSize: 13 }}>
              This is a published minimum equivalence, <strong>not your exact converted GPA</strong>.
            </p>}
            {result.source_url && <p><a href={result.source_url} target="_blank" rel="noopener noreferrer">
              Official source ({result.academic_cycle})
            </a></p>}
            <p style={{ fontSize: 13, opacity: 0.8 }}>This tool does not decide scholarship eligibility; SWI-Prolog applies verified requirements.</p>
          </div>}
        </>
      )}
    </section>
  );
}
