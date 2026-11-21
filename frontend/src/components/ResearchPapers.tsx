
import { useState } from "react";

export type ResearchPaper = {
  id: string;
  title: string;
  research_area: string;
  abstract: string;
  status: string;
  venue_type: string;
  venue_name: string;

  // Authorship information
  author_position: string;
  total_authors: string;
  is_co_first_author: boolean;
  is_corresponding_author: boolean;

  // Publication details
  publication_year: string;
  acceptance_date: string;
  doi: string;
  paper_url: string;
  indexing: string;
  ranking_system: string;
  ranking: string;
  ranking_year: string;
  ranking_source_url: string;
};

type ResearchPapersProps = {
  papers: ResearchPaper[];
  onChange: (papers: ResearchPaper[]) => void;
};

function createEmptyPaper(): ResearchPaper {
  return {
    id: crypto.randomUUID(),
    title: "",
    research_area: "",
    abstract: "",
    status: "",
    venue_type: "",
    venue_name: "",

    author_position: "",
    total_authors: "",
    is_co_first_author: false,
    is_corresponding_author: false,

    publication_year: "",
    acceptance_date: "",
    doi: "",
    paper_url: "",
    indexing: "",
    ranking_system: "",
    ranking: "",
    ranking_year: "",
    ranking_source_url: "",
  };
}

function getAuthorshipSummary(paper: ResearchPaper): string {
  const position = Number(paper.author_position);
  const total = Number(paper.total_authors);

  const hasPosition = paper.author_position.trim() !== "";
  const hasTotal = paper.total_authors.trim() !== "";

  const validPosition =
    hasPosition &&
    Number.isInteger(position) &&
    position >= 1;

  const validTotal =
    hasTotal &&
    Number.isInteger(total) &&
    total >= 1;

  const parts: string[] = [];

  if (validPosition && validTotal && position <= total) {
    parts.push(`Author ${position} of ${total}`);
  } else if (validPosition && !hasTotal) {
    parts.push(`Author position: ${position}`);
  } else if (!hasPosition && validTotal) {
    parts.push(`${total} total authors`);
  } else {
    parts.push("Author position not specified");
  }

  if (paper.is_co_first_author) {
    parts.push("Equal contribution");
  }

  if (paper.is_corresponding_author) {
    parts.push("Corresponding author");
  }

  return parts.join(" · ");
}

function hasInvalidAuthorPosition(paper: ResearchPaper): boolean {
  const positionText = paper.author_position.trim();
  const totalText = paper.total_authors.trim();

  if (!positionText && !totalText) {
    return false;
  }

  const position = Number(positionText);
  const total = Number(totalText);

  if (
    positionText &&
    (!Number.isInteger(position) || position < 1)
  ) {
    return true;
  }

  if (
    totalText &&
    (!Number.isInteger(total) || total < 1)
  ) {
    return true;
  }

  return Boolean(
    positionText &&
      totalText &&
      position > total
  );
}

