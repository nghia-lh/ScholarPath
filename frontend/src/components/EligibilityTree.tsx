
import "./EligibilityTree.css";

export type EligibilityStatus =
  | "satisfied"
  | "violated"
  | "unknown";

export type EligibilityCondition = {
  field: string;
  certificate?: string | null;
  operator?: string;
  expected?: unknown;
  actual?: unknown;
  status: EligibilityStatus;
  source_ids?: string[];
  note?: string | null;
  children?: EligibilityCondition[];
};

type Props = {
  conditions: EligibilityCondition[];
  title?: string;
};

const STATUS_LABEL: Record<EligibilityStatus, string> = {
  satisfied: "Satisfied",
  violated: "Not Met",
  unknown: "Unknown",
};

function normalizeStatus(
  status: unknown
): EligibilityStatus {
  if (status === "satisfied" || status === "violated") {
    return status;
  }

  return "unknown";
}

function formatField(field: string): string {
  const names: Record<string, string> = {
    nationality: "Nationality",
    degree_level: "Degree Level",
    field: "Academic Field",
    gpa: "Grade Point Average",
    ielts: "IELTS",
    toefl: "TOEFL",
    budget_usd: "Annual Budget (USD)",
    language_certificates: "Language Qualification",
    academic_tests: "Academic Standardized Test",
  };

  return (
    names[field] ??
    field
      .replace(/_/g, " ")
      .replace(/\b\w/g, (letter) => letter.toUpperCase())
  );
}

function formatValue(value: unknown): string {
  if (
    value === null ||
    value === undefined ||
    value === ""
  ) {
    return "Not provided";
  }

  if (typeof value === "number") {
    return String(value);
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  if (Array.isArray(value)) {
    return value.map(formatValue).join(", ");
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
}

function formatRequirement(
  condition: EligibilityCondition
): string {
  const expected = formatValue(condition.expected);

  switch (condition.operator) {
    case "minimum":
      return `At least ${expected}`;
    case "maximum":
      return `At most ${expected}`;
    case "equals":
      return `Equals ${expected}`;
    case "one_of":
      return `One of: ${expected}`;
    default:
      return expected;
  }
}

function StatusIcon({
  status,
}: {
  status: EligibilityStatus;
}) {
  return (
    <span
      className={`et-status-icon et-status-icon--${status}`}
      aria-hidden="true"
    >
      {status === "satisfied"
        ? "✓"
        : status === "violated"
          ? "×"
          : "?"}
    </span>
  );
}

function StatusLabel({
  status,
}: {
  status: EligibilityStatus;
}) {
  return (
    <span
      className={`et-status-label et-status-label--${status}`}
    >
      <StatusIcon status={status} />
      {STATUS_LABEL[status]}
    </span>
  );
}

function ConditionNode({
  condition,
  depth,
}: {
  condition: EligibilityCondition;
  depth: number;
}) {
  const status = normalizeStatus(condition.status);

  const isGroup =
    condition.operator === "all" ||
    condition.operator === "any";

  if (isGroup) {
    const isAnd = condition.operator === "all";

    return (
      <div className="et-group">
        <div className="et-group-header">
          <div className="et-group-identity">
            <span
              className={
                isAnd
                  ? "et-operator et-operator--and"
                  : "et-operator et-operator--or"
              }
            >
              {isAnd ? "AND" : "OR"}
            </span>

            <div>
              <strong>
                {isAnd
                  ? "All conditions required"
                  : "At least one condition required"}
              </strong>

              <p>
                {isAnd
                  ? "Every condition in this group must be satisfied."
                  : "Any one satisfied condition is enough."}
              </p>
            </div>
          </div>

          <StatusLabel status={status} />
        </div>

        <div className="et-group-children">
          {condition.children &&
          condition.children.length > 0 ? (
            condition.children.map((child, index) => (
              <ConditionNode
                key={`${depth}-${index}-${child.field}`}
                condition={child}
                depth={depth + 1}
              />
            ))
          ) : (
            <p className="et-empty">
              No child conditions were provided.
            </p>
          )}
        </div>
      </div>
    );
  }

  const conditionName =
    condition.certificate ||
    formatField(condition.field);

  const sourceIds = Array.isArray(condition.source_ids)
    ? condition.source_ids.filter(
        (value): value is string =>
          typeof value === "string" &&
          value.trim().length > 0
      )
    : [];

  return (
    <div className={`et-leaf et-leaf--${status}`}>
      <div className="et-leaf-header">
        <div className="et-leaf-title">
          <StatusIcon status={status} />
          <strong>{conditionName}</strong>
        </div>

        <span
          className={`et-pill et-pill--${status}`}
        >
          {STATUS_LABEL[status]}
        </span>
      </div>

      <div className="et-leaf-values">
        <div>
          <span className="et-value-label">
            Requirement
          </span>

          <strong>
            {formatRequirement(condition)}
          </strong>
        </div>

        <div>
          <span className="et-value-label">
            Your Profile
          </span>

          <strong>
            {formatValue(condition.actual)}
          </strong>
        </div>
      </div>

      {condition.note && (
        <p className="et-note">
          {condition.note}
        </p>
      )}

      {sourceIds.length > 0 && (
        <div className="et-sources">
          <span>Evidence references</span>

          <div className="et-source-list">
            {sourceIds.map((sourceId, index) => (
              <span
                className="et-source-tag"
                key={`${sourceId}-${index}`}
                title="Verified catalog source identifier"
              >
                {sourceId}
              </span>
            ))}
          </div>

          <small>
            Source identifiers are shown as recorded.
            Official links are not available in this
            evaluation response.
          </small>
        </div>
      )}
    </div>
  );
}

export default function EligibilityTree({
  conditions,
  title = "Eligibility Requirements",
}: Props) {
  if (!conditions.length) {
    return (
      <div className="et-empty-state">
        <strong>Detailed requirements unavailable</strong>

        <p>
          ScholarPath does not yet have a complete
          verified rule set for this opportunity.
          No eligibility conclusion can be made.
        </p>
      </div>
    );
  }

  return (
    <section
      className="et-root"
      aria-label={title}
    >
      <div className="et-title">
        <div>
          <h4>{title}</h4>

          <p>
            Rule-based evaluation using recorded
            evidence and SWI-Prolog.
          </p>
        </div>
      </div>

      <div className="et-nodes">
        {conditions.map((condition, index) => (
          <ConditionNode
            key={`${index}-${condition.field}`}
            condition={condition}
            depth={0}
          />
        ))}
      </div>

      <div className="et-legend">
        <span>
          <StatusIcon status="satisfied" />
          Requirement met
        </span>

        <span>
          <StatusIcon status="violated" />
          Requirement not met
        </span>

        <span>
          <StatusIcon status="unknown" />
          Insufficient information
        </span>
      </div>
    </section>
  );
}
