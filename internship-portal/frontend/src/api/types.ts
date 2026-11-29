// ===== Primitives =====
export type ISODateTime = string; // "2026-11-28T09:15:02Z"
export type ISODate = string;     // "2026-11-28"

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ApiErrorBody {
  error: { code: string; message: string; details: Record<string, unknown> | null };
}

// ===== Enums (values must match DATABASE.md §2) =====
export type InputType =
  | "linkedin_profile_url" | "linkedin_job_url" | "linkedin_company_url"
  | "job_posting_url" | "careers_page_url" | "company_website" | "other_url"
  | "company_name" | "person_name" | "role_title" | "free_text";
export type ClassificationMethod = "rule" | "llm";
export type ResearchMode = "target" | "discovery";
export type JobOrigin = "user" | "queue" | "rerun" | "scheduled";
export type JobStatus = "queued" | "running" | "succeeded" | "partial" | "failed" | "cancelled";
export type JobStep =
  | "queued" | "classify" | "research_company" | "structure_company" | "save_company"
  | "research_people" | "structure_people" | "save_people" | "prioritize"
  | "queue_similar" | "finalize";
export type EventLevel = "info" | "warning" | "error";
export type QueueStatus = "pending" | "queued" | "done" | "dismissed";
export type ResultAction = "created" | "updated" | "unchanged";

export type HiringStatus = "actively_hiring_interns" | "hiring_other_roles" | "no_relevant_openings" | "unknown";
export type IndiaPresence = "india_office" | "india_remote_or_covering" | "none_found" | "unknown";
export type ResearchDepth = "full" | "light";
export type Tristate = "yes" | "no" | "unknown";

export type OpportunityDomain =
  | "investment_banking" | "m_and_a" | "private_equity" | "venture_capital"
  | "consulting" | "strategy" | "corporate_finance" | "equity_research"
  | "financial_advisory" | "transaction_advisory" | "asset_management" | "other_finance";
export type DomainGroup = "finance" | "m_and_a" | "private_equity" | "consulting" | "strategy";
export type OpportunityStatus = "currently_open" | "not_yet_open" | "closed" | "unverified" | "networking_only";
export type RoleFamily = "target" | "adjacent" | "excluded";
export type InternshipSeason = "summer" | "winter" | "off_cycle" | "rolling" | "unspecified";
export type Accessibility = "india" | "international_accessible" | "international_restricted";
export type ApplicationStatus =
  | "not_applied" | "saved" | "applied" | "interviewing" | "offer" | "rejected" | "withdrawn";

export type VerificationStatus = "verified" | "public_unverified" | "estimated" | "not_available";
export type RoleCategory =
  | "investment_banking" | "m_and_a" | "private_equity" | "venture_capital" | "consulting"
  | "strategy" | "corporate_finance" | "investment_management" | "equity_research"
  | "talent_acquisition" | "leadership" | "other";
export type Seniority =
  | "analyst" | "associate" | "manager" | "vp" | "director" | "partner" | "founder" | "hr_ta" | "other";
export type Confidence = "high" | "medium" | "low";
export type OutreachPriority = "high" | "medium" | "low";
export type OutreachStatus =
  | "not_contacted" | "planned" | "contacted" | "replied" | "meeting_scheduled"
  | "not_interested" | "do_not_contact";

export type EmailStatus =
  | "draft" | "approved" | "sent" | "replied" | "no_response" | "bounced" | "declined" | "opted_out";
export type RelationshipStatus = "cold" | "contacted" | "engaged" | "warm" | "referral_offered" | "closed";
export type MessageDirection = "outbound" | "inbound";
export type MessageKind = "initial" | "follow_up_1" | "follow_up_2" | "reply" | "note";
export type MessageStatus = "draft" | "approved" | "sent" | "received" | "logged";

export type EntityType = "company" | "contact" | "opportunity";
export type ChangeSource = "research" | "user" | "system";
export type SourceType =
  | "official_site" | "careers_page" | "job_board" | "news" | "linkedin_search_result"
  | "directory" | "filing" | "user_input" | "other";
export type LedgerKind = "search_result" | "fetched" | "cited" | "user_input";
export type ActivityKind =
  | "job_submitted" | "job_started" | "job_finished" | "job_cancelled" | "job_requeued"
  | "queue_item_added" | "queue_item_run" | "queue_item_dismissed"
  | "record_updated" | "record_deleted" | "export_generated" | "outreach_logged";

