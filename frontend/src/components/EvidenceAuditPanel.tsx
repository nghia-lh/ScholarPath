
import "./EvidenceAuditPanel.css";

export type EvidenceStatus = "ready" | "needs_review" | "incomplete";

export type EvidenceAudit = {
  target_id?: string;
  evidence_status?: EvidenceStatus | string;
  requirements_complete?: boolean;
  total_atomic_rules?: number;
  reviewed_atomic_rules?: number;
  issues?: string[];
  evaluation_scope?: string;
  availability_checked?: boolean;
};

export type EvidenceSource = {
  id: string;
  title?: string;
  url?: string;
  verified_at?: string;
  status?: string;
};

type Props = {
  audit?: EvidenceAudit | null;
  evaluationPerformed: boolean;
  sourceIds?: string[];
  sourceRegistry?: Record<string, EvidenceSource>;
};

function safeOfficialUrl(url: unknown): string | null {
  if (typeof url !== "string") return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}

export default function EvidenceAuditPanel({
  audit,
  evaluationPerformed,
  sourceIds = [],
  sourceRegistry = {},
}: Props) {
  const state = audit?.evidence_status ?? "incomplete";
  const ready = state === "ready";
  const issues = Array.isArray(audit?.issues)
    ? audit.issues.filter((value): value is string => typeof value === "string")
    : [];
  const referenced = [...new Set(sourceIds.filter(Boolean))];

  return (
    <section className="ev-panel" aria-label="Requirement evidence verification">
      <div className="ev-heading">
        <strong>Requirement Evidence</strong>
        <span className={`ev-state ev-state--${ready ? "ready" : "pending"}`}>
          {ready ? "Evidence ready" : state === "needs_review" ? "Needs review" : "Not yet verified"}
        </span>
      </div>
      {!ready && (
        <p className="ev-message">
          Requirements not yet verified. ScholarPath cannot determine your eligibility
          from the current knowledge base. This does not mean you are ineligible.
        </p>
      )}
      {ready && !evaluationPerformed && (
        <p className="ev-message">Evidence has been reviewed, but an applicant eligibility evaluation has not been completed.</p>
      )}
      {typeof audit?.total_atomic_rules === "number" && (
        <p className="ev-metrics">
          Reviewed rules: {audit.reviewed_atomic_rules ?? 0} / {audit.total_atomic_rules}
        </p>
      )}
      {issues.length > 0 && (
        <details className="ev-issues">
          <summary>Why a conclusion is unavailable ({issues.length})</summary>
          <ul>{issues.map((issue, index) => <li key={`${index}-${issue}`}>{issue}</li>)}</ul>
        </details>
      )}
      {referenced.length > 0 && (
        <div className="ev-sources">
          <strong>Recorded sources</strong>
          <ul>
            {referenced.map((sourceId) => {
              const source = sourceRegistry[sourceId];
              const url = safeOfficialUrl(source?.url);
              return (
                <li key={sourceId}>
                  {url ? (
                    <a href={url} target="_blank" rel="noopener noreferrer">
                      {source?.title || sourceId}
                    </a>
                  ) : (
                    <span>{source?.title || sourceId}</span>
                  )}
                  <small> Source ID: {sourceId}{source?.verified_at ? ` · Recorded review: ${source.verified_at}` : ""}</small>
                </li>
              );
            })}
          </ul>
          <p className="ev-disclaimer">A source listed here documents the opportunity; it does not mean each eligibility condition has been reviewed against that source.</p>
        </div>
      )}
      <p className="ev-disclaimer">
        This assessment concerns documented requirements only. Deadlines and current application availability are not checked.
      </p>
    </section>
  );
}
