
import { useMemo, useState } from "react";
import type { ReactNode } from "react";

import EligibilityTree from "../EligibilityTree";
import EvidenceAuditPanel from "../EvidenceAuditPanel";

import type {
  EligibilityCondition,
  EligibilityStatus,
} from "../EligibilityTree";

import type {
  EvidenceAudit,
  EvidenceSource,
} from "../EvidenceAuditPanel";

import "./ScholarshipExplorer.css";

export type ScholarshipEntry = {
  id: string;
  name?: string;
  provider?: string;
  university?: string;
  country?: string;
  countries?: string[];
  funding_type?: string;
  funding_coverage?: string;
  eligible_degree_levels?: string[];
  fields?: string[];
  notes?: string;
  source_ids?: string[];
};

export type ScholarshipResult = {
  id: string;
  name: string;
  status: EligibilityStatus;
  reason: string;
  conditions: EligibilityCondition[];
  evaluationPerformed: boolean;
  evidenceAudit?: EvidenceAudit;
  sourceIds?: string[];
  geographyUncertain?: boolean;
  error?: string;
};

type Props = {
  scholarships: ScholarshipEntry[];
  results: ScholarshipResult[];
  sourceRegistry: Record<string, EvidenceSource>;
  selectedDegree: string;
};

type Tab = "overview" | "eligibility" | "sources";

const FUNDING_NAMES: Record<string, string> = {
  government_scholarship: "Government scholarship",
  government_supported_scholarship: "Government-supported funding",
  university_research_scholarship: "University research funding",
  international_scholarship: "International scholarship",
};

