import { useState, type ReactNode } from "react";
import EligibilityTree, { formatField, type EligibilityCondition } from "../EligibilityTree";
import { entryFactFields } from "../../utils/readinessPresentation";
import { answerValue, inlineFieldFor, rootProgress, guidedLeaves, type Answer } from "../../utils/guidedEligibility";

type Props = { id: string; conditions: EligibilityCondition[]; onApply: (answers: Record<string, Answer>) => Promise<void>; onProfile: (field: string) => void; onDetailedInputs: () => void };

export default function GuidedEligibility({id, conditions, onApply, onProfile, onDetailedInputs}: Props) {
  const [draft, setDraft] = useState<Record<string, Answer>>({});
  const [busy,setBusy] = useState(false);
  const progress = rootProgress(conditions);
  const dirty = Object.keys(draft).length > 0;
  function renderInput(row: EligibilityCondition) {
    if (row.profile_input_field === "academic_history") return <button type="button" className="sp-guided-link" onClick={()=>onProfile("academic_history")}>Review the academic facts used by Prolog →</button>;
    if (row.profile_input_field === "date_of_birth") return <button type="button" className="sp-guided-link" onClick={onDetailedInputs}>Review the declared birth date →</button>;
    if (!inlineFieldFor(id,row.field) || typeof row.expected !== "boolean" || row.operator !== "equals") return null;
    const initial = answerValue(row.actual);
    const value = Object.hasOwn(draft,row.field) ? draft[row.field] : initial;
    return <label className="sp-inline-answer" key={row.field}>
      <span>{formatField(row.field)}</span>
      <select aria-label={`Answer: ${formatField(row.field)}`} value={value} disabled={busy} onChange={e=>{
        const next = e.target.value as Answer;
        setDraft(previous=>{const updated={...previous}; if(next===initial) delete updated[row.field]; else updated[row.field]=next;return updated;});
      }}><option value="">Not sure / unknown</option><option value="yes">{entryFactFields.has(row.field) ? "Yes — all entry conditions independently known" : "Yes"}</option><option value="no">No</option></select>
      {entryFactFields.has(row.field) && <small>Do not infer full entry from GPA or IELTS alone. Use Unknown unless you independently know the academic and English requirements are both met.</small>}
    </label>;
  }
  function nestedInputs(row: EligibilityCondition): ReactNode[] {
    const seen = new Set<string>();
    return guidedLeaves(row).flatMap(leaf=>{
      if (seen.has(leaf.field)) return [];
      seen.add(leaf.field);
      const input=renderInput(leaf); return input?[input]:[];
    });
  }
  function editor(row: EligibilityCondition) {
    if(row.children?.length) {
      const inputs=nestedInputs(row);
      return inputs.length?<details className="sp-nested-answers"><summary>Answer facts in this rule group</summary><p>Alternatives and exceptions are evaluated by Prolog. You do not need to satisfy every branch.</p>{inputs}</details>:row.status!=="satisfied"?<button type="button" className="sp-guided-link" onClick={onDetailedInputs}>Open relevant inputs →</button>:null;
    }
    const input=renderInput(row);
    if(input)return input;
    if(row.status === "satisfied")return null;
    const general=["degree_level","nationality","is_full_time_study","gpa","gpa_scale","ielts","toefl","language_certificates"].includes(row.field);
    return <button type="button" className="sp-guided-link" onClick={general?()=>onProfile(row.field):onDetailedInputs}>{general?"Edit academic profile →":"Open relevant inputs →"}</button>;
  }
  return <div className="sp-guided-eligibility">
    <div className="sp-progress-panel">
      <div className="sp-progress-heading"><div><small>YOUR REVIEWED REQUIREMENTS</small><h4>{progress.met}/{progress.total} checks met</h4></div><span className="sp-prolog-tag">SWI-Prolog</span></div>
      <div className="sp-progress-track" role="img" aria-label={`${progress.met} met, ${progress.unknown} need review, ${progress.failed} not met`}>
        {([['met',progress.met],['unknown',progress.unknown],['failed',progress.failed]] as const).map(([status,n])=><span key={status} className={`sp-progress-${status}`} style={{width:`${progress.total?n/progress.total*100:0}%`}}/>)}
      </div>
      <div className="sp-progress-stats"><span className="sp-stat-met">✓ {progress.met} Met</span><span className="sp-stat-unknown">? {progress.unknown} Need review</span><span className="sp-stat-failed">× {progress.failed} Not met</span></div>
      <p>Counts are reviewed checks or rule groups, not a scholarship probability.</p>
    </div>
    <div className="sp-guided-next"><strong>{progress.failed ? "Review the red checks first" : progress.unknown ? "Complete the yellow checks" : "Review or update your answers"}</strong><p>Answer only facts you know. Use Unknown if you are unsure. Changes do not affect eligibility until Prolog runs again.</p></div>
    {dirty && <div className="sp-pending-note" role="status">Unsaved answers · the badges show your last analyzed profile.</div>}
    <EligibilityTree title="Documented eligibility conditions" compact conditions={conditions} renderEditor={editor}/>
    <div className="sp-recheck-bar"><button type="button" className="sp-recheck-button" disabled={!dirty||busy} onClick={async()=>{setBusy(true);try{await onApply(draft);}finally{setBusy(false);}}}>{busy?"Re-evaluating…":"Re-evaluate with Prolog"}</button><button type="button" disabled={!dirty||busy} className="sp-guided-link" onClick={()=>setDraft({})}>Discard changes</button><small>{dirty?`${Object.keys(draft).length} edited answer(s)`:"Edit an answer to run again"}</small></div>
  </div>;
}
