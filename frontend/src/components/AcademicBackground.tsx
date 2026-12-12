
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
};

export type AcademicCourseRecord = {
  id: string;
  course_id: string;
  subject_code: string;
  credit_system: string;
  credits: string;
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