export default function ResearchPapers({
  papers,
  onChange,
}: ResearchPapersProps) {
  const [expandedIds, setExpandedIds] = useState<string[]>([]);

  function addPaper() {
    const paper = createEmptyPaper();
    onChange([...papers, paper]);
  }

  function removePaper(id: string) {
    onChange(papers.filter((paper) => paper.id !== id));

    setExpandedIds((current) =>
      current.filter((paperId) => paperId !== id)
    );
  }

  function updatePaper<K extends keyof ResearchPaper>(
    id: string,
    field: K,
    value: ResearchPaper[K]
  ) {
    onChange(
      papers.map((paper) =>
        paper.id === id
          ? { ...paper, [field]: value }
          : paper
      )
    );
  }

  function toggleDetails(id: string) {
    setExpandedIds((current) =>
      current.includes(id)
        ? current.filter((paperId) => paperId !== id)
        : [...current, id]
    );
  }

  return (
    <section className="research-section">
      <div className="research-header">
        <div>
          <h3>Research & Publications</h3>
          <p>
            Add research papers, conference publications,
            or manuscripts to your academic profile.
            This section is optional.
          </p>
        </div>
      </div>

      {papers.length === 0 && (
        <div className="research-empty-state">
          <div
            className="research-empty-icon"
            aria-hidden="true"
          >
            ◇
          </div>

          <strong>No research papers added</strong>

          <p>
            You can skip this section or add your
            research experience.
          </p>
        </div>
      )}

      {papers.map((paper, index) => {
        const isExpanded = expandedIds.includes(paper.id);
        const invalidAuthors = hasInvalidAuthorPosition(paper);

        return (
          <article className="paper-card" key={paper.id}>
            <div className="paper-heading">
              <div>
                <span className="paper-number">
                  PUBLICATION {String(index + 1).padStart(2, "0")}
                </span>

                <h4>
                  {paper.title.trim() || "Untitled Research Paper"}
                </h4>
              </div>

              <button
                type="button"
                className="remove-button"
                onClick={() => removePaper(paper.id)}
              >
                Remove
              </button>
            </div>

            {/* ---------------------------------------
                Basic paper information
                --------------------------------------- */}

            <label>
              Paper Title
              <input
                type="text"
                value={paper.title}
                onChange={(event) =>
                  updatePaper(
                    paper.id,
                    "title",
                    event.target.value
                  )
                }
                placeholder="Enter paper title"
              />
            </label>

            <label>
              Research Field
              <input
                type="text"
                value={paper.research_area}
                onChange={(event) =>
                  updatePaper(
                    paper.id,
                    "research_area",
                    event.target.value
                  )
                }
                placeholder="e.g. Artificial Intelligence"
              />
            </label>

            <div className="field-grid">
              <label>
                Publication Status
                <select
                  value={paper.status}
                  onChange={(event) =>
                    updatePaper(
                      paper.id,
                      "status",
                      event.target.value
                    )
                  }
                >
                  <option value="">Select status</option>
                  <option value="submitted">Submitted</option>
                  <option value="under_review">Under Review</option>
                  <option value="accepted">Accepted</option>
                  <option value="published">Published</option>
                  <option value="preprint">Preprint</option>
                </select>
              </label>

              <label>
                Venue Type
                <select
                  value={paper.venue_type}
                  onChange={(event) =>
                    updatePaper(
                      paper.id,
                      "venue_type",
                      event.target.value
                    )
                  }
                >
                  <option value="">Select venue type</option>
                  <option value="journal">Journal</option>
                  <option value="conference">Conference</option>
                  <option value="workshop">Workshop</option>
                  <option value="other">Other</option>
                </select>
              </label>
            </div>

            <label>
              Journal / Conference / Venue Name
              <input
                type="text"
                value={paper.venue_name}
                onChange={(event) =>
                  updatePaper(
                    paper.id,
                    "venue_name",
                    event.target.value
                  )
                }
                placeholder="e.g. NeurIPS, ICML, IEEE Transactions"
              />
            </label>

            <label>
              Publication Year
              <input
                type="number"
                min="1900"
                max="2100"
                step="1"
                value={paper.publication_year}
                onChange={(event) =>
                  updatePaper(
                    paper.id,
                    "publication_year",
                    event.target.value
                  )
                }
                placeholder="e.g. 2026"
              />
            </label>

            {/* ---------------------------------------
                Authorship information
                --------------------------------------- */}

            <div className="authorship-section">
              <div className="authorship-header">
                <h4>Authorship Information</h4>
                <p>
                  Specify your position in the author list
                  and any additional authorship contributions.
                </p>
              </div>

              <div className="field-grid">
                <label>
                  Author Position
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={paper.author_position}
                    onChange={(event) =>
                      updatePaper(
                        paper.id,
                        "author_position",
                        event.target.value
                      )
                    }
                    placeholder="e.g. 2"
                  />
                </label>

                <label>
                  Total Authors
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={paper.total_authors}
                    onChange={(event) =>
                      updatePaper(
                        paper.id,
                        "total_authors",
                        event.target.value
                      )
                    }
                    placeholder="e.g. 5"
                  />
                </label>
              </div>

              {invalidAuthors && (
                <p className="authorship-warning" role="alert">
                  Enter positive whole numbers. Author position
                  cannot exceed the total number of authors.
                </p>
              )}

              <div className="authorship-options">
                <label className="authorship-checkbox">
                  <input
                    type="checkbox"
                    checked={paper.is_co_first_author}
                    onChange={(event) =>
                      updatePaper(
                        paper.id,
                        "is_co_first_author",
                        event.target.checked
                      )
                    }
                  />

                  <span>
                    <strong>
                      Equal Contribution / Co-first Author
                    </strong>

                    <small>
                      Select only if the publication explicitly
                      recognizes equal first-author contribution.
                    </small>
                  </span>
                </label>

                <label className="authorship-checkbox">
                  <input
                    type="checkbox"
                    checked={paper.is_corresponding_author}
                    onChange={(event) =>
                      updatePaper(
                        paper.id,
                        "is_corresponding_author",
                        event.target.checked
                      )
                    }
                  />

                  <span>
                    <strong>Corresponding Author</strong>

                    <small>
                      Select if you are officially designated
                      as a corresponding author.
                    </small>
                  </span>
                </label>
              </div>

              <div className="authorship-summary">
                <span>Authorship Summary</span>
                <strong>{getAuthorshipSummary(paper)}</strong>
              </div>
            </div>

            {/* ---------------------------------------
                Additional optional information
                --------------------------------------- */}

            <button
              type="button"
              className="paper-details-toggle"
              aria-expanded={isExpanded}
              onClick={() => toggleDetails(paper.id)}
            >
              <span>
                Additional Details
                <small>Optional</small>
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
                  Abstract / Research Summary
                  <textarea
                    value={paper.abstract}
                    onChange={(event) =>
                      updatePaper(
                        paper.id,
                        "abstract",
                        event.target.value
                      )
                    }
                    placeholder="Briefly describe your research contribution"
                    rows={4}
                  />
                </label>

                <label>
                  Acceptance Date
                  <input
                    type="date"
                    value={paper.acceptance_date}
                    onChange={(event) =>
                      updatePaper(
                        paper.id,
                        "acceptance_date",
                        event.target.value
                      )
                    }
                  />
                </label>

                <div className="field-grid">
                  <label>
                    DOI
                    <input
                      type="text"
                      value={paper.doi}
                      onChange={(event) =>
                        updatePaper(
                          paper.id,
                          "doi",
                          event.target.value
                        )
                      }
                      placeholder="e.g. 10.1234/example"
                    />
                  </label>

                  <label>
                    Paper URL
                    <input
                      type="url"
                      value={paper.paper_url}
                      onChange={(event) =>
                        updatePaper(
                          paper.id,
                          "paper_url",
                          event.target.value
                        )
                      }
                      placeholder="https://..."
                    />
                  </label>
                </div>

                <label>
                  Indexing
                  <select
                    value={paper.indexing}
                    onChange={(event) =>
                      updatePaper(
                        paper.id,
                        "indexing",
                        event.target.value
                      )
                    }
                  >
                    <option value="">Not specified</option>
                    <option value="scopus">Scopus</option>
                    <option value="web_of_science">
                      Web of Science
                    </option>
                    <option value="ei_compendex">
                      EI Compendex
                    </option>
                    <option value="other">Other</option>
                  </select>
                </label>

                <div className="field-grid">
                  <label>
                    Ranking System
                    <select
                      value={paper.ranking_system}
                      onChange={(event) =>
                        updatePaper(
                          paper.id,
                          "ranking_system",
                          event.target.value
                        )
                      }
                    >
                      <option value="">Not specified</option>
                      <option value="scimago">SCImago</option>
                      <option value="jcr">JCR</option>
                      <option value="core">CORE</option>
                      <option value="other">Other</option>
                    </select>
                  </label>

                  <label>
                    Ranking
                    <input
                      type="text"
                      value={paper.ranking}
                      onChange={(event) =>
                        updatePaper(
                          paper.id,
                          "ranking",
                          event.target.value
                        )
                      }
                      placeholder="e.g. Q1 or A*"
                    />
                  </label>
                </div>

                <div className="field-grid">
                  <label>
                    Ranking Year
                    <input
                      type="number"
                      min="1900"
                      max="2100"
                      step="1"
                      value={paper.ranking_year}
                      onChange={(event) =>
                        updatePaper(
                          paper.id,
                          "ranking_year",
                          event.target.value
                        )
                      }
                      placeholder="e.g. 2025"
                    />
                  </label>

                  <label>
                    Ranking Source URL
                    <input
                      type="url"
                      value={paper.ranking_source_url}
                      onChange={(event) =>
                        updatePaper(
                          paper.id,
                          "ranking_source_url",
                          event.target.value
                        )
                      }
                      placeholder="https://..."
                    />
                  </label>
                </div>

                <p className="research-note">
                  Publication links, DOI, indexing and ranking
                  evidence are optional and are not independently
                  verified by ScholarPath.
                </p>
              </div>
            )}
          </article>
        );
      })}

      <button
        type="button"
        className="add-paper-button"
        onClick={addPaper}
      >
        + Add Research Paper
      </button>

      <p className="research-note">
        Research records are self-reported. Their academic
        relevance is evaluated only when a program or
        scholarship has applicable verified criteria.
      </p>
    </section>
  );
}
