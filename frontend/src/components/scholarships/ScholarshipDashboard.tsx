
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";

import EligibilityTree, {
  ConditionChanges,
  type EligibilityCondition,
  type EligibilityStatus,
} from "../EligibilityTree";

import EvidenceAuditPanel, {
  type EvidenceAudit,
  type EvidenceSource,
} from "../EvidenceAuditPanel";

import "./ScholarshipDashboard.css";
import { CampusVisual, DiscoveryIcon } from "./CampusVisual";
import FinancialPlanner from "./FinancialPlanner";
import ScholarshipGpaReference from "../ScholarshipGpaReference";
import GuidedEligibility from "./GuidedEligibility";
import AcademicReadiness, { encodeProgrammeContext } from "./AcademicReadiness";
import { rootProgress, type Answer } from "../../utils/guidedEligibility";
import { discoveryDegreeLevels, scholarshipDegreeMatches } from "../../utils/opportunityFilters";
import DecisionComparison from "./DecisionComparison";
import ApplicationPortfolio from "./ApplicationPortfolio";
import ProfileWhatIf from "./ProfileWhatIf";
import { annualProfileBudget, comparisonTier, programmeNeedsReview, profileComparisonIds, reviewedTuitionPolicy, reviewedFundingOptions, profileScenario, validWhatIfComparisonRow, type WhatIfComparisonRow, type FundingMetadata } from "../../utils/profileComparison";
import OxfordSelectedCoursePanel from "./OxfordSelectedCoursePanel";
import { hasVerifiedCourseworkGap } from "../../utils/courseworkPrompt";
import { detailWhatIfOptions } from "../../utils/detailWhatIfOptions";

// ======================================================
// TYPES
// ======================================================

export type DashboardScholarship = {
  id: string;
  name?: string;
  provider?: string;
  university?: string;
  country?: string;
  countries?: string[];
  funding_type?: string;
  funding_coverage?: string;
  funding_details?: FundingMetadata;
  official_scholarship_url?: string;
  competitive_selection_review?: {type:string;criteria?:string[];source_url?:string;award_decision?:string;};
  official_link_scope?: "scholarship_page" | "official_scheme_or_programme_page";
  application_round_guidance?: {
    cycle: string;
    nature: string;
    source_url: string;
    rounds: Array<{
      id: string;
      audience: string;
      intakes: string[];
      opens?: string;
      closes?: string;
      status_as_of_2026_12_10?: string;
      note: string;
    }>;
    notice: string;
  };
  eligible_degree_levels?: string[];
  fields?: string[];
  notes?: string;
  source_ids?: string[];
  verification?: {
    source_id?: string;
    review_scope?: string;
  };
};

type ApplicationCalendarStatus = {
  status: "open" | "closed" | "upcoming" | "unknown";
  as_of_date: string;
  calendar_timezone?: string;
  precision?: "calendar_date_only";
  application_mode?: "automatic_consideration" | "admission_linked_statement" | "separate_application";
  opening_time?: string | null;
  deadline_time?: string | null;
  note?: string;
  source_reviewed_on?: string;
  rounds?: {id: string; audience: string; status: "open" | "closed" | "upcoming" | "unknown"; opens_on: string | null; closes_on: string | null}[];
  cycle: string | null;
  opens_on: string | null;
  closes_on: string | null;
  source_url: string | null;
  reason: string;
  separate_from_eligibility: true;
  verified_round?: string | null;
  verified_round_status?: "open" | "closed" | "upcoming" | "unknown" | null;
  published_other_round?: {
    round: string;
    published_deadline_day_month: string;
    cycle_year_verified: boolean;
    status: "unknown";
    source_id: string;
    source_url: string;
  } | null;
};

export type DashboardAssessment = {
  id: string;
  name: string;
  status: EligibilityStatus;
  reason: string;
  conditions: EligibilityCondition[];
  evaluationPerformed: boolean;
  evidenceAudit?: EvidenceAudit;
  sourceIds?: string[];
  reasoningEngine?: string;
  applicationStatus?: ApplicationCalendarStatus;
  geographyUncertain?: boolean;
  boundedInitial?: {
    scholarship_id: string;
    status: "eligible" | "ineligible" | "unknown";
    evaluation_performed: boolean;
    reasoning_engine: string;
    entry_cycle?: string;
    catalog_wide_release: false;
    overall_catalog_scholarship_eligibility: "unknown";
    application_timing?: { status: string; reasoning_engine: string; official_deadline_date?: string; official_opening_date?: string; published_enrolment_period?: string; official_window_source_url?: string; official_source_url?: string; conditions?: EligibilityCondition[]; reason?: string; automatic_consideration?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[] } };
    academic_entry_preview?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[]; official_source_url?: string; notice?: string };
    declared_minimum_preview?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[]; official_source_url?: string; notice?: string };
    official_application_award_terms?: { selection_procedure_reference?: {
      source_url?: string; procedure_version?: string; amendment_effective?: string;
      stipend_duration_reference?: { phd_eft_years: number; research_master_eft_years: number; prior_study_reduces_duration: boolean; part_time_pro_rata: boolean };
      concurrent_stipends_permitted?: boolean;
    } };
    joint_home_role_preview?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[]; official_source_url?: string; notice?: string };
    prior_english_study?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[]; official_source_url?: string; notice?: string };
    language_test_pathway?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[]; official_source_url?: string; notice?: string };
    language_score_preview?: { status: string; reasoning_engine: string; conditions: EligibilityCondition[]; official_source_url?: string; notice?: string; reason?: string };
    conditions?: EligibilityCondition[];
    reason?: string;
  };
  error?: string;
};

export type StagedScholarshipPreview = {
  scholarship_id: string;
  status: string;
  staged_requirement_count: number;
  nus_computing_admission_preview?: {
    scope: string;
    status: EligibilityStatus;
    reasoning_engine: string | null;
    overall_admission_eligibility: "unknown";
    overall_scholarship_eligibility: "unknown";
    admission_automation_activated: false;
    selected_programme_id?: string;
    conditions?: EligibilityCondition[];
    official_source_url?: string;
    reason?: string;
  } | null;
  published_initial_policy_assessment?: {
    scope: "reviewed_public_initial_applicant_conditions_only";
    status: "meets_published_initial_conditions" | "fails_published_initial_conditions" | "insufficient_applicant_information";
    prolog_status: EligibilityStatus;
    reasoning_engine: "swi_prolog";
    checked_requirement_count: number;
    award_selection_verified: false;
    overall_scholarship_eligibility: "unknown";
    notice: string;
  } | null;
  staged_requirements_result?: {
    reasoning_engine?: string;
    status?: EligibilityStatus;
    conditions?: EligibilityCondition[];
  } | null;
  unresolved_staged_inputs?: Array<{
    field: string;
    input_state: string;
    is_applicability_prerequisite?: boolean;
  }> | null;
  unresolved_mandatory_requirements?: string[];
  overall_scholarship_eligibility: "unknown";
  eligibility_automation_activated: false;
};

type Props = {
  scholarships: DashboardScholarship[];
  results: DashboardAssessment[];
  focusedScholarshipIds?: string[];
  comparisonCandidateIds?: string[];
  stagedPreviews: Record<string, StagedScholarshipPreview>;
  stagedPreviewError: string;
  analyzedProfile: Record<string, unknown> | null;
  requestedRouteAward:string|null;
  onRouteOpened:()=>void;
  programmeSelections: Record<string,string>;
  programmeContexts: Record<string,Record<string,string>>;
  onSelectProgramme: (id:string,code:string)=>void;
  onProgrammeContext: (code:string,context:Record<string,string>)=>void;
  sources: EvidenceSource[];
  degree: string;
  onHome: () => void;
  onProfile: () => void;
  onAddCoursework: () => void;
  onResults: () => void;
  onPrograms: () => void;
  onReviewPolicy: (group: string) => void;
  onReviewMaastricht: () => void;
  onReviewBristol: () => void;
  onReviewOxford: () => void;
  hasResults: boolean;
  savedOnly?: boolean;
  demoProfile?: boolean;
  onApplyAnswers: (id: string, answers: Record<string, Answer>) => Promise<void>;
  onEditProfileFact: (field: string) => void;
  analysisBusy: boolean;
  analysisError: string;
};

type Tab =
  | "eligibility"
  | "overview"
  | "benefits"
  | "sources";

type StatusTone =
  | "success"
  | "warning"
  | "danger"
  | "neutral";

const POLICY_GROUPS: Record<string, string> = {
  monash_international_merit_undergraduate: "monash",
  deakin_international_excellence: "deakin",
  griffith_vice_chancellor_international: "griffith-coursework",
  griffith_international_academic_merit: "griffith-coursework",
  griffith_guiprs: "griffith-research",
  griffith_guprs: "griffith-research",
  unsw_international_student_award: "unsw",
  unsw_international_scientia_coursework: "unsw",
};

const SAVED_KEY =
  "scholarpath.saved-scholarships.v1";

// ======================================================
// DISPLAY HELPERS
// ======================================================

const officialScholarshipLink = (value?: string): string | null => {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" ? url.toString() : null;
  } catch {
    return null;
  }
};

const pretty = (value?: string) =>
  value
    ? value
        .replace(/_/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase())
    : "Not recorded";

const degreeLabel = (value: string) =>
  value === "master"
    ? "Coursework Master's"
    : value === "research_master" ? "Research Master"
    : value === "bachelor"
      ? "Bachelor's"
      : value === "phd"
        ? "PhD"
        : pretty(value);

const countriesOf = (
  s: DashboardScholarship
) =>
  s.countries?.length
    ? s.countries
    : s.country
      ? [s.country]
      : [];

function readSaved(): string[] {
  try {
    const value: unknown = JSON.parse(
      localStorage.getItem(SAVED_KEY) || "[]"
    );

    return Array.isArray(value)
      ? value.filter(
          (v): v is string =>
            typeof v === "string"
        )
      : [];
  } catch {
    return [];
  }
}

// ======================================================
// EVALUATION STATUS
// ======================================================

// Never claim eligibility unless backend evaluation
// was performed with ready evidence.

function statusFor(
  result?: DashboardAssessment
): {
  text: string;
  tone: StatusTone;
} {
  if (!result) {
    return {
      text: "Not evaluated",
      tone: "neutral",
    };
  }

  if (result.error) {
    return {
      text: "Evaluation error",
      tone: "warning",
    };
  }

  if (
    !result.evaluationPerformed ||
    result.reasoningEngine !== "swi_prolog" ||
    result.evidenceAudit?.evidence_status !== "ready"
  ) {
    return {
      text: "Not verified",
      tone: "neutral",
    };
  }

  if (result.geographyUncertain) {
    return {
      text: "Coverage uncertain",
      tone: "warning",
    };
  }

  if (result.status === "satisfied") {
    return {
      text: "Requirements met",
      tone: "success",
    };
  }

  if (result.status === "violated") {
    return {
      text: "Requirements not met",
      tone: "danger",
    };
  }

  return {
    text: "More information needed",
    tone: "warning",
  };
}

// ======================================================
// STATUS BADGE
// ======================================================

function Badge({
  text,
  tone,
}: {
  text: string;
  tone: StatusTone;
}) {
  return (
    <span
      className={`spd-badge spd-badge--${tone}`}
    >
      <span aria-hidden="true">
        {tone === "success"
          ? "✓"
          : tone === "danger"
            ? "×"
            : tone === "warning"
              ? "!"
              : "i"}
      </span>

      {text}
    </span>
  );
}

// ======================================================
// PROVIDER LOGO
// ======================================================

// ======================================================
// OFFICIAL SOURCES
// ======================================================

