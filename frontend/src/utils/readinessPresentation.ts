/** Presentation only: all score statuses are returned by SWI-Prolog. */
export function previewCourse<T extends {code:string}>(selected:string, choices:T[]):string {
  // An example is not a selection. Never guess among multiple courses.
  return !selected && choices.length === 1 && choices[0].code !== 'maastricht_hdt' ? choices[0].code : '';
}
export type ScoreNode = {field:string;certificate?:string|null;actual?:unknown;expected?:unknown;status:string;children?:ScoreNode[]};
export function scoreRows(conditions:ScoreNode[]):ScoreNode[] {
  return conditions.flatMap(row=>row.children?.length ? scoreRows(row.children) : /^language_report_\d+_(score|listening|reading|writing|speaking)$/.test(row.field) ? [row] : []);
}
export const entryFactFields = new Set(['meets_programme_entry_requirements','meets_deakin_excellence_programme_entry_requirements','has_maastricht_2027_met_specific_programme_admission_requirements']);
export function hasDeclaredEntryMet(conditions:ScoreNode[]):boolean {
  return conditions.some(row=>entryFactFields.has(row.field) && row.actual===true || hasDeclaredEntryMet(row.children??[]));
}

/** Preserve the engine's partial operand rather than displaying an exact total. */
export function observedCreditLabel(row: { actual_is_lower_bound?: boolean; observed_lower_bound?: unknown }): string | undefined {
  if (row.actual_is_lower_bound !== true) return undefined;
  const n = row.observed_lower_bound;
  return typeof n === 'number' && Number.isFinite(n) && n >= 0
    ? `At least ${n} (declared subtotal; exact total unknown)`
    : 'Declared subtotal unavailable; exact total unknown';
}
