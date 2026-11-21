
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";

import ResearchPapers from "./components/ResearchPapers";
import type { ResearchPaper } from "./components/ResearchPapers";

import ResearchExperience from "./components/ResearchExperience";
import type { ResearchExperienceRecord } from "./components/ResearchExperience";

import ResearchProposal, {
  EMPTY_RESEARCH_PROPOSAL,
} from "./components/ResearchProposal";
import type { ResearchProposalData } from "./components/ResearchProposal";

import GermanGradeConversion from "./components/GermanGradeConversion";

import "./App.css";

// ==========================================================
// ScholarPath — Application configuration
// ==========================================================

const API_BASE_URL = "http://127.0.0.1:8000";

// ==========================================================
// Types
// ==========================================================

type Program = {
  id: string;
  program_name?: string;
  university?: string;
  country?: string;
  degree_level?: string;
  field?: string;
  fields?: string[];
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
};

type EligibilityStatus = "satisfied" | "violated" | "unknown";

type EvaluationCondition = {
  field: string;
  operator?: string;
  expected?: unknown;
  actual?: unknown;
  status: EligibilityStatus;
  note?: string | null;
  source_ids?: string[];
};

type EvaluationItem = {
  target_id: string;
  target_type: string;
  name?: string;
  status: EligibilityStatus;
  reason?: string;
  evaluation_performed: boolean;
  conditions: EvaluationCondition[];
};

type EvaluationResult = {
  overall_status: EligibilityStatus;
  reasoning_engine?: string;
  results: EvaluationItem[];
  program_scholarship_coverage_checked?: boolean;
  note?: string;
};

type ProfileForm = {
  nationality: string;
  target_degree_level: string;
  gpa: string;
  gpa_scale: string;
  ielts: string;
  budget_usd: string;
};

// ==========================================================
// Default values
// ==========================================================

const EMPTY_PROFILE: ProfileForm = {
  nationality: "Vietnam",
  target_degree_level: "",
  gpa: "",
  gpa_scale: "4.0",
  ielts: "",
  budget_usd: "",
};

const SAMPLE_PROFILE: ProfileForm = {
  nationality: "Vietnam",
  target_degree_level: "master",
  gpa: "3.6",
  gpa_scale: "4.0",
  ielts: "7.0",
  budget_usd: "15000",
};

const STATUS_LABELS: Record<EligibilityStatus, string> = {
  satisfied: "Requirements Satisfied",
  violated: "Requirements Not Met",
  unknown: "More Information Needed",
};

const STATUS_DESCRIPTIONS: Record<EligibilityStatus, string> = {
  satisfied:
    "The evaluated mandatory requirements were satisfied. This does not guarantee admission or scholarship funding.",
  violated:
    "At least one evaluated mandatory requirement was not satisfied.",
  unknown:
    "There is not enough verified information to determine eligibility.",
};

// ==========================================================
// Helper functions
// ==========================================================

function optionalNumber(value: string): number | null {
  if (value.trim() === "") return null;

  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") {
    return "Not provided";
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
}