function OfficialSources({
  ids,
  registry,
}: {
  ids: string[];
  registry: Record<string, EvidenceSource>;
}) {
  if (!ids.length) {
    return (
      <p className="spd-muted">
        No official source record is currently linked.
      </p>
    );
  }

  return (
    <div className="spd-source-list">
      {ids.map((id) => {
        const source = registry[id];

        let href: string | undefined;

        try {
          if (source?.url) {
            const parsed = new URL(source.url);

            if (
              parsed.protocol === "https:" ||
              parsed.protocol === "http:"
            ) {
              href = parsed.toString();
            }
          }
        } catch {
          // Invalid URLs remain unlinked.
        }

        return (
          <div
            className="spd-source"
            key={id}
          >
            <span
              className="spd-source-icon"
              aria-hidden="true"
            >
              ↗
            </span>

            <div>
              {href ? (
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {source?.title || id}
                </a>
              ) : (
                <strong>
                  {source?.title || id}
                </strong>
              )}

              <small>
                {id}

                {source?.verified_at
                  ? ` · Checked ${source.verified_at}`
                  : ""}
              </small>
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ======================================================
// OVERVIEW INFORMATION
// ======================================================

function SummaryFacts({
  scholarship,
}: {
  scholarship: DashboardScholarship;
}) {
  return (
    <div className="spd-facts">
      <div>
        <span>Provider</span>
        <strong>
          {scholarship.provider ||
            "Not recorded"}
        </strong>
      </div>

      <div>
        <span>University</span>
        <strong>
          {scholarship.university ||
            "Not recorded"}
        </strong>
      </div>

      <div>
        <span>Destinations</span>
        <strong>
          {countriesOf(scholarship).join(", ") ||
            "Not recorded"}
        </strong>
      </div>

      <div>
        <span>Degree</span>
        <strong>
          {discoveryDegreeLevels(scholarship)
            .map(degreeLabel)
            .join(" / ") ||
            "Not recorded"}
        </strong>
      </div>

      <div>
        <span>Funding</span>
        <strong>
          {pretty(scholarship.funding_type)}
        </strong>
      </div>

      <div>
        <span>Fields</span>
        <strong>
          {scholarship.fields
            ?.map(pretty)
            .join(", ") ||
            "Not recorded"}
        </strong>
      </div>
    </div>
  );
}

// ======================================================
// MAIN DASHBOARD
// ======================================================

export default function ScholarshipDashboard({
  scholarships,
  results,
  focusedScholarshipIds = [],
  comparisonCandidateIds = [],
  stagedPreviews,
  stagedPreviewError,
  analyzedProfile, requestedRouteAward, onRouteOpened, programmeSelections, programmeContexts, onSelectProgramme, onProgrammeContext,
  sources,
  degree,
  onHome,
  onProfile,
  onAddCoursework,
  onResults,
  onPrograms,
  onReviewPolicy,
  onReviewMaastricht,
  onReviewBristol,
  onReviewOxford,
  hasResults,
  savedOnly = false,
  demoProfile = false,
  onApplyAnswers, onEditProfileFact, analysisBusy, analysisError,
}: Props) {
  // No scholarship selected by default.
  const [selectedId, setSelectedId] =
    useState<string | null>(null);

  // Assess all selected routes independently of which detail panel is mounted.
  // Key the snapshot by the exact profile + selections + contexts; stale responses cannot rank.
  const programmeRequestKey = JSON.stringify([analyzedProfile, programmeSelections, programmeContexts, focusedScholarshipIds]);
  const [programmeReview, setProgrammeReview] = useState<{key:string; review:Record<string,boolean>} | null>(null);
  useEffect(()=>{
    if (!hasResults || !analyzedProfile) return;
    const controller = new AbortController();
    const selectedRoutes = Object.entries(programmeSelections).filter(([id,code])=>code && focusedScholarshipIds.includes(id));
    void (async()=>{
      const rows = await Promise.all(selectedRoutes.map(async ([id,code])=>{
        try {
          const response = await fetch("http://127.0.0.1:8000/api/verified/scholarship-academic-readiness", {signal:controller.signal,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({scholarship_id:id,profile:analyzedProfile,course_code:code,context:encodeProgrammeContext(programmeContexts[code] ?? {})})});
          if(!response.ok) return [id,true] as const;
          return [id,programmeNeedsReview(await response.json(),code,id)] as const;
        } catch { return [id,true] as const; }
      }));
      if (!controller.signal.aborted) setProgrammeReview({key:programmeRequestKey,review:Object.fromEntries(rows)});
    })();
    return ()=>controller.abort();
  },[programmeRequestKey,hasResults]);
  const whatIfProfile = analyzedProfile ? {...analyzedProfile, programme_contexts:Object.fromEntries(Object.entries(programmeContexts).map(([code,context])=>[code,encodeProgrammeContext(context)]))} : null;
  const [tool, setTool] = useState<"compare" | "whatif" | null>(null);
  const [tab, setTab] =
    useState<Tab>("eligibility");

  const [whatIfField, setWhatIfField] = useState("is_full_time_study");
  const [whatIfValue, setWhatIfValue] = useState("true");
  const [whatIfScope, setWhatIfScope] = useState<"selected" | "catalog">("selected");
  const scenarioOptions = detailWhatIfOptions(selectedId, whatIfScope);
  const [whatIfResult, setWhatIfResult] = useState<{
    rows: Array<{ scholarshipId: string; oldStatus: string | null;
      newStatus: string | null; changed: boolean }>;
    changedCount: number;
    selectedScholarshipId: string;
    scope: "selected" | "catalog";
    verifiedEligibility: boolean;
    verifiedComparison?: WhatIfComparisonRow;
    boundedResearch?: boolean;
    boundedScreens?: Array<{ status: string; evaluation_performed: boolean; reasoning_engine: string;
      prolog_status?: string | null; conditions: EligibilityCondition[]; reason?: string }>;
  } | null>(null);
  const [whatIfError, setWhatIfError] = useState("");
  const [whatIfBusy, setWhatIfBusy] = useState(false);
  const whatIfVersion = useRef(0);

  async function runWhatIf() {
    if (!selectedId || !analyzedProfile || whatIfBusy) return;
    if (!scenarioOptions.some(option => option.value === whatIfField)) {
      setWhatIfError("Select a fact available for this scenario scope.");
      return;
    }
    setWhatIfError("");
    setWhatIfResult(null);
    let scenario: Record<string, unknown>;
    try {
      if (whatIfField === "gpa" || whatIfField === "ielts" || whatIfField === "is_full_time_study") {
        scenario = profileScenario(analyzedProfile, whatIfField, whatIfValue);
      } else {
        const value = whatIfValue === "unknown" ? null : whatIfValue === "true";
        scenario = { ...analyzedProfile, [whatIfField]: value };
        if (JSON.stringify(analyzedProfile[whatIfField]) === JSON.stringify(value)) {
          throw new Error("Choose a different value from the analyzed profile.");
        }
      }
    } catch (cause) {
      setWhatIfError(cause instanceof Error ? cause.message : "Invalid scenario");
      return;
    }
    const request = ++whatIfVersion.current;
    setWhatIfBusy(true);
    try {
      // A released scholarship must use the REAL evidence-gated eligibility
      // What-if, never the older partial subset preview. Unreleased awards
      // continue to use staged What-if with explicit non-eligibility labels.
      if (whatIfScope === "selected" && assessment?.evaluationPerformed === true &&
          assessment.reasoningEngine === "swi_prolog" &&
          assessment.evidenceAudit?.evidence_status === "ready") {
        const response = await fetch("http://127.0.0.1:8000/api/verified/verified-what-if", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ baseline: analyzedProfile, scenario, scholarship_id: selectedId }),
        });
        if (!response.ok) throw new Error(`Verified What-if failed (HTTP ${response.status})`);
        const data: WhatIfComparisonRow = await response.json();
        if (!validWhatIfComparisonRow(data, selectedId)) throw new Error("Verified What-if response violates the SWI-Prolog safety contract");
        if (request !== whatIfVersion.current) return;
        setWhatIfResult({
          rows: [{ scholarshipId: selectedId,
            oldStatus: data.baseline_prolog_status, newStatus: data.scenario_prolog_status,
            changed: data.eligibility_changed! }],
          changedCount: data.eligibility_changed ? 1 : 0,
          selectedScholarshipId: selectedId, scope: "selected", verifiedEligibility: true, verifiedComparison: data,
        });
        return;
      }
      if (whatIfScope === "selected" && assessment?.boundedInitial?.scholarship_id === selectedId &&
          assessment.boundedInitial.catalog_wide_release === false) {
        const response = await fetch("http://127.0.0.1:8000/api/verified/bounded-research-what-if", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ baseline: analyzedProfile, scenario, scholarship_id: selectedId }),
        });
        if (!response.ok) throw new Error(`Research What-if failed (HTTP ${response.status})`);
        const data = await response.json();
        const labels: Record<string, string> = { satisfied: "eligible", violated: "ineligible", unknown: "unknown" };
        const valid = (r: typeof data.baseline) => r && Array.isArray(r.conditions) &&
          (r.evaluation_performed === true ? r.reasoning_engine === "swi_prolog" &&
            ["satisfied", "violated", "unknown"].includes(r.prolog_status) && labels[r.prolog_status] === r.status && r.conditions.length > 0 :
            r.evaluation_performed === false && r.reasoning_engine === "not_evaluated" &&
            r.status === "unknown" && r.prolog_status == null && r.conditions.length === 0);
        if (data.scope !== "bounded_reviewed_research_what_if_NOT_catalog_eligibility" ||
            data.scholarship_id !== selectedId || data.catalog_wide_release !== false ||
            data.overall_catalog_scholarship_eligibility !== "unknown" || data.award_received !== "not_determined" ||
            data.application_availability_checked !== false || !valid(data.baseline) || !valid(data.scenario) ||
            data.screen_status_changed !== (data.baseline.status !== data.scenario.status)) {
          throw new Error("Research What-if response violates the signed policy scope");
        }
        if (request !== whatIfVersion.current) return;
        setWhatIfResult({rows: [{ scholarshipId: selectedId, oldStatus: data.baseline.status,
          newStatus: data.scenario.status, changed: data.screen_status_changed }],
          changedCount: data.screen_status_changed ? 1 : 0, selectedScholarshipId: selectedId,
          scope: "selected", verifiedEligibility: false, boundedResearch: true,
          boundedScreens: [data.baseline, data.scenario]});
        return;
      }
      if (whatIfScope === "selected" && focusedScholarshipIds.includes(selectedId)) {
        throw new Error("A released policy requires a valid SWI-Prolog baseline. Re-analyze your profile first.");
      }
      const response = await fetch("http://127.0.0.1:8000/api/verified/staged-what-if", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ baseline: analyzedProfile, scenario,
          scholarship_id: whatIfScope === "selected" ? selectedId : null }),
      });
      if (!response.ok) throw new Error(`What-if service unavailable (HTTP ${response.status})`);
      const data: {
        scope?: string;
        overall_scholarship_eligibility?: string;
        eligibility_automation_activated?: boolean;
        selected_count?: number;
        catalog_count?: number;
        changed_staged_status_count?: number;
        results?: Array<{
          scholarship_id: string;
          baseline_staged_status: string | null;
          scenario_staged_status: string | null;
          staged_status_changed: boolean;
          overall_scholarship_eligibility: string;
          eligibility_automation_activated: boolean;
        }>;
      } = await response.json();
      const rows = data.results;
      const validStatus = (v: string | null) => v === null ||
        v === "satisfied" || v === "violated" || v === "unknown";
      if (data.scope !== "staged_what_if_only_NOT_overall_eligibility" ||
          data.overall_scholarship_eligibility !== "unknown" ||
          data.eligibility_automation_activated !== false ||
          !Array.isArray(rows) || !Number.isInteger(data.selected_count) ||
          data.selected_count !== rows.length ||
          (whatIfScope === "selected" &&
            (rows.length !== 1 || rows[0].scholarship_id !== selectedId)) ||
          (whatIfScope === "catalog" && data.selected_count !== data.catalog_count) ||
          new Set(rows.map((r) => r.scholarship_id)).size !== rows.length ||
          rows.some((item) => !item.scholarship_id ||
            !validStatus(item.baseline_staged_status) ||
            !validStatus(item.scenario_staged_status) ||
            typeof item.staged_status_changed !== "boolean" ||
            item.staged_status_changed !==
              (item.baseline_staged_status !== item.scenario_staged_status) ||
            item.overall_scholarship_eligibility !== "unknown" ||
            item.eligibility_automation_activated !== false) ||
          data.changed_staged_status_count !== rows.filter((item) => item.staged_status_changed).length) {
        throw new Error("What-if response failed the partial-evidence safety contract.");
      }
      if (request !== whatIfVersion.current) return;
      setWhatIfResult({
        rows: rows.map((item) => ({ scholarshipId: item.scholarship_id,
          oldStatus: item.baseline_staged_status,
          newStatus: item.scenario_staged_status,
          changed: item.staged_status_changed })),
        changedCount: data.changed_staged_status_count as number,
        selectedScholarshipId: selectedId, scope: whatIfScope,
        verifiedEligibility: false,
      });
    } catch (error) {
      if (request === whatIfVersion.current) setWhatIfError(error instanceof Error ? error.message : "What-if could not run");
    } finally {
      if (request === whatIfVersion.current) setWhatIfBusy(false);
    }
  }

  const [query, setQuery] = useState("");

  const [countryQuery, setCountryQuery] =
    useState("");

  const [countries, setCountries] =
    useState<string[]>([]);

  const [degrees, setDegrees] =
    useState<string[]>(
      degree ? [degree] : []
    );

  const [funding, setFunding] =
    useState<string[]>([]);

  const [statuses, setStatuses] =
    useState<StatusTone[]>([]);

  const [sort, setSort] = useState("status");
  const [showAllEvaluated, setShowAllEvaluated] = useState(false);
  const [showFullCatalog, setShowFullCatalog] = useState(false);
  const focusSet = useMemo(() => new Set(focusedScholarshipIds), [focusedScholarshipIds]);
  const candidateSet = useMemo(() => new Set(comparisonCandidateIds), [comparisonCandidateIds]);
  const profileScope = hasResults && !savedOnly && !showAllEvaluated && !showFullCatalog;
  const readyResultCounts = useMemo(() => {
    const relevant = results.filter(result => focusSet.has(result.id) && (!profileScope || candidateSet.has(result.id)));
    const isProlog = (r: DashboardAssessment) => r.evaluationPerformed &&
      r.reasoningEngine === "swi_prolog" &&
      r.evidenceAudit?.evidence_status === "ready" && !r.geographyUncertain && !r.error;
    return {
      total: relevant.length,
      eligible: relevant.filter(r => isProlog(r) && r.status === "satisfied").length,
      ineligible: relevant.filter(r => isProlog(r) && r.status === "violated").length,
      unknown: relevant.filter(r => !isProlog(r) || r.status === "unknown").length,
    };
  }, [results, focusSet, candidateSet, profileScope]);

  const [
    showAllCountries,
    setShowAllCountries,
  ] = useState(false);

  const [saved, setSaved] =
    useState<string[]>(readSaved);

  const [filterSlot, setFilterSlot] =
    useState<HTMLElement | null>(null);

  const detailRef =
    useRef<HTMLElement | null>(null);

  // ====================================================
  // LIFECYCLE
  // ====================================================

  useEffect(() => {
    setFilterSlot(
      document.getElementById(
        "scholarpath-filter-slot"
      )
    );
  }, []);

  useEffect(() => {
    // All ten outcomes are retained; the default view uses the existing profile discovery scope.
    setDegrees(hasResults ? [] : degree ? [degree] : []);
    setShowAllEvaluated(false);
    setShowFullCatalog(false);
  }, [degree, hasResults]);

  // Saved is a separate workspace: discovery filters must not hide bookmarks.
  useEffect(() => {
    resetFilters();
    setShowAllEvaluated(false);
    setShowFullCatalog(false);
    setSelectedId(null);
    setTool(null);
  }, [savedOnly]);

  useEffect(() => {
    try {
      localStorage.setItem(
        SAVED_KEY,
        JSON.stringify(saved)
      );
    } catch {
      // Browser storage is optional.
    }
  }, [saved]);

  useEffect(()=>{
    if(requestedRouteAward && hasResults && focusedScholarshipIds.includes(requestedRouteAward)){
      setSelectedId(requestedRouteAward); setTab("eligibility"); onRouteOpened();
    }
  },[requestedRouteAward,hasResults,focusedScholarshipIds,onRouteOpened]);

  // When another scholarship is selected,
  // reset only the detail pane scroll.
  useEffect(() => {
    if (detailRef.current) {
      detailRef.current.scrollTop = 0;
    }
  }, [selectedId]);

  useEffect(() => {
    whatIfVersion.current += 1;
    setWhatIfBusy(false);
    setWhatIfResult(null);
    setWhatIfError("");
    setWhatIfScope("selected");
    setWhatIfField("is_full_time_study");
    setWhatIfValue("true");
  }, [selectedId, analyzedProfile]);

  // ====================================================
  // DATA LOOKUPS
  // ====================================================

  const resultsById = useMemo(
    () =>
      new Map(
        results.map((r) => [r.id, r])
      ),
    [results]
  );

  // Reuse the analyzed result and existing degree/destination discovery filter.
  const comparisonRows = results.map(row=>{
    if (!programmeSelections[row.id]) return row;
    const review = programmeReview?.key === programmeRequestKey ? programmeReview.review[row.id] : undefined;
    return {...row, programmeReviewRequired:review !== false};
  });
  const comparisonIds = profileComparisonIds(comparisonRows, comparisonCandidateIds, focusedScholarshipIds);
  const comparisonById = new Map(comparisonRows.map(row=>[row.id,row]));
  const comparisonCatalog = scholarships.filter(item=>focusSet.has(item.id)).map((item) => {
    const row = comparisonById.get(item.id);
    return { id: item.id, name: item.name || item.id,
      tuitionPolicy: reviewedTuitionPolicy(item.funding_details),
      fundingOptions: reviewedFundingOptions(item.id, analyzedProfile?.degree_level, item.funding_details),
      eligibility: row ? (comparisonTier(row) === "met" ? "Initial scholarship requirements met" :
        comparisonTier(row) === "not_met" ? "Requirements not met" : "Needs review / not verified") : "Not evaluated" };
  });
  const portfolioCandidates = comparisonRows.filter(row=>focusSet.has(row.id) && comparisonCandidateIds.includes(row.id) && row.evaluationPerformed && row.reasoningEngine==='swi_prolog' && row.evidenceAudit?.evidence_status==='ready' && !row.geographyUncertain && !row.error && ['satisfied','violated','unknown'].includes(row.status)).map(row=>({id:row.id,name:scholarships.find(item=>item.id===row.id)?.name||row.id,tier:comparisonTier(row)}));
  const profileBudget = annualProfileBudget(analyzedProfile?.budget_usd);

  const registry = useMemo(
    () =>
      Object.fromEntries(
        sources.map((s) => [s.id, s])
      ) as Record<string, EvidenceSource>,
    [sources]
  );

  const allCountries = useMemo(
    () =>
      [
        ...new Set(
          scholarships.flatMap(countriesOf)
        ),
      ].sort(),
    [scholarships]
  );

  const allFunding = useMemo(
    () =>
      [
        ...new Set(
          scholarships
            .map((s) => s.funding_type)
            .filter(
              (v): v is string => !!v
            )
        ),
      ].sort(),
    [scholarships]
  );

  // ====================================================
  // ACTIONS
  // ====================================================

  function toggle<T>(
    value: T,
    current: T[],
    set: (value: T[]) => void
  ) {
    set(
      current.includes(value)
        ? current.filter((v) => v !== value)
        : [...current, value]
    );
  }

  function toggleSaved(id: string) {
    if (savedOnly && selectedId === id && saved.includes(id)) setSelectedId(null);
    setSaved((current) =>
      current.includes(id)
        ? current.filter((x) => x !== id)
        : [...current, id]
    );
  }

  function resetFilters() {
    setQuery("");
    setCountryQuery("");
    setCountries([]);
    setDegrees([]);
    setFunding([]);
    setStatuses([]);
  }

  function openDetails(id: string) {
    setSelectedId(id);
    setTab("eligibility");

    // List and details scroll independently.
    // The list stays at its current position.
  }

  // ====================================================
  // FILTER SCHOLARSHIPS
  // ====================================================

  const visible = useMemo(
    () =>
      scholarships
        .filter((s) => {
          if (focusedScholarshipIds.length && !savedOnly && !showFullCatalog && !focusSet.has(s.id)) return false;
          if (profileScope && !candidateSet.has(s.id)) return false;
          if (
            savedOnly &&
            !saved.includes(s.id)
          ) {
            return false;
          }

          const searchable = [
            s.name,
            s.provider,
            s.university,
            s.notes,
            ...countriesOf(s),
            ...(s.fields || []),
          ]
            .filter(Boolean)
            .join(" ")
            .toLowerCase();

          if (
            query.trim() &&
            !searchable.includes(
              query.trim().toLowerCase()
            )
          ) {
            return false;
          }

          if (
            countries.length &&
            !countriesOf(s).some(
              (country) =>
                countries.includes(country)
            )
          ) {
            return false;
          }

          // Unknown degree coverage is
          // not automatically ineligible.
          if (
            degrees.length &&
            !degrees.some(d => scholarshipDegreeMatches(s,d))
          ) {
            return false;
          }

          if (
            funding.length &&
            !funding.includes(
              s.funding_type || ""
            )
          ) {
            return false;
          }

          if (
            statuses.length &&
            !statuses.includes(
              statusFor(
                resultsById.get(s.id)
              ).tone
            )
          ) {
            return false;
          }

          return true;
        })
        .sort((a, b) =>
          sort === "status"
            ? ({success: 0, warning: 1, danger: 2, neutral: 3}[statusFor(resultsById.get(a.id)).tone] - {success: 0, warning: 1, danger: 2, neutral: 3}[statusFor(resultsById.get(b.id)).tone] || (a.name || a.id).localeCompare(b.name || b.id))
            : sort === "country"
            ? (
                countriesOf(a)[0] || ""
              ).localeCompare(
                countriesOf(b)[0] || ""
              )
            : (
                a.name || a.id
              ).localeCompare(
                b.name || b.id
              )
        ),
    [
      scholarships,
      focusSet,
      focusedScholarshipIds.length,
      showFullCatalog,
      profileScope,
      candidateSet,
      savedOnly,
      saved,
      query,
      countries,
      degrees,
      funding,
      statuses,
      resultsById,
      sort,
    ]
  );

  // ====================================================
  // SELECTED SCHOLARSHIP
  // ====================================================

  const selected = selectedId
    ? scholarships.find(
        (s) => s.id === selectedId
      )
    : undefined;

  // Evaluation belongs to the selected scholarship.
  const assessment = selected
    ? resultsById.get(selected.id)
    : undefined;

  const selectedStatus =
    statusFor(assessment);
  const staged = selected ? stagedPreviews[selected.id] : undefined;
  const stagedEvidence = staged?.status === "partial_prolog_preview" &&
    staged.staged_requirements_result?.reasoning_engine === "swi_prolog"
      ? staged.staged_requirements_result : null;

  // The signed route screen and programme admission preview are separate
  // from catalogue eligibility and are never used for ranking.
  const bounded = assessment?.boundedInitial;
  const reviewedBounded = bounded && selected?.id === bounded.scholarship_id &&
    assessment?.status === "unknown" && !assessment.evaluationPerformed &&
    bounded.catalog_wide_release === false &&
    bounded.overall_catalog_scholarship_eligibility === "unknown" &&
    bounded.evaluation_performed === true && bounded.reasoning_engine === "swi_prolog" &&
    ["eligible", "ineligible", "unknown"].includes(bounded.status) &&
    Array.isArray(bounded.conditions) && bounded.conditions.length > 0 ? bounded : null;
  const admission = staged?.nus_computing_admission_preview;
  const reviewedAdmission = admission && !assessment?.geographyUncertain &&
    ["nus_research_scholarship", "nus_asean_research_scholarship"].includes(selected?.id ?? "") &&
    !!admission.selected_programme_id &&
    admission.selected_programme_id === analyzedProfile?.selected_verified_programme_id &&
    admission.scope === "NUS_Computing_PhD_reviewed_initial_admission_conditions_ONLY" &&
    admission.overall_admission_eligibility === "unknown" &&
    admission.overall_scholarship_eligibility === "unknown" &&
    admission.admission_automation_activated === false && admission.reasoning_engine === "swi_prolog" &&
    ["satisfied", "violated", "unknown"].includes(admission.status) &&
    Array.isArray(admission.conditions) && admission.conditions.length > 0 ? admission : null;

  const sourceIds = selected
    ? [
        ...new Set([
          ...(selected.source_ids || []),

          ...(selected.verification?.source_id
            ? [
                selected.verification.source_id,
              ]
            : []),

          ...(assessment?.sourceIds || []),
        ]),
      ]
    : [];

  // ====================================================
  // SIDEBAR FILTERS
  // ====================================================

  const filters = (
    <div className="spd-filters">
      <h3>Search &amp; Filters</h3>

      <label className="spd-search-label">
        Search scholarships

        <input
          type="search"
          value={query}
          onChange={(e) =>
            setQuery(e.target.value)
          }
          placeholder="Search scholarships..."
        />
      </label>

      <fieldset>
        <legend>Degree Level</legend>

        {[
          "bachelor",
          "master",
          "research_master",
          "phd",
        ].map((d) => (
          <label key={d}>
            <input
              type="checkbox"
              checked={degrees.includes(d)}
              onChange={() =>
                toggle(
                  d,
                  degrees,
                  setDegrees
                )
              }
            />

            {degreeLabel(d)}
          </label>
        ))}
      </fieldset>

      <fieldset>
        <legend>Destination Countries</legend>

        <input
          type="search"
          aria-label="Search countries"
          placeholder="Search countries..."
          value={countryQuery}
          onChange={(e) =>
            setCountryQuery(e.target.value)
          }
        />

        {allCountries
          .filter((c) =>
            c
              .toLowerCase()
              .includes(
                countryQuery.toLowerCase()
              )
          )
          .slice(
            0,
            showAllCountries
              ? undefined
              : 5
          )
          .map((c) => (
            <label key={c}>
              <input
                type="checkbox"
                checked={countries.includes(c)}
                onChange={() =>
                  toggle(
                    c,
                    countries,
                    setCountries
                  )
                }
              />

              {c}
            </label>
          ))}

        {allCountries.length > 5 && (
          <button
            type="button"
            className="spd-filter-link"
            onClick={() =>
              setShowAllCountries(
                (v) => !v
              )
            }
          >
            {showAllCountries
              ? "Show fewer"
              : "Show more"}
          </button>
        )}
      </fieldset>

      <fieldset>
        <legend>Funding Type</legend>

        {allFunding.map((f) => (
          <label key={f}>
            <input
              type="checkbox"
              checked={funding.includes(f)}
              onChange={() =>
                toggle(
                  f,
                  funding,
                  setFunding
                )
              }
            />

            {pretty(f)}
          </label>
        ))}
      </fieldset>

      <fieldset>
        <legend>Eligibility Status</legend>

        {(
          [
            [
              "success",
              "Requirements met",
            ],
            [
              "warning",
              "Needs review",
            ],
            [
              "neutral",
              "Not verified / evaluated",
            ],
            [
              "danger",
              "Requirements not met",
            ],
          ] as [StatusTone, string][]
        ).map(([tone, title]) => (
          <label key={tone}>
            <input
              type="checkbox"
              checked={statuses.includes(
                tone
              )}
              onChange={() =>
                toggle(
                  tone,
                  statuses,
                  setStatuses
                )
              }
            />

            {title}
          </label>
        ))}
      </fieldset>

      <button
        type="button"
        className="spd-filter-link"
        onClick={resetFilters}
      >
        Clear all filters
      </button>
    </div>
  );

  // ====================================================
  // RENDER
  // ====================================================

  return (
    <div
      className={`sdb-app spd-dashboard ${
        selected
          ? "spd-dashboard--open"
          : "spd-dashboard--closed"
      }`}
    >
      {/* FILTERS GO INTO SHARED SIDEBAR */}

      {filterSlot
        ? createPortal(
            filters,
            filterSlot
          )
        : (
          <div className="spd-filter-fallback">
            {filters}
          </div>
        )}

      {/* SCHOLARSHIP LIST */}

      <main
        className="sdb-main spd-list"
        aria-label="Scholarship opportunities"
      >
        <header className="spd-heading">
          <span className="spd-eyebrow">
            SCHOLARPATH DISCOVERY
          </span>

          <h1>
            {savedOnly
              ? "Saved Scholarships"
              : "Scholarship Opportunities"}
          </h1>

          <p>
            {savedOnly
              ? "Review your bookmarked opportunities."
              : "Find scholarships that match your academic goals and review verified criteria."}
          </p>
        </header>

        {hasResults && focusedScholarshipIds.length > 0 && !savedOnly && (
          <div className="spd-screening-summary" role="status">
            <strong>Scholarship eligibility — SWI-Prolog screening</strong>
            {demoProfile && <p className="spd-demo-banner">Fictional demo profile — not an actual scholarship application.</p>}
            <div className="spd-view-switch" role="group" aria-label="Result scope">
              <button type="button" aria-pressed={profileScope} onClick={() => {setShowAllEvaluated(false);setShowFullCatalog(false);setSelectedId(null);resetFilters();}}>For my profile</button>
              <button type="button" aria-pressed={showAllEvaluated && !showFullCatalog} onClick={() => {setShowAllEvaluated(true);setShowFullCatalog(false);setSelectedId(null);resetFilters();}}>All {focusedScholarshipIds.length} evaluated</button>
            </div>
            <details className="spd-reference-controls" open={showFullCatalog || undefined}>
              <summary>Reference catalog (optional)</summary>
              <p>Browse all catalog records, including limited research reviews. Reference entries are not released eligibility decisions.</p>
              <button type="button" aria-pressed={showFullCatalog} onClick={() => {setShowFullCatalog(true);resetFilters();}}>Full catalog</button>
            </details>
            <p className="spd-muted">{profileScope ? `${readyResultCounts.total} evaluated awards in your degree and destination search scope.` : showFullCatalog ? "Full catalog includes unevaluated reference entries. Counts below cover released policies only." : "All released outcomes, including other degrees and destinations."} Counts are before manual filters.</p>
            <div className="sp-screening-counts"><span className="sp-count-met"><b>{readyResultCounts.eligible}</b> Requirements met</span><span className="sp-count-review"><b>{readyResultCounts.unknown}</b> Need review</span><span className="sp-count-notmet"><b>{readyResultCounts.ineligible}</b> Not met</span></div>
            <p className="spd-plain-result">{readyResultCounts.eligible === 0 && readyResultCounts.unknown > 0 ? "No confirmed eligible options yet. Open a yellow card to see what still needs checking." : readyResultCounts.eligible > 0 ? "Green means the reviewed initial conditions are met, not that an award has been granted." : "Review the criteria or explore other options."}</p>
            <p className="spd-muted">Yellow: not enough verified information. Red: a reviewed requirement failed. Deadline and funding are separate.</p>
            {profileBudget === "0" && <p className="spd-budget-hint">Your annual budget is USD 0. Review funding gaps and living costs under Benefits; tuition support alone may not cover all costs.</p>}
            <details className="spd-scope-details"><summary>About these results</summary><p>Results below assess initial scholarship requirements only; English score readiness, admission and competitive selection are separate. Final scope: 10 catalog-released initial eligibility policies (4 Bachelor, 4 Coursework, 2 Research). Five bounded research reviews remain in the full catalog as reference, not final eligibility. Expired cycles are assessed separately from application availability. Degree and destination filtering is not an eligibility decision. Programme field fit is assessed separately.</p></details>
            <button type="button" onClick={onPrograms}>Explore matched programmes &amp; self-funded alternatives →</button>
          </div>
        )}

        {analysisBusy && <div className="spd-guidance" role="status">Re-evaluating your updated profile with SWI-Prolog… Old results have been cleared.</div>}
        {analysisError && <div className="spd-guidance spd-guidance--error" role="alert">{analysisError} <button type="button" onClick={onProfile}>Review profile and retry</button></div>}
        {hasResults && analyzedProfile && !savedOnly && <section className="spd-tools" aria-label="Decision support tools">
          <strong>Decision support tools</strong><p>Compare options, plan costs or test a change without editing your profile.</p>
          <div className="spd-tool-grid">
            <button type="button" className="spd-tool--blue" aria-pressed={tool === "compare"} onClick={() => setTool(tool === "compare" ? null : "compare")}>⇄ <b>Compare &amp; rank</b><small>Includes sensitivity</small></button>
            <button type="button" className="spd-tool--purple" aria-pressed={tool === "whatif"} onClick={() => setTool(tool === "whatif" ? null : "whatif")}>↗ <b>What-if</b><small>Test profile changes</small></button>
            <button type="button" className="spd-tool--teal" disabled={!selectedId} onClick={() => setTab("benefits")}>▣ <b>Financial planning</b><small>{selectedId ? "Selected award" : "Open an award first"}</small></button>
          </div>
          <div hidden={tool !== "compare"} aria-label="Profile-based comparison"><p className="spd-muted">Selected programmes are reviewed independently of the open detail panel. Missing, pending or failed reviewed components require review, not scholarship rejection. Initial scholarship results do not certify full admission. Unselected programmes remain unassessed.</p><DecisionComparison suggestedIds={comparisonIds} catalog={comparisonCatalog} annualBudgetUsd={profileBudget}/>{portfolioCandidates.length>0&&<ApplicationPortfolio key={JSON.stringify(portfolioCandidates)} candidates={portfolioCandidates}/>}</div>
          {focusedScholarshipIds.length === 10 && <div hidden={tool !== "whatif"}><ProfileWhatIf key={programmeRequestKey} profile={whatIfProfile ?? analyzedProfile} ids={focusedScholarshipIds} expanded={tool === "whatif"} names={Object.fromEntries(scholarships.map(s => [s.id,s.name ?? s.id]))}/></div>}
        </section>}

        <div className="spd-search">
          <span aria-hidden="true">
            <DiscoveryIcon name="search" />
          </span>

          <input
            type="search"
            value={query}
            onChange={(e) =>
              setQuery(e.target.value)
            }
            placeholder="Search scholarships by name, university, or keyword..."
            aria-label="Search scholarships"
          />
        </div>

        <div className="spd-toolbar">
          <div className="spd-chips">
            {degrees.map((d) => (
              <button
                type="button"
                key={d}
                onClick={() =>
                  toggle(
                    d,
                    degrees,
                    setDegrees
                  )
                }
              >
                {degreeLabel(d)} ×
              </button>
            ))}

            {countries.map((c) => (
              <button
                type="button"
                key={c}
                onClick={() =>
                  toggle(
                    c,
                    countries,
                    setCountries
                  )
                }
              >
                {c} ×
              </button>
            ))}

            {degrees.length +
              countries.length +
              funding.length +
              statuses.length >
              0 && (
              <button
                type="button"
                className="spd-clear"
                onClick={resetFilters}
              >
                Clear all
              </button>
            )}
          </div>

          <div className="spd-sort">
            <span>
              {visible.length} results
            </span>

            <select
              aria-label="Sort scholarships"
              value={sort}
              onChange={(e) =>
                setSort(
                  e.target.value
                )
              }
            >
              <option value="status">
                Eligibility status
              </option>
              <option value="name">
                Name A–Z
              </option>

              <option value="country">
                Country A–Z
              </option>
            </select>
          </div>
        </div>

        <div className="spd-cards">
          {!visible.length && (
            <div className="spd-empty">
              <h3>
                No scholarships match your filters
              </h3>

              <p>
                Try adjusting the filters
                or review your saved opportunities.
              </p>

              <button
                type="button"
                onClick={resetFilters}
              >
                Clear filters
              </button>
            </div>
          )}

          {visible.map((s) => {
            const row = resultsById.get(s.id);
            const state = statusFor(row);
            const progress = row?.evaluationPerformed && row.reasoningEngine === "swi_prolog" && row.evidenceAudit?.evidence_status === "ready" && !row.error && !row.geographyUncertain && row.conditions.length ? rootProgress(row.conditions) : null;

            const bookmarked =
              saved.includes(s.id);

            return (
              <article
                className={`spd-card ${
                  selectedId === s.id
                    ? "spd-card--selected"
                    : ""
                }`}
                key={s.id}
              >
                <button type="button" className="sp-campus-trigger" aria-label={`Open ${s.name || s.id}`} onClick={() => openDetails(s.id)}><CampusVisual key={s.id} institution={s} /></button>

                <div className="spd-card-content">
                  <h2>
                    {s.name || s.id}
                  </h2>

                  <p className="spd-provider">
                    {s.provider ||
                      s.university ||
                      "Provider not recorded"}
                  </p>

                  <div className="spd-meta">
                    <span>
                      <DiscoveryIcon name="pin" />{" "}
                      {countriesOf(s).join(", ") ||
                        "Not recorded"}
                    </span>

                    <span>
                      <DiscoveryIcon name="degree" />{" "}
                      {discoveryDegreeLevels(s)
                        .map(degreeLabel)
                        .join(" / ") ||
                        "Not recorded"}
                    </span>

                    <span>
                      <DiscoveryIcon name="funding" />{" "}
                      {pretty(s.funding_type)}
                    </span>
                  </div>

                  {progress && <div className="spd-card-progress"><span>✓ {progress.met}/{progress.total} checks met</span>{progress.unknown > 0 && <span className="spd-card-review">? {progress.unknown} to review</span>}{progress.failed > 0 && <span className="spd-card-failed">× {progress.failed} not met</span>}</div>}
                  {hasResults && !focusSet.has(s.id) && <p className="spd-card-guidance">Reference only — no released eligibility result.</p>}
                  {hasResults && focusSet.has(s.id) && <p className={`spd-card-guidance spd-card-guidance--${state.tone}`}>{state.tone === "success" ? "Initial conditions met — award not guaranteed." : state.tone === "danger" ? "See which reviewed condition failed." : state.tone === "warning" ? "Open Eligibility to review missing facts and answer them." : "No verified eligibility conclusion."}</p>}
                  <div className="spd-card-bottom">
                    <Badge {...state} />

                    <button
                      type="button"
                      className="spd-detail-button"
                      onClick={() =>
                        openDetails(s.id)
                      }
                      aria-label={`View details for ${
                        s.name || s.id
                      }`}
                    >
                      View Details

                      <span aria-hidden="true">
                        →
                      </span>
                    </button>
                    {officialScholarshipLink(s.official_scholarship_url) && (
                      <a
                        className="spd-official-link"
                        href={officialScholarshipLink(s.official_scholarship_url) || undefined}
                        target="_blank"
                        rel="noopener noreferrer"
                        aria-label={`Open official scholarship website for ${s.name || s.id}`}
                      >
                        Official Website ↗
                      </a>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  className="spd-bookmark"
                  aria-pressed={bookmarked}
                  aria-label={
                    bookmarked
                      ? "Remove from saved"
                      : "Save scholarship"
                  }
                  onClick={() =>
                    toggleSaved(s.id)
                  }
                >
                  <DiscoveryIcon name="bookmark" />
                </button>
              </article>
            );
          })}
        </div>

        <p className="spd-footnote">
          ScholarPath evaluates documented
          requirements, not admission probability.
          Application dates are shown separately when reviewed; this is not a live portal check. <a href={`${import.meta.env.BASE_URL}campus/credits.txt`} target="_blank" rel="noopener noreferrer">Campus photo credits ↗</a>
        </p>
      </main>

      {/* DETAILS FOR THE SELECTED SCHOLARSHIP */}

      {selected && (
        <aside
          ref={detailRef}
          className="sdb-detail spd-detail"
          aria-label={`Details for ${
            selected.name || selected.id
          }`}
        >
          <div className="sp-campus-header">
            <CampusVisual key={selected.id} institution={selected} hero />
            <div className="spd-detail-actions">
            <button type="button" className="sp-hero-save" aria-label={saved.includes(selected.id) ? "Remove from saved" : "Save scholarship"} aria-pressed={saved.includes(selected.id)} onClick={() => toggleSaved(selected.id)}><DiscoveryIcon name="bookmark" /></button>

            <button
              type="button"
              aria-label="Close details"
              onClick={() =>
                setSelectedId(null)
              }
            >
              ×
            </button>
            </div>
          </div>

          <div className="spd-detail-heading">
            

            <div>
              <h2>
                {selected.name ||
                  selected.id}
              </h2>

              <p>
                {selected.provider ||
                  selected.university ||
                  "Provider not recorded"}
              </p>
            </div>
          </div>

          <div className="spd-detail-meta spd-meta">
            <span>
              <DiscoveryIcon name="pin" />{" "}
              {countriesOf(selected).join(", ") ||
                "Not recorded"}
            </span>

            <span>
              <DiscoveryIcon name="degree" />{" "}
              {discoveryDegreeLevels(selected)
                .map(degreeLabel)
                .join(" / ") ||
                "Not recorded"}
            </span>

            <span>
              <DiscoveryIcon name="funding" />{" "}
              {pretty(
                selected.funding_type
              )}
            </span>
          </div>

          {officialScholarshipLink(selected.official_scholarship_url) ? (
            <div className="spd-official-destination">
              <a
                href={officialScholarshipLink(selected.official_scholarship_url) || undefined}
                target="_blank"
                rel="noopener noreferrer"
              >
                Official Scholarship Website ↗
              </a>
              {selected.official_link_scope === "official_scheme_or_programme_page" && (
                <small>Official programme or scholarship-scheme page; check the specific award and intake.</small>
              )}
            </div>
          ) : (
            <p className="spd-muted">An official scholarship page has not been verified.</p>
          )}

          {hasResults && !focusSet.has(selected.id) && <p className="spd-reference-active">Reference only — not one of the ten released initial eligibility policies.</p>}

          {/* DETAIL TABS */}

          <div
            className="spd-tabs"
            role="tablist"
            aria-label="Scholarship information"
          >
            {(
              [
                "overview",
                "eligibility",
                "benefits",
                "sources",
              ] as Tab[]
            ).map((t) => (
              <button
                type="button"
                key={t}
                role="tab"
                aria-selected={
                  tab === t
                }
                className={
                  tab === t
                    ? "spd-tab--active"
                    : ""
                }
                onClick={() =>
                  setTab(t)
                }
              >
                {pretty(t)}
              </button>
            ))}
          </div>

          <div className="spd-detail-body">
            {/* OVERVIEW */}

            {tab === "overview" && (
              <section>
                <h3>
                  Scholarship Overview
                </h3>

                <SummaryFacts
                  scholarship={selected}
                />

                {selected.notes && (
                  <div className="spd-note">
                    {selected.notes}
                  </div>
                )}

                {selected.application_round_guidance?.nature === "application_window_information_only" && (
                  <div className="spd-note" data-testid="scholarship-round-guidance">
                    <h4>Application rounds — {selected.application_round_guidance.cycle}</h4>
                    {selected.application_round_guidance.rounds.map(round => (
                      <p key={round.id}>
                        <strong>{round.audience}:</strong>{" "}
                        {round.intakes.join(" / ")}.{" "}
                        {round.opens && round.closes
                          ? `Applications ${round.opens} to ${round.closes}. `
                          : round.status_as_of_2026_12_10 === "closed"
                            ? "Round closed as of 10 December 2026. "
                            : "Date not confirmed. "}
                        {round.note}
                      </p>
                    ))}
                    <small>{selected.application_round_guidance.notice}{" "}
                      <a href={selected.application_round_guidance.source_url}
                        target="_blank" rel="noopener noreferrer">Official Griffith key dates ↗</a>
                    </small>
                  </div>
                )}

                <button
                  type="button"
                  className="spd-detail-button"
                  onClick={() =>
                    setTab("eligibility")
                  }
                >
                  Review Eligibility →
                </button>
              </section>
            )}

            {/* ELIGIBILITY */}

            {tab === "eligibility" && (
              <section>
                <h3>
                  Eligibility Summary
                </h3>

                <p className="spd-muted">
                  Your declared profile compared
                  with the recorded criteria
                  of this scholarship.
                </p>

                <div
                  className={`spd-evaluation spd-evaluation--${selectedStatus.tone}`}
                >
                  <div className="spd-evaluation-head">
                    <span>
                      Reviewed initial eligibility status
                    </span>

                    <Badge {...selectedStatus} />
                  </div>

                  <p>{selectedStatus.tone === "success" ? "Your supplied facts meet the reviewed initial scholarship conditions. Programme English scores, evidence validity and competitive selection are separate and may remain unknown. This does not guarantee admission or a scholarship award." : selectedStatus.tone === "danger" ? "At least one required condition failed under the reviewed rules. Check the red rows below." : selectedStatus.tone === "warning" ? "A confirmed result is not available yet. Check the yellow rows or evaluation notes below; unanswered facts are not failures." : "Analyze your profile or check the official source. No verified conclusion is available."}</p>
                  {assessment?.reason && <details><summary>Technical evaluation note</summary><p>{assessment.reason}</p></details>}
                </div>

                {hasResults && assessment?.evaluationPerformed && !assessment.error &&
                  assessment.reasoningEngine === "swi_prolog" && assessment.evidenceAudit?.evidence_status === "ready" &&
                  comparisonCandidateIds.includes(selected.id) && POLICY_GROUPS[selected.id] && (
                    <button type="button" className="spd-review-facts" onClick={() => onReviewPolicy(POLICY_GROUPS[selected.id])}>
                      Open all detailed inputs →
                    </button>
                  )}

                <details className="spd-note" aria-label="Application availability separate from scholarship eligibility">
                  <summary><strong>Application Status: {assessment?.applicationStatus
                    ? ({open: "Open", closed: "Closed", upcoming: "Upcoming", unknown: "Unknown"} as const)[assessment.applicationStatus.status]
                    : "Unknown"}</strong></summary>
                  <p>
                    {assessment?.applicationStatus?.status === "closed"
                      ? `The verified application deadline for ${assessment.applicationStatus.cycle ?? "this"} cycle has passed. You can still simulate historical eligibility.`
                      : assessment?.applicationStatus?.status === "open"
                      ? "The verified application window includes the date shown below."
                      : assessment?.applicationStatus?.status === "upcoming"
                      ? "The verified application window has not opened yet."
                      : assessment?.applicationStatus?.reason === "partial_day_boundary"
                        ? "This date contains a partial application window; check the published local time."
                        : "A general application window is not established. Unknown does not mean closed."}
                    {assessment?.applicationStatus?.closes_on
                      ? ` Deadline: ${assessment.applicationStatus.closes_on}${assessment.applicationStatus.deadline_time ? ` (${assessment.applicationStatus.deadline_time})` : ""}.` : ""}
                    {assessment?.applicationStatus?.as_of_date
                      ? ` Calendar date: ${assessment.applicationStatus.as_of_date} (${assessment.applicationStatus.calendar_timezone ?? "UTC"}). Not a live portal check.` : ""}
                  </p>
                  {assessment?.applicationStatus?.opens_on && <p>Opens: {assessment.applicationStatus.opens_on}{assessment.applicationStatus.opening_time ? ` (${assessment.applicationStatus.opening_time})` : ""}.</p>}
                  {assessment?.applicationStatus?.application_mode && <p><strong>Application process: </strong>{{automatic_consideration: "Automatic consideration", admission_linked_statement: "Admission-linked statement", separate_application: "Separate scholarship application"}[assessment.applicationStatus.application_mode]}.</p>}
                  {assessment?.applicationStatus?.note && <p>{assessment.applicationStatus.note}</p>}
                  {assessment?.applicationStatus?.rounds?.map(round => (
                    <p key={round.id}><strong>{round.audience}: {round.status}.</strong>{round.opens_on ? ` ${round.opens_on} to ${round.closes_on}.` : round.closes_on ? ` Deadline: ${round.closes_on}.` : ""}</p>
                  ))}
                  {assessment?.applicationStatus?.source_reviewed_on && <p>Calendar source reviewed: {assessment.applicationStatus.source_reviewed_on}.</p>}
                  {assessment?.applicationStatus?.verified_round === "international_round_1" && (
                    <p><strong>Monash international Round 1: {assessment.applicationStatus.verified_round_status === "closed" ? "Closed" : "Opening not verified"}.</strong> This does not establish whether the scholarship's other rounds are closed.</p>
                  )}
                  {assessment?.applicationStatus?.published_other_round?.round === "international_round_3" && (
                    <p><strong>Monash international Round 3: 31 August (published schedule).</strong> The official source does not verify this date for the 2027 cycle, so the 2027 application status remains Unknown.</p>
                  )}
                  {assessment?.applicationStatus?.source_url && (
                    <a href={assessment.applicationStatus.source_url} target="_blank" rel="noopener noreferrer">
                      Official application source
                    </a>
                  )}
                  <p>Application status does not determine academic eligibility or award selection.</p>
                </details>

                {assessment?.evaluationPerformed &&
                  assessment.reasoningEngine === "swi_prolog" &&
                  selected?.verification?.review_scope ===
                    "initial_substantive_eligibility_to_be_considered_NOT_award_or_acceptance" && (
                    <details className="spd-note" aria-label="Published initial eligibility scope">
                      <summary><strong>Eligibility scope and award selection</strong></summary>
                      <p>
                        SWI-Prolog checks the published initial eligibility conditions.
                        Academic merit selection, an actual scholarship offer,
                        acceptance, and payments are separate and not guaranteed.
                        Applicant declarations and the course offer require evidence.
                      </p>
                    </details>
                  )}

                {hasResults && analyzedProfile && focusedScholarshipIds.includes(selected.id) && <AcademicReadiness key={JSON.stringify([selected.id, analyzedProfile])} id={selected.id} profile={analyzedProfile} awardConditions={assessment?.conditions ?? []} onProfile={onEditProfileFact} course={programmeSelections[selected.id] ?? ""} contexts={programmeContexts} onSelect={code=>onSelectProgramme(selected.id,code)} onContext={onProgrammeContext}/>}

                {assessment?.evaluationPerformed &&
                assessment.reasoningEngine === "swi_prolog" &&
                assessment.evidenceAudit
                  ?.evidence_status === "ready" &&
                assessment.conditions.length > 0 ? (
                  <div className="spd-tree">
                    {hasResults && !assessment.geographyUncertain && focusedScholarshipIds.includes(selected.id) && comparisonCandidateIds.includes(selected.id) && analyzedProfile ? <GuidedEligibility key={selected.id} id={selected.id} conditions={assessment.conditions} onApply={answers=>onApplyAnswers(selected.id,answers)} onProfile={onEditProfileFact} onDetailedInputs={POLICY_GROUPS[selected.id] ? ()=>onReviewPolicy(POLICY_GROUPS[selected.id]) : selected.id === "maastricht_nl_high_potential_scholarship" ? onReviewMaastricht : selected.id === "bristol_think_big_scholarship" ? onReviewBristol : onProfile}/>
                    : <EligibilityTree title="Documented eligibility conditions" compact conditions={assessment.conditions}/>}
                  </div>
                ) : (
                  <div className="spd-unverified">
                    <strong>
                      Detailed eligibility
                      not yet established
                    </strong>

                    <p>
                      Missing or unverified
                      evidence must remain unknown;
                      it is not treated as a
                      failed requirement.
                    </p>
                  </div>
                )}

                {analyzedProfile && <details className="spd-note spd-gpa-reference"><summary><strong>Academic GPA &amp; official equivalence</strong></summary><ScholarshipGpaReference key={selected.id} fixedScholarshipId={selected.id} grade={String(analyzedProfile.gpa ?? "")} maximumGrade={String(analyzedProfile.gpa_scale ?? "")} initialPassMark={String(analyzedProfile.gpa_minimum_passing_grade ?? "")} initialQualification={String(analyzedProfile.gpa_qualification_type ?? "")} initialIntake={String(analyzedProfile.griffith_commencement_intake ?? "")} onEditGpaDetails={()=>onEditProfileFact("gpa_qualification_type")}/></details>}
                {hasResults && reviewedBounded && (
                  <div className="spd-note" aria-label="Verified research route prerequisites">
                    <strong>Verified research route — SWI-Prolog</strong>
                    <p>Entry cycle: {reviewedBounded.entry_cycle ?? "Unknown"}. Initial prerequisite result: <strong>
                      {reviewedBounded.status === "eligible" ? "Meets reviewed prerequisites" :
                        reviewedBounded.status === "ineligible" ? "Does not meet reviewed prerequisites" : "Unknown"}
                    </strong>.</p>
                    <p>Overall scholarship eligibility remains unknown; this is not admission or an award decision.</p>
                    <EligibilityTree title="Source-reviewed route conditions" conditions={reviewedBounded.conditions ?? []}/>
                    {reviewedBounded.joint_home_role_preview && <section aria-label="Monash joint award home institution">
                      <strong>Joint award home institution — separate policy component</strong>
                      <p>Result: {reviewedBounded.joint_home_role_preview.status}. Joint programme eligibility is not established.</p>
                      {reviewedBounded.joint_home_role_preview.reasoning_engine === "swi_prolog" && <EligibilityTree title="Home institution condition (SWI-Prolog)" conditions={reviewedBounded.joint_home_role_preview.conditions}/>}
                      {reviewedBounded.joint_home_role_preview.official_source_url === "https://www.monash.edu/graduate-research/programs-industry/research-degrees/joint-research-awards" && <a href={reviewedBounded.joint_home_role_preview.official_source_url} target="_blank" rel="noopener noreferrer">Official joint award information</a>}
                      <p>{reviewedBounded.joint_home_role_preview.notice}</p>
                    </section>}
                    {reviewedBounded.declared_minimum_preview?.reasoning_engine === "swi_prolog" && <section aria-label="Monash combined academic and English components">
                      <strong>Declared academic qualification + English proficiency</strong>
                      <p>Combined component result: {reviewedBounded.declared_minimum_preview.status}. This is not full admission or scholarship eligibility.</p>
                      <EligibilityTree title="Combined minimum components (SWI-Prolog)" conditions={reviewedBounded.declared_minimum_preview.conditions}/>
                      <p>{reviewedBounded.declared_minimum_preview.notice}</p>
                    </section>}
                    {reviewedBounded.scholarship_id === "monash_graduate_scholarship" && reviewedBounded.official_application_award_terms?.selection_procedure_reference?.source_url === "https://publicpolicydms.monash.edu/Monash/documents/1935809" && reviewedBounded.official_application_award_terms.selection_procedure_reference.stipend_duration_reference && <section aria-label="Monash published stipend and selection terms">
                      <strong>Published stipend duration and competitive selection</strong>
                      <p>PhD: {reviewedBounded.official_application_award_terms.selection_procedure_reference.stipend_duration_reference.phd_eft_years} equivalent full-time years; Research Master: {reviewedBounded.official_application_award_terms.selection_procedure_reference.stipend_duration_reference.research_master_eft_years} years. Previous study may reduce the period; part-time duration is pro rata. Actual award and future rates are not guaranteed.</p>
                      <p>Full-time and first-class honours or equivalent are competitive priorities, not universal eligibility cutoffs. Concurrent stipends are permitted in principle (4.28.3), but the termination provision 6.3.7 also applies; confirm the specific award combination before counting it. Part-time and external study have exceptions; full-time preference is not a blanket exclusion.</p>
                      <a href={reviewedBounded.official_application_award_terms.selection_procedure_reference.source_url} target="_blank" rel="noopener noreferrer">Official scholarship procedure (v3.1)</a>
                    </section>}
                    {reviewedBounded.academic_entry_preview && <section aria-label="Monash standard academic qualification component">
                      <strong>Monash academic qualification — standard entry component</strong>
                      <p>Result: {reviewedBounded.academic_entry_preview.status}. Not a complete admission or scholarship verdict.</p>
                      {reviewedBounded.academic_entry_preview.reasoning_engine === "swi_prolog" && <EligibilityTree title="Standard academic pathways (SWI-Prolog)" conditions={reviewedBounded.academic_entry_preview.conditions}/>}
                      <p>{reviewedBounded.academic_entry_preview.notice}</p>
                      {reviewedBounded.academic_entry_preview.official_source_url === "https://www.monash.edu/graduate-research/study/apply/admission-criteria" && <a href={reviewedBounded.academic_entry_preview.official_source_url} target="_blank" rel="noopener noreferrer">Official academic entry requirements</a>}
                    </section>}
                    {reviewedBounded.language_score_preview && <section aria-label="Monash IT language score component">
                      <strong>Monash IT language score component — not full English eligibility</strong>
                      <p>Result: {reviewedBounded.language_score_preview.reasoning_engine === "swi_prolog" ? reviewedBounded.language_score_preview.status : "Unknown — no comparable scores"}.</p>
                      <p>Enter optional individual skills on the same certificate. TOEFL needs an exact test date. Validity, test format and alternative English pathways are not decided here.</p>
                      {reviewedBounded.language_score_preview.reasoning_engine === "swi_prolog" && <EligibilityTree title="Published score thresholds (SWI-Prolog)" conditions={reviewedBounded.language_score_preview.conditions}/>}
                      {reviewedBounded.language_score_preview.official_source_url === "https://www.monash.edu/graduate-research/study/apply/english-language-proficiency-requirements-for-admission" && <a href={reviewedBounded.language_score_preview.official_source_url} target="_blank" rel="noopener noreferrer">Official Monash graduate research language requirements</a>}
                    </section>}
                    {reviewedBounded.language_test_pathway && <section aria-label="Monash approved English test pathway">
                      <strong>Monash approved English test pathway (SWI-Prolog)</strong>
                      <p>Result: {reviewedBounded.language_test_pathway.status}. A failed test pathway does not exclude other English proficiency routes. An application date is needed for this dated check; missing information remains Unknown.</p>
                      {reviewedBounded.language_test_pathway.reasoning_engine === "swi_prolog" && <EligibilityTree title="Score, test centre, application date and commencement validity" conditions={reviewedBounded.language_test_pathway.conditions}/>}
                      <p>{reviewedBounded.language_test_pathway.notice}</p>
                    </section>}
                    {reviewedBounded.prior_english_study && <section aria-label="Monash alternative English study pathway">
                      <strong>Monash alternative English pathway (SWI-Prolog)</strong>
                      <p>Published prerequisites: {reviewedBounded.prior_english_study.status}. University recognition is separate.</p>
                      {reviewedBounded.prior_english_study.reasoning_engine === "swi_prolog" && <EligibilityTree title="Alternative English pathway conditions" conditions={reviewedBounded.prior_english_study.conditions}/>}
                      <p>{reviewedBounded.prior_english_study.notice}</p>
                      {reviewedBounded.prior_english_study.official_source_url === "https://www.monash.edu/graduate-research/study/apply/english-language-proficiency-requirements-for-admission" && <a href={reviewedBounded.prior_english_study.official_source_url} target="_blank" rel="noopener noreferrer">Official alternative English pathways</a>}
                    </section>}
                    {reviewedBounded.application_timing && <section aria-label="Separate scholarship application timing">
                      <strong>Application round — separate from academic eligibility</strong>
                      <p>{reviewedBounded.application_timing.official_opening_date && <>Opening date: {reviewedBounded.application_timing.official_opening_date}. </>}Closing date: {reviewedBounded.application_timing.official_deadline_date ?? "Not verified"}. Result: {reviewedBounded.application_timing.reasoning_engine === "swi_prolog" ? reviewedBounded.application_timing.status : "Unknown — not evaluated"}.</p>
                      {reviewedBounded.application_timing.reasoning_engine === "swi_prolog" && <EligibilityTree title="Application timing check (SWI-Prolog)" conditions={reviewedBounded.application_timing.conditions ?? []}/>}
                      {reviewedBounded.application_timing.official_source_url?.startsWith("https://") && <a href={reviewedBounded.application_timing.official_source_url} target="_blank" rel="noopener noreferrer">Official round information</a>}
                      {reviewedBounded.application_timing.automatic_consideration?.reasoning_engine === "swi_prolog" && <>
                        <p>Automatic consideration in this round: {reviewedBounded.application_timing.automatic_consideration.status}.</p>
                        <EligibilityTree title="New application and round conditions — not award selection" conditions={reviewedBounded.application_timing.automatic_consideration.conditions}/>
                      </>}
                      {reviewedBounded.application_timing.official_window_source_url === "https://www.monash.edu/graduate-research/study/apply" && <p><a href={reviewedBounded.application_timing.official_window_source_url} target="_blank" rel="noopener noreferrer">Official round opening and enrolment period</a>: {reviewedBounded.application_timing.published_enrolment_period}.</p>}
                      <p>Timing does not override the prerequisite result or imply an award.</p>
                    </section>}

                  </div>
                )}
                {hasResults && reviewedAdmission && (
                  <div className="spd-note" aria-label="Separate NUS admission prerequisites">
                    <strong>NUS Computing PhD — separate admission prerequisites (SWI-Prolog)</strong>
                    <p>Reviewed admission subset: <strong>{reviewedAdmission.status}</strong>. Overall admission and scholarship eligibility are not established by this check.</p>
                    <p>Language scores are taken from your profile. Test validity, special cases and new TOEFL scale comparability require further review.</p>
                    <EligibilityTree title="Programme admission conditions — not scholarship eligibility" conditions={reviewedAdmission.conditions ?? []}/>
                    {reviewedAdmission.official_source_url === "https://www.comp.nus.edu.sg/programmes/pg/phdis/admissions/" && (
                      <a href={reviewedAdmission.official_source_url} target="_blank" rel="noopener noreferrer">Official NUS admission requirements</a>
                    )}
                  </div>
                )}

                {hasResults && !focusSet.has(selected.id) && !assessment?.evaluationPerformed && (
                  <details className="spd-unverified" aria-label="Partial Prolog preview">
                    <summary><strong>SWI-Prolog staged criteria preview — NOT final eligibility</strong></summary>
                    <p>
                      The scholarship has not passed the full evidence release gate.
                      The information below checks only source-reviewed conditions.
                      A satisfied subset does not mean you qualify for the award.
                    </p>
                    {stagedEvidence && Array.isArray(stagedEvidence.conditions) ? (
                      <>
                        {staged?.published_initial_policy_assessment?.reasoning_engine === "swi_prolog" &&
                         staged.published_initial_policy_assessment.scope === "reviewed_public_initial_applicant_conditions_only" &&
                         staged.published_initial_policy_assessment.prolog_status === stagedEvidence.status && (
                          <div className="spd-unverified" aria-label="Published initial policy assessment">
                            <strong>Published initial eligibility criteria (SWI-Prolog)</strong>
                            <p>
                              {staged.published_initial_policy_assessment.status === "meets_published_initial_conditions"
                                ? "Meets the reviewed publicly published initial conditions."
                                : staged.published_initial_policy_assessment.status === "fails_published_initial_conditions"
                                  ? "Does not meet the reviewed publicly published initial conditions."
                                  : "More applicant evidence is needed to check the published initial conditions."}
                              {" "}Checked {staged.published_initial_policy_assessment.checked_requirement_count} requirements.
                            </p>
                            <p>Scholarship award and overall eligibility: <strong>not determined</strong>. {staged.published_initial_policy_assessment.notice}</p>
                          </div>
                        )}
                        <p>
                          Staged conditions: {staged?.staged_requirement_count ?? 0}.
                          Prolog subset result: <strong>{stagedEvidence.status || "unknown"}</strong>.
                          Overall scholarship eligibility: <strong>unknown</strong>.
                        </p>
                        <EligibilityTree
                          title="Prolog staged subset — incomplete policy"
                          conditions={stagedEvidence.conditions}
                        />
                        {!!staged?.unresolved_staged_inputs?.length && (
                          <div>
                            <strong>Information to clarify for the staged rules</strong>
                            <ul>
                              {staged.unresolved_staged_inputs.map((item, index) => (
                                <li key={`${item.field}-${index}`}>
                                  {pretty(item.field)} — {item.input_state === "supplied_but_unresolved"
                                    ? "supplied but not comparable or conclusive"
                                    : "missing or not comparable"}
                                  {item.is_applicability_prerequisite ? " (scope prerequisite)" : ""}
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </>
                    ) : (
                      <p>
                        {staged?.status === "no_verified_staged_criteria"
                          ? "No staged conditions are available for this scholarship."
                          : stagedPreviewError || "Staged Prolog preview unavailable or its evidence is incomplete."}
                      </p>
                    )}
                  </details>
                )}

                {hasResults && analyzedProfile && (
                  <details className="spd-unverified" aria-label="Prolog what-if simulation">
                    <summary><strong>What-if — SWI-Prolog eligibility comparison</strong></summary>
                    <p>{focusSet.has(selected.id) ? "Compare reviewed initial requirements for this scholarship. Admission and award selection remain separate." : "Reference only: compare reviewed route prerequisites or staged subsets, not overall eligibility."}</p>
                    <details className="spd-reference-controls" key={selectedId ?? "none"}>
                      <summary>Advanced scope — reference previews</summary>
                      <p>All-catalog simulations check staged subsets only, not overall eligibility. Limited research routes retain their reviewed prerequisite scope.</p>
                      <label>
                        Comparison scope
                        <select aria-label="Comparison scope" disabled={whatIfBusy} value={whatIfScope} onChange={(e) => {
                          setWhatIfScope(e.target.value as "selected" | "catalog");
                          setWhatIfField("is_full_time_study");
                          setWhatIfValue("true");
                          setWhatIfError("");
                          setWhatIfResult(null);
                        }}>
                          <option value="selected">This scholarship</option>
                          <option value="catalog">All 54 catalog scholarships (staged only)</option>
                        </select>
                      </label>
                    </details>
                    {whatIfScope === "catalog" && <p className="spd-reference-active" role="status">Active scope: all 54 catalog records — staged preview only.</p>}
                    <label>
                      Change field
                      <select aria-label="Change field" disabled={whatIfBusy} value={whatIfField} onChange={(e) => {
                        setWhatIfField(e.target.value);
                        setWhatIfValue(e.target.value === "gpa" ? "" : e.target.value === "ielts" ? "7.0" : "true");
                        setWhatIfResult(null);
                        setWhatIfError("");
                      }}>
                        {scenarioOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
                      </select>
                    </label>
                    <label>
                      Scenario value
                      {whatIfField === "gpa" || whatIfField === "ielts" ? (
                        <input disabled={whatIfBusy} type="number" min="0" max={whatIfField === "ielts" ? "9" : String(analyzedProfile.gpa_scale ?? "")}
                          step={whatIfField === "ielts" ? "0.5" : "0.01"} value={whatIfValue}
                          onChange={(e) => { setWhatIfValue(e.target.value); setWhatIfResult(null); }}
                          placeholder={whatIfField === "ielts" ? "IELTS overall" : "GPA"} />
                      ) : (
                        <select disabled={whatIfBusy} value={whatIfValue} onChange={(e) => { setWhatIfValue(e.target.value); setWhatIfResult(null); }}>
                          <option value="true">Yes</option>
                          <option value="false">No</option>
                          <option value="unknown">Not specified</option>
                        </select>
                      )}
                    </label>
                    {whatIfField === "ielts" && <p className="spd-muted">For a scenario changing both overall and skill scores, use the profile-wide What-if panel. Existing certificate details must remain coherent.</p>}
                    <button type="button" className="spd-detail-button" disabled={whatIfBusy}
                      onClick={() => { void runWhatIf(); }}>
                      {whatIfBusy ? "Comparing..." : "Run SWI-Prolog What-if"}
                    </button>
                    {whatIfError && <p role="alert">{whatIfError}</p>}
                    {whatIfResult?.selectedScholarshipId === selectedId && (
                      <div role="status">
                        {whatIfResult.scope === "selected" ? (
                          <p>{whatIfResult.verifiedEligibility ? "Verified initial eligibility" : whatIfResult.boundedResearch ? "Reviewed research route prerequisites" : "Staged subset only"}: <strong>{whatIfResult.rows[0]?.oldStatus ?? (whatIfResult.verifiedEligibility ? "Outside reviewed scope" : "not staged")}</strong>
                            {" → "}<strong>{whatIfResult.rows[0]?.newStatus ?? (whatIfResult.verifiedEligibility ? "Outside reviewed scope" : "not staged")}</strong>.
                            {whatIfResult.verifiedComparison?.comparison_performed === false ? " Not comparable; no eligibility transition inferred." : whatIfResult.rows[0]?.changed ? " Status changed." : " No status change."}
                            {whatIfResult.verifiedEligibility ? " This does not predict an award." : " This is not full eligibility."}</p>
                        ) : (
                          <>
                            <p><strong>{whatIfResult.changedCount}</strong> of <strong>{whatIfResult.rows.length}</strong> scholarships have a changed staged status. This is not a ranking or eligibility count.</p>
                            {whatIfResult.changedCount > 0 && (
                              <ul>
                                {whatIfResult.rows.filter((row) => row.changed).slice(0, 10).map((row) => (
                                  <li key={row.scholarshipId}>{row.scholarshipId}: {row.oldStatus ?? "not staged"} → {row.newStatus ?? "not staged"}</li>
                                ))}
                              </ul>
                            )}
                            {whatIfResult.changedCount > 10 && <p>Showing the first 10 changed staged statuses.</p>}
                          </>
                        )}
                        {whatIfResult.verifiedComparison && <div>{whatIfResult.verifiedComparison.comparison_performed !== false && <ConditionChanges before={whatIfResult.verifiedComparison.baseline_conditions} after={whatIfResult.verifiedComparison.scenario_conditions}/>}<EligibilityTree title="Baseline Prolog conditions" conditions={whatIfResult.verifiedComparison.baseline_conditions}/><EligibilityTree title="Scenario Prolog conditions" conditions={whatIfResult.verifiedComparison.scenario_conditions}/></div>}
                        {whatIfResult.boundedScreens?.map((screen, index) => (
                          <div key={index}>
                            <p><strong>{index === 0 ? "Baseline" : "Scenario"}</strong>: {screen.evaluation_performed
                              ? "SWI-Prolog" : "Outside verified scope — not evaluated"}</p>
                            {screen.evaluation_performed ? <EligibilityTree title="Reviewed route conditions" conditions={screen.conditions} />
                              : <p>{screen.reason ?? "No reviewed route result"}</p>}
                          </div>
                        ))}
                        {!whatIfResult.verifiedEligibility && <p>Overall scholarship eligibility remains <strong>unknown</strong> for all partial reviews.</p>}
                      </div>
                    )}
                  </details>
                )}

                {assessment && hasVerifiedCourseworkGap(assessment) && (
                  <div className="spd-unverified">
                    <strong>Additional academic information needed</strong>
                    <p>A verified prerequisite requires details of completed courses.
                    Missing information remains unknown, not failed.</p>
                    <button type="button" className="spd-detail-button"
                      onClick={onAddCoursework}>Add relevant courses</button>
                  </div>
                )}

                {focusedScholarshipIds.includes(selected.id) && selected.competitive_selection_review?.type === "competitive_selection_not_hard_eligibility" && <details className="spd-note spd-advisory">
                  <summary><strong>Documented competitive selection factors</strong></summary>
                  <ul>{selected.competitive_selection_review.criteria?.map((factor,i)=><li key={i}>{factor}</li>)}</ul>
                  <p>{selected.competitive_selection_review.award_decision}</p>
                  {selected.competitive_selection_review.source_url && <a href={selected.competitive_selection_review.source_url} target="_blank" rel="noopener noreferrer">Official selection criteria ↗</a>}
                </details>}
                {!focusedScholarshipIds.includes(selected.id) && <details className="spd-note spd-advisory">
                  <summary><strong>Competitive advantages (optional)</strong></summary>

                  <p>
                    Optional strengths such as
                    publications or research
                    experience should appear
                    only when the official
                    scholarship criteria support
                    them. They are not
                    automatically mandatory.
                  </p>
                </details>}

                {hasResults && selected?.id === "maastricht_nl_high_potential_scholarship" &&
                  assessment?.status !== "violated" && (
                  <div className="spd-unverified" aria-label="Maastricht contextual programme follow-up">
                    <strong>Want to check your specific Maastricht programme?</strong>
                    <p>ScholarPath first screens your general profile. Only then can you optionally enter the named Master's programme and other Maastricht-specific facts. The released preliminary scholarship eligibility check uses SWI-Prolog; this does not verify admission or promise an award.</p>
                    <button type="button" className="spd-detail-button" onClick={onReviewMaastricht}>
                      Review Maastricht-specific questions
                    </button>
                  </div>
                )}

                {hasResults && selected?.id === "bristol_think_big_scholarship" && (
                  <div className="spd-unverified" aria-label="Bristol contextual eligibility follow-up">
                    <strong>Want to review the Bristol Think Big conditions?</strong>
                    <p>After initial profile screening, provide optional Bristol-specific facts. Course offer and study route remain source-scoped; the initial eligibility check does not guarantee admission or an award.</p>
                    <button type="button" className="spd-detail-button" onClick={onReviewBristol}>
                      Review Bristol-specific questions
                    </button>
                  </div>
                )}
                {hasResults && selected?.id === "oxford_clarendon_scholarship" && (
                  <OxfordSelectedCoursePanel />
                )}
                {hasResults && selected?.id === "oxford_clarendon_scholarship" && (
                  <div className="spd-unverified" aria-label="Oxford contextual eligibility follow-up">
                    <strong>Want to check the Oxford Clarendon-specific conditions?</strong>
                    <p>Only after initial screening, review Oxford degree, deferral and course funding deadline facts. Missing claims remain UNKNOWN; no automatic eligibility release.</p>
                    <button type="button" className="spd-detail-button" onClick={onReviewOxford}>
                      Review Oxford-specific questions
                    </button>
                  </div>
                )}

                <div className="spd-action-row">
                  <button
                    type="button"
                    onClick={onProfile}
                  >
                    Edit My Profile
                  </button>

                  {hasResults && (
                    <button
                      type="button"
                      onClick={onResults}
                    >
                      Full Evaluation
                    </button>
                  )}
                </div>
              </section>
            )}

            {/* BENEFITS */}

            {tab === "benefits" && (
              <section>
                <h3>
                  Funding &amp; Benefits
                </h3>

                <div className="spd-facts">
                  <div>
                    <span>
                      Funding type
                    </span>

                    <strong>
                      {pretty(
                        selected.funding_type
                      )}
                    </strong>
                  </div>

                  <div>
                    <span>
                      Recorded coverage
                    </span>

                    <strong>
                      {selected.funding_coverage ||
                        pretty(selected.funding_details?.coverage_class)}
                    </strong>
                  </div>
                </div>

                {selected.funding_details && (
                  <div className="spd-advisory" data-testid="verified-funding-breakdown">
                    <h4>Recorded funding components</h4>
                    {selected.funding_details.tuition && (
                      <p><strong>Tuition:</strong> {selected.funding_details.tuition.coverage === "not_covered_by_this_award"
                        ? "Not covered by this award"
                        : selected.funding_details.tuition.coverage === "full_waiver"
                          ? "Full tuition fee offset (subject to award conditions)"
                          : pretty(selected.funding_details.tuition.coverage)}
                      </p>
                    )}
                    {selected.funding_details.award_options?.some((opt) => opt.fixed_tuition_contribution) ? (
                      <div data-testid="funding-alternative-options">
                        <strong>Tuition award alternatives (not combined):</strong>
                        {selected.funding_details.award_options.filter((opt) => opt.fixed_tuition_contribution).map((opt) => (
                          <p key={opt.option_id || `${opt.route}-${opt.fixed_tuition_contribution?.amount}`}>
                            {pretty(opt.route)}: {opt.fixed_tuition_contribution?.amount?.toLocaleString("en-GB") ?? "Not recorded"}
                            {` ${opt.fixed_tuition_contribution?.currency || ""} tuition discount`}
                            {opt.fixed_tuition_contribution?.frequency === "annual" ? " per eligible covered year" : " (first year only)"}
                          </p>
                        ))}
                        <p className="spd-muted">These are possible award levels, not multiple guaranteed payments. Do not sum these options.</p>
                      </div>
                    ) : null}
                    {selected.funding_details.award_duration?.undergraduate_years_max != null && (
                      <p><strong>Undergraduate duration:</strong> up to {selected.funding_details.award_duration.undergraduate_years_max} years, subject to renewal conditions.</p>
                    )}
                    {selected.funding_details.award_duration?.postgraduate_years_max != null && (
                      <p><strong>Postgraduate duration:</strong> first {selected.funding_details.award_duration.postgraduate_years_max} year only.</p>
                    )}
                    {selected.funding_details.stipend?.rates?.length ? (
                      <div>
                        <strong>Living stipend (published rates):</strong>
                        {selected.funding_details.stipend?.rates?.map((rate, index) => (
                          <p key={`${rate.degree || "degree"}-${index}`}>
                            {pretty(rate.degree)}: {rate.amount?.toLocaleString("en-AU") ?? "Not recorded"} {selected.funding_details?.stipend?.currency || ""}
                            {` / ${selected.funding_details?.stipend?.frequency || "year"}`}
                            {rate.rate_year ? ` (${rate.rate_year} rate)` : ""}
                            {rate.study_load ? `, ${pretty(rate.study_load)}` : ""}
                          </p>
                        ))}
                        {typeof selected.funding_details.stipend.part_time_rate_percent_of_full_time === "number" && (
                          <p>Approved part-time stipend: {selected.funding_details.stipend.part_time_rate_percent_of_full_time}% of the full-time rate.</p>
                        )}
                      </div>
                    ) : null}
                    {selected.funding_details.living_support?.coverage === "not_included_in_this_award" && (
                      <p><strong>Living stipend:</strong> Not included in this award.</p>
                    )}
                    {selected.funding_details.award_duration && (
                      <p><strong>Maximum standard duration:</strong>{" "}
                        {selected.funding_details.award_duration.research_master_years_max != null
                          ? `${selected.funding_details.award_duration.research_master_years_max} years (Research Master); ` : ""}
                        {selected.funding_details.award_duration.phd_years_max != null
                          ? `${selected.funding_details.award_duration.phd_years_max} years (PhD)` : ""}
                        {selected.funding_details.award_duration.phd_extension_months === "up_to_6_when_approved"
                          ? "; PhD extension up to 6 months only if approved" : ""}.
                      </p>
                    )}
                    {selected.funding_details.review_status === "verified_components_not_exhaustive" && (
                      <p><strong>Scope:</strong> Verified components only; other award conditions may apply.</p>
                    )}
                    {selected.funding_details.policy_scope && <p className="spd-muted">{selected.funding_details.policy_scope}</p>}
                  </div>
                )}
                <p className="spd-muted">
                  An award for tuition fees does not imply a living stipend, and a stipend
                  does not imply a tuition waiver. Eligibility and final award selection
                  must be evaluated separately.
                </p>
                <FinancialPlanner key={`${selected.id}-${profileBudget}`} scholarshipId={selected.id} annualBudgetUsd={profileBudget} />
                {hasResults && <p className="spd-muted">Compare multiple alternatives in the profile-based comparison above the results list.</p>}
              </section>
            )}

            {/* SOURCES */}

            {tab === "sources" && (
              <section>
                <h3>
                  Official Sources &amp; Evidence
                </h3>

                <OfficialSources
                  ids={sourceIds}
                  registry={registry}
                />

                <EvidenceAuditPanel
                  audit={
                    assessment?.evidenceAudit
                  }
                  evaluationPerformed={
                    assessment?.evaluationPerformed ??
                    false
                  }
                  sourceIds={sourceIds}
                  sourceRegistry={registry}
                />
              </section>
            )}

            {/* SOURCES SHORTCUT */}

            {tab !== "sources" && (
              <section className="spd-source-shortcut">
                <h3>
                  Official Sources
                </h3>

                <OfficialSources
                  ids={sourceIds}
                  registry={registry}
                />

                <button
                  type="button"
                  className="spd-text-link"
                  onClick={() =>
                    setTab("sources")
                  }
                >
                  View Evidence Audit →
                </button>
              </section>
            )}

            <p className="spd-disclaimer">
              Eligibility is a rule-based
              assessment of documented criteria.
              It does not guarantee selection
              or scholarship funding.
            </p>

            <button
              type="button"
              className="spd-text-link"
              onClick={onHome}
            >
              Back to Home
            </button>
          </div>
        </aside>
      )}
    </div>
  );
}
