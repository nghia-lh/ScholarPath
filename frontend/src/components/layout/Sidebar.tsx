
import { useEffect, useState } from "react";
import type { ReactNode } from "react";

import "./Sidebar.css";

type SectionId =
  | "home"
  | "profile-section"
  | "opportunities-section"
  | "results-section";

type SidebarProps = {
  hasResults?: boolean;
  apiConnected?: boolean;
};

type NavigationItem = {
  id: SectionId;
  label: string;
  icon: ReactNode;
};

function NavigationIcon({
  name,
}: {
  name: "home" | "search" | "user" | "results";
}) {
  const common = {
    width: 19,
    height: 19,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true as const,
  };

  if (name === "home") {
    return (
      <svg {...common}>
        <path d="m3 10 9-7 9 7" />
        <path d="M5 9.5V20h14V9.5" />
        <path d="M9 20v-7h6v7" />
      </svg>
    );
  }

  if (name === "search") {
    return (
      <svg {...common}>
        <circle cx="10.8" cy="10.8" r="7.2" />
        <path d="m16.2 16.2 5 5" />
      </svg>
    );
  }

  if (name === "user") {
    return (
      <svg {...common}>
        <circle cx="12" cy="8" r="4" />
        <path d="M4.5 21c.5-4.2 3-6.5 7.5-6.5s7 2.3 7.5 6.5" />
      </svg>
    );
  }

  return (
    <svg {...common}>
      <path d="M4 4h16v16H4z" />
      <path d="M8 15l3-3 2 2 4-5" />
      <path d="M8 8h4" />
    </svg>
  );
}

function BrandIcon() {
  return (
    <span className="sp-nav-brand-icon" aria-hidden="true">
      <svg
        width="26"
        height="26"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="m2 9.5 10-5 10 5-10 5-10-5Z" />
        <path d="M6 11.5V16c3 3 9 3 12 0v-4.5" />
        <path d="M22 9.5V16" />
      </svg>
    </span>
  );
}

export default function Sidebar({
  hasResults = false,
  apiConnected = false,
}: SidebarProps) {
  const [activeSection, setActiveSection] =
    useState<SectionId>("home");

  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    function syncSection() {
      const hash = window.location.hash.slice(1);

      if (
        hash === "profile-section" ||
        hash === "opportunities-section" ||
        hash === "results-section"
      ) {
        setActiveSection(hash);
      } else {
        setActiveSection("home");
      }
    }

    syncSection();

    window.addEventListener("hashchange", syncSection);

    return () => {
      window.removeEventListener(
        "hashchange",
        syncSection
      );
    };
  }, []);

  const navigation: NavigationItem[] = [
    {
      id: "home",
      label: "Home",
      icon: <NavigationIcon name="home" />,
    },
    {
      id: "opportunities-section",
      label: "Scholarships",
      icon: <NavigationIcon name="search" />,
    },
    {
      id: "profile-section",
      label: "My Profile",
      icon: <NavigationIcon name="user" />,
    },
    ...(hasResults
      ? [
          {
            id: "results-section" as const,
            label: "My Results",
            icon: <NavigationIcon name="results" />,
          },
        ]
      : []),
  ];

  function navigate(id: SectionId) {
    setActiveSection(id);
    setMobileOpen(false);

    if (id === "home") {
      window.history.replaceState(
        null,
        "",
        window.location.pathname +
          window.location.search
      );

      window.scrollTo({
        top: 0,
        behavior: "smooth",
      });

      return;
    }

    const element = document.getElementById(id);

    if (element) {
      window.history.replaceState(
        null,
        "",
        `#${id}`
      );

      element.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }

  return (
    <>
      <button
        type="button"
        className="sp-mobile-menu-button"
        aria-label={
          mobileOpen ? "Close navigation" : "Open navigation"
        }
        aria-expanded={mobileOpen}
        aria-controls="sp-main-navigation"
        onClick={() => setMobileOpen((value) => !value)}
      >
        {mobileOpen ? "×" : "☰"}
      </button>

      {mobileOpen && (
        <button
          type="button"
          className="sp-nav-overlay"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        id="sp-main-navigation"
        className={`sp-nav-sidebar ${
          mobileOpen ? "sp-nav-sidebar--open" : ""
        }`}
        aria-label="Main navigation"
      >
        <button
          type="button"
          className="sp-nav-brand"
          onClick={() => navigate("home")}
        >
          <BrandIcon />
          <span>ScholarPath</span>
        </button>

        <p className="sp-nav-caption">WORKSPACE</p>

        <nav
          className="sp-nav-links"
          aria-label="Sections"
        >
          {navigation.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`sp-nav-link ${
                activeSection === item.id
                  ? "sp-nav-link--active"
                  : ""
              }`}
              aria-current={
                activeSection === item.id
                  ? "page"
                  : undefined
              }
              onClick={() => navigate(item.id)}
            >
              <span className="sp-nav-link-icon">
                {item.icon}
              </span>

              <span>{item.label}</span>

              {activeSection === item.id && (
                <span
                  className="sp-nav-active-marker"
                  aria-hidden="true"
                />
              )}
            </button>
          ))}
        </nav>

        <div className="sp-nav-bottom">
          <div className="sp-nav-system">
            <span
              className={`sp-nav-system-dot ${
                apiConnected
                  ? "sp-nav-system-dot--online"
                  : ""
              }`}
            />

            <span>
              {apiConnected
                ? "System connected"
                : "Connection unavailable"}
            </span>
          </div>

          <div className="sp-nav-version">
            <strong>ScholarPath v0.2</strong>
            <span>Study Abroad Decision Support</span>
          </div>
        </div>
      </aside>
    </>
  );
}