function formatFieldName(value: string): string {
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function degreeLabel(value?: string): string {
  const labels: Record<string, string> = {
    bachelor: "Bachelor's",
    master: "Master's",
    phd: "PhD",
  };

  return labels[value ?? ""] ?? value ?? "Not specified";
}

// Remove React-only IDs before sending records to the API.
function stripLocalId<T extends { id: string }>(
  records: T[]
): Array<Omit<T, "id">> {
  return records.map((record) => {
    const entries = Object.entries(record).filter(
      ([key]) => key !== "id"
    );

    return Object.fromEntries(entries) as Omit<T, "id">;
  });
}

// ==========================================================
// Main App
// ==========================================================

export default function App() {
  // --------------------------------------------------------
  // Catalog state
  // --------------------------------------------------------

  const [programs, setPrograms] = useState<Program[]>([]);
  const [scholarships, setScholarships] = useState<Scholarship[]>([]);

  const [catalogLoading, setCatalogLoading] = useState(true);
  const [apiReady, setApiReady] = useState(false);

  // --------------------------------------------------------
  // Student profile
  // --------------------------------------------------------

  const [profile, setProfile] = useState<ProfileForm>({
    ...EMPTY_PROFILE,
  });

  // Published and unpublished research papers
  const [papers, setPapers] = useState<ResearchPaper[]>([]);

  // Research projects, internships, laboratory experience
  const [researchExperiences, setResearchExperiences] = useState<
    ResearchExperienceRecord[]
  >([]);

  // Optional research proposal
  const [researchProposal, setResearchProposal] =
    useState<ResearchProposalData>({
      ...EMPTY_RESEARCH_PROPOSAL,
    });

  // --------------------------------------------------------
  // Opportunity selection
  // --------------------------------------------------------

  const [countryFilter, setCountryFilter] = useState("");
  const [programId, setProgramId] = useState("");
  const [scholarshipId, setScholarshipId] = useState("");

  // --------------------------------------------------------
  // Analysis state
  // --------------------------------------------------------

  const [result, setResult] = useState<EvaluationResult | null>(
    null
  );

  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState("");
  const [sampleLoaded, setSampleLoaded] = useState(false);

  // --------------------------------------------------------
  // References
  // --------------------------------------------------------

  const profileRef = useRef<HTMLElement | null>(null);
  const resultsRef = useRef<HTMLElement | null>(null);

  // ========================================================
  // 1. Load programs and scholarships from FastAPI
  // ========================================================

  useEffect(() => {
    let cancelled = false;

    async function loadCatalog() {
      setCatalogLoading(true);

      try {
        const [
          healthResponse,
          programsResponse,
          scholarshipsResponse,
        ] = await Promise.all([
          fetch(`${API_BASE_URL}/api/health`),
          fetch(`${API_BASE_URL}/api/verified/programs`),
          fetch(`${API_BASE_URL}/api/verified/scholarships`),
        ]);

        if (!programsResponse.ok || !scholarshipsResponse.ok) {
          throw new Error(
            "Unable to load university programs and scholarships."
          );
        }

        const programsData = await programsResponse.json();
        const scholarshipsData = await scholarshipsResponse.json();

        const healthData = healthResponse.ok
          ? await healthResponse.json()
          : null;

        if (cancelled) return;

        setPrograms(
          Array.isArray(programsData.programs)
            ? programsData.programs
            : []
        );

        setScholarships(
          Array.isArray(scholarshipsData.scholarships)
            ? scholarshipsData.scholarships
            : []
        );

        setApiReady(healthData?.status === "ok");
      } catch (err) {
        if (cancelled) return;

        setApiReady(false);

        setError(
          err instanceof Error
            ? err.message
            : "Unable to connect to the ScholarPath API."
        );
      } finally {
        if (!cancelled) {
          setCatalogLoading(false);
        }
      }
    }

    void loadCatalog();

    return () => {
      cancelled = true;
    };
  }, []);

  // ========================================================
  // 2. Program discovery filters
  // ========================================================

  const countries = useMemo(() => {
    return Array.from(
      new Set(
        programs
          .map((program) => program.country)
          .filter(
            (country): country is string => Boolean(country)
          )
      )
    ).sort();
  }, [programs]);

  const visiblePrograms = useMemo(() => {
    return programs.filter((program) => {
      const matchesCountry =
        !countryFilter || program.country === countryFilter;

      const matchesDegree =
        !profile.target_degree_level ||
        program.degree_level === profile.target_degree_level;

      return matchesCountry && matchesDegree;
    });
  }, [programs, countryFilter, profile.target_degree_level]);

  const selectedProgram = programs.find(
    (program) => program.id === programId
  );

  const selectedScholarship = scholarships.find(
    (scholarship) => scholarship.id === scholarshipId
  );

  // A real catalog entry is shown in the hero.
  // The snapshot is not an eligibility result.
  const featuredProgram =
    programs.find(
      (program) =>
        program.id === "tuebingen_msc_machine_learning"
    ) ?? programs[0];

  // German conversion should only appear when a German
  // university program has been explicitly selected.
  const selectedProgramCountry = selectedProgram?.country ?? "";

  const isGermanProgram =
    selectedProgramCountry.trim().toLowerCase() === "germany";

  // ========================================================
  // 3. Update profile
  // ========================================================

  function updateProfile(
    key: keyof ProfileForm,
    value: string
  ) {
    setProfile((current) => ({
      ...current,
      [key]: value,
    }));

    setResult(null);
    setSampleLoaded(false);
  }

  function changeDegree(value: string) {
    setProfile((current) => ({
      ...current,
      target_degree_level: value,
    }));

    // The previous program may not belong to the new level.
    if (
      selectedProgram &&
      value &&
      selectedProgram.degree_level !== value
    ) {
      setProgramId("");
    }

    setResult(null);
    setSampleLoaded(false);
  }

  function changeGpaScale(scale: string) {
    setProfile((current) => ({
      ...current,
      gpa_scale: scale,

      // Never silently convert an existing GPA.
      gpa: "",
    }));

    setResult(null);
    setSampleLoaded(false);
  }

  // ========================================================
  // 4. Reset all
  // ========================================================

  function resetAll() {
    setProfile({ ...EMPTY_PROFILE });

    setPapers([]);
    setResearchExperiences([]);
    setResearchProposal({ ...EMPTY_RESEARCH_PROPOSAL });

    setCountryFilter("");
    setProgramId("");
    setScholarshipId("");

    setResult(null);
    setError("");
    setSampleLoaded(false);
  }

  // ========================================================
  // 5. Load demonstration profile
  // ========================================================

  function trySampleProfile() {
    setProfile({ ...SAMPLE_PROFILE });

    setPapers([]);
    setResearchExperiences([]);
    setResearchProposal({ ...EMPTY_RESEARCH_PROPOSAL });

    setCountryFilter("");
    setProgramId("");
    setScholarshipId("");

    setResult(null);
    setError("");
    setSampleLoaded(true);

    requestAnimationFrame(() => {
      profileRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    });
  }

  // ========================================================
  // 6. Eligibility analysis
  // ========================================================

  async function analyzeProfile(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setError("");
    setResult(null);

    if (!programId && !scholarshipId) {
      setError(
        "Please select at least one university program or scholarship."
      );
      return;
    }

    if (
      profile.gpa !== "" &&
      (Number(profile.gpa) < 0 ||
        Number(profile.gpa) > Number(profile.gpa_scale))
    ) {
      setError("GPA must be within the selected grading scale.");
      return;
    }

    const applicantProfile = {
      nationality: profile.nationality.trim() || null,

      degree_level:
        selectedProgram?.degree_level ||
        profile.target_degree_level ||
        null,

      gpa: optionalNumber(profile.gpa),
      gpa_scale: profile.gpa_scale,
      ielts: optionalNumber(profile.ielts),
      budget_usd: optionalNumber(profile.budget_usd),

      // Research publications
      research_papers: stripLocalId(papers),

      // Research participation without requiring papers
      research_experiences: stripLocalId(researchExperiences),

      // Proposal is optional; do not send a blank proposal
      research_proposal:
        researchProposal.status.trim() !== ""
          ? { ...researchProposal }
          : null,
    };

    setAnalyzing(true);

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/verified/evaluate-profile`,
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            profile: applicantProfile,
            program_id: programId || null,
            scholarship_id: scholarshipId || null,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Unable to evaluate your profile."
        );
      }

      setResult(data as EvaluationResult);

      requestAnimationFrame(() => {
        resultsRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "An unexpected error occurred."
      );
    } finally {
      setAnalyzing(false);
    }
  }

  // ========================================================
  // 7. Render
  // ========================================================

  return (
    <div className="app-shell">
      {/* ===================================================
          HEADER
          =================================================== */}

      <header className="site-header">
        <div className="brand">
          <span className="brand-mark">S</span>
          <span>ScholarPath</span>
        </div>

        <div className="header-actions">
          <span
            className={`system-indicator ${
              apiReady ? "ready" : ""
            }`}
          >
            <span className="status-dot" />

            {catalogLoading
              ? "Checking Connection"
              : apiReady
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
        {/* =================================================
            HERO BANNER
            ================================================= */}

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
              Explore international degrees and scholarships
              tailored to your goals, with clear,
              evidence-based eligibility insights.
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
              <span>Transparent eligibility reasoning</span>
              <span>International opportunities</span>
            </div>
          </div>

          {/* Featured program from the real catalog */}

          <aside className="program-snapshot">
            <div className="snapshot-topline">
              <span className="snapshot-label">
                PROGRAM SNAPSHOT
              </span>
            </div>

            {featuredProgram ? (
              <>
                <div className="snapshot-icon" aria-hidden="true">
                  🎓
                </div>

                <h3>
                  {featuredProgram.program_name ??
                    "Degree Program"}
                </h3>

                <p className="snapshot-university">
                  {featuredProgram.university ??
                    "University not specified"}
                </p>

                <div className="snapshot-divider" />

                <div className="snapshot-detail">
                  <span>Destination</span>
                  <strong>
                    {featuredProgram.country ?? "Not specified"}
                  </strong>
                </div>

                <div className="snapshot-detail">
                  <span>Degree</span>
                  <strong>
                    {degreeLabel(featuredProgram.degree_level)}
                  </strong>
                </div>

                <div className="snapshot-detail">
                  <span>Eligibility</span>
                  <span className="snapshot-pending">
                    Needs assessment
                  </span>
                </div>

                <div className="snapshot-footnote">
                  Explore admission requirements, funding
                  opportunities and eligibility evidence.
                </div>
              </>
            ) : (
              <div className="snapshot-empty">
                Program previews will appear when catalog
                data is available.
              </div>
            )}
          </aside>
        </section>

        {/* =================================================
            MAIN WORKSPACE
            ================================================= */}

        <form onSubmit={analyzeProfile}>
          <div className="workspace redesigned-workspace">
            {/* =============================================
                01 — ACADEMIC PROFILE
                ============================================= */}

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
                    Tell us about your academic background,
                    language proficiency and research experience.
                  </p>
                </div>
              </div>

              {sampleLoaded && (
                <div className="sample-notice">
                  A sample student profile has been loaded.
                  Replace these values with your actual
                  information when ready.
                </div>
              )}

              {/* -------------------------------------------
                  Nationality
                  ------------------------------------------- */}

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

              {/* -------------------------------------------
                  Degree
                  ------------------------------------------- */}

              <label>
                Target Degree Level

                <select
                  value={profile.target_degree_level}
                  onChange={(event) =>
                    changeDegree(event.target.value)
                  }
                >
                  <option value="">All degree levels</option>
                  <option value="bachelor">Bachelor's</option>
                  <option value="master">Master's</option>
                  <option value="phd">PhD</option>
                </select>
              </label>

              {/* -------------------------------------------
                  GPA and IELTS
                  ------------------------------------------- */}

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
                      updateProfile("gpa", event.target.value)
                    }
                    placeholder="Enter GPA"
                  />
                </label>

                <div className="form-field">
                  <span className="field-label">GPA Scale</span>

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
                          profile.gpa_scale === scale ? "active" : ""
                        }
                        aria-pressed={profile.gpa_scale === scale}
                        onClick={() => changeGpaScale(scale)}
                      >
                        {scale}
                      </button>
                    ))}
                  </div>
                </div>

                <label>
                  IELTS Overall

                  <input
                    type="number"
                    min="0"
                    max="9"
                    step="0.5"
                    value={profile.ielts}
                    onChange={(event) =>
                      updateProfile("ielts", event.target.value)
                    }
                    placeholder="e.g. 7.0"
                  />
                </label>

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

              {/* -------------------------------------------
                  Budget quick-select
                  ------------------------------------------- */}

              <div className="budget-suggestions">
                <span>Quick select:</span>

                {[
                  { label: "$0", value: "0" },
                  { label: "$15,000", value: "15000" },
                  { label: "$30,000", value: "30000" },
                ].map((option) => (
                  <button
                    key={option.value}
                    type="button"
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

              {/* -------------------------------------------
                  German conversion:
                  ONLY for a selected German program.
                  ------------------------------------------- */}

              {isGermanProgram && (
                <GermanGradeConversion
                  country={selectedProgramCountry}
                  grade={profile.gpa}
                  maximumGrade={profile.gpa_scale}
                />
              )}

              {/* -------------------------------------------
                  RESEARCH EXPERIENCE
                  ------------------------------------------- */}

              <ResearchExperience
                experiences={researchExperiences}
                onChange={(nextExperiences) => {
                  setResearchExperiences(nextExperiences);
                  setResult(null);
                  setSampleLoaded(false);
                }}
              />

              {/* -------------------------------------------
                  RESEARCH & PUBLICATIONS
                  ------------------------------------------- */}

              <ResearchPapers
                papers={papers}
                onChange={(nextPapers) => {
                  setPapers(nextPapers);
                  setResult(null);
                  setSampleLoaded(false);
                }}
              />

              {/* -------------------------------------------
                  RESEARCH PROPOSAL
                  ------------------------------------------- */}

              <ResearchProposal
                proposal={researchProposal}
                onChange={(nextProposal) => {
                  setResearchProposal(nextProposal);
                  setResult(null);
                  setSampleLoaded(false);
                }}
              />
            </section>

            {/* =============================================
                02 + 03 — OPPORTUNITIES
                ============================================= */}

            <section
              className="panel catalog-panel"
              id="opportunities-section"
            >
              {/* -------------------------------------------
                  UNIVERSITY PROGRAMS
                  ------------------------------------------- */}

              <div className="section-heading">
                <span className="step">02</span>

                <div>
                  <h2>Discover Programs</h2>
                  <p>
                    Explore degree programs by destination
                    and academic level.
                  </p>
                </div>
              </div>

              <label>
                Destination Country

                <select
                  value={countryFilter}
                  onChange={(event) => {
                    setCountryFilter(event.target.value);
                    setProgramId("");
                    setResult(null);
                  }}
                >
                  <option value="">All countries</option>

                  {countries.map((country) => (
                    <option key={country} value={country}>
                      {country}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                University Program

                <select
                  value={programId}
                  onChange={(event) => {
                    const nextId = event.target.value;
                    setProgramId(nextId);
                    setResult(null);

                    const program = programs.find(
                      (item) => item.id === nextId
                    );

                    // Keep the target degree synchronized with
                    // the explicitly selected university program.
                    if (program?.degree_level) {
                      setProfile((current) => ({
                        ...current,
                        target_degree_level:
                          program.degree_level ?? "",
                      }));
                    }
                  }}
                >
                  <option value="">
                    Select a program (optional)
                  </option>

                  {visiblePrograms.map((program) => (
                    <option key={program.id} value={program.id}>
                      {program.program_name ?? "Unnamed Program"}
                      {" — "}
                      {program.university ??
                        program.country ??
                        "Unknown University"}
                    </option>
                  ))}
                </select>
              </label>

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
                      degreeLabel(selectedProgram.degree_level),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </div>
              )}

              {/* -------------------------------------------
                  SCHOLARSHIPS
                  ------------------------------------------- */}

              <div className="section-heading second-heading">
                <span className="step">03</span>

                <div>
                  <h2>Explore Scholarships</h2>
                  <p>
                    Find scholarship and funding opportunities
                    that may support your study plans.
                  </p>
                </div>
              </div>

              <label>
                Scholarship or Funding Opportunity

                <select
                  value={scholarshipId}
                  onChange={(event) => {
                    setScholarshipId(event.target.value);
                    setResult(null);
                  }}
                >
                  <option value="">
                    Select a scholarship (optional)
                  </option>

                  {scholarships.map((scholarship) => (
                    <option
                      key={scholarship.id}
                      value={scholarship.id}
                    >
                      {scholarship.name ?? "Unnamed Scholarship"}
                      {" — "}
                      {scholarship.country ??
                        scholarship.provider ??
                        "International"}
                    </option>
                  ))}
                </select>
              </label>

              {selectedScholarship && (
                <div className="selected-summary">
                  <strong>
                    {selectedScholarship.name ??
                      selectedScholarship.id}
                  </strong>
                  <span>
                    {selectedScholarship.provider ??
                      selectedScholarship.country ??
                      "Funding Provider"}
                  </span>
                </div>
              )}

              <p className="helper-text">
                A scholarship being listed does not mean
                it funds the selected degree program.
                Funding compatibility must be verified.
              </p>

              {/* -------------------------------------------
                  SUBMIT
                  ------------------------------------------- */}

              <button
                type="submit"
                className="analyze-button"
                disabled={catalogLoading || analyzing}
              >
                {analyzing
                  ? "Analyzing Your Profile..."
                  : "Analyze My Profile"}
              </button>

              <p className="research-note">
                ScholarPath evaluates verified requirements
                only. Unverified or incomplete conditions
                are reported as unknown.
              </p>
            </section>
          </div>
        </form>

        {/* =================================================
            ERRORS
            ================================================= */}

        {error && (
          <div className="error-message" role="alert">
            {error}
          </div>
        )}

        {/* =================================================
            04 — ELIGIBILITY ANALYSIS
            ================================================= */}

        {result && (
          <section
            className="panel results-panel"
            id="results-section"
            ref={resultsRef}
          >
            <div className="section-heading">
              <span className="step">04</span>

              <div>
                <h2>Eligibility Analysis</h2>
                <p>
                  Transparent assessment of verified
                  admission and scholarship criteria.
                </p>
              </div>
            </div>

            <div
              className={`overall-status ${result.overall_status}`}
            >
              {STATUS_LABELS[result.overall_status] ??
                result.overall_status}
            </div>

            <p className="helper-text">
              {STATUS_DESCRIPTIONS[result.overall_status]}
            </p>

            {/* Results per selected opportunity */}

            {(result.results ?? []).map((item) => (
              <article
                className="result-item"
                key={`${item.target_type}-${item.target_id}`}
              >
                <div className="result-heading">
                  <strong>
                    {item.name ?? item.target_id}
                  </strong>

                  <span className={`status-tag ${item.status}`}>
                    {STATUS_LABELS[item.status] ?? item.status}
                  </span>
                </div>

                {item.reason && <p>{item.reason}</p>}

                {!item.evaluation_performed && (
                  <p className="helper-text">
                    Verified eligibility rules are not
                    complete. No definitive eligibility
                    decision was made.
                  </p>
                )}

                {/* Prolog condition trace */}

                {(item.conditions ?? []).map(
                  (condition, index) => {
                    const actual =
                      typeof condition.actual === "number"
                        ? condition.actual
                        : null;

                    const expected =
                      typeof condition.expected === "number"
                        ? condition.expected
                        : null;

                    const gap =
                      condition.status === "violated" &&
                      condition.operator === "minimum" &&
                      actual !== null &&
                      expected !== null
                        ? expected - actual
                        : null;

                    return (
                      <div
                        className={`logic-check ${condition.status}`}
                        key={`${condition.field}-${index}`}
                      >
                        <span
                          className="logic-icon"
                          aria-hidden="true"
                        >
                          {condition.status === "satisfied"
                            ? "✓"
                            : condition.status === "violated"
                              ? "×"
                              : "?"}
                        </span>

                        <div className="logic-content">
                          <div className="logic-heading">
                            <strong>
                              {formatFieldName(condition.field)}
                            </strong>

                            <span
                              className={`status-tag ${condition.status}`}
                            >
                              {STATUS_LABELS[condition.status] ??
                                condition.status}
                            </span>
                          </div>

                          <p>
                            Required:{" "}
                            {formatValue(condition.expected)}
                            {" · "}
                            Provided:{" "}
                            {formatValue(condition.actual)}
                          </p>

                          {gap !== null && gap > 0 && (
                            <p className="logic-explanation">
                              Your value is{" "}
                              {Number(gap.toFixed(2))} below
                              the recorded minimum.
                            </p>
                          )}

                          {condition.note && (
                            <p className="logic-explanation">
                              {condition.note}
                            </p>
                          )}
                        </div>
                      </div>
                    );
                  }
                )}
              </article>
            ))}

            {result.program_scholarship_coverage_checked ===
              false && (
              <p className="disclaimer">
                This assessment does not confirm
                that the selected scholarship covers
                the selected university program.
              </p>
            )}

            {result.note && (
              <p className="disclaimer">{result.note}</p>
            )}

            <p className="research-note">
              Evaluation engine:{" "}
              {result.reasoning_engine ?? "Not specified"}
            </p>
          </section>
        )}

        {/* =================================================
            FOOTER
            ================================================= */}

        <footer>
          ScholarPath · Study Abroad Decision Support
          <br />
          Always verify admission requirements, scholarship
          conditions and deadlines through official sources.
        </footer>
      </main>
    </div>
  );
}

