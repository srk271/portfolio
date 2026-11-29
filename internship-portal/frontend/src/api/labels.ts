import type * as T from "./types";

export const INPUT_TYPE_LABELS: Record<T.InputType, string> = {
  linkedin_profile_url: "LinkedIn profile URL", linkedin_job_url: "LinkedIn job URL",
  linkedin_company_url: "LinkedIn company URL", job_posting_url: "Job posting URL",
  careers_page_url: "Careers page URL", company_website: "Company website", other_url: "Other URL",
  company_name: "Company name", person_name: "Person name", role_title: "Job role title", free_text: "Free text",
};
export const JOB_STATUS_LABELS: Record<T.JobStatus, string> = {
  queued: "Queued", running: "Running", succeeded: "Completed", partial: "Completed with warnings",
  failed: "Failed", cancelled: "Cancelled",
};
export const JOB_STEP_LABELS: Record<T.JobStep, string> = {
  queued: "Waiting in queue", classify: "Classifying input",
  research_company: "Researching company & openings", structure_company: "Structuring company findings",
  save_company: "Saving company & openings", research_people: "Finding relevant people",
  structure_people: "Structuring people findings", save_people: "Saving contacts",
  prioritize: "Scoring & prioritising", queue_similar: "Queueing similar companies", finalize: "Finishing up",
};
export const JOB_ORIGIN_LABELS: Record<T.JobOrigin, string> = {
  user: "Submitted", queue: "Research queue", rerun: "Re-research", scheduled: "Scheduled",
};
export const HIRING_STATUS_LABELS: Record<T.HiringStatus, string> = {
  actively_hiring_interns: "Actively hiring interns", hiring_other_roles: "Hiring (other roles)",
  no_relevant_openings: "No relevant openings found", unknown: "Unknown",
};
export const INDIA_PRESENCE_LABELS: Record<T.IndiaPresence, string> = {
  india_office: "India office", india_remote_or_covering: "Covers India / remote",
  none_found: "No India presence found", unknown: "Unknown",
};
export const RESEARCH_DEPTH_LABELS: Record<T.ResearchDepth, string> = {
  full: "Full", light: "Light (pending full research)",
};
export const DOMAIN_LABELS: Record<T.OpportunityDomain, string> = {
  investment_banking: "Investment Banking", m_and_a: "M&A", private_equity: "Private Equity",
  venture_capital: "Venture Capital", consulting: "Consulting", strategy: "Strategy",
  corporate_finance: "Corporate Finance", equity_research: "Equity Research",
  financial_advisory: "Financial Advisory", transaction_advisory: "Transaction Advisory",
  asset_management: "Asset Management", other_finance: "Other Finance",
};
export const DOMAIN_GROUP_LABELS: Record<T.DomainGroup, string> = {
  finance: "Finance", m_and_a: "M&A", private_equity: "PE / VC", consulting: "Consulting", strategy: "Strategy",
};
export const OPPORTUNITY_STATUS_LABELS: Record<T.OpportunityStatus, string> = {
  currently_open: "Currently Open", not_yet_open: "Applications Not Yet Open", closed: "Closed",
  unverified: "Unverified", networking_only: "Networking Opportunity Only",
};
export const SEASON_LABELS: Record<T.InternshipSeason, string> = {
  summer: "Summer", winter: "Winter", off_cycle: "Off-cycle", rolling: "Rolling / year-round", unspecified: "Unspecified",
};
export const APPLICATION_STATUS_LABELS: Record<T.ApplicationStatus, string> = {
  not_applied: "Not applied", saved: "Saved", applied: "Applied", interviewing: "Interviewing",
  offer: "Offer", rejected: "Rejected", withdrawn: "Withdrawn",
};
export const VERIFICATION_LABELS: Record<T.VerificationStatus, string> = {
  verified: "Verified", public_unverified: "Publicly listed but unverified",
  estimated: "Estimated", not_available: "Not available",
};
export const ROLE_CATEGORY_LABELS: Record<T.RoleCategory, string> = {
  investment_banking: "Investment Banking", m_and_a: "M&A", private_equity: "Private Equity",
  venture_capital: "Venture Capital", consulting: "Consulting", strategy: "Strategy / Corp Dev",
  corporate_finance: "Corporate Finance / FP&A", investment_management: "Investment / Asset Management",
  equity_research: "Equity Research", talent_acquisition: "Talent Acquisition / HR",
  leadership: "Leadership / Founder", other: "Other",
};
export const SENIORITY_LABELS: Record<T.Seniority, string> = {
  analyst: "Analyst", associate: "Associate", manager: "Manager / Consultant", vp: "VP / Senior Manager",
  director: "Director / Principal", partner: "Partner / MD", founder: "Founder / CXO",
  hr_ta: "HR / Talent Acquisition", other: "Other",
};
export const OUTREACH_PRIORITY_LABELS: Record<T.OutreachPriority, string> = { high: "High", medium: "Medium", low: "Low" };
export const OUTREACH_STATUS_LABELS: Record<T.OutreachStatus, string> = {
  not_contacted: "Not contacted", planned: "Planned", contacted: "Contacted", replied: "Replied",
  meeting_scheduled: "Meeting scheduled", not_interested: "Not interested", do_not_contact: "Do not contact",
};
export const EMAIL_STATUS_LABELS: Record<T.EmailStatus, string> = {
  draft: "Draft", approved: "Approved", sent: "Sent", replied: "Replied", no_response: "No response",
  bounced: "Bounced", declined: "Declined", opted_out: "Opted out",
};
export const RELATIONSHIP_LABELS: Record<T.RelationshipStatus, string> = {
  cold: "Cold", contacted: "Contacted", engaged: "Engaged", warm: "Warm",
  referral_offered: "Referral offered", closed: "Closed",
};
export const MESSAGE_KIND_LABELS: Record<T.MessageKind, string> = {
  initial: "Initial email", follow_up_1: "Follow-up 1", follow_up_2: "Follow-up 2", reply: "Reply", note: "Note",
};
export const SOURCE_TYPE_LABELS: Record<T.SourceType, string> = {
  official_site: "Official site", careers_page: "Careers page", job_board: "Job board", news: "News",
  linkedin_search_result: "LinkedIn (search result)", directory: "Directory", filing: "Filing / regulator",
  user_input: "User input", other: "Other",
};

// Badge colour classes (Tailwind). Scores: 9-10 green, 7-8 lime, 5-6 amber, 0-4 red, null gray.
export function scoreTone(score: number | null): "green" | "lime" | "amber" | "red" | "gray" {
  if (score === null) return "gray";
  if (score >= 9) return "green";
  if (score >= 7) return "lime";
  if (score >= 5) return "amber";
  return "red";
}
