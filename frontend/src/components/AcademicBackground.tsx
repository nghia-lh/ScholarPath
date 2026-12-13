
import { useEffect, useRef, useState } from "react";
import "./AcademicBackground.css";

export type AcademicField = {
  id: string;
  name: string;
  discovery_terms: string[];
};

export type AcademicDegreeRecord = {
  id: string;
  degree_level: string;
  status: "completed" | "in_progress";
  field_of_study: string;
  institution: string;
  completion_date: string;
  award_country?: string;
  secondary_qualification?: string;
  vn_grade12_all_average?: string;
  vn_deakin_diploma_score?: string;
  vn_griffith_four_subject_average?: string;
  ib_diploma_points?: string;
  ib_math_subject?: string;
  ib_math_grade?: string;
  ib_english_subject?: string;
  ib_english_grade?: string;
  institution_english_all_aspects?: string;
  whed_sole_english?: string;
  australian_aqf8_honours?: string;
  research_component_cp?: string;
  research_component_fte_semesters?: string;
  examined_independent_research?: string;
  gpa?: string;
  gpa_scale?: string;
  honours_classification?: string;
  thesis_grade?: string;
  thesis_grade_scale?: string;
  english_medium_full_time_years?: string;
  taught_examined_english?: string;
  maastricht_education_route?: string;
  thesis_completed?: string;
  maastricht_relevant_additional_ects?: string;
  unsw_wam_basis?: string;
  unsw_comparable_wam?: string;
};

export type AcademicCourseRecord = {
  id: string;
  course_id: string;
  subject_code: string;
  credit_system: string;
  credits: string;
  grade?: string;
  grade_scale?: string;
  status: "completed" | "in_progress";
};

type Props = {
  fields: AcademicField[];
  previousField: string;
  targetField: string;
  loading: boolean;

  academicHistory: AcademicDegreeRecord[];
  coursework: AcademicCourseRecord[];
  courseworkComplete: boolean;

  courseworkRequested?: boolean;
  courseworkFocusToken?: number;

  onPreviousFieldChange: (value: string) => void;
  onTargetFieldChange: (value: string) => void;

  onAcademicHistoryChange: (
    value: AcademicDegreeRecord[]
  ) => void;

  onCourseworkChange: (
    value: AcademicCourseRecord[]
  ) => void;

  onCourseworkCompleteChange: (
    value: boolean
  ) => void;
};

let nextLocalId = 0;

function localId(): string {
  nextLocalId += 1;
  return `academic-${Date.now()}-${nextLocalId}`;
}

export function newAcademicDegree(): AcademicDegreeRecord {
  return {
    id: localId(),
    degree_level: "",
    status: "in_progress",
    field_of_study: "",
    institution: "",
    completion_date: "",
  };
}

export function newAcademicCourse(): AcademicCourseRecord {
  return {
    id: localId(),
    course_id: "",
    subject_code: "",
    credit_system: "ECTS",
    credits: "",
    status: "completed",
  };
}

function SectionIcon({
  type,
}: {
  type: "degree" | "course";
}) {
  if (type === "degree") {
    return (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="m2 9 10-5 10 5-10 5L2 9ZM6 11v6c3.5 3 8.5 3 12 0v-6M22 9v7" />
      </svg>
    );
  }

  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M4 5h7v15H4zM13 5h7v15h-7zM7 9h2M16 9h2" />
    </svg>
  );
}

function TrashIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 6h18M8 6V4h8v2M5 6l1 14h12l1-14M10 10v6M14 10v6" />
    </svg>
  );
}

