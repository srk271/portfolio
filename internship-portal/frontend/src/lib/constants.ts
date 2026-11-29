import { JOB_STEP_LABELS } from "@/api/labels";
import type * as T from "@/api/types";

/**
 * Labels from DATABASE.md §2 that API.md §3.1 (labels.ts, kept verbatim) does not include.
 */
export const QUEUE_STATUS_LABELS: Record<T.QueueStatus, string> = {
  pending: "Pending",
  queued: "Job queued",
  done: "Done",
  dismissed: "Dismissed",
};

export const RESULT_ACTION_LABELS: Record<T.ResultAction, string> = {
  created: "New",
  updated: "Updated",
  unchanged: "Unchanged",
};

export const CLASSIFICATION_METHOD_LABELS: Record<T.ClassificationMethod, string> = {
  rule: "Rule-based",
  llm: "AI-classified",
};

export const RESEARCH_MODE_LABELS: Record<T.ResearchMode, string> = {
  target: "Specific target",
  discovery: "Role discovery",
};

export const TRISTATE_LABELS: Record<T.Tristate, string> = { yes: "Yes", no: "No", unknown: "Unknown" };

export const ROLE_FAMILY_LABELS: Record<T.RoleFamily, string> = {
  target: "Target role",
  adjacent: "Borderline (finance component)",
  excluded: "Out of scope",
};

export const ACCESSIBILITY_LABELS: Record<T.Accessibility, string> = {
  india: "India",
  international_accessible: "International (accessible)",
  international_restricted: "International (restricted)",
};

export const CONFIDENCE_LABELS: Record<T.Confidence, string> = { high: "High", medium: "Medium", low: "Low" };

export const SKIP_REASON_LABELS: Record<T.SkipReason, string> = {
  duplicate_in_batch: "Duplicate of an earlier line in this batch",
  already_active: "Already being researched",
  too_long: "Line is longer than 2,000 characters",
  over_limit: "Over the per-batch input limit",
};

export const ACTIVITY_KIND_LABELS: Record<T.ActivityKind, string> = {
  job_submitted: "Job submitted",
  job_started: "Job started",
  job_finished: "Job finished",
  job_cancelled: "Job cancelled",
  job_requeued: "Job re-queued",
  queue_item_added: "Added to queue",
  queue_item_run: "Queue item run",
  queue_item_dismissed: "Queue item dismissed",
  record_updated: "Record updated",
  record_deleted: "Record deleted",
  export_generated: "Export generated",
  outreach_logged: "Outreach logged",
};

export const LEDGER_KIND_LABELS: Record<T.LedgerKind, string> = {
  search_result: "Search result",
  fetched: "Fetched",
  cited: "Cited",
  user_input: "User input",
};

export const CHANGE_SOURCE_LABELS: Record<T.ChangeSource, string> = {
  research: "Research",
  user: "You",
  system: "System",
};

export const ENTITY_TYPE_LABELS: Record<T.EntityType, string> = {
  company: "Company",
  contact: "Contact",
  opportunity: "Internship",
};

/** DATABASE.md §2.3 domain groups. */
export const DOMAIN_GROUP_DOMAINS: Record<T.DomainGroup, T.OpportunityDomain[]> = {
  finance: ["investment_banking", "corporate_finance", "equity_research", "financial_advisory", "asset_management", "other_finance"],
  m_and_a: ["m_and_a", "transaction_advisory"],
  private_equity: ["private_equity", "venture_capital"],
  consulting: ["consulting"],
  strategy: ["strategy"],
};

export const DOMAIN_GROUP_ORDER: T.DomainGroup[] = ["finance", "m_and_a", "private_equity", "consulting", "strategy"];

export const ALL_DOMAINS: T.OpportunityDomain[] = [
  "investment_banking", "m_and_a", "private_equity", "venture_capital", "consulting", "strategy",
  "corporate_finance", "equity_research", "financial_advisory", "transaction_advisory", "asset_management", "other_finance",
];

export const ACTIVE_JOB_STATUSES: T.JobStatus[] = ["queued", "running"];
export const TERMINAL_JOB_STATUSES: T.JobStatus[] = ["succeeded", "partial", "failed", "cancelled"];

export function isActiveJob(status: T.JobStatus): boolean {
  return status === "queued" || status === "running";
}

/** Accepted research input types, shown as helper text in the Research Workspace. */
export const ACCEPTED_INPUTS: { label: string; example: string }[] = [
  { label: "Company name", example: "a firm's official name" },
  { label: "Company website", example: "https://…" },
  { label: "Careers page URL", example: "the firm's careers / students page" },
  { label: "Job posting URL", example: "an ATS or job-board link" },
  { label: "LinkedIn profile URL", example: "linkedin.com/in/…" },
  { label: "LinkedIn job URL", example: "linkedin.com/jobs/view/…" },
  { label: "LinkedIn company URL", example: "linkedin.com/company/…" },
  { label: "Person name", example: "a professional's full name" },
  { label: "Job role title", example: "\"M&A Analyst Intern\"" },
  { label: "Free text", example: "a description of what you're looking for" },
];

/** Progress caption: the live step while active; "Finished" / "Stopped during …" once terminal. */
export function jobProgressLabel(job: Pick<T.ResearchJobSummary, "status" | "current_step">): string {
  if (job.status === "succeeded" || job.status === "partial") return "Finished";
  if (job.status === "failed" || job.status === "cancelled") return `Stopped during: ${JOB_STEP_LABELS[job.current_step]}`;
  return JOB_STEP_LABELS[job.current_step];
}