function readable(value?: string): string {
  if (!value) return "Not specified";

  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function degreeName(value: string): string {
  if (value === "master") return "Master's";
  if (value === "bachelor") return "Bachelor's";
  if (value === "phd") return "PhD";

  return readable(value);
}

function degreeSummary(values?: string[]): string {
  return values?.length
    ? values.map(degreeName).join(" / ")
    : "Degree not specified";
}

function fundingName(value?: string): string {
  return value
    ? FUNDING_NAMES[value] ?? readable(value)
    : "Funding type not specified";
}

function providerBadge(
  value?: string
): {
  initials: string;
  kind: string;
} {
  const normalized = (value ?? "").toLowerCase();

  if (normalized.includes("daad")) {
    return {
      initials: "DAAD",
      kind: "daad",
    };
  }

  if (
    normalized.includes("singapore") ||
    normalized.includes("nus")
  ) {
    return {
      initials: "NUS",
      kind: "nus",
    };
  }

  if (normalized.includes("jasso")) {
    return {
      initials: "JASSO",
      kind: "japan",
    };
  }

  if (
    normalized.includes("japan") ||
    normalized.includes("mext")
  ) {
    return {
      initials: "JP",
      kind: "japan",
    };
  }

  if (normalized.includes("korea")) {
    return {
      initials: "KR",
      kind: "korea",
    };
  }

  if (
    normalized.includes("european") ||
    normalized.includes("erasmus")
  ) {
    return {
      initials: "EU",
      kind: "europe",
    };
  }

  return {
    initials: "SP",
    kind: "default",
  };
}

function ProviderBadge({
  provider,
}: {
  provider?: string;
}) {
  const badge = providerBadge(provider);

  return (
    <div
      className={`sxe-provider-badge sxe-provider-badge--${badge.kind}`}
      aria-hidden="true"
    >
      <span>{badge.initials}</span>
    </div>
  );
}

function resultStatus(
  result: ScholarshipResult
): {
  label: string;
  kind: string;
} {
  if (result.error) {
    return {
      label: "Assessment error",
      kind: "error",
    };
  }

  if (
    !result.evaluationPerformed ||
    result.evidenceAudit?.evidence_status !== "ready"
  ) {
    return {
      label: "Eligibility not verified",
      kind: "neutral",
    };
  }

  if (result.geographyUncertain) {
    return {
      label: "Geographic eligibility uncertain",
      kind: "neutral",
    };
  }

  if (result.status === "satisfied") {
    return {
      label: "Requirements met",
      kind: "success",
    };
  }

  if (result.status === "violated") {
    return {
      label: "Requirements not met",
      kind: "danger",
    };
  }

  return {
    label: "More profile information needed",
    kind: "neutral",
  };
}

function Status({
  result,
}: {
  result: ScholarshipResult;
}) {
  const status = resultStatus(result);

  return (
    <span
      className={`sxe-status sxe-status--${status.kind}`}
    >
      <span
        className="sxe-status-icon"
        aria-hidden="true"
      >
        {status.kind === "success"
          ? "✓"
          : status.kind === "danger"
            ? "×"
            : "?"}
      </span>

      {status.label}
    </span>
  );
}

function InfoRow({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="sxe-info-row">
      <span>{label}</span>
      <strong>{children}</strong>
    </div>
  );
}

function ScholarshipDetail({
  entry,
  result,
  sourceRegistry,
  onBack,
}: {
  entry: ScholarshipEntry;
  result: ScholarshipResult;
  sourceRegistry: Record<string, EvidenceSource>;
  onBack: () => void;
}) {
  const [tab, setTab] = useState<Tab>("overview");

  const sources = [
    ...new Set([
      ...(entry.source_ids ?? []),
      ...(result.sourceIds ?? []),
    ]),
  ];

  const destination =
    entry.country ||
    entry.countries?.join(", ") ||
    "Multiple destinations";

  return (
    <section
      className="sxe-shell sxe-detail"
      aria-label={`${result.name} details`}
    >
      <button
        type="button"
        className="sxe-back"
        onClick={onBack}
      >
        <span aria-hidden="true">←</span>
        Back to scholarships
      </button>

      <div className="sxe-detail-header">
        <ProviderBadge provider={entry.provider} />

        <div>
          <h2>{result.name}</h2>

          <p>
            Scholarship details · {destination}
          </p>
        </div>
      </div>

      <div
        className="sxe-tabs"
        role="tablist"
        aria-label="Scholarship detail sections"
      >
        {(
          [
            "overview",
            "eligibility",
            "sources",
          ] as const
        ).map((value) => (
          <button
            key={value}
            type="button"
            role="tab"
            id={`sxe-tab-${value}`}
            aria-selected={tab === value}
            aria-controls={`sxe-panel-${value}`}
            className={
              tab === value
                ? "sxe-tab sxe-tab--active"
                : "sxe-tab"
            }
            onClick={() => setTab(value)}
          >
            {readable(value)}
          </button>
        ))}
      </div>

      <div
        className="sxe-detail-content"
        role="tabpanel"
        id={`sxe-panel-${tab}`}
        aria-labelledby={`sxe-tab-${tab}`}
      >
        {tab === "overview" && (
          <>
            <h3>Scholarship overview</h3>

            <div className="sxe-info-table">
              <InfoRow label="Provider">
                {entry.provider || "Not specified"}
              </InfoRow>

              <InfoRow label="Destination">
                {destination}
              </InfoRow>

              <InfoRow label="Degree">
                {degreeSummary(
                  entry.eligible_degree_levels
                )}
              </InfoRow>

              <InfoRow label="Funding type">
                {fundingName(entry.funding_type)}
              </InfoRow>

              <InfoRow label="Funding coverage">
                {entry.funding_coverage ||
                  "Not yet recorded"}
              </InfoRow>

              <InfoRow label="Field">
                {entry.fields?.length
                  ? entry.fields
                      .map((field) =>
                        readable(field)
                      )
                      .join(", ")
                  : "Program-specific / not yet recorded"}
              </InfoRow>
            </div>

            {entry.notes && (
              <div className="sxe-note">
                <strong>
                  Important information
                </strong>

                <p>{entry.notes}</p>
              </div>
            )}

            <div className="sxe-note sxe-note--subtle">
              <strong>About this result</strong>

              <p>
                Listed in the ScholarPath catalog.
                This is not confirmation of
                eligibility, admission, or
                scholarship funding.
              </p>
            </div>
          </>
        )}

        {tab === "eligibility" && (
          <>
            <h3>Eligibility assessment</h3>

            <div className="sxe-note">
              <Status result={result} />

              <p>{result.reason}</p>
            </div>

            {!result.evaluationPerformed &&
              !result.error && (
                <p className="sxe-helper">
                  ScholarPath has not verified the
                  complete eligibility rule set.
                  This is a knowledge-base
                  limitation, not a failed
                  requirement in your profile.
                </p>
              )}

            {result.error && (
              <p
                className="sxe-error"
                role="alert"
              >
                {result.error}
              </p>
            )}

            {result.evaluationPerformed &&
              result.conditions.length > 0 && (
                <EligibilityTree
                  conditions={result.conditions}
                  title="Evaluated requirements"
                />
              )}

            {result.evaluationPerformed &&
              result.conditions.length === 0 && (
                <p className="sxe-helper">
                  No detailed explanation tree
                  was returned.
                </p>
              )}
          </>
        )}

        {tab === "sources" && (
          <>
            <h3>Sources & verification</h3>

            <EvidenceAuditPanel
              audit={result.evidenceAudit}
              evaluationPerformed={
                result.evaluationPerformed
              }
              sourceIds={sources}
              sourceRegistry={sourceRegistry}
            />

            <p className="sxe-helper">
              A recorded source is not necessarily
              a verified eligibility rule.
              Current application availability
              and deadlines are not evaluated.
            </p>
          </>
        )}
      </div>
    </section>
  );
}

export default function ScholarshipExplorer({
  scholarships,
  results,
  sourceRegistry,
  selectedDegree,
}: Props) {
  const [openedId, setOpenedId] =
    useState<string | null>(null);

  const [country, setCountry] =
    useState("all");

  const [funding, setFunding] =
    useState("all");

  const [search, setSearch] =
    useState("");

  const byId = useMemo(
    () =>
      new Map(
        scholarships.map((entry) => [
          entry.id,
          entry,
        ])
      ),
    [scholarships]
  );

  const countries = useMemo(
    () =>
      [
        ...new Set(
          scholarships.flatMap((entry) =>
            entry.countries?.length
              ? entry.countries
              : entry.country
                ? [entry.country]
                : []
          )
        ),
      ].sort(),
    [scholarships]
  );

  const fundingTypes = useMemo(
    () =>
      [
        ...new Set(
          scholarships
            .map((entry) => entry.funding_type)
            .filter(
              (value): value is string =>
                Boolean(value)
            )
        ),
      ].sort(),
    [scholarships]
  );

  const visible = useMemo(
    () =>
      results.filter((result) => {
        const entry = byId.get(result.id);

        if (!entry) return false;

        const destinations =
          entry.countries?.length
            ? entry.countries
            : entry.country
              ? [entry.country]
              : [];

        if (
          country !== "all" &&
          !destinations.includes(country)
        ) {
          return false;
        }

        if (
          funding !== "all" &&
          entry.funding_type !== funding
        ) {
          return false;
        }

        const needle =
          search.trim().toLowerCase();

        return (
          !needle ||
          [
            result.name,
            entry.provider,
            ...destinations,
          ]
            .join(" ")
            .toLowerCase()
            .includes(needle)
        );
      }),
    [
      results,
      byId,
      country,
      funding,
      search,
    ]
  );

  const selectedResult =
    results.find(
      (result) => result.id === openedId
    );

  const selectedEntry =
    selectedResult
      ? byId.get(selectedResult.id)
      : undefined;

  if (selectedResult && selectedEntry) {
    return (
      <ScholarshipDetail
        key={selectedResult.id}
        entry={selectedEntry}
        result={selectedResult}
        sourceRegistry={sourceRegistry}
        onBack={() => setOpenedId(null)}
      />
    );
  }

  return (
    <section
      className="sxe-shell"
      aria-label="Scholarship opportunities"
    >
      <div className="sxe-heading">
        <div>
          <h2>Scholarship Opportunities</h2>

          <p>
            Explore funding options based on
            your study preferences.
          </p>
        </div>

        <span className="sxe-result-count">
          {visible.length} results
        </span>
      </div>

      <div className="sxe-filters">
        <label>
          <span>Destination</span>

          <select
            value={country}
            onChange={(event) =>
              setCountry(event.target.value)
            }
          >
            <option value="all">
              All countries
            </option>

            {countries.map((value) => (
              <option
                key={value}
                value={value}
              >
                {value}
              </option>
            ))}
          </select>
        </label>

        <div className="sxe-readonly-filter">
          <span>Degree</span>

          <strong>
            {selectedDegree
              ? degreeName(selectedDegree)
              : "All degrees"}
          </strong>
        </div>

        <label>
          <span>Funding</span>

          <select
            value={funding}
            onChange={(event) =>
              setFunding(event.target.value)
            }
          >
            <option value="all">
              All funding types
            </option>

            {fundingTypes.map((value) => (
              <option
                key={value}
                value={value}
              >
                {fundingName(value)}
              </option>
            ))}
          </select>
        </label>

        <label className="sxe-search-label">
          <span>Search</span>

          <input
            type="search"
            value={search}
            placeholder="Search scholarships..."
            onChange={(event) =>
              setSearch(event.target.value)
            }
          />
        </label>
      </div>

      <div className="sxe-list">
        {visible.map((result) => {
          const entry = byId.get(result.id)!;

          const destination =
            entry.country ||
            entry.countries?.join(", ") ||
            "Multiple destinations";

          return (
            <article
              className="sxe-item"
              key={result.id}
            >
              <ProviderBadge
                provider={entry.provider}
              />

              <div className="sxe-item-main">
                <h3>{result.name}</h3>

                <p className="sxe-item-provider">
                  {entry.provider ||
                    "Provider not specified"}
                  {" · "}
                  {destination}
                </p>

                <div className="sxe-item-meta">
                  <span>
                    {degreeSummary(
                      entry.eligible_degree_levels
                    )}
                  </span>

                  <span>
                    {fundingName(
                      entry.funding_type
                    )}
                  </span>
                </div>

                <p className="sxe-description">
                  {entry.notes ||
                    "Recorded scholarship opportunity. Detailed requirements are available when verified."}
                </p>

                <div className="sxe-item-bottom">
                  <Status result={result} />

                  <button
                    type="button"
                    className="sxe-details-button"
                    onClick={() =>
                      setOpenedId(result.id)
                    }
                  >
                    View details

                    <span aria-hidden="true">
                      ›
                    </span>
                  </button>
                </div>
              </div>
            </article>
          );
        })}

        {visible.length === 0 && (
          <p className="sxe-empty">
            No scholarships match these filters.
          </p>
        )}
      </div>

      <p className="sxe-disclaimer">
        Discovery results are limited to recorded
        opportunities. Eligibility, deadlines
        and current application availability
        require separate verification.
      </p>
    </section>
  );
}