export default function AcademicBackground({
  fields,
  previousField,
  targetField,
  loading,
  academicHistory,
  coursework,
  courseworkComplete,
  courseworkRequested = false,
  courseworkFocusToken = 0,
  onPreviousFieldChange,
  onTargetFieldChange,
  onAcademicHistoryChange,
  onCourseworkChange,
  onCourseworkCompleteChange,
}: Props) {
  const [editingCoursework, setEditingCoursework] =
    useState(false);

  // Keep the requested section available while the
  // student is editing. A parent re-evaluation must not
  // make the form disappear in the middle of entry.
  const [courseworkSessionOpen, setCourseworkSessionOpen] =
    useState(false);

  const courseworkRef = useRef<HTMLDivElement>(null);
  const handledFocusToken = useRef(0);

  const showCoursework =
    courseworkRequested ||
    courseworkSessionOpen ||
    editingCoursework ||
    courseworkFocusToken > 0;

  // Contextual CTA from scholarship/program results.
  // The token increases for each explicit navigation.
  useEffect(() => {
    if (
      courseworkFocusToken <= 0 ||
      courseworkFocusToken === handledFocusToken.current
    ) {
      return;
    }

    handledFocusToken.current = courseworkFocusToken;

    setCourseworkSessionOpen(true);
    setEditingCoursework(true);
  }, [courseworkFocusToken]);

  // Scroll only when explicitly sent here by the CTA.
  useEffect(() => {
    if (
      courseworkFocusToken > 0 &&
      editingCoursework &&
      courseworkRef.current
    ) {
      courseworkRef.current.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [courseworkFocusToken, editingCoursework]);

  function updateDegree(
    id: string,
    key: keyof AcademicDegreeRecord,
    value: string
  ) {
    onAcademicHistoryChange(
      academicHistory.map((item) =>
        item.id === id
          ? { ...item, [key]: value }
          : item
      )
    );
  }

  function updateCourse(
    id: string,
    key: keyof AcademicCourseRecord,
    value: string
  ) {
    onCourseworkChange(
      coursework.map((item) =>
        item.id === id
          ? { ...item, [key]: value }
          : item
      )
    );
  }

  function addCourse() {
    setCourseworkSessionOpen(true);
    setEditingCoursework(true);

    onCourseworkChange([
      ...coursework,
      newAcademicCourse(),
    ]);

    // New coursework makes an earlier declaration of
    // a complete transcript no longer reliable.
    onCourseworkCompleteChange(false);
  }

  function removeCourse(id: string) {
    onCourseworkChange(
      coursework.filter((item) => item.id !== id)
    );

    onCourseworkCompleteChange(false);
  }

  function openCourseworkEditor() {
    setCourseworkSessionOpen(true);
    setEditingCoursework(true);
  }

  function closeCourseworkEditor() {
    // Keep the summary visible in the current session,
    // so saved entries remain accessible.
    setCourseworkSessionOpen(true);
    setEditingCoursework(false);
  }

  return (
    <section className="academic-background-section sp-academic">

      {/* BASIC ACADEMIC INFORMATION */}

      <div className="sp-academic__intro">
        <div className="sp-academic__eyebrow">
          ACADEMIC PROFILE
        </div>

        <h3>
          Academic Background &amp; Study Goals
        </h3>

        <p>
          Start with your fields of study.
          Additional academic information will be
          requested when a verified opportunity needs it.
        </p>
      </div>

      <div className="sp-academic__basic">
        <div className="sp-academic__basic-heading">
          <span className="sp-academic__step">
            01
          </span>

          <strong>Study fields</strong>

          <span className="sp-academic__minor">
            Basic information
          </span>
        </div>

        <div className="sp-academic__grid">

          <label className="sp-academic__field">
            <span>Previous field of study</span>

            <select
              value={previousField}
              disabled={loading}
              onChange={(event) =>
                onPreviousFieldChange(
                  event.target.value
                )
              }
            >
              <option value="">
                {loading
                  ? "Loading fields..."
                  : "Select your previous field"}
              </option>

              {fields.map((field) => (
                <option
                  key={field.id}
                  value={field.id}
                >
                  {field.name}
                </option>
              ))}
            </select>

            <small>
              Your current or most recent field.
            </small>
          </label>

          <label className="sp-academic__field">
            <span>Target field of study</span>

            <select
              value={targetField}
              disabled={loading}
              onChange={(event) =>
                onTargetFieldChange(
                  event.target.value
                )
              }
            >
              <option value="">
                {loading
                  ? "Loading fields..."
                  : "All study fields"}
              </option>

              {fields.map((field) => (
                <option
                  key={field.id}
                  value={field.id}
                >
                  {field.name}
                </option>
              ))}
            </select>

            <small>
              The field you want to pursue.
            </small>
          </label>

        </div>
      </div>

      <div className="sp-academic__optional-heading">
        <span>ACADEMIC QUALIFICATIONS</span>
        <span>Additional information</span>
      </div>

      {/* DEGREE HISTORY */}

      <details className="sp-academic__disclosure">
        <summary className="sp-academic__summary">
          <span className="sp-academic__symbol sp-academic__symbol--degree">
            <SectionIcon type="degree" />
          </span>

          <span className="sp-academic__summary-copy">
            <strong>Degree history</strong>
            <small>
              Completed and ongoing degrees
            </small>
          </span>

          <span className="sp-academic__count">
            {academicHistory.length
              ? `${academicHistory.length} added`
              : "Optional"}
          </span>

          <span
            className="sp-academic__chevron"
            aria-hidden="true"
          >
            ⌄
          </span>
        </summary>

        <div className="sp-academic__content">
          <p className="sp-academic__hint">
            Record your qualifications if available.
            An ongoing degree does not count as completed.
          </p>

          {academicHistory.length === 0 && (
            <div className="sp-academic__empty">
              No degrees added yet.
            </div>
          )}

          {academicHistory.map((degree, index) => (
            <div
              key={degree.id}
              className="sp-academic__record"
            >
              <div className="sp-academic__record-head">
                <strong className="sp-academic__record-title">
                  Degree {index + 1}
                </strong>

                <button
                  type="button"
                  className="sp-academic__remove"
                  aria-label={`Remove degree ${index + 1}`}
                  onClick={() =>
                    onAcademicHistoryChange(
                      academicHistory.filter(
                        (item) => item.id !== degree.id
                      )
                    )
                  }
                >
                  <TrashIcon />
                  Remove
                </button>
              </div>

              <div className="sp-academic__grid">
                <label className="sp-academic__field">
                  <span>Degree level</span>

                  <select
                    value={degree.degree_level}
                    onChange={(event) =>
                      updateDegree(
                        degree.id,
                        "degree_level",
                        event.target.value
                      )
                    }
                  >
                    <option value="">
                      Select degree
                    </option>
                    <option value="high_school">
                      High school
                    </option>
                    <option value="bachelor">
                      Bachelor
                    </option>
                    <option value="master">
                      Master
                    </option>
                    <option value="research_master">
                      Research Master
                    </option>
                    <option value="phd">
                      PhD
                    </option>
                  </select>
                </label>

                <label className="sp-academic__field">
                  <span>Status</span>

                  <select
                    value={degree.status}
                    onChange={(event) =>
                      updateDegree(
                        degree.id,
                        "status",
                        event.target.value
                      )
                    }
                  >
                    <option value="completed">
                      Completed
                    </option>
                    <option value="in_progress">
                      In progress
                    </option>
                  </select>
                </label>

                <label className="sp-academic__field">
                  <span>Field of study</span>

                  <input
                    type="text"
                    value={degree.field_of_study}
                    placeholder="e.g. Computer Science"
                    onChange={(event) =>
                      updateDegree(
                        degree.id,
                        "field_of_study",
                        event.target.value
                      )
                    }
                  />
                </label>

                <label className="sp-academic__field">
                  <span>Institution</span>

                  <input
                    type="text"
                    value={degree.institution}
                    placeholder="University / institution"
                    onChange={(event) =>
                      updateDegree(
                        degree.id,
                        "institution",
                        event.target.value
                      )
                    }
                  />
                </label>

                <label className="sp-academic__field"><span>Fully taught and examined in English?</span><select value={degree.taught_examined_english ?? ""} onChange={e=>updateDegree(degree.id,"taught_examined_english",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label>
                <label className="sp-academic__field"><span>Awarding country</span><input type="text" value={degree.award_country ?? ""} onChange={e=>updateDegree(degree.id,"award_country",e.target.value)}/></label>
                <label className="sp-academic__field"><span>Degree GPA / average</span><input type="number" min="0" step="any" value={degree.gpa ?? ""} onChange={e=>updateDegree(degree.id,"gpa",e.target.value)}/></label>
                <label className="sp-academic__field"><span>Degree GPA maximum</span><input type="number" min="0" step="any" value={degree.gpa_scale ?? ""} onChange={e=>updateDegree(degree.id,"gpa_scale",e.target.value)}/></label>
                <label className="sp-academic__field"><span>Honours classification (as awarded)</span><input type="text" value={degree.honours_classification ?? ""} onChange={e=>updateDegree(degree.id,"honours_classification",e.target.value)}/></label>
                <label className="sp-academic__field"><span>Examined research / thesis grade</span><input type="number" min="0" step="any" value={degree.thesis_grade ?? ""} onChange={e=>updateDegree(degree.id,"thesis_grade",e.target.value)}/></label>
                <label className="sp-academic__field"><span>Research grade maximum</span><input type="number" min="0" step="any" value={degree.thesis_grade_scale ?? ""} onChange={e=>updateDegree(degree.id,"thesis_grade_scale",e.target.value)}/></label>
                <label className="sp-academic__field"><span>Full-time English-medium study years (excluding study abroad)</span><input type="number" min="0" step="any" value={degree.english_medium_full_time_years ?? ""} onChange={e=>updateDegree(degree.id,"english_medium_full_time_years",e.target.value)}/></label>
                {degree.degree_level !== "high_school" && degree.status === "completed" && <details className="sp-academic__field"><summary>Optional prior-study English pathways (Monash / UNSW)</summary><p>Declare facts only; no letter or document is required. Leave unknown facts blank.</p><label>English used for instruction, communication and assessment across the whole institution? <select value={degree.institution_english_all_aspects ?? ""} onChange={e=>updateDegree(degree.id,"institution_english_all_aspects",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label><label>Institution listed in WHED with English as its sole language of instruction? <select value={degree.whed_sole_english ?? ""} onChange={e=>updateDegree(degree.id,"whed_sole_english",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label><a href="https://www.whed.net/" target="_blank" rel="noopener noreferrer">WHED institution reference</a></details>}
                {degree.degree_level === "bachelor" && degree.status === "completed" && <label className="sp-academic__field"><span>Australian AQF Level 8 Bachelor Honours (Griffith research pathway)?</span><select value={degree.australian_aqf8_honours ?? ""} onChange={e=>updateDegree(degree.id,"australian_aqf8_honours",e.target.value)}><option value="">Unknown / not applicable</option><option value="yes">Yes</option><option value="no">No</option></select><small>For this pathway enter the awarded classification above, e.g. Class I or Class IIA.</small></label>}
                {["master","research_master"].includes(degree.degree_level) && degree.status === "completed" && <details className="sp-academic__field"><summary>Griffith significant research component (if applicable)</summary><label>Research component credit points on Griffith scale <input type="number" min="0" step="any" value={degree.research_component_cp ?? ""} onChange={e=>updateDegree(degree.id,"research_component_cp",e.target.value)}/></label><label>Full-time equivalent research semesters/trimesters <input type="number" min="0" step="any" value={degree.research_component_fte_semesters ?? ""} onChange={e=>updateDegree(degree.id,"research_component_fte_semesters",e.target.value)}/></label><label>Major supervised, essentially independent research output formally examined? <select value={degree.examined_independent_research ?? ""} onChange={e=>updateDegree(degree.id,"examined_independent_research",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label><p>These facts are compared against the usual standard route only; shorter or non-standard research qualifications can be reviewed by the university.</p></details>}
                {degree.degree_level === "high_school" && <details className="sp-academic__field" open>
                  <summary>Secondary entry scores for reviewed Bachelor programmes</summary>
                  <p>Enter final qualification facts, not university GPA. Different universities use different score bases; leave unconfirmed values empty.</p>
                  <label>Secondary qualification <select value={degree.secondary_qualification ?? ""} onChange={e=>updateDegree(degree.id,"secondary_qualification",e.target.value)}><option value="">Unknown / other</option><option value="vietnam_diploma">Vietnamese upper-secondary graduation diploma</option><option value="ib_diploma">International Baccalaureate Diploma</option></select></label>
                  {degree.secondary_qualification === "vietnam_diploma" && <>
                    <label>All Grade 12 subject average /10 (Monash) <input type="number" min="0" max="10" step="any" value={degree.vn_grade12_all_average ?? ""} onChange={e=>updateDegree(degree.id,"vn_grade12_all_average",e.target.value)}/></label>
                    <label>Vietnam diploma score /10 on Deakin entry basis (if known) <input type="number" min="0" max="10" step="any" value={degree.vn_deakin_diploma_score ?? ""} onChange={e=>updateDegree(degree.id,"vn_deakin_diploma_score",e.target.value)}/></label>
                    <label>Grade 12 average of four academic subjects /10 (Griffith 2026) <input type="number" min="0" max="10" step="any" value={degree.vn_griffith_four_subject_average ?? ""} onChange={e=>updateDegree(degree.id,"vn_griffith_four_subject_average",e.target.value)}/></label>
                  </>}
                  {degree.secondary_qualification === "ib_diploma" && <><label>Final IB Diploma points /45 <input type="number" min="0" max="45" step="1" value={degree.ib_diploma_points ?? ""} onChange={e=>updateDegree(degree.id,"ib_diploma_points",e.target.value)}/></label><label>IB Mathematics subject <select value={degree.ib_math_subject ?? ""} onChange={e=>updateDegree(degree.id,"ib_math_subject",e.target.value)}><option value="">Unknown / not declared</option><option value="aa_sl">Analysis and Approaches SL</option><option value="aa_hl">Analysis and Approaches HL</option><option value="ai_sl">Applications and Interpretations SL</option><option value="ai_hl">Applications and Interpretations HL</option></select></label><label>IB Mathematics grade /7 <input type="number" min="1" max="7" step="1" value={degree.ib_math_grade ?? ""} onChange={e=>updateDegree(degree.id,"ib_math_grade",e.target.value)}/></label><label>IB English subject (Monash alternative English route) <select value={degree.ib_english_subject ?? ""} onChange={e=>updateDegree(degree.id,"ib_english_subject",e.target.value)}><option value="">Unknown / not declared</option><option value="a_literature_sl">English A Literature SL</option><option value="a_language_literature_sl">English A Language and Literature SL</option><option value="literature_performance_sl">Literature and Performance SL</option><option value="literary_arts_sl">Literary Arts SL</option><option value="ab_sl">English AB SL</option><option value="b_sl">English B SL</option><option value="a_literature_hl">English A Literature HL</option><option value="a_language_literature_hl">English A Language and Literature HL</option><option value="b_hl">English B HL</option></select></label><label>IB English grade /7 <input type="number" min="1" max="7" step="1" value={degree.ib_english_grade ?? ""} onChange={e=>updateDegree(degree.id,"ib_english_grade",e.target.value)}/></label></>}
                </details>}
                {degree.degree_level === "bachelor" && degree.status === "completed" && <details className="sp-academic__field">
                  <summary>Programme-specific academic facts (Maastricht / UNSW)</summary>
                  <p>Only enter these if applicable. Use the awarding country of this degree above, not your citizenship. No GPA conversion is performed.</p>
                  <label className="sp-academic__field"><span>Maastricht prior education route</span><select value={degree.maastricht_education_route ?? ""} onChange={e=>updateDegree(degree.id,"maastricht_education_route",e.target.value)}><option value="">Unknown / not applicable</option><option value="dutch_university">Dutch university bachelor (not university of applied sciences)</option><option value="professional_bachelor">Professional bachelor / university of applied sciences</option><option value="non_eea_university">University bachelor outside EEA (excluding UK and Switzerland)</option><option value="eea_university">University bachelor in EEA, UK or Switzerland</option></select></label>
                  <label className="sp-academic__field"><span>Completed thesis in this degree?</span><select value={degree.thesis_completed ?? ""} onChange={e=>updateDegree(degree.id,"thesis_completed",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label>
                  <label className="sp-academic__field"><span>Additional relevant statistics and methodology ECTS (Maastricht; Board decides relevance)</span><input type="number" min="0" step="any" value={degree.maastricht_relevant_additional_ects ?? ""} onChange={e=>updateDegree(degree.id,"maastricht_relevant_additional_ects",e.target.value)}/></label>
                  <label className="sp-academic__field"><span>UNSW comparable WAM basis (only if known)</span><select value={degree.unsw_wam_basis ?? ""} onChange={e=>updateDegree(degree.id,"unsw_wam_basis",e.target.value)}><option value="">Unknown / not applicable</option><option value="ordinary">Comparable WAM, non-Chinese qualification</option><option value="china_211">Comparable WAM, Chinese 211 university</option><option value="china_non_211">Comparable WAM, Chinese non-211 university</option></select></label>
                  <label className="sp-academic__field"><span>Comparable weighted average mark (%) — not converted GPA</span><input type="number" min="0" max="100" step="any" value={degree.unsw_comparable_wam ?? ""} onChange={e=>updateDegree(degree.id,"unsw_comparable_wam",e.target.value)}/></label>
                </details>}
                {degree.status === "completed" && (
                  <label className="sp-academic__field">
                    <span>Completion date</span>

                    <input
                      type="date"
                      value={degree.completion_date}
                      onChange={(event) =>
                        updateDegree(
                          degree.id,
                          "completion_date",
                          event.target.value
                        )
                      }
                    />
                  </label>
                )}
              </div>
            </div>
          ))}

          <button
            type="button"
            className="sp-academic__add"
            onClick={() =>
              onAcademicHistoryChange([
                ...academicHistory,
                newAcademicDegree(),
              ])
            }
          >
            + Add degree
          </button>
        </div>
      </details>

      {/* PROGRESSIVE COURSEWORK */}

      {showCoursework && (
        <div
          ref={courseworkRef}
          className="sp-academic__disclosure"
          data-testid="progressive-coursework"
        >
          <div className="sp-academic__summary">
            <span className="sp-academic__symbol sp-academic__symbol--course">
              <SectionIcon type="course" />
            </span>

            <span className="sp-academic__summary-copy">
              <strong>
                Additional coursework information
              </strong>
              <small>
                Course prerequisites and academic credits
              </small>
            </span>

            <span className="sp-academic__count">
              Optional
            </span>
          </div>

          <div className="sp-academic__content">
            <p className="sp-academic__hint">
              Add relevant courses when a verified
              program or scholarship requirement
              needs academic credit information.
              Missing details remain unknown.
            </p>

            {!editingCoursework ? (
              <>
                <div className="sp-academic__record">
                  <strong>
                    {coursework.length === 0
                      ? "No coursework information added"
                      : `${coursework.length} course(s) recorded`}
                  </strong>

                  <p className="sp-academic__hint">
                    {courseworkComplete
                      ? "You have declared your transcript complete."
                      : "You can add or update relevant courses."}
                  </p>
                </div>

                <button
                  type="button"
                  className="sp-academic__add"
                  onClick={openCourseworkEditor}
                >
                  Customize coursework
                </button>
              </>
            ) : (
              <>
                {coursework.length === 0 && (
                  <div className="sp-academic__empty">
                    No courses added yet.
                    Add a course using the button below.
                  </div>
                )}

                {coursework.map((course, index) => (
                  <div
                    className="sp-academic__record"
                    key={course.id}
                    data-testid={`coursework-record-${index}`}
                  >
                    <div className="sp-academic__record-head">
                      <strong className="sp-academic__record-title">
                        Course {index + 1}
                      </strong>

                      <button
                        type="button"
                        className="sp-academic__remove"
                        aria-label={`Remove course ${index + 1}`}
                        onClick={() =>
                          removeCourse(course.id)
                        }
                      >
                        <TrashIcon />
                        Remove
                      </button>
                    </div>

                    <div className="sp-academic__grid">

                      <label className="sp-academic__field">
                        <span>Course code</span>

                        <input
                          type="text"
                          value={course.course_id}
                          placeholder="e.g. MATH101"
                          onChange={(event) =>
                            updateCourse(
                              course.id,
                              "course_id",
                              event.target.value
                            )
                          }
                        />
                      </label>

                      <label className="sp-academic__field">
                        <span>Subject area</span>

                        <input
                          type="text"
                          value={course.subject_code}
                          placeholder="e.g. mathematics"
                          onChange={(event) =>
                            updateCourse(
                              course.id,
                              "subject_code",
                              event.target.value
                            )
                          }
                        />
                      </label>

                      <label className="sp-academic__field">
                        <span>Credit system</span>

                        <select
                          value={course.credit_system}
                          onChange={(event) =>
                            updateCourse(
                              course.id,
                              "credit_system",
                              event.target.value
                            )
                          }
                        >
                          <option value="ECTS">
                            ECTS
                          </option>
                          <option value="US">
                            US credits
                          </option>
                          <option value="OTHER">
                            Other / Vietnamese credits
                          </option>
                        </select>
                      </label>

                      <label className="sp-academic__field">
                        <span>Credits</span>

                        <input
                          type="number"
                          min="0"
                          step="0.5"
                          value={course.credits}
                          placeholder="e.g. 6"
                          onChange={(event) =>
                            updateCourse(
                              course.id,
                              "credits",
                              event.target.value
                            )
                          }
                        />
                      </label>

                      <label className="sp-academic__field"><span>Course grade (optional)</span><input type="number" min="0" step="any" value={course.grade ?? ""} onChange={e=>updateCourse(course.id,"grade",e.target.value)}/></label>
                      <label className="sp-academic__field"><span>Grade maximum (optional)</span><input type="number" min="0" step="any" value={course.grade_scale ?? ""} onChange={e=>updateCourse(course.id,"grade_scale",e.target.value)}/></label>
                      <label className="sp-academic__field">
                        <span>Status</span>

                        <select
                          value={course.status}
                          onChange={(event) =>
                            updateCourse(
                              course.id,
                              "status",
                              event.target.value
                            )
                          }
                        >
                          <option value="completed">
                            Completed
                          </option>
                          <option value="in_progress">
                            In progress
                          </option>
                        </select>
                      </label>

                    </div>
                  </div>
                ))}

                <button
                  type="button"
                  className="sp-academic__add"
                  onClick={addCourse}
                >
                  + Add course
                </button>

                <div className="sp-academic__confirmation">
                  <label className="sp-academic__checkline">
                    <input
                      type="checkbox"
                      checked={courseworkComplete}
                      onChange={(event) =>
                        onCourseworkCompleteChange(
                          event.target.checked
                        )
                      }
                    />

                    <span>
                      <strong>
                        I have entered my complete transcript
                      </strong>

                      <small>
                        Check only when every course from
                        your transcript has been entered.
                        Otherwise leave this unchecked.
                      </small>
                    </span>
                  </label>
                </div>

                <div
                  style={{
                    display: "flex",
                    justifyContent: "flex-end",
                    marginTop: 12,
                  }}
                >
                  <button
                    type="button"
                    className="sp-academic__add"
                    onClick={closeCourseworkEditor}
                  >
                    Done editing
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      <p className="sp-academic__footnote">
        Academic information is self-reported.
        SWI-Prolog evaluates documented and verified
        admission and scholarship requirements.
      </p>
    </section>
  );
}
