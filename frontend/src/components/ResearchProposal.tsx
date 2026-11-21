
export type ResearchProposalData = {
  status: string;
  title: string;
  research_field: string;
  objectives: string;
  methodology: string;
  intended_supervisor: string;
  document_url: string;
};

export const EMPTY_RESEARCH_PROPOSAL: ResearchProposalData = {
  status: "",
  title: "",
  research_field: "",
  objectives: "",
  methodology: "",
  intended_supervisor: "",
  document_url: "",
};

type Props = {
  proposal: ResearchProposalData;
  onChange: (proposal: ResearchProposalData) => void;
};

export default function ResearchProposal({
  proposal,
  onChange,
}: Props) {
  function update<K extends keyof ResearchProposalData>(
    key: K,
    value: ResearchProposalData[K]
  ) {
    onChange({ ...proposal, [key]: value });
  }

  const hasProposal = proposal.status !== "";

  return (
    <section className="research-section">
      <div className="research-header">
        <div>
          <h3>Research Proposal</h3>
          <p>
            Describe a proposed research direction for research-based
            Master's or PhD applications. This section is optional.
          </p>
        </div>
      </div>

      <label>
        Proposal Status
        <select
          value={proposal.status}
          onChange={(event) =>
            update("status", event.target.value)
          }
        >
          <option value="">No proposal / Not specified</option>
          <option value="planning">Planning a research proposal</option>
          <option value="drafting">Currently drafting</option>
          <option value="ready">Proposal prepared</option>
          <option value="submitted">Proposal submitted</option>
        </select>
      </label>

      {hasProposal && (
        <div className="proposal-detail-fields">
          <label>
            Proposed Research Title
            <input
              type="text"
              value={proposal.title}
              onChange={(event) =>
                update("title", event.target.value)
              }
              placeholder="e.g. Robust Multimodal Learning"
            />
          </label>

          <label>
            Research Field
            <input
              type="text"
              value={proposal.research_field}
              onChange={(event) =>
                update("research_field", event.target.value)
              }
              placeholder="e.g. Artificial Intelligence"
            />
          </label>

          <label>
            Research Objectives
            <textarea
              rows={3}
              value={proposal.objectives}
              onChange={(event) =>
                update("objectives", event.target.value)
              }
              placeholder="What research problem do you aim to investigate?"
            />
          </label>

          <label>
            Proposed Methodology
            <textarea
              rows={3}
              value={proposal.methodology}
              onChange={(event) =>
                update("methodology", event.target.value)
              }
              placeholder="Describe the methods you plan to use."
            />
          </label>

          <label>
            Intended Supervisor (Optional)
            <input
              type="text"
              value={proposal.intended_supervisor}
              onChange={(event) =>
                update("intended_supervisor", event.target.value)
              }
              placeholder="Name of a potential academic supervisor"
            />
          </label>

          <label>
            Proposal Document URL (Optional)
            <input
              type="url"
              value={proposal.document_url}
              onChange={(event) =>
                update("document_url", event.target.value)
              }
              placeholder="https://..."
            />
          </label>

          <p className="research-note">
            A proposal marked as prepared or submitted is
            self-reported; the document and submission status
            have not been independently verified.
          </p>
        </div>
      )}

      {!hasProposal && (
        <div className="proposal-empty-note">
          A research proposal is not required for every degree
          program. Add one only if relevant to your plans.
        </div>
      )}
    </section>
  );
}
