import type { ReactNode } from "react";
import "./EligibilityTree.css";
import { conditionDeltas } from "../utils/profileComparison";
import { observedCreditLabel } from "../utils/readinessPresentation";
import "./EligibilityTree.extra.css";

export type EligibilityStatus = "satisfied" | "violated" | "unknown";

export type EligibilityCondition = {
  field: string;
  certificate?: string | null;
  operator?: string;
  expected?: unknown;
  actual?: unknown;
  actual_is_lower_bound?: boolean;
  profile_input_field?: "academic_history" | "date_of_birth";
  observed_lower_bound?: unknown;
  status: EligibilityStatus;
  source_ids?: string[];
  note?: string | null;
  children?: EligibilityCondition[];
  count?: number;
  minimum?: number;
  k?: number;
  reason?: string | null;
  applicability?: "applies" | "not_applicable" | "unknown";
};

type Props = {
  conditions: EligibilityCondition[];
  title?: string;
  compact?: boolean;
  renderEditor?: (row: EligibilityCondition) => ReactNode;
};

const STATUS_LABEL: Record<EligibilityStatus, string> = {
  satisfied: "Met",
  violated: "Not met",
  unknown: "Needs review",
};

function normalizeStatus(value: unknown): EligibilityStatus {
  return value === "satisfied" || value === "violated" ? value : "unknown";
}

