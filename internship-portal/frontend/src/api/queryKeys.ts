import type { QueryParams } from "./client";

/**
 * Query keys (API.md §13). List keys share a root (e.g. ["companies"]) so a single
 * invalidation refreshes every list + facets for that resource.
 */
export const queryKeys = {
  auth: ["auth"] as const,
  settings: ["settings"] as const,
  overview: ["overview"] as const,

  classify: (text: string) => ["classify", text] as const,
  jobsRoot: ["jobs"] as const,
  jobs: (params: QueryParams) => ["jobs", params] as const,
  activeJobs: ["jobs", "active-indicator"] as const,
  job: (id: number) => ["job", id] as const,

  companiesRoot: ["companies"] as const,
  companies: (params: QueryParams) => ["companies", "list", params] as const,
  companyFacets: ["companies", "facets"] as const,
  company: (id: number) => ["company", id] as const,
  companyHistory: (id: number, page: number) => ["company", id, "history", page] as const,

  contactsRoot: ["contacts"] as const,
  contactsLists: ["contacts", "list"] as const,
  contacts: (params: QueryParams) => ["contacts", "list", params] as const,
  contactFacets: ["contacts", "facets"] as const,
  contact: (id: number) => ["contact", id] as const,
  contactHistory: (id: number, page: number) => ["contact", id, "history", page] as const,

  opportunitiesRoot: ["opportunities"] as const,
  opportunitiesLists: ["opportunities", "list"] as const,
  opportunities: (params: QueryParams) => ["opportunities", "list", params] as const,
  opportunityFacets: (shortlisted: string) => ["opportunities", "facets", shortlisted] as const,
  opportunity: (id: number) => ["opportunity", id] as const,
  opportunityHistory: (id: number, page: number) => ["opportunity", id, "history", page] as const,

  threadsRoot: ["threads"] as const,
  threads: (params: QueryParams) => ["threads", params] as const,
  thread: (id: number) => ["thread", id] as const,

  queueRoot: ["queue"] as const,
  queue: (params: QueryParams) => ["queue", params] as const,
  activityRoot: ["activity"] as const,
  activity: (params: QueryParams) => ["activity", params] as const,
};
