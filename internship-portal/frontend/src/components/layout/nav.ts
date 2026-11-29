import { Briefcase, Building2, LayoutDashboard, Mail, Settings, Telescope, Users, Workflow, type LucideIcon } from "lucide-react";
import { matchPath } from "react-router";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  description: string;
}

/** Sidebar order per ARCHITECTURE.md §5.1. */
export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true, description: "Your research pipeline at a glance" },
  { to: "/research", label: "Research Workspace", icon: Telescope, description: "Paste inputs and watch research jobs run" },
  { to: "/companies", label: "Companies", icon: Building2, description: "Researched firms, scored by priority" },
  { to: "/people", label: "People", icon: Users, description: "Professionals and their public contact details" },
  { to: "/internships", label: "Internship Tracker", icon: Briefcase, description: "Finance, consulting and strategy internships" },
  { to: "/outreach", label: "Email Outreach", icon: Mail, description: "Track outreach; Gmail automation arrives in Phase 4" },
  { to: "/automation", label: "Automation", icon: Workflow, description: "Research queue, activity log and history" },
  { to: "/settings", label: "Settings", icon: Settings, description: "Integrations, models and limits" },
];

const DETAIL_TITLES: { pattern: string; title: string; description: string }[] = [
  { pattern: "/research/jobs/:id", title: "Research Job", description: "Timeline, results, sources and cost" },
  { pattern: "/companies/:id", title: "Company", description: "Profile, contacts, internships and sources" },
  { pattern: "/people/:id", title: "Contact", description: "Profile, contact details and outreach" },
  { pattern: "/internships/:id", title: "Internship", description: "Job description, status evidence and sources" },
];

export function pageMetaForPath(pathname: string): { title: string; description: string } {
  for (const d of DETAIL_TITLES) {
    if (matchPath(d.pattern, pathname)) return { title: d.title, description: d.description };
  }
  for (const item of NAV_ITEMS) {
    if (matchPath({ path: item.to, end: true }, pathname)) return { title: item.label, description: item.description };
  }
  return { title: "Page not found", description: "" };
}
