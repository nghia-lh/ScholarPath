
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";

import AcademicBackground from "./components/AcademicBackground";
import type { AcademicField } from "./components/AcademicBackground";

import DestinationPreferences from "./components/DestinationPreferences";
import GermanGradeConversion from "./components/GermanGradeConversion";

import ResearchExperience from "./components/ResearchExperience";
import type { ResearchExperienceRecord } from "./components/ResearchExperience";

import ResearchPapers from "./components/ResearchPapers";
import type { ResearchPaper } from "./components/ResearchPapers";

import ResearchProposal, {
  EMPTY_RESEARCH_PROPOSAL,
} from "./components/ResearchProposal";
import type { ResearchProposalData } from "./components/ResearchProposal";

import Qualifications from "./components/Qualifications";
import type {
  LanguageCertificate,
  AcademicTest,
} from "./components/Qualifications";

import EligibilityTree from "./components/EligibilityTree";
import type {
  EligibilityCondition,
  EligibilityStatus,
} from "./components/EligibilityTree";

import { discoverPrograms } from "./utils/programDiscovery";

import {
  countryMatches,
  isGeographicScopeLabel,
  normalizeCountry,
  scholarshipCountryMatches,
  scholarshipDegreeMatches,
  scholarshipGeographyUncertain,
} from "./utils/opportunityFilters";

import "./App.css";

// ==========================================================
// 1. CONFIGURATION
// ==========================================================

const API_URL = "http://127.0.0.1:8000";

const DEFAULT_COUNTRIES = [
  "Australia",
  "Austria",
  "Belgium",
  "Canada",
  "China",
  "Denmark",
  "Finland",
  "France",
  "Germany",
  "Hong Kong",
  "Ireland",
  "Italy",
  "Japan",
  "Netherlands",
  "New Zealand",
  "Norway",
  "Singapore",
  "South Korea",
  "Spain",
  "Sweden",
  "Switzerland",
  "Taiwan",
  "United Kingdom",
  "United States",
];

// ==========================================================
// 2. TYPES
// ==========================================================

type Verification = {
  status?: string;
  eligibility_automation_ready?: boolean;
  requirements_complete?: boolean;
};

type Program = {
  id: string;
  program_name?: string;
  university?: string;
  country?: string;
  degree_level?: string;
  field?: string;
  fields?: string[];
  verification?: Verification;
};

type Scholarship = {
  id: string;
  name?: string;
  provider?: string;
  university?: string;
  country?: string;
  countries?: string[];
  funding_type?: string;
  eligible_degree_levels?: string[];
  verification?: Verification;
};

type ProfileForm = {
  nationality: string;
  previous_field_of_study: string;
  target_field_of_study: string;
  target_degree_level: string;
  gpa: string;
  gpa_scale: string;
  budget_usd: string;
};

type EvaluationItem = {
  target_id: string;

  // Backend returns "admission", not "program".
  target_type: "admission" | "scholarship";

  status: EligibilityStatus;
  reason?: string;
  evaluation_performed: boolean;
  reasoning_engine?: string;
  conditions: EligibilityCondition[];
};

type EvaluationResponse = {
  overall_status: EligibilityStatus;
  reasoning_engine?: string;
  results: EvaluationItem[];
  note?: string;
};

type Assessment = {
  id: string;
  type: "program" | "scholarship";
  name: string;
  subtitle: string;
  status: EligibilityStatus;
  reason: string;
  conditions: EligibilityCondition[];
  evaluationPerformed: boolean;
  reasoningEngine?: string;
  geographyUncertain?: boolean;
  error?: string;
};

// ==========================================================
// 3. DEFAULT PROFILE
// ==========================================================

const EMPTY_PROFILE: ProfileForm = {
  nationality: "Vietnam",
  previous_field_of_study: "",
  target_field_of_study: "",
  target_degree_level: "",
  gpa: "",
  gpa_scale: "4.0",
  budget_usd: "",
};

const SAMPLE_PROFILE: ProfileForm = {
  nationality: "Vietnam",
  previous_field_of_study: "software_engineering",
  target_field_of_study: "artificial_intelligence",
  target_degree_level: "master",
  gpa: "3.6",
  gpa_scale: "4.0",
  budget_usd: "15000",
};

const STATUS_LABELS: Record<EligibilityStatus, string> = {
  satisfied: "Requirements Satisfied",
  violated: "Requirements Not Met",
  unknown: "More Information Needed",
};

const STATUS_ORDER: Record<EligibilityStatus, number> = {
  satisfied: 0,
  unknown: 1,
  violated: 2,
};

// ==========================================================
// 4. HELPERS
// ==========================================================

function toOptionalNumber(value: string): number | null {
  if (!value.trim()) return null;

  const number = Number(
    value.trim().replace(",", ".")
  );

  return Number.isFinite(number) ? number : null;
}

function isInvalidNumber(value: string): boolean {
  return (
    value.trim() !== "" &&
    toOptionalNumber(value) === null
  );
}

function displayDegree(value?: string): string {
  switch (value) {
    case "bachelor":
      return "Bachelor's";
    case "master":
      return "Master's";
    case "phd":
      return "PhD";
    default:
      return value || "Not specified";
  }
}

function normalizeStatus(
  value: unknown
): EligibilityStatus {
  if (value === "satisfied" || value === "violated") {
    return value;
  }

  return "unknown";
}

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : "Unexpected error.";
}

function removeLocalIds<T extends { id: string }>(
  items: T[]
): Array<Omit<T, "id">> {
  return items.map((item) => {
    const { id: _localId, ...data } = item;
    void _localId;
    return data;
  });
}

