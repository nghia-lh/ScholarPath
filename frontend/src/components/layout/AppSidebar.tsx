
import {
  useState,
  type ReactNode,
} from "react";

import type {
  ScholarPathView,
} from "./AppLayout";

export type ProfileSnapshot = {
  nationality: string;
  degree: string;
  field: string;
  gpa: string;
  gpaScale: string;
  language: string;
  papers: number;
  budget: string;
  destinations: string[];
};

type SidebarProps = {
  view: ScholarPathView;
  onNavigate: (view: ScholarPathView) => void;
  apiConnected: boolean;
  hasResults: boolean;
  profile?: ProfileSnapshot;
};

type IconName =
  | "home"
  | "search"
  | "programs"
  | "bookmark"
  | "user";

const NAV: {
  id: ScholarPathView;
  label: string;
  icon: IconName;
}[] = [
  {
    id: "profile",
    label: "My Profile",
    icon: "user",
  },
  {
    id: "scholarships",
    label: "Explore Scholarships",
    icon: "search",
  },
  {
    id: "programs",
    label: "Explore Programs",
    icon: "programs",
  },
  {
    id: "saved",
    label: "Saved",
    icon: "bookmark",
  },
  {
    id: "home",
    label: "Home",
    icon: "home",
  },
];

function Icon({
  name,
}: {
  name: IconName;
}) {
  const paths: Record<IconName, ReactNode> = {
    home: (
      <>
        <path d="m3 10 9-7 9 7" />
        <path d="M5 9v12h14V9" />
        <path d="M9 21v-8h6v8" />
      </>
    ),

    search: (
      <>
        <circle cx="10.5" cy="10.5" r="7" />
        <path d="m16 16 5 5" />
      </>
    ),

    programs: (
      <>
        <path d="M3 4h8v16H3z" />
        <path d="M13 4h8v16h-8z" />
        <path d="M6 8h2M16 8h2" />
      </>
    ),

    bookmark: (
      <path d="M5 3h14v18l-7-4.5L5 21V3Z" />
    ),

    user: (
      <>
        <circle cx="12" cy="8" r="4" />
        <path d="M4 21c0-4 3-7 8-7s8 3 8 7" />
      </>
    ),
  };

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
      {paths[name]}
    </svg>
  );
}

function display(value: string): string {
  if (!value.trim()) {
    return "Not provided";
  }

  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) =>
      char.toUpperCase()
    );
}

export default function AppSidebar({
  view,
  onNavigate,
  apiConnected,
  hasResults,
  profile,
}: SidebarProps) {
  const [mobileOpen, setMobileOpen] =
    useState(false);

  function navigate(next: ScholarPathView) {
    onNavigate(next);
    setMobileOpen(false);
  }

  const summary: [string, string][] = profile
    ? [
        [
          "Nationality",
          display(profile.nationality),
        ],
        [
          "Target degree",
          display(profile.degree),
        ],
        [
          "Target field",
          display(profile.field),
        ],
        [
          "GPA",
          profile.gpa
            ? `${profile.gpa} / ${profile.gpaScale}`
            : "Not provided",
        ],
        [
          "Language",
          profile.language || "Not provided",
        ],
        [
          "Papers",
          String(profile.papers),
        ],
        [
          "Budget",
          profile.budget
            ? `$${profile.budget} / year`
            : "Not provided",
        ],
        [
          "Destinations",
          profile.destinations.length
            ? profile.destinations.join(", ")
            : "All recorded",
        ],
      ]
    : [];

  return (
    <>
      <button
        type="button"
        className="sp-mobile-nav-toggle"
        aria-label={
          mobileOpen
            ? "Close navigation"
            : "Open navigation"
        }
        aria-controls="scholarpath-main-nav"
        aria-expanded={mobileOpen}
        onClick={() =>
          setMobileOpen((value) => !value)
        }
      >
        {mobileOpen ? "×" : "☰"}
      </button>

      {mobileOpen && (
        <button
          type="button"
          className="sp-mobile-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        id="scholarpath-main-nav"
        className={`sp-unified-sidebar${
          mobileOpen ? " is-open" : ""
        }`}
        aria-label="ScholarPath navigation"
      >
        <button
          type="button"
          className="sp-unified-brand"
          onClick={() => navigate("profile")}
        >
          <svg
            width="32"
            height="32"
            viewBox="0 0 32 32"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M16 8C11.5 5 7.3 4.9 4 6v19c4.1-.9 8.2-.6 12 2.2V8Z"
              fill="#77C6FF"
            />
            <path
              d="M16 8c4.5-3 8.7-3.1 12-2v19c-4.1-.9-8.2-.6-12 2.2V8Z"
              fill="#F5FAFF"
            />
            <path
              d="M16 9v17"
              stroke="#B5DDFF"
              strokeWidth="1.4"
            />
          </svg>

          <span>ScholarPath</span>
        </button>

        <nav
          className="sp-unified-nav"
          aria-label="Main sections"
        >
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`sp-unified-nav-item${
                view === item.id
                  ? " is-active"
                  : ""
              }`}
              aria-current={
                view === item.id
                  ? "page"
                  : undefined
              }
              onClick={() =>
                navigate(item.id)
              }
            >
              <span className="sp-menu-icon">
                <Icon name={item.icon} />
              </span>

              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        {profile && (
          <section
            className="sp-sidebar-profile"
            aria-label="Current profile summary"
          >
            <div className="sp-sidebar-section-header">
              <h3>Your Profile</h3>

              <button
                type="button"
                onClick={() =>
                  navigate("profile")
                }
              >
                Edit
              </button>
            </div>

            <div className="sp-sidebar-summary">
              {summary.map(([label, value]) => (
                <div
                  className="sp-sidebar-summary-row"
                  key={label}
                >
                  <span>{label}</span>

                  <strong title={value}>
                    {value}
                  </strong>
                </div>
              ))}
            </div>

            <div
              className={`sp-sidebar-eval-state${
                hasResults
                  ? " is-ready"
                  : ""
              }`}
            >
              {hasResults
                ? "Analysis available"
                : "Analyze to refresh results"}
            </div>
          </section>
        )}

        <div
          id="scholarpath-filter-slot"
          className="sp-nav-filter-slot"
        />

        <div className="sp-unified-sidebar-footer">
          <span
            className={`sp-connection-dot${
              apiConnected
                ? " is-online"
                : ""
            }`}
          />

          <span>
            {apiConnected
              ? "API connected"
              : "API unavailable"}
          </span>

          <small>
            ScholarPath v0.2 · SWI-Prolog DSS
          </small>
        </div>
      </aside>
    </>
  );
}