export function formatField(field: string): string {
  const names: Record<string, string> = {
    nationality: "Nationality", degree_level: "Degree Level",
    field: "Academic Field", gpa: "Grade Point Average",
    ielts: "IELTS", toefl: "TOEFL", budget_usd: "Annual Budget (USD)",
    language_certificates: "Language Qualification",
    academic_tests: "Academic Standardized Test",
    is_full_time_study: "Full-time study",
    is_maastricht_2027_35_or_younger_on_sept_1: "Age 35 or younger on 1 September 2027",
    is_unsw_international_student: "International student at UNSW",
    is_unsw_scientia_term1_2027_eligible_route: "Eligible UNSW on-campus course, Term 1 2027",
    has_unsw_scientia_offer_by_2026_10_30: "Qualifying UNSW offer by 30 October 2026",
    is_unsw_scientia_pending_year12_or_uac_applicant: "Pending Year 12 results or eligible UAC applicant",
    has_unsw_isa_eligible_country_citizenship: "Citizenship on official ISA eligible-country list",
    is_unsw_isa_eligible_2026_2027_start: "Starting UNSW studies in 2026 or 2027",
    is_unsw_isa_new_eligible_study_route: "New eligible UNSW coursework route",
    is_unsw_isa_not_current_student: "Not currently a UNSW student",
    has_unsw_isa_completed_undergrad_to_postgrad: "Completed UNSW undergraduate; starting postgraduate degree",
    has_unsw_isa_tuition_payable_to_unsw: "Tuition payable to UNSW",
    has_unsw_isa_qualifying_admission_offer: "Qualifying UNSW admission offer",
    has_unsw_isa_personal_statement_within_500_words: "Personal statement submitted, at most 500 words",
    is_guiprs_2027_non_domestic_student: "Not an Australian domestic student",
    has_guiprs_2027_eligible_hdr_enrolment: "Eligible Griffith research degree commenced or planned",
    has_guiprs_2027_honours_2a_or_equivalent: "Honours 2A or officially confirmed equivalent",
    has_guiprs_2027_within_two_applications_five_years: "Within two scholarship applications in five years",
    has_guprs_2027_no_same_or_higher_degree_conflict: "No completed doctoral-level degree (doctoral applicants)",
    is_international_fee_paying: "International fee-paying status",
    meets_programme_entry_requirements: "Meet programme academic and English entry requirements",
    has_griffith_vc_au_nz_citizenship: "Australian or New Zealand citizenship (including dual citizenship)",
    has_programme_offer_by_deadline: "Programme offer received by scholarship deadline",
    is_new_commencing_student: "New commencing student",
    griffith_commencement_intake: "Planned Griffith intake",
    is_deakin_excellence_new_international_student: "New international student enrolling at Deakin",
    meets_deakin_excellence_programme_entry_requirements: "Meet Deakin degree admission and English requirements",
    is_deakin_excellence_health_quota_programme: "Enrolling in a Health quota programme",
    is_deakin_excellence_resident_in_home_country: "Resident in country of citizenship",
    is_monash_merit_international_student: "International student",
    has_monash_merit_unconditional_offer: "Unconditional Monash course offer",
    is_monash_merit_australian_campus: "Australian Monash campus",
    is_monash_merit_current_student: "Currently a Monash student",
    is_monash_merit_australian_year12_student: "Studying Australian Year 12",
    is_monash_merit_md_commencing: "Starting the excluded medical degree",
    is_monash_merit_pathway_programme: "Monash pathway programme",
    is_monash_merit_transfer_applicant: "Transfer from another campus / Australian university",
    is_monash_merit_full_time_long_term_staff: "Excluded long-term Monash employment",
  };
  return names[field] ?? field.replace(/_/g, " ").replace(/\b\w/g, letter => letter.toUpperCase());
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Not provided";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) return value.map(formatValue).join(", ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function formatRequirement(condition: EligibilityCondition): string {
  const expected = formatValue(condition.expected);
  switch (condition.operator) {
    case "minimum": return `At least ${expected}`;
    case "maximum": return `At most ${expected}`;
    case "equals": return expected;
    case "one_of": return `One of: ${expected}`;
    default: return expected;
  }
}

function StatusIcon({ status }: { status: EligibilityStatus }) {
  return <span className={`et-status-icon et-status-icon--${status}`} aria-hidden="true">
    {status === "satisfied" ? "✓" : status === "violated" ? "×" : "?"}
  </span>;
}

function StatusLabel({ status }: { status: EligibilityStatus }) {
  return <span className={`et-status-label et-status-label--${status}`}>
    <StatusIcon status={status} />{STATUS_LABEL[status]}
  </span>;
}

function ConditionNode({ condition, depth }: { condition: EligibilityCondition; depth: number }) {
  const status = normalizeStatus(condition.status);
  const operator = condition.operator;
  const isGroup = operator === "all" || operator === "any" || operator === "not" || operator === "at_least" || operator === "conditional";

  if (isGroup) {
    const count = condition.count ?? condition.minimum ?? condition.k;
    const group = operator === "all"
      ? { code: "AND", title: "All conditions required", detail: "Every condition in this group must be satisfied." }
      : operator === "any"
        ? { code: "OR", title: "At least one condition required", detail: "Any one satisfied condition is enough." }
        : operator === "not"
          ? { code: "NOT", title: "Negated condition", detail: "The nested condition must not hold." }
          : operator === "conditional"
            ? { code: "IF", title: "Conditional requirement", detail: condition.applicability === "not_applicable" ? "Scope does not apply; nested statuses do not impose a requirement." : condition.applicability === "applies" ? "Scope applies; the requirement must be met." : "Scope is unknown; the requirement cannot be inferred." }
            : { code: "N-OF", title: "Minimum number of conditions", detail: typeof count === "number" ? `At least ${count} nested conditions must be satisfied.` : "Threshold not included in the evaluation response." };
    return <div className="et-group">
      <div className="et-group-header">
        <div className="et-group-identity">
          <span className={`et-operator et-operator--${operator}`}>{group.code}</span>
          <div><strong>{group.title}</strong><p>{group.detail}</p></div>
        </div>
        <StatusLabel status={status} />
      </div>
      <div className="et-group-children">
        {condition.children?.length ? condition.children.map((child, index) =>
          <div key={`${depth}-${index}-${child.field}`}>{operator === "conditional" && <small>{index === 0 ? "Applicability condition" : "Requirement if applicable"}</small>}<ConditionNode condition={child} depth={depth + 1} /></div>
        ) : <p className="et-empty">No child conditions were provided.</p>}
      </div>
      {(condition.note || condition.reason) && <p className="et-note et-group-note">{condition.note || condition.reason}</p>}
    </div>;
  }

  const conditionName = condition.certificate || formatField(condition.field);
  const sourceIds = Array.isArray(condition.source_ids)
    ? condition.source_ids.filter((value): value is string => typeof value === "string" && value.trim().length > 0)
    : [];

  return <div className={`et-leaf et-leaf--${status}`}>
    <div className="et-leaf-header">
      <div className="et-leaf-title"><StatusIcon status={status}/><strong>{conditionName}</strong></div>
      <span className={`et-pill et-pill--${status}`}>{STATUS_LABEL[status]}</span>
    </div>
    <div className="et-leaf-values">
      <div><span className="et-value-label">Requirement</span><strong>{formatRequirement(condition)}</strong></div>
      <div><span className="et-value-label">Your Profile</span><strong>{observedCreditLabel(condition) ?? formatValue(condition.actual)}</strong></div>
    </div>
    {(condition.note || condition.reason) && <p className="et-note">{condition.note || condition.reason}</p>}
    {sourceIds.length > 0 && <div className="et-sources">
      <span>Evidence references</span>
      <div className="et-source-list">{sourceIds.map((id, index) =>
        <span className="et-source-tag" key={`${id}-${index}`}>{id}</span>
      )}</div>
      <small>Rule-level source references. See recorded sources in the evidence panel for official URLs.</small>
    </div>}
  </div>;
}

// Expose GPA and certificate rules without flattening or recomputing OR/NOT/IF.
function containsAcademicCondition(row: EligibilityCondition): boolean {
  return /gpa|ielts|toefl|language_certificates|research_papers/i.test(row.field || "") || Boolean(row.children?.some(containsAcademicCondition));
}

export default function EligibilityTree({ conditions, title = "Eligibility Requirements", compact = false, renderEditor }: Props) {
  if (!conditions.length) return <div className="et-empty-state">
    <strong>Detailed requirements unavailable</strong>
    <p>ScholarPath does not yet have an evaluated rule tree for this opportunity. No eligibility conclusion can be made.</p>
  </div>;

  // Presentation only: prioritize unresolved root requirements. Never infer a
  // verdict by counting leaf nodes of OR/NOT/N-of groups.
  const priority = { violated: 0, unknown: 1, satisfied: 2 };
  const orderRows = (rows: EligibilityCondition[]) => [...rows].sort((a,b) => priority[normalizeStatus(a.status)] - priority[normalizeStatus(b.status)]);
  return <section className="et-root" aria-label={title}>
    <div className="et-title"><div><h4>{title}</h4><p>Recorded requirements evaluated through SWI-Prolog. A missing fact is not a failed condition.</p></div></div>
    {compact ? <>
      <div className="et-compact-list">
        {orderRows(conditions).map((condition, index) => {
          // The top-level AND is displayed as a group. OR/NOT/N-of groups remain intact.
          const rows = condition.operator === "all" && condition.children?.length ? condition.children : [condition];
          return <div className="et-compact-group" key={`${index}-${condition.field}`}>
            {condition.operator === "all" && condition.children?.length ? <div className="et-compact-group-title"><strong>All conditions required (AND)</strong><StatusLabel status={normalizeStatus(condition.status)}/></div> : null}
            {orderRows(rows).map((row, rowIndex) => {
              const groupTitle = row.operator === "all" ? "All conditions (AND)" : row.operator === "any" ? "Alternative conditions (OR)" : row.operator === "not" ? "Exception / negation (NOT)" : row.operator === "at_least" ? "Minimum conditions (N-of)" : row.operator === "conditional" ? "Conditional requirement" : null;
              return <div className={`et-compact-row et-row--${normalizeStatus(row.status)}`} key={`${rowIndex}-${row.field}`}>
                <div><strong>{groupTitle ?? row.certificate ?? formatField(row.field)}</strong>
                  {!groupTitle && <small>Your answer: {observedCreditLabel(row) ?? formatValue(row.actual)} · Required: {formatRequirement(row)}</small>}
                  {groupTitle && <><small>{row.operator === "any" ? "Only one alternative is required." : "Review the combined condition."}</small><details open={containsAcademicCondition(row)} className="et-full-details"><summary>View conditions in this group</summary><ConditionNode condition={row} depth={0}/></details></>}
                  {renderEditor?.(row)}
                </div><StatusLabel status={normalizeStatus(row.status)}/>
              </div>;
            })}
          </div>;
        })}
      </div>
      <details className="et-full-details"><summary>View full Prolog rule explanation &amp; evidence</summary>
        <div className="et-nodes">{conditions.map((condition, index) =>
          <ConditionNode key={`${index}-${condition.field}`} condition={condition} depth={0}/>
        )}</div>
      </details>
    </> :     <div className="et-nodes">{conditions.map((condition, index) =>
      <ConditionNode key={`${index}-${condition.field}`} condition={condition} depth={0}/>
    )}</div>}
    <div className="et-legend">
      <span><StatusIcon status="satisfied"/>Requirement met</span>
      <span><StatusIcon status="violated"/>Requirement not met</span>
      <span><StatusIcon status="unknown"/>Insufficient information</span>
    </div>
  </section>;
}

/** Display exact changes between two returned SWI-Prolog explanations. */
export function ConditionChanges({before,after}:{before:EligibilityCondition[];after:EligibilityCondition[]}) {
  const changes=conditionDeltas(before,after);
  if(changes===null) return <p>Rule structures differ; inspect the two proof trees independently.</p>;
  if(!changes.length) return <p>No reviewed rule operands or statuses changed. The modified facts may not affect this policy.</p>;
  const shown=(r:EligibilityCondition)=>observedCreditLabel(r)??formatValue(r.actual);
  return <div aria-label="Changed Prolog conditions"><strong>{changes.length} changed proof node(s)</strong><ul>{changes.map(({path,baseline:a,scenario:b})=><li key={path}><strong>{path}. {b.certificate|| (b.field==="rule_group"?String(b.operator).toUpperCase():formatField(b.field))}</strong>: {STATUS_LABEL[a.status]} → {STATUS_LABEL[b.status]}{!b.children?.length && <> · actual: {shown(a)} → {shown(b)} · requirement: {formatRequirement(a)} → {formatRequirement(b)}</>}{a.applicability!==b.applicability && <> · applicability: {a.applicability??"—"} → {b.applicability??"—"}</>}</li>)}</ul><p>Changes are proof-node differences, not mandatory improvements or probabilities.</p></div>;
}