function statusCount(
  items: Assessment[],
  status: EligibilityStatus
): number {
  return items.filter(
    (item) => item.status === status
  ).length;
}

function qualificationYearIsValid(value: string): boolean {
  if (!value.trim()) return true;

  const year = Number(value);

  return (
    Number.isInteger(year) &&
    year >= 1950 &&
    year <= new Date().getFullYear()
  );
}

function getQualificationError(
  languages: LanguageCertificate[],
  academics: AcademicTest[]
): string | null {
  for (const item of languages) {
    if (!item.score.trim()) {
      return (
        `Please enter a score or level for ` +
        `${item.certificate}, or remove the empty certificate.`
      );
    }

    if (!qualificationYearIsValid(item.test_year)) {
      return (
        `Please enter a valid test year for ` +
        `${item.certificate}.`
      );
    }

    if (
      item.certificate === "IELTS Academic" ||
      item.certificate === "IELTS General Training"
    ) {
      const score = toOptionalNumber(item.score);

      if (
        score === null ||
        score < 0 ||
        score > 9 ||
        score * 2 !== Math.round(score * 2)
      ) {
        return (
          "IELTS overall must be between 0 and 9 " +
          "in 0.5-band increments."
        );
      }
    }
  }

  for (const item of academics) {
    if (!item.score.trim()) {
      return (
        `Please enter a score for ${item.exam}, ` +
        "or remove the empty test."
      );
    }

    if (!qualificationYearIsValid(item.test_year)) {
      return `Please enter a valid test year for ${item.exam}.`;
    }

    if (item.exam === "SAT") {
      const score = toOptionalNumber(item.score);

      if (
        score === null ||
        !Number.isInteger(score) ||
        score < 400 ||
        score > 1600 ||
        score % 10 !== 0
      ) {
        return (
          "SAT total score must be between 400 and 1600, " +
          "in increments of 10."
        );
      }
    }

    if (item.exam === "ACT") {
      const score = toOptionalNumber(item.score);

      if (
        score === null ||
        !Number.isInteger(score) ||
        score < 1 ||
        score > 36
      ) {
        return "ACT composite score must be between 1 and 36.";
      }
    }
  }

  return null;
}

function getLegacyIelts(
  certificates: LanguageCertificate[]
): number | null {
  // Only IELTS Academic can populate the legacy field.
  // Other language/academic tests are never converted.
  const record = certificates.find(
    (item) =>
      item.certificate === "IELTS Academic" &&
      item.score.trim() !== ""
  );

  return record
    ? toOptionalNumber(record.score)
    : null;
}

// ==========================================================
// 5. API
// ==========================================================

async function fetchJson<T>(
  path: string,
  signal: AbortSignal
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(
      `${API_URL}${path}`,
      { signal }
    );
  } catch (caught) {
    if (signal.aborted) throw caught;

    throw new Error(
      `Cannot connect to ${path}. Check FastAPI and CORS.`
    );
  }

  if (!response.ok) {
    throw new Error(
      `${path} returned HTTP ${response.status}`
    );
  }

  return (await response.json()) as T;
}

async function evaluateTargetApi(
  applicant: Record<string, unknown>,
  programId: string | null,
  scholarshipId: string | null
): Promise<EvaluationResponse> {
  const response = await fetch(
    `${API_URL}/api/verified/evaluate-profile`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        profile: applicant,
        program_id: programId,
        scholarship_id: scholarshipId,
      }),
    }
  );

  let data: unknown;

  try {
    data = await response.json();
  } catch {
    throw new Error(
      `Invalid evaluation API response: HTTP ${response.status}`
    );
  }

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;

    if (
      data &&
      typeof data === "object" &&
      "detail" in data
    ) {
      detail = JSON.stringify(data.detail);
    }

    throw new Error(detail);
  }

  if (
    !data ||
    typeof data !== "object" ||
    !("results" in data) ||
    !Array.isArray(data.results)
  ) {
    throw new Error(
      "Unexpected profile evaluation response."
    );
  }

  return data as EvaluationResponse;
}

function findEvaluationItem(
  response: EvaluationResponse,
  targetId: string,
  type: "admission" | "scholarship"
): EvaluationItem | undefined {
  return response.results.find(
    (item) =>
      item.target_id === targetId &&
      item.target_type === type
  );
}

function assessmentStatus(
  item: EvaluationItem | undefined,
  automationReady: boolean
): EligibilityStatus {
  if (!automationReady) return "unknown";

  if (!item || item.evaluation_performed !== true) {
    return "unknown";
  }

  return normalizeStatus(item.status);
}

// ==========================================================
// 6. EVALUATE PROGRAMS AND SCHOLARSHIPS
// ==========================================================

async function assessProgram(
  applicant: Record<string, unknown>,
  program: Program
): Promise<Assessment> {
  const base = {
    id: program.id,
    name: program.program_name ?? program.id,
    subtitle: [
      program.university,
      program.country,
      displayDegree(program.degree_level),
    ]
      .filter(Boolean)
      .join(" · "),
    type: "program" as const,
  };

  try {
    const response = await evaluateTargetApi(
      applicant,
      program.id,
      null
    );

    // FIX: Backend returns "admission".
    const item = findEvaluationItem(
      response,
      program.id,
      "admission"
    );

    const ready =
      program.verification
        ?.eligibility_automation_ready === true &&
      program.verification
        ?.requirements_complete === true;

    const status = assessmentStatus(
      item,
      ready
    );

    return {
      ...base,
      status,
      evaluationPerformed:
        ready && item?.evaluation_performed === true,
      reasoningEngine: item?.reasoning_engine,
      reason: !ready
        ? "Verified admission requirements are not complete enough for a final automated determination."
        : item?.reason ||
          "More information is required.",
      conditions:
        item?.evaluation_performed === true
          ? item.conditions ?? []
          : [],
    };
  } catch (caught) {
    return {
      ...base,
      status: "unknown",
      evaluationPerformed: false,
      reason: "Program evaluation could not be completed.",
      conditions: [],
      error: errorMessage(caught),
    };
  }
}

