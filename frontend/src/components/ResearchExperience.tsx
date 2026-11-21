
import { useState } from "react";

export type ResearchExperienceRecord = {
  id: string;
  title: string;
  research_field: string;
  institution: string;
  role: string;
  start_date: string;
  end_date: string;
  is_ongoing: boolean;
  description: string;
  supervisor: string;
  project_url: string;
};

type Props = {
  experiences: ResearchExperienceRecord[];
  onChange: (experiences: ResearchExperienceRecord[]) => void;
};

function emptyExperience(): ResearchExperienceRecord {
  return {
    id: crypto.randomUUID(),
    title: "",
    research_field: "",
    institution: "",
    role: "",
    start_date: "",
    end_date: "",
    is_ongoing: false,
    description: "",
    supervisor: "",
    project_url: "",
  };
}

export default function ResearchExperience({
  experiences,
  onChange,
}: Props) {
  const [expandedIds, setExpandedIds] = useState<string[]>([]);

  function addExperience() {
    onChange([...experiences, emptyExperience()]);
  }

  function removeExperience(id: string) {
    onChange(experiences.filter((item) => item.id !== id));
    setExpandedIds((current) =>
      current.filter((itemId) => itemId !== id)
    );
  }

  function updateExperience<K extends keyof ResearchExperienceRecord>(
    id: string,
    key: K,
    value: ResearchExperienceRecord[K]
  ) {
    onChange(
      experiences.map((item) =>
        item.id === id ? { ...item, [key]: value } : item
      )
    );
  }

  function toggleDetails(id: string) {
    setExpandedIds((current) =>
      current.includes(id)
        ? current.filter((itemId) => itemId !== id)
        : [...current, id]
    );
  }

  return (
    <section className="research-section">
      <div className="research-header">
        <div>
          <h3>Research Experience</h3>
          <p>
            Add research projects, assistantships, lab work or
            academic theses. Publications are not required.
          </p>
        </div>
      </div>

      {experiences.length === 0 && (
        <div className="research-empty-state">
          <div className="research-empty-icon" aria-hidden="true">
            ◇
          </div>
          <strong>No research experience added</strong>
          <p>
            This section is optional. You can still explore
            programs without research experience.
          </p>
        </div>
      )}

      {experiences.map((item, index) => {
        const isExpanded = expandedIds.includes(item.id);

        return (
          <article className="paper-card" key={item.id}>
            <div className="paper-heading">
              <div>
                <span className="paper-number">
                  EXPERIENCE {String(index + 1).padStart(2, "0")}
                </span>
                <h4>
                  {item.title.trim() || "Untitled Research Experience"}
                </h4>
              </div>

              <button
                type="button"
                className="remove-button"
                onClick={() => removeExperience(item.id)}
              >
                Remove
              </button>
            </div>

            <label>
              Project / Research Title
              <input
                type="text"
                value={item.title}
                onChange={(event) =>
                  updateExperience(item.id, "title", event.target.value)
                }
                placeholder="e.g. Computer Vision Research Project"
              />
            </label>

            <div className="field-grid">
              <label>
                Research Field
                <input
                  type="text"
                  value={item.research_field}
                  onChange={(event) =>
                    updateExperience(
                      item.id,
                      "research_field",
                      event.target.value
                    )
                  }
                  placeholder="e.g. Machine Learning"
                />
              </label>

              <label>
                Your Role
                <select
                  value={item.role}
                  onChange={(event) =>
                    updateExperience(item.id, "role", event.target.value)
                  }
                >
                  <option value="">Select role</option>
                  <option value="research_assistant">Research Assistant</option>
                  <option value="student_researcher">Student Researcher</option>
                  <option value="research_intern">Research Intern</option>
                  <option value="thesis_student">Thesis Student</option>
                  <option value="project_lead">Project Lead</option>
                  <option value="independent_researcher">
                    Independent Researcher
                  </option>
                  <option value="other">Other</option>
                </select>
              </label>
            </div>

            <label>
              University / Institution / Laboratory
              <input
                type="text"
                value={item.institution}
                onChange={(event) =>
                  updateExperience(
                    item.id,
                    "institution",
                    event.target.value
                  )
                }
                placeholder="e.g. University Research Laboratory"
              />
            </label>

            <div className="field-grid">
              <label>
                Start Month
                <input
                  type="month"
                  value={item.start_date}
                  onChange={(event) =>
                    updateExperience(
                      item.id,
                      "start_date",
                      event.target.value
                    )
                  }
                />
              </label>

              <label>
                End Month
                <input
                  type="month"
                  value={item.end_date}
                  disabled={item.is_ongoing}
                  min={item.start_date || undefined}
                  onChange={(event) =>
                    updateExperience(
                      item.id,
                      "end_date",
                      event.target.value
                    )
                  }
                />
              </label>
            </div>

            <label className="scholarpath-check-row">
              <input
                type="checkbox"
                checked={item.is_ongoing}
                onChange={(event) => {
                  onChange(
                    experiences.map((experience) =>
                      experience.id === item.id
                        ? {
                            ...experience,
                            is_ongoing: event.target.checked,
                            end_date: event.target.checked
                              ? ""
                              : experience.end_date,
                          }
                        : experience
                    )
                  );
                }}
              />
              <span>This research is ongoing</span>
            </label>

            <label>
              Research Activities & Contributions
              <textarea
                rows={3}
                value={item.description}
                onChange={(event) =>
                  updateExperience(
                    item.id,
                    "description",
                    event.target.value
                  )
                }
                placeholder="Describe the research methods, your contributions and outcomes."
              />
            </label>

            {item.start_date &&
              item.end_date &&
              !item.is_ongoing &&
              item.end_date < item.start_date && (
                <p className="authorship-warning" role="alert">
                  End month cannot be earlier than start month.
                </p>
              )}

            <button
              type="button"
              className="paper-details-toggle"
              aria-expanded={isExpanded}
              onClick={() => toggleDetails(item.id)}
            >
              <span>
                Additional Details <small>Optional</small>
              </span>
              <span
                className={`paper-toggle-chevron ${
                  isExpanded ? "expanded" : ""
                }`}
                aria-hidden="true"
              >
                ▾
              </span>
            </button>

            {isExpanded && (
              <div className="paper-additional-details">
                <label>
                  Research Supervisor
                  <input
                    type="text"
                    value={item.supervisor}
                    onChange={(event) =>
                      updateExperience(
                        item.id,
                        "supervisor",
                        event.target.value
                      )
                    }
                    placeholder="Supervisor's name (optional)"
                  />
                </label>

                <label>
                  Project URL
                  <input
                    type="url"
                    value={item.project_url}
                    onChange={(event) =>
                      updateExperience(
                        item.id,
                        "project_url",
                        event.target.value
                      )
                    }
                    placeholder="https://..."
                  />
                </label>
              </div>
            )}
          </article>
        );
      })}

      <button
        type="button"
        className="add-paper-button"
        onClick={addExperience}
      >
        + Add Research Experience
      </button>

      <p className="research-note">
        Research experience is self-reported and does not
        automatically establish eligibility for admission.
      </p>
    </section>
  );
}
