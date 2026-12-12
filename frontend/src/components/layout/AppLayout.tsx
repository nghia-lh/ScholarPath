
import type { ReactNode } from "react";

import AppSidebar, {
  type ProfileSnapshot,
} from "./AppSidebar";

import "./AppLayout.css";

export type ScholarPathView =
  | "home"
  | "scholarships"
  | "saved"
  | "programs"
  | "profile"
  | "results";

type AppLayoutProps = {
  view: ScholarPathView;
  onNavigate: (next: ScholarPathView) => void;
  apiConnected: boolean;
  hasResults: boolean;
  profile?: ProfileSnapshot;
  children: ReactNode;
};

export default function AppLayout({
  view,
  onNavigate,
  apiConnected,
  hasResults,
  profile,
  children,
}: AppLayoutProps) {
  return (
    <div
      className="app-shell sp-unified-shell"
      data-view={view}
    >
      <AppSidebar
        view={view}
        onNavigate={onNavigate}
        apiConnected={apiConnected}
        hasResults={hasResults}
        profile={profile}
      />

      {children}
    </div>
  );
}