async function assessScholarship(
  applicant: Record<string, unknown>,
  scholarship: Scholarship,
  countries: string[]
): Promise<Assessment> {
  const geographyUncertain =
    scholarshipGeographyUncertain(
      scholarship,
      countries
    );

  const base = {
    id: scholarship.id,
    name: scholarship.name ?? scholarship.id,
    subtitle: [
      scholarship.provider,
      scholarship.country,
      scholarship.funding_type,
    ]
      .filter(Boolean)
      .join(" · "),
    type: "scholarship" as const,
    geographyUncertain,
  };

  try {
    const response = await evaluateTargetApi(
      applicant,
      null,
      scholarship.id
    );

    const item = findEvaluationItem(
      response,
      scholarship.id,
      "scholarship"
    );

    const ready =
      scholarship.verification
        ?.eligibility_automation_ready === true &&
      scholarship.verification
        ?.requirements_complete === true;

    const evaluated =
      ready && item?.evaluation_performed === true;

    const status = geographyUncertain
      ? "unknown"
      : assessmentStatus(item, ready);

    return {
      ...base,
      status,
      evaluationPerformed: evaluated,
      reasoningEngine: item?.reasoning_engine,
      reason: geographyUncertain
        ? "The scholarship's geographical coverage still needs verification for the selected destinations."
        : !ready
          ? "Verified scholarship eligibility rules are not yet complete."
          : item?.reason ||
            "More information is required.",
      conditions: evaluated
        ? item?.conditions ?? []
        : [],
    };
  } catch (caught) {
    return {
      ...base,
      status: "unknown",
      evaluationPerformed: false,
      reason: "Scholarship evaluation could not be completed.",
      conditions: [],
      error: errorMessage(caught),
    };
  }
}

async function evaluateInBatches<T, R>(
  items: T[],
  evaluator: (item: T) => Promise<R>,
  batchSize = 4
): Promise<R[]> {
  const results: R[] = [];

  for (
    let index = 0;
    index < items.length;
    index += batchSize
  ) {
    const batch = items.slice(index, index + batchSize);

    const evaluated = await Promise.all(
      batch.map(evaluator)
    );

    results.push(...evaluated);
  }

  return results;
}

// ==========================================================
// 7. RESULTS
// ==========================================================

function ResultCard({
  item,
}: {
  item: Assessment;
}) {
  const hasConditions =
    item.evaluationPerformed &&
    item.conditions.length > 0;

  return (
    <article className="result-item">
      <div className="result-heading">
        <strong>{item.name}</strong>

        <span
          className={`status-tag ${item.status}`}
        >
          {STATUS_LABELS[item.status]}
        </span>
      </div>

      <p className="helper-text">
        {item.subtitle}
      </p>

      <p>{item.reason}</p>

      {item.geographyUncertain && (
        <p className="helper-text">
          Destination eligibility is provisional and
          must be verified independently.
        </p>
      )}

      {item.error && (
        <p
          className="error-message"
          role="alert"
        >
          {item.error}
        </p>
      )}

      {hasConditions ? (
        <EligibilityTree
          title={
            item.type === "program"
              ? "Admission Requirements"
              : "Scholarship Eligibility Requirements"
          }
          conditions={item.conditions}
        />
      ) : (
        <div className="profile-completeness-notice">
          <strong>
            Detailed Eligibility Assessment Unavailable
          </strong>

          <p>
            This opportunity does not yet have a
            complete evaluated rule set. ScholarPath
            cannot confirm eligibility from the
            available information.
          </p>
        </div>
      )}

      {item.evaluationPerformed &&
        item.reasoningEngine && (
          <p className="helper-text">
            Reasoning engine:{" "}
            {item.reasoningEngine}
          </p>
        )}
    </article>
  );
}

function ResultSection({
  step,
  title,
  description,
  items,
}: {
  step: string;
  title: string;
  description: string;
  items: Assessment[];
}) {
  return (
    <>
      <div className="section-heading second-heading">
        <span className="step">{step}</span>

        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
      </div>

      <div className="program-discovery-summary">
        <strong>{items.length}</strong>

        <span>
          opportunities screened ·{" "}
          {statusCount(items, "satisfied")} satisfied ·{" "}
          {statusCount(items, "unknown")} unknown ·{" "}
          {statusCount(items, "violated")} not met
        </span>
      </div>

      {items.length === 0 && (
        <p className="academic-no-results">
          No recorded opportunities match these filters.
        </p>
      )}

      {items.map((item) => (
        <ResultCard
          key={`${item.type}-${item.id}`}
          item={item}
        />
      ))}
    </>
  );
}

// ==========================================================
// 8. MAIN APPLICATION
// ==========================================================