// ===== Shared small objects =====
export interface CompanyRef { id: number; display_id: string; name: string; }
export interface ContactRef {
  id: number; display_id: string; full_name: string;
  designation: string | null; company: CompanyRef;
}
export interface NewsItem { title: string; date: ISODate | null; url: string; }
export interface OtherContact { label: string; value: string; url: string | null; }
export interface FacetValue<T extends string = string> { value: T; count: number; }

export interface SourceRef {
  id: number;
  url: string;
  title: string | null;
  source_type: SourceType;
  field: string;             // "*" = evidence the record exists, else the supported field name
  snippet: string | null;
  page_age: string | null;
  retrieved_at: ISODateTime;
  job_id: number | null;
}

export interface FieldChange {
  id: number;
  entity_type: EntityType;
  entity_id: number;
  field: string;             // "*" with new_value "created" marks record creation
  old_value: unknown;
  new_value: unknown;
  change_source: ChangeSource;
  job_id: number | null;
  changed_at: ISODateTime;
}

// ===== Companies =====
export interface CompanySummary {
  id: number;
  display_id: string;
  name: string;
  website: string | null;
  domain: string | null;
  industry: string | null;
  headquarters: string | null;
  hiring_status: HiringStatus;
  india_presence: IndiaPresence;
  research_depth: ResearchDepth;
  priority_score: number | null;
  priority_explanation: string | null;
  contacts_count: number;
  verified_emails_count: number;      // contacts with email_status = verified
  opportunities_count: number;        // shortlisted opportunities
  open_opportunities_count: number;   // shortlisted AND status = currently_open
  discovered_from: CompanyRef | null;
  has_pending_queue_item: boolean;    // queue item with status pending|queued
  last_researched_at: ISODateTime | null;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface SimilarCompany {
  id: number;
  display_id: string;
  name: string;
  website: string | null;
  research_depth: ResearchDepth;
  priority_score: number | null;
  queue_item_id: number | null;
  queue_status: QueueStatus | null;
}

export interface CompanyDetail extends CompanySummary {
  linkedin_url: string | null;
  company_size: string | null;
  office_locations: string[];
  description: string | null;
  core_business: string | null;
  relevant_departments: string[];
  finance_divisions: string[];
  internship_availability: string | null;
  runs_internship_program: Tristate;
  careers_url: string | null;
  recent_announcements: NewsItem[];
  recruitment_updates: NewsItem[];
  domain_fit_score: number | null;
  domain_fit_explanation: string | null;
  outreach_strategy: string | null;
  research_notes: string | null;
  notes: string | null;
  locked_fields: string[];
  first_researched_at: ISODateTime | null;
  top_contacts: ContactSummary[];          // recommended_rank 1..3, ascending (0–3 items)
  contacts: ContactSummary[];              // all contacts, relevance_score desc
  opportunities: OpportunitySummary[];     // all, incl. shortlisted=false (flagged)
  sources: SourceRef[];                    // entity_type=company
  similar_companies: SimilarCompany[];     // companies with discovered_from_company_id = this id
  pending_queue_item: QueueItem | null;    // for THIS company, status pending|queued
  active_job: ResearchJobSummary | null;   // queued/running job targeting this company
  recent_jobs: ResearchJobSummary[];       // up to 10 jobs that touched this company, newest first
}

export interface CompanyUpdate {
  // Research-written fields: setting any of these adds it to locked_fields.
  name?: string;
  website?: string | null;
  industry?: string | null;
  headquarters?: string | null;
  hiring_status?: HiringStatus;
  careers_url?: string | null;
  priority_score?: number | null;   // 0..10; null = unlock + recompute
  outreach_strategy?: string | null;
  research_notes?: string | null;
  // User-owned (never locked, never written by research):
  notes?: string | null;
  // Remove locks so the next research may update these fields again:
  unlock_fields?: string[];
}

export interface CompanyFacets {
  industries: FacetValue[];
  hiring_statuses: FacetValue<HiringStatus>[];
  research_depths: FacetValue<ResearchDepth>[];
}

// ===== Contacts =====
export interface ContactSummary {
  id: number;
  display_id: string;
  full_name: string;
  company: CompanyRef;
  designation: string | null;
  department: string | null;
  role_category: RoleCategory;
  seniority: Seniority;
  location: string | null;
  linkedin_url: string | null;
  professional_email: string | null;
  email_status: VerificationStatus;
  phone: string | null;
  phone_status: VerificationStatus;
  relevance_score: number | null;
  relevance_explanation: string | null;
  recommended_rank: number | null;         // 1..3 or null
  outreach_priority: OutreachPriority;
  outreach_status: OutreachStatus;
  last_contacted_on: ISODate | null;
  next_follow_up_on: ISODate | null;
  is_submitted_input: boolean;
  source_url: string;
  last_verified_at: ISODateTime;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface ContactDetail extends ContactSummary {
  background: string | null;
  previous_experience: string[];
  education: string[];
  other_contacts: OtherContact[];
  why_relevant: string | null;
  recruitment_relevance: string | null;
  outreach_approach: string | null;
  email_source_url: string | null;
  email_pattern: string | null;
  phone_source_url: string | null;
  role_current_confidence: Confidence;
  notes: string | null;
  locked_fields: string[];
  sources: SourceRef[];
  outreach_threads: OutreachThreadSummary[];
  company_outreach_strategy: string | null;
}

export interface ContactUpdate {
  // Research-written (locks on set):
  designation?: string | null;
  department?: string | null;
  location?: string | null;
  linkedin_url?: string | null;          // must be linkedin.com/in/...; 409 if another contact has it
  professional_email?: string | null;    // null clears email; email_status must then be not_available
  email_status?: VerificationStatus;     // required when professional_email is set to a non-null value
  phone?: string | null;
  // User-owned:
  outreach_status?: OutreachStatus;
  last_contacted_on?: ISODate | null;
  next_follow_up_on?: ISODate | null;
  notes?: string | null;
  unlock_fields?: string[];
}

export interface ContactFacets {
  role_categories: FacetValue<RoleCategory>[];
  departments: FacetValue[];               // distinct non-null department values, top 50 by count
  email_statuses: FacetValue<VerificationStatus>[];
  outreach_statuses: FacetValue<OutreachStatus>[];
}

// ===== Opportunities =====
export interface OpportunitySummary {
  id: number;
  display_id: string;
  company: CompanyRef;
  title: string;
  domain: OpportunityDomain;
  status: OpportunityStatus;
  season: InternshipSeason;
  location: string | null;
  duration: string | null;
  stipend: string | null;
  deadline: ISODate | null;
  deadline_text: string | null;
  application_url: string | null;
  relevance_score: number | null;
  relevance_explanation: string | null;
  shortlisted: boolean;
  application_status: ApplicationStatus;
  is_stale: boolean;                 // currently_open AND last_checked_at older than 30 days
  days_until_deadline: number | null; // negative if passed; null if no exact deadline
  source_url: string;
  last_checked_at: ISODateTime;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface OpportunityDetail extends OpportunitySummary {
  description: string | null;
  qualifications: string | null;
  required_skills: string[];
  preferred_education: string | null;
  role_family: RoleFamily;
  accessibility: Accessibility;
  status_evidence: string | null;
  notes: string | null;
  locked_fields: string[];
  sources: SourceRef[];
}

export interface OpportunityUpdate {
  // Research-written (locks on set):
  status?: OpportunityStatus;
  deadline?: ISODate | null;
  shortlisted?: boolean;
  // User-owned:
  application_status?: ApplicationStatus;
  notes?: string | null;
  unlock_fields?: string[];
}

export interface OpportunityFacets {
  domains: FacetValue<OpportunityDomain>[];       // counts respect the shortlisted filter
  statuses: FacetValue<OpportunityStatus>[];
  seasons: FacetValue<InternshipSeason>[];
}

// ===== Research =====
export interface Classification {
  company_name: string | null;
  person_name: string | null;
  role_title: string | null;
  location_hint: string | null;
  url: string | null;
  linkedin_slug: string | null;
  linkedin_job_id: string | null;
  name_guess: string | null;            // from a LinkedIn slug, e.g. "Priya Mehta"
  confidence: Confidence | null;
  explanation: string | null;
}

export interface JobCounts { companies: number; contacts: number; opportunities: number; }

export interface ResearchJobSummary {
  id: number;
  display_id: string;
  batch_id: string;
  input_text: string;
  input_type: InputType;
  classification_method: ClassificationMethod;
  mode: ResearchMode;
  origin: JobOrigin;
  status: JobStatus;
  current_step: JobStep;
  progress_percent: number;
  current_message: string | null;
  target_company: CompanyRef | null;
  summary: string | null;               // full text; may be null until finalize
  counts: JobCounts;
  warnings_count: number;
  error_code: string | null;
  error_message: string | null;
  estimated_cost_usd: number | null;
  created_at: ISODateTime;
  started_at: ISODateTime | null;
  finished_at: ISODateTime | null;
}

export interface ResearchJobEvent {
  id: number;
  level: EventLevel;
  step: JobStep;
  message: string;
  progress_percent: number | null;
  created_at: ISODateTime;
}

export interface JobResultEntity {
  entity_type: EntityType;
  entity_id: number;
  action: ResultAction;
  label: string;                 // snapshot label (survives deletion)
  exists: boolean;               // false if the entity was deleted since
  score: number | null;          // priority (company) / relevance (contact, opportunity); null if deleted
  subtitle: string | null;       // company: industry; contact: designation; opportunity: domain label + status label
}

export interface LedgerEntry {
  id: string;                    // "S1", "S2", ...
  url: string;
  title: string | null;
  kinds: LedgerKind[];
  source_type: SourceType;
  page_age: string | null;
  retrieved_at: ISODateTime;
  snippets: string[];
}

export interface JobUsage {
  model: string | null;
  input_tokens: number;
  output_tokens: number;
  cache_creation_input_tokens: number;
  cache_read_input_tokens: number;
  web_search_requests: number;
  web_fetch_requests: number;
  estimated_cost_usd: number | null;
}

export interface ResearchJobDetail extends ResearchJobSummary {
  classification: Classification;
  pending_tasks: string[];
  warnings: string[];
  attempts: number;
  cancel_requested: boolean;
  events: ResearchJobEvent[];          // ascending by id, max 300
  results: {
    companies: JobResultEntity[];
    contacts: JobResultEntity[];
    opportunities: JobResultEntity[];
  };
  usage: JobUsage;
  report_company: string | null;       // raw Markdown research notes
  report_people: string | null;
  ledger: LedgerEntry[];
}

export interface CreateResearchJobsRequest {
  text: string;                        // one input per line; 1..RESEARCH_MAX_INPUTS_PER_BATCH non-blank lines
}

export type SkipReason = "duplicate_in_batch" | "already_active" | "too_long" | "over_limit";
export interface SkippedLine {
  line_number: number;                 // 1-based line in the submitted text
  text: string;
  reason: SkipReason;
  existing_job_id: number | null;      // for already_active
}

export interface CreateResearchJobsResponse {
  batch_id: string;
  jobs: ResearchJobSummary[];          // created jobs, in line order
  skipped: SkippedLine[];              // blank lines are ignored silently
}

export interface ClassifyRequest { text: string; }
export interface ClassifiedLine {
  line_number: number;
  text: string;
  input_type: InputType | null;        // null = ambiguous; the AI classifies it when the job runs
  candidates: InputType[];             // possible types when ambiguous, e.g. ["company_name","person_name"]
  extracted: Classification;
}
export interface ClassifyResponse { lines: ClassifiedLine[]; }

// ===== Automation =====
export interface QueueItem {
  id: number;
  company: CompanyRef;
  company_website: string | null;
  input_text: string;
  reason: string | null;
  suggested_by_job_id: number | null;
  status: QueueStatus;
  job_id: number | null;
  job_status: JobStatus | null;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface RunQueueItemResponse { queue_item: QueueItem; job: ResearchJobSummary; }

export interface ActivityEntry {
  id: number;
  kind: ActivityKind;
  message: string;
  entity_type: EntityType | null;
  entity_id: number | null;
  job_id: number | null;
  created_at: ISODateTime;
}

// ===== Outreach (manual tracking in MVP; Gmail in Phase 4) =====
export interface OutreachThreadSummary {
  id: number;
  contact: ContactRef;
  email_address: string | null;
  subject: string | null;
  initial_sent_on: ISODate | null;
  email_status: EmailStatus;
  follow_up_count: number;
  first_follow_up_on: ISODate | null;
  second_follow_up_on: ISODate | null;
  last_reply_on: ISODate | null;
  next_action: string | null;
  next_action_due_on: ISODate | null;
  relationship_status: RelationshipStatus;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface OutreachMessage {
  id: number;
  thread_id: number;
  direction: MessageDirection;
  kind: MessageKind;
  status: MessageStatus;
  subject: string | null;
  body: string | null;
  occurred_at: ISODateTime;
  created_at: ISODateTime;
}

export interface OutreachThreadDetail extends OutreachThreadSummary {
  messages: OutreachMessage[];         // ascending by occurred_at
}

export interface CreateOutreachThreadRequest {
  contact_id: number;
  email_address?: string | null;       // default: contact.professional_email
  subject?: string | null;
  relationship_status?: RelationshipStatus; // default "cold"
}

export interface UpdateOutreachThreadRequest {
  email_address?: string | null;
  subject?: string | null;
  email_status?: EmailStatus;
  relationship_status?: RelationshipStatus;
  next_action?: string | null;
  next_action_due_on?: ISODate | null;
}

export interface CreateOutreachMessageRequest {
  kind: MessageKind;                   // direction/status are derived server-side
  subject?: string | null;
  body?: string | null;
  occurred_at?: ISODateTime;           // default: now
}

// ===== Dashboard =====
export interface OverviewResponse {
  anthropic_configured: boolean;
  totals: {
    companies: number;
    companies_full: number;
    companies_light: number;
    contacts: number;
    verified_emails: number;
    public_emails: number;             // public_unverified
    estimated_emails: number;
    opportunities_shortlisted: number;
    active_opportunities: number;      // shortlisted, currently_open, deadline null or >= today
  };
  domain_groups: Record<DomainGroup, number>;        // shortlisted, status != closed
  domain_counts: Record<OpportunityDomain, number>;  // same filter, per domain (all 12 keys present)
  outreach: {
    emails_sent: number;               // outbound messages with status "sent"
    replies: number;                   // inbound messages
    follow_ups_pending: number;        // contacts with next_follow_up_on set and outreach_status in (planned, contacted)
    follow_ups_overdue: number;        // subset of the above with next_follow_up_on < today
  };
  research: {
    jobs_queued: number;
    jobs_running: number;
    pending_queue_items: number;
    jobs_last_7_days: number;
    cost_last_7_days_usd: number | null;
    last_job_finished_at: ISODateTime | null;
  };
  upcoming_deadlines: OpportunitySummary[];   // shortlisted, status in (currently_open, not_yet_open), deadline >= today, asc, max 5
  top_companies: CompanySummary[];            // priority desc, max 5
  recent_jobs: ResearchJobSummary[];          // created_at desc, max 5
}

// ===== Settings & auth =====
export interface IntegrationStatus {
  connected: boolean;
  available_in_phase: number | null;   // null = available now
  description: string;
}

export interface SettingsResponse {
  version: string;
  anthropic: {
    configured: boolean;               // ANTHROPIC_API_KEY present (value never returned)
    model: string;                     // CLAUDE_MODEL
    fast_model: string;                // CLAUDE_FAST_MODEL
    extract_model: string;             // CLAUDE_EXTRACT_MODEL
    research_effort: string;
    web_search_tool: string;           // e.g. "web_search_20260209"
    web_fetch_tool: string;            // e.g. "web_fetch_20260209"
    dynamic_filtering: boolean;
    refusal_fallback: "default" | "off";
    setup_hint: string | null;         // non-null when not configured
  };
  research_limits: {
    max_searches_per_job: number;
    max_fetches_per_job: number;
    max_continuations_per_stage: number;
    max_output_tokens_per_call: number;
    fetch_max_content_tokens: number;
    max_input_tokens_per_job: number;
    daily_job_limit: number;           // 0 = unlimited
    daily_cost_limit_usd: number;      // 0 = unlimited
    max_inputs_per_batch: number;
  };
  usage_today: { jobs: number; estimated_cost_usd: number };
  worker: { enabled: boolean; alive: boolean; concurrency: number };
  auth: { enabled: boolean };
  database: { backend: "sqlite" | "postgresql"; location: string }; // "data/portal.db" or "postgresql (host hidden)"
  integrations: {
    anthropic: IntegrationStatus;
    gmail: IntegrationStatus;          // connected=false, available_in_phase=4
    google_sheets: IntegrationStatus;  // connected=false, available_in_phase=6
    supabase_auth: IntegrationStatus;  // connected=false, available_in_phase=6
  };
}

export interface AuthStatus { auth_enabled: boolean; authenticated: boolean; }
export interface LoginRequest { password: string; }
export interface HealthResponse { status: "ok"; version: string; }