export default function App() {
  const [programs, setPrograms] =
    useState<Program[]>([]);

  const [scholarships, setScholarships] =
    useState<Scholarship[]>([]);

  const [academicFields, setAcademicFields] =
    useState<AcademicField[]>([]);

  const [catalogLoading, setCatalogLoading] =
    useState(true);

  const [apiReady, setApiReady] =
    useState(false);

  const [catalogError, setCatalogError] =
    useState("");

  const [profile, setProfile] =
    useState<ProfileForm>({
      ...EMPTY_PROFILE,
    });

  const [papers, setPapers] =
    useState<ResearchPaper[]>([]);

  const [
    researchExperiences,
    setResearchExperiences,
  ] = useState<ResearchExperienceRecord[]>([]);

  const [
    researchProposal,
    setResearchProposal,
  ] = useState<ResearchProposalData>({
    ...EMPTY_RESEARCH_PROPOSAL,
  });

  const [
    languageCertificates,
    setLanguageCertificates,
  ] = useState<LanguageCertificate[]>([]);

  const [
    academicTests,
    setAcademicTests,
  ] = useState<AcademicTest[]>([]);

  const [
    selectedCountries,
    setSelectedCountries,
  ] = useState<string[]>([]);

  const [programId, setProgramId] =
    useState("");

  const [
    programResults,
    setProgramResults,
  ] = useState<Assessment[]>([]);

  const [
    scholarshipResults,
    setScholarshipResults,
  ] = useState<Assessment[]>([]);

  const [hasEvaluated, setHasEvaluated] =
    useState(false);

  const [analyzing, setAnalyzing] =
    useState(false);

  const [error, setError] = useState("");

  const [sampleLoaded, setSampleLoaded] =
    useState(false);

  const profileRef =
    useRef<HTMLElement | null>(null);

  const resultsRef =
    useRef<HTMLElement | null>(null);

  const analysisVersionRef = useRef(0);

  const analysisLockRef = useRef(false);

  // ========================================================
  // 9. LOAD CATALOG
  // ========================================================

  useEffect(() => {
    const controller = new AbortController();

    async function loadData() {
      setCatalogLoading(true);
      setCatalogError("");
      setApiReady(false);

      const responses = await Promise.allSettled([
        fetchJson<{ status: string }>(
          "/api/health",
          controller.signal
        ),
        fetchJson<{ programs: Program[] }>(
          "/api/verified/programs",
          controller.signal
        ),
        fetchJson<{ scholarships: Scholarship[] }>(
          "/api/verified/scholarships",
          controller.signal
        ),
        fetchJson<{ fields: AcademicField[] }>(
          "/api/academic-fields",
          controller.signal
        ),
      ]);

      if (controller.signal.aborted) return;

      const [
        healthResult,
        programResult,
        scholarshipResult,
        fieldResult,
      ] = responses;

      const problems: string[] = [];

      if (healthResult.status === "fulfilled") {
        setApiReady(
          healthResult.value.status === "ok"
        );
      } else {
        problems.push(
          `Health: ${errorMessage(healthResult.reason)}`
        );
      }

      if (programResult.status === "fulfilled") {
        setPrograms(
          Array.isArray(programResult.value.programs)
            ? programResult.value.programs
            : []
        );
      } else {
        setPrograms([]);
        problems.push(
          `Programs: ${errorMessage(programResult.reason)}`
        );
      }

      if (scholarshipResult.status === "fulfilled") {
        setScholarships(
          Array.isArray(
            scholarshipResult.value.scholarships
          )
            ? scholarshipResult.value.scholarships
            : []
        );
      } else {
        setScholarships([]);
        problems.push(
          `Scholarships: ${errorMessage(
            scholarshipResult.reason
          )}`
        );
      }

      if (fieldResult.status === "fulfilled") {
        setAcademicFields(
          Array.isArray(fieldResult.value.fields)
            ? fieldResult.value.fields
            : []
        );
      } else {
        setAcademicFields([]);
        problems.push(
          `Academic Fields: ${errorMessage(
            fieldResult.reason
          )}`
        );
      }

      setCatalogError(problems.join(" | "));
      setCatalogLoading(false);
    }

    void loadData();

    return () => controller.abort();
  }, []);

  // ========================================================
  // 10. DISCOVERY
  // ========================================================

  const availableCountries = useMemo(() => {
    const catalogCountries = [
      ...programs
        .map((program) => program.country)
        .filter(
          (country): country is string =>
            Boolean(country)
        ),

      ...scholarships.flatMap((scholarship) => [
        ...(scholarship.countries ?? []),
        ...(scholarship.country
          ? [scholarship.country]
          : []),
      ]),
    ];

    const countries = new Map<string, string>();

    for (const country of [
      ...DEFAULT_COUNTRIES,
      ...catalogCountries,
    ]) {
      const normalized = normalizeCountry(country);

      if (
        normalized &&
        !isGeographicScopeLabel(country)
      ) {
        countries.set(normalized, country);
      }
    }

    return Array.from(countries.values()).sort(
      (a, b) => a.localeCompare(b)
    );
  }, [programs, scholarships]);

  const visiblePrograms = useMemo(() => {
    const matching = discoverPrograms(programs, {
      country: "",
      degreeLevel: profile.target_degree_level,
      targetFieldId:
        profile.target_field_of_study,
      academicFields,
    });

    return matching.filter((program) =>
      countryMatches(
        program.country,
        selectedCountries
      )
    );
  }, [
    programs,
    selectedCountries,
    profile.target_degree_level,
    profile.target_field_of_study,
    academicFields,
  ]);

  const visibleScholarships = useMemo(() => {
    return scholarships.filter(
      (scholarship) =>
        scholarshipCountryMatches(
          scholarship,
          selectedCountries
        ) &&
        scholarshipDegreeMatches(
          scholarship,
          profile.target_degree_level
        )
    );
  }, [
    scholarships,
    selectedCountries,
    profile.target_degree_level,
  ]);

  const selectedProgram = programs.find(
    (program) => program.id === programId
  );

  const selectedProgramCountry =
    selectedProgram?.country ?? "";

  const isGermanProgram =
    normalizeCountry(selectedProgramCountry) ===
    "germany";

  const selectedField = academicFields.find(
    (field) =>
      field.id === profile.target_field_of_study
  );

  const programDestinations = new Set(
    programs
      .map((program) => program.country)
      .filter(Boolean)
  ).size;

  const uncertainGeographyCount =
    visibleScholarships.filter((scholarship) =>
      scholarshipGeographyUncertain(
        scholarship,
        selectedCountries
      )
    ).length;

  // ========================================================
  // 11. PROFILE GUIDANCE
  // ========================================================

  const profileSuggestions = useMemo(() => {
    const suggestions: string[] = [];

    if (!profile.target_degree_level) {
      suggestions.push(
        "Select a specific degree level for more focused screening."
      );
    }

    if (!profile.gpa.trim()) {
      suggestions.push(
        "Add your GPA if it is available."
      );
    }

    if (
      !profile.target_field_of_study ||
      profile.target_field_of_study === "other"
    ) {
      suggestions.push(
        "Choose a target academic field if you have one."
      );
    }

    if (languageCertificates.length === 0) {
      suggestions.push(
        "Add language qualifications if you have them. This is optional."
      );
    }

    return suggestions;
  }, [
    profile.target_degree_level,
    profile.gpa,
    profile.target_field_of_study,
    languageCertificates.length,
  ]);

  // ========================================================
  // 12. INVALIDATE OLD RESULTS
  // ========================================================

  function clearEvaluation() {
    analysisVersionRef.current += 1;
    setProgramResults([]);
    setScholarshipResults([]);
    setHasEvaluated(false);
    setError("");
  }

  function updateProfile(
    key: keyof ProfileForm,
    value: string
  ) {
    setProfile((previous) => ({
      ...previous,
      [key]: value,
    }));

    clearEvaluation();
    setSampleLoaded(false);
  }

  function updateDegree(value: string) {
    setProfile((previous) => ({
      ...previous,
      target_degree_level: value,
    }));

    setProgramId("");
    clearEvaluation();
    setSampleLoaded(false);
  }

  function updateGpaScale(value: string) {
    setProfile((previous) => ({
      ...previous,
      gpa_scale: value,
      gpa: "",
    }));

    clearEvaluation();
    setSampleLoaded(false);
  }

  function updateSelectedCountries(countries: string[]) {
    setSelectedCountries(countries);
    setProgramId("");
    clearEvaluation();
    setSampleLoaded(false);
  }

  // ========================================================
  // 13. RESET AND SAMPLE
  // ========================================================

  function resetAll() {
    setProfile({ ...EMPTY_PROFILE });
    setPapers([]);
    setResearchExperiences([]);
    setResearchProposal({
      ...EMPTY_RESEARCH_PROPOSAL,
    });
    setLanguageCertificates([]);
    setAcademicTests([]);
    setSelectedCountries([]);
    setProgramId("");
    setSampleLoaded(false);
    clearEvaluation();
  }

  function trySampleProfile() {
    setProfile({ ...SAMPLE_PROFILE });
    setPapers([]);
    setResearchExperiences([]);
    setResearchProposal({
      ...EMPTY_RESEARCH_PROPOSAL,
    });

    setLanguageCertificates([
      {
        id: "sample-ielts",
        certificate: "IELTS Academic",
        score: "7.0",
        test_year: "2026",
      },
    ]);

    setAcademicTests([]);
    setSelectedCountries([]);
    setProgramId("");
    setSampleLoaded(true);
    clearEvaluation();

    requestAnimationFrame(() => {
      profileRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    });
  }

  // ========================================================
  // 14. ANALYZE PROFILE
  // ========================================================

  async function analyzeProfile(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (analysisLockRef.current) return;

    clearEvaluation();

    if (!apiReady || catalogError) {
      setError(
        "ScholarPath could not load its backend catalogs."
      );
      return;
    }

    if (
      isInvalidNumber(profile.gpa) ||
      isInvalidNumber(profile.budget_usd)
    ) {
      setError(
        "Please enter a valid GPA and annual budget."
      );
      return;
    }

    const qualificationError = getQualificationError(
      languageCertificates,
      academicTests
    );

    if (qualificationError) {
      setError(qualificationError);
      return;
    }

    const gpa = toOptionalNumber(profile.gpa);

    const budget = toOptionalNumber(
      profile.budget_usd
    );

    if (
      gpa !== null &&
      (gpa < 0 ||
        gpa > Number(profile.gpa_scale))
    ) {
      setError(
        "GPA must be within the selected grading scale."
      );
      return;
    }

    if (budget !== null && budget < 0) {
      setError(
        "Annual budget cannot be negative."
      );
      return;
    }

    if (
      visiblePrograms.length === 0 &&
      visibleScholarships.length === 0
    ) {
      setError(
        "No recorded opportunities match the selected filters."
      );
      return;
    }

    const applicant: Record<string, unknown> = {
      nationality:
        profile.nationality.trim() || null,

      previous_field_of_study:
        profile.previous_field_of_study || null,

      target_field_of_study:
        profile.target_field_of_study || null,

      degree_level:
        profile.target_degree_level || null,

      gpa,
      gpa_scale: profile.gpa_scale,
      budget_usd: budget,

      // Compatibility with existing IELTS rules.
      ielts: getLegacyIelts(languageCertificates),

      // Structured qualifications used in Module 11A.
      language_certificates:
        removeLocalIds(languageCertificates).map(
          (item) => ({
            ...item,
            score: item.score.trim(),
            test_year: item.test_year
              ? Number(item.test_year)
              : null,
          })
        ),

      academic_tests:
        removeLocalIds(academicTests).map(
          (item) => ({
            ...item,
            score: item.score.trim(),
            test_year: item.test_year
              ? Number(item.test_year)
              : null,
          })
        ),

      research_papers: removeLocalIds(papers),

      research_experiences:
        removeLocalIds(researchExperiences),

      research_proposal: researchProposal.status
        ? { ...researchProposal }
        : null,
    };

    const version = analysisVersionRef.current;

    analysisLockRef.current = true;
    setAnalyzing(true);

    try {
      const assessedPrograms =
        await evaluateInBatches(
          visiblePrograms,
          (program) =>
            assessProgram(applicant, program)
        );

      if (analysisVersionRef.current !== version) {
        return;
      }

      const assessedScholarships =
        await evaluateInBatches(
          visibleScholarships,
          (scholarship) =>
            assessScholarship(
              applicant,
              scholarship,
              selectedCountries
            )
        );

      if (analysisVersionRef.current !== version) {
        return;
      }

      assessedPrograms.sort(
        (a, b) =>
          STATUS_ORDER[a.status] -
          STATUS_ORDER[b.status]
      );

      assessedScholarships.sort(
        (a, b) =>
          STATUS_ORDER[a.status] -
          STATUS_ORDER[b.status]
      );

      setProgramResults(assessedPrograms);
      setScholarshipResults(assessedScholarships);
      setHasEvaluated(true);

      requestAnimationFrame(() => {
        if (analysisVersionRef.current === version) {
          resultsRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "start",
          });
        }
      });
    } catch (caught) {
      if (analysisVersionRef.current === version) {
        setError(errorMessage(caught));
      }
    } finally {
      analysisLockRef.current = false;
      setAnalyzing(false);
    }
  }

  // ========================================================
  // 15. RESULT SUMMARY
  // ========================================================

  const allResults = [
    ...programResults,
    ...scholarshipResults,
  ];

  const screeningTotal = allResults.length;

  const determinateCount = allResults.filter(
    (item) => item.status !== "unknown"
  ).length;

  const unknownCount =
    screeningTotal - determinateCount;

  // ========================================================
  // 16. RENDER
  // ========================================================

  return (
    <div className="app-shell">
      {/* HEADER */}

      <header className="site-header">
        <div className="brand">
          <span className="brand-mark">S</span>
          <span>ScholarPath</span>
        </div>

        <div className="header-actions">
          <span
            className={`system-indicator ${
              apiReady && !catalogError ? "ready" : ""
            }`}
          >
            <span className="status-dot" />

            {catalogLoading
              ? "Checking Connection"
              : apiReady && !catalogError
                ? "API Connected"
                : "API Unavailable"}
          </span>

          <button
            type="button"
            className="reset-button"
            onClick={resetAll}
          >
            Reset All
          </button>
        </div>
      </header>

      <main className="container">
        {/* HERO */}

        <section className="hero hero-light">
          <div className="hero-content">
            <span className="hero-eyebrow">
              DISCOVER · EVALUATE · PLAN
            </span>

            <h1>
              Find the right study abroad program
              and funding for you.
            </h1>

            <p>
              Explore international degrees and
              scholarships tailored to your goals,
              with clear, evidence-based eligibility
              insights.
            </p>

            <div className="hero-actions">
              <a
                className="hero-primary-btn"
                href="#opportunities-section"
              >
                Explore Programs
              </a>

              <button
                type="button"
                className="hero-secondary-btn"
                onClick={trySampleProfile}
              >
                Try Sample Profile
              </button>
            </div>

            <div className="hero-features">
              <span>
                Transparent eligibility reasoning
              </span>

              <span>
                International opportunities
              </span>
            </div>
          </div>

          <aside className="program-snapshot">
            <div className="snapshot-topline">
              <span className="snapshot-label">
                STUDY ABROAD OVERVIEW
              </span>
            </div>

            <div
              className="snapshot-icon"
              aria-hidden="true"
            >
              🌍
            </div>

            <h3>Your Global Study Journey</h3>

            <p className="snapshot-university">
              Explore university programs and scholarship
              opportunities across destinations.
            </p>

            <div className="snapshot-divider" />

            <div className="snapshot-detail">
              <span>Recorded Programs</span>

              <strong>
                {catalogLoading
                  ? "..."
                  : programs.length}
              </strong>
            </div>

            <div className="snapshot-detail">
              <span>Recorded Scholarships</span>

              <strong>
                {catalogLoading
                  ? "..."
                  : scholarships.length}
              </strong>
            </div>

            <div className="snapshot-detail">
              <span>Program Destinations</span>

              <strong>
                {catalogLoading
                  ? "..."
                  : programDestinations}
              </strong>
            </div>

            <div className="snapshot-footnote">
              Catalog counts do not represent every
              worldwide opportunity or eligibility.
            </div>
          </aside>
        </section>

        {catalogError && (
          <div
            className="error-message"
            role="alert"
          >
            Catalog loading error: {catalogError}
          </div>
        )}

        {/* MAIN FORM */}

        <form onSubmit={analyzeProfile}>
          <div className="workspace redesigned-workspace">
            {/* ACADEMIC PROFILE */}

            <section
              className="panel profile-panel"
              id="profile-section"
              ref={profileRef}
            >
              <div className="section-heading">
                <span className="step">01</span>

                <div>
                  <h2>Build Your Academic Profile</h2>

                  <p>
                    Tell us about your academic
                    background, qualifications and
                    research experience.
                  </p>
                </div>
              </div>

              {sampleLoaded && (
                <div className="sample-notice">
                  A sample student profile has been loaded.
                  Replace these values with your actual
                  information before using the results.
                </div>
              )}

              <label>
                Nationality

                <input
                  type="text"
                  value={profile.nationality}
                  onChange={(event) =>
                    updateProfile(
                      "nationality",
                      event.target.value
                    )
                  }
                  placeholder="e.g. Vietnam"
                />
              </label>

              <label>
                Target Degree Level

                <select
                  value={profile.target_degree_level}
                  onChange={(event) =>
                    updateDegree(event.target.value)
                  }
                >
                  <option value="">
                    All degree levels
                  </option>

                  <option value="bachelor">
                    Bachelor's
                  </option>

                  <option value="master">
                    Master's
                  </option>

                  <option value="phd">
                    PhD
                  </option>
                </select>
              </label>

              <AcademicBackground
                fields={academicFields}
                previousField={
                  profile.previous_field_of_study
                }
                targetField={
                  profile.target_field_of_study
                }
                loading={catalogLoading}
                onPreviousFieldChange={(value) =>
                  updateProfile(
                    "previous_field_of_study",
                    value
                  )
                }
                onTargetFieldChange={(value) => {
                  updateProfile(
                    "target_field_of_study",
                    value
                  );

                  setProgramId("");
                }}
              />

              <div className="field-grid">
                <label>
                  GPA

                  <input
                    type="number"
                    min="0"
                    max={Number(profile.gpa_scale)}
                    step="0.01"
                    value={profile.gpa}
                    onChange={(event) =>
                      updateProfile(
                        "gpa",
                        event.target.value
                      )
                    }
                    placeholder="Enter GPA"
                  />
                </label>

                <div className="form-field">
                  <span className="field-label">
                    GPA Scale
                  </span>

                  <div
                    className="segmented-control"
                    role="group"
                    aria-label="GPA Scale"
                  >
                    {["4.0", "10.0"].map((scale) => (
                      <button
                        key={scale}
                        type="button"
                        className={
                          profile.gpa_scale === scale
                            ? "active"
                            : ""
                        }
                        aria-pressed={
                          profile.gpa_scale === scale
                        }
                        onClick={() =>
                          updateGpaScale(scale)
                        }
                      >
                        {scale}
                      </button>
                    ))}
                  </div>
                </div>

                <label>
                  Annual Budget (USD)

                  <input
                    type="number"
                    min="0"
                    step="100"
                    value={profile.budget_usd}
                    onChange={(event) =>
                      updateProfile(
                        "budget_usd",
                        event.target.value
                      )
                    }
                    placeholder="e.g. 15000"
                  />
                </label>
              </div>

              <div className="budget-suggestions">
                <span>Quick select:</span>

                {[
                  { label: "$0", value: "0" },
                  { label: "$15,000", value: "15000" },
                  { label: "$30,000", value: "30000" },
                ].map((option) => (
                  <button
                    type="button"
                    key={option.value}
                    className={
                      profile.budget_usd === option.value
                        ? "budget-chip active"
                        : "budget-chip"
                    }
                    onClick={() =>
                      updateProfile(
                        "budget_usd",
                        option.value
                      )
                    }
                  >
                    {option.label}
                  </button>
                ))}
              </div>

              <Qualifications
                languageCertificates={
                  languageCertificates
                }
                academicTests={academicTests}
                onLanguageChange={(items) => {
                  setLanguageCertificates(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
                onAcademicChange={(items) => {
                  setAcademicTests(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              />

              {isGermanProgram && (
                <GermanGradeConversion
                  country={selectedProgramCountry}
                  grade={profile.gpa}
                  maximumGrade={profile.gpa_scale}
                />
              )}

              <ResearchExperience
                experiences={researchExperiences}
                onChange={(items) => {
                  setResearchExperiences(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              />

              <ResearchPapers
                papers={papers}
                onChange={(items) => {
                  setPapers(items);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              />

              <ResearchProposal
                proposal={researchProposal}
                onChange={(value) => {
                  setResearchProposal(value);
                  clearEvaluation();
                  setSampleLoaded(false);
                }}
              />
            </section>

            {/* DISCOVERY */}

            <section
              className="panel catalog-panel"
              id="opportunities-section"
            >
              <div className="section-heading">
                <span className="step">02</span>

                <div>
                  <h2>Discover Programs</h2>

                  <p>
                    Explore programs across your
                    preferred destinations and
                    academic fields.
                  </p>
                </div>
              </div>

              <DestinationPreferences
                availableCountries={availableCountries}
                selectedCountries={selectedCountries}
                onChange={updateSelectedCountries}
              />

              <p className="helper-text">
                {selectedCountries.length === 0
                  ? "All recorded destinations are included."
                  : `${selectedCountries.length} preferred destination(s) selected.`}
              </p>

              <div className="program-discovery-summary">
                <strong>
                  {catalogLoading
                    ? "..."
                    : visiblePrograms.length}
                </strong>

                <span>
                  recorded programs match the
                  current filters
                </span>
              </div>

              {selectedField &&
                profile.target_field_of_study !==
                  "other" && (
                  <p className="academic-filter-caption">
                    Target field:{" "}
                    <strong>
                      {selectedField.name}
                    </strong>
                  </p>
                )}

              {visiblePrograms.length === 0 &&
                !catalogLoading &&
                !catalogError && (
                  <p className="academic-no-results">
                    No recorded university programs
                    match these filters. This does
                    not imply that no opportunities
                    exist worldwide.
                  </p>
                )}

              <label>
                University Program (Optional)

                <select
                  value={programId}
                  onChange={(event) => {
                    setProgramId(event.target.value);
                    clearEvaluation();
                  }}
                >
                  <option value="">
                    Automatic screening — All matching programs
                  </option>

                  {visiblePrograms.map((program) => (
                    <option
                      value={program.id}
                      key={program.id}
                    >
                      {program.program_name ??
                        "Unnamed Program"}
                      {" — "}
                      {program.university ??
                        "Unknown University"}
                    </option>
                  ))}
                </select>
              </label>

              <p className="helper-text">
                Selecting a program is optional.
                Automatic screening still covers
                all matching programs.
              </p>

              {selectedProgram && (
                <div className="selected-summary">
                  <strong>
                    {selectedProgram.program_name ??
                      selectedProgram.id}
                  </strong>

                  <span>
                    {[
                      selectedProgram.university,
                      selectedProgram.country,
                      displayDegree(
                        selectedProgram.degree_level
                      ),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </div>
              )}

              {/* SCHOLARSHIP DISCOVERY */}

              <div className="section-heading second-heading">
                <span className="step">03</span>

                <div>
                  <h2>Explore Scholarships</h2>

                  <p>
                    Screen recorded funding
                    opportunities independently
                    from university admission.
                  </p>
                </div>
              </div>

              <div className="program-discovery-summary">
                <strong>
                  {catalogLoading
                    ? "..."
                    : visibleScholarships.length}
                </strong>

                <span>
                  recorded scholarships match
                  destination and degree preferences
                </span>
              </div>

              {uncertainGeographyCount > 0 && (
                <p className="helper-text">
                  {uncertainGeographyCount} scholarship
                  candidate(s) have geographical coverage
                  that requires further verification.
                </p>
              )}

              {visibleScholarships.length === 0 &&
                !catalogLoading &&
                !catalogError && (
                  <p className="academic-no-results">
                    No recorded scholarships match
                    the selected filters.
                  </p>
                )}

              {visibleScholarships.length > 0 && (
                <div className="selected-summary">
                  <strong>
                    Automatic Scholarship Screening
                  </strong>

                  <span>
                    No individual scholarship selection
                    is required. All matching recorded
                    scholarships are screened.
                  </span>
                </div>
              )}

              <p className="helper-text">
                Scholarship eligibility is separate
                from program admission. Scholarship
                funding for a specific university
                program must be verified independently.
              </p>

              {/* PROFILE GUIDANCE */}

              {profileSuggestions.length > 0 && (
                <div
                  className="profile-completeness-notice"
                  role="status"
                >
                  <strong>
                    Improve Your Profile Assessment
                  </strong>

                  <p>
                    You can explore opportunities
                    with your current profile.
                    Additional information can improve
                    screening when an opportunity
                    has verified rules.
                  </p>

                  <p>Suggested information:</p>

                  <ul>
                    {profileSuggestions.map((message) => (
                      <li key={message}>
                        {message}
                      </li>
                    ))}
                  </ul>

                  <p>
                    These suggestions are optional.
                    Missing information is not
                    automatically a failed requirement.
                  </p>
                </div>
              )}

              <button
                type="submit"
                className="analyze-button"
                disabled={
                  analyzing ||
                  catalogLoading ||
                  !apiReady ||
                  Boolean(catalogError)
                }
              >
                {analyzing
                  ? "Analyzing Your Opportunities..."
                  : "Analyze My Profile"}
              </button>

              <p className="research-note">
                ScholarPath evaluates only supported,
                verified requirements. Missing
                criteria are reported as Unknown.
              </p>
            </section>
          </div>
        </form>

        {error && (
          <div
            className="error-message"
            role="alert"
          >
            {error}
          </div>
        )}

        {/* EXPLAINABLE RESULTS */}

        {hasEvaluated && (
          <section
            className="panel results-panel"
            id="results-section"
            ref={resultsRef}
          >
            <div className="section-heading">
              <span className="step">04</span>

              <div>
                <h2>
                  Opportunity Screening Results
                </h2>

                <p>
                  Admission and scholarship screening
                  using available verified rules.
                </p>
              </div>
            </div>

            <div className="program-discovery-summary">
              <strong>
                {screeningTotal}
              </strong>

              <span>
                opportunities screened ·{" "}
                {determinateCount} determinate results ·{" "}
                {unknownCount} unknown
              </span>
            </div>

            <p className="helper-text">
              An opportunity is marked Satisfied
              only when its recorded, complete
              verified requirement set has been
              evaluated successfully. This does
              not guarantee admission or funding.
            </p>

            <ResultSection
              step="05"
              title="University Program Results"
              description="Admission checks for recorded programs."
              items={programResults}
            />

            <ResultSection
              step="06"
              title="Scholarship Screening Results"
              description="Independent funding opportunity checks."
              items={scholarshipResults}
            />

            <p className="disclaimer">
              Results are limited to ScholarPath's
              recorded knowledge base. Satisfied
              conditions do not guarantee admission
              or scholarship funding. Always
              verify application requirements
              and deadlines with official sources.
            </p>
          </section>
        )}

        <footer>
          ScholarPath · Study Abroad Decision Support
          <br />
          Always verify admission requirements,
          language qualifications and scholarship
          deadlines through official sources.
        </footer>
      </main>
    </div>
  );
}
