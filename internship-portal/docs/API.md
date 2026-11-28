# Internship Portal: REST API Contract

Status: authoritative contract between the backend (FastAPI) and the frontend (React). Both engineers build against this document in parallel. If the contract must change, update this file first.
Related: [DATABASE.md](DATABASE.md) (enums, columns), [RESEARCH_ENGINE.md](RESEARCH_ENGINE.md), [ARCHITECTURE.md](ARCHITECTURE.md).

> JSON examples are **illustrative contract samples**. Names such as "Example Capital Advisors" are fictional placeholders. Never ship them as data, fixtures or UI defaults. The app has no seed or demo data.

---

## 1. Conventions

| Topic | Rule |
|---|---|
| Base path | All endpoints live under `/api`. Every other path serves the SPA (`index.html`). Unknown `/api/*` paths return the 404 JSON error, never the SPA. |
| Format | `application/json; charset=utf-8` request and response bodies. The only exception is the `.xlsx` export. |
| Field naming | `snake_case` everywhere, including the TypeScript types (copy them verbatim; no case conversion). |
| Nullability | Response objects always contain every declared field. Unknown scalars are `null`. Lists are `[]`, never `null`. |
| Datetimes | ISO 8601 UTC with `Z`, e.g. `"2026-11-28T09:15:02Z"` (`ISODateTime`). |
| Dates | `"YYYY-MM-DD"` (`ISODate`), e.g. deadlines and follow-up dates. "Today" is computed in `APP_TIMEZONE` (default `Asia/Kolkata`). |
| IDs | Integer `id` in paths. `display_id` strings (`CMP-000012`, `CON-…`, `OPP-…`, `JOB-…`) are for display only. |
| Enums | Lowercase snake_case values from DATABASE.md §2. Display labels come from `labels.ts` (§3). |
| Auth | If `PORTAL_PASSWORD` is set, every `/api/*` endpoint except `/api/health`, `/api/auth/status`, `/api/auth/login` and `/api/auth/logout` requires the session cookie, otherwise `401 auth_required`. With no password set, auth is disabled and everything is open. |
| CORS | Not needed: dev uses the Vite proxy and prod is same-origin. The backend enables CORS only when `CORS_ORIGINS` is set. |
| Status codes | `200` OK, `201` created, `202` accepted (job queued), `204` no content, `4xx`/`5xx` with the error envelope (§2). |

### 1.1 Pagination, sorting, filtering (all list endpoints)

| Query param | Type | Default | Rule |
|---|---|---|---|
| `page` | int ≥ 1 | `1` | |
| `page_size` | int 1–100 | `25` | Values > 100 → `422 validation_error`. |
| `sort` | string | per endpoint | One field from that endpoint's allowed list. Prefix with `-` for descending (e.g. `-priority_score`). NULLs always sort last. A tie-breaker of `id DESC` is always appended. |
| `q` | string | — | Case-insensitive substring search over the listed fields (SQL `LIKE '%q%'` / `ILIKE`). Trimmed. Empty means no filter. |
| Multi-value filters | comma-separated | — | `status=currently_open,not_yet_open`. Values are validated against the enum. |
| Booleans | `true` / `false` | — | |
| Dates | `YYYY-MM-DD` | — | |

Paginated response envelope (`Paginated<T>`):

```json
{ "items": [], "total": 0, "page": 1, "page_size": 25, "pages": 0 }
```

`pages = ceil(total / page_size)` (0 when total is 0). A `page` beyond `pages` returns `items: []` (not an error).

---

## 2. Error format

Every non-2xx JSON response:

```json
{
  "error": {
    "code": "anthropic_not_configured",
    "message": "Research needs an Anthropic API key. Add ANTHROPIC_API_KEY=... to internship-portal/.env and restart the server.",
    "details": { "missing": ["ANTHROPIC_API_KEY"] }
  }
}
```

The backend registers exception handlers for `HTTPException`, `RequestValidationError` and generic `Exception`, so FastAPI's default `{"detail": …}` shape never appears.

| HTTP | `code` | When | `details` |
|---|---|---|---|
| 400 | `bad_request` | Semantically invalid request (e.g. a message `kind` not allowed for this thread state). | `null` or object |
| 401 | `auth_required` | Password set and no or invalid session cookie. | `null` |
| 401 | `invalid_credentials` | Wrong password on login. | `null` |
| 404 | `not_found` | Unknown id or unknown `/api` route. | `{"resource": "company", "id": 12}` |
| 409 | `conflict` | Unique clash (e.g. PATCH a LinkedIn URL that another contact already has). | `{"field": "linkedin_url", "existing_id": 7}` |
| 409 | `job_not_cancellable` | Cancel requested on a finished job. | `{"status": "succeeded"}` |
| 409 | `job_not_retryable` | Retry requested on a `queued`/`running`/`succeeded` job. | `{"status": "running"}` |
| 409 | `research_already_active` | Re-research or queue run while a queued/running job already targets the company. | `{"job_id": 41}` |
| 409 | `queue_item_not_pending` | Run or dismiss on a queue item that is not `pending`. | `{"status": "queued"}` |
| 413 | `payload_too_large` | Request body > 256 KB. | `null` |
| 422 | `validation_error` | Pydantic / query validation failed. | `{"fields": [{"loc": ["body","text"], "msg": "Field required", "type": "missing"}]}` |
| 429 | `daily_limit_reached` | `RESEARCH_DAILY_JOB_LIMIT` or `RESEARCH_DAILY_COST_LIMIT_USD` reached. | `{"limit": "jobs" \| "cost", "value": 40, "resets_at": ISODateTime}` |
| 500 | `internal_error` | Unhandled exception. The message is generic and the stack trace goes to the server log only. | `null` |
| 503 | `anthropic_not_configured` | Research submission, re-research or queue run without `ANTHROPIC_API_KEY`. | `{"missing": ["ANTHROPIC_API_KEY"]}` |

Frontend handling: `apiFetch` throws an `ApiError { status, code, message, details }`. A `401 auth_required` anywhere redirects to `/login?next=<path>`. `503 anthropic_not_configured` shows the `NotConfiguredBanner` with a link to `/settings`.

---

## 3. TypeScript types (copy verbatim into `frontend/src/api/types.ts`)

```ts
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
```

### 3.1 Labels (copy verbatim into `frontend/src/api/labels.ts`)

The backend keeps an identical Python mapping in `backend/app/models/labels.py`, used by the Excel export.

```ts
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
```

---

## 4. Health, auth, settings

### `GET /api/health`
Open. → `200 HealthResponse` `{"status":"ok","version":"0.1.0"}`.

### `GET /api/auth/status`
Open. → `200 AuthStatus`. With auth disabled: `{"auth_enabled": false, "authenticated": true}`.

### `POST /api/auth/login`
Open. Body `LoginRequest`. Compares with `hmac.compare_digest` against `PORTAL_PASSWORD`.
- `204`, with `Set-Cookie: portal_session=<itsdangerous-signed token>; HttpOnly; SameSite=Lax; Path=/; Max-Age=SESSION_MAX_AGE_DAYS*86400` (`Secure` when `COOKIE_SECURE=true`).
- `401 invalid_credentials`. Add a fixed 500 ms delay on failure.
- When auth is disabled: `204` without a cookie.

### `POST /api/auth/logout`
Open. `204`. Clears the cookie (`Max-Age=0`).

### `GET /api/settings`
→ `200 SettingsResponse`. **Never** includes secret values (API key, password, session secret, DB credentials).
When the key is missing: `anthropic.configured=false`, and `setup_hint` = `"Create internship-portal/.env with ANTHROPIC_API_KEY=sk-ant-... and restart the backend. Get a key at console.anthropic.com."`.
Integration descriptions:
- gmail: "Gmail is not connected. Phase 4 adds Google OAuth: drafts are created for your approval, nothing is sent without explicit approval, replies are monitored, and follow-ups are scheduled at +5 and +7 days."
- google_sheets: "Google Sheets sync is not connected (Phase 6). Use the Excel export meanwhile."
- supabase_auth: "Single-user mode. Supabase Auth is planned for Phase 6."

---

## 5. Dashboard

### `GET /api/dashboard/overview`
→ `200 OverviewResponse`. All counts come from live queries and the response is never cached. An empty database returns zeros, empty lists and all 12 `domain_counts` keys set to 0.

---

## 6. Research jobs

### `POST /api/research/classify`
Rule-based preview only: no AI call and no cost. Works even without an API key. Body `ClassifyRequest` (max 50 lines evaluated). → `200 ClassifyResponse`. The frontend calls it debounced (400 ms) while the user types.

### `POST /api/research/jobs`
Body `CreateResearchJobsRequest`. Processing:
1. If `ANTHROPIC_API_KEY` is missing → `503 anthropic_not_configured` and nothing is created.
2. Split on `\n`, trim each line, ignore blank lines. If there are 0 non-blank lines → `422 validation_error`.
3. Lines over 2,000 chars → skipped `too_long`. Non-blank lines beyond `RESEARCH_MAX_INPUTS_PER_BATCH` (default 20) → skipped `over_limit`.
4. A repeat of an earlier line in the same batch (same `normalized_input`) → skipped `duplicate_in_batch`.
5. A queued/running job with the same `normalized_input` → skipped `already_active` with `existing_job_id`.
6. Daily limits: if creating these jobs would exceed `RESEARCH_DAILY_JOB_LIMIT` (count of jobs created today, APP_TIMEZONE), or today's summed `estimated_cost_usd` ≥ `RESEARCH_DAILY_COST_LIMIT_USD` → `429 daily_limit_reached` and nothing is created.
7. Rule-classify each line (`input_type`, `classification`, `mode`). Ambiguous lines get a provisional `input_type` (first candidate) with `classification_method="rule"`. The worker refines them in step `classify`.
8. Insert jobs (`status=queued`), write `activity_log` `job_submitted`, then call `worker.notify()`.

→ `202 CreateResearchJobsResponse`. If every line was skipped, the response is still `202` with `jobs: []`.

```json
{
  "batch_id": "3f1c2a9e-0d4b-4d8e-9a51-5c2a7b1e9f10",
  "jobs": [
    {
      "id": 18, "display_id": "JOB-000018", "batch_id": "3f1c2a9e-0d4b-4d8e-9a51-5c2a7b1e9f10",
      "input_text": "Example Capital Advisors", "input_type": "company_name",
      "classification_method": "rule", "mode": "target", "origin": "user",
      "status": "queued", "current_step": "queued", "progress_percent": 0,
      "current_message": "Waiting in queue", "target_company": null, "summary": null,
      "counts": {"companies": 0, "contacts": 0, "opportunities": 0}, "warnings_count": 0,
      "error_code": null, "error_message": null, "estimated_cost_usd": null,
      "created_at": "2026-11-28T09:15:02Z", "started_at": null, "finished_at": null
    }
  ],
  "skipped": []
}
```

### `GET /api/research/jobs`
Query: `page`, `page_size`, `sort` (allowed: `created_at`, `finished_at`, `status`; default `-created_at`), `q` (over `input_text`, `summary`), `status` (multi), `batch_id`, `origin` (multi), `input_type` (multi), `created_from` (date), `created_to` (date).
→ `200 Paginated<ResearchJobSummary>`. This endpoint serves both the Research History view and the "active jobs" indicator (`status=queued,running`).

### `GET /api/research/jobs/{id}`
→ `200 ResearchJobDetail` | `404`. Polled every 2 s while `status ∈ {queued, running}`.

### `GET /api/research/jobs/{id}/events?after_id={n}`
→ `200 { "items": ResearchJobEvent[] }` with events where `id > after_id`, ascending, max 100. Optional lightweight polling; the detail endpoint already includes events.

### `POST /api/research/jobs/{id}/cancel`
- `queued` → status becomes `cancelled` immediately (`finished_at=now`).
- `running` → sets `cancel_requested=true`. The worker stops at the next checkpoint.
- Any terminal status → `409 job_not_cancellable`.

→ `202 ResearchJobSummary`.

### `POST /api/research/jobs/{id}/retry`
Allowed when status ∈ {`failed`, `cancelled`, `partial`}, otherwise `409 job_not_retryable`. `503` without a key. `429` if over the daily limit. Creates a **new** job with the same `input_text`, `input_type`, `classification`, `mode` and `target_company_id`, plus `origin="rerun"` and a new `batch_id`. → `202 ResearchJobSummary` (the new job).

---

## 7. Companies

### `GET /api/companies`
Query:

| Param | Type | Notes |
|---|---|---|
| `q` | string | Over `name`, `domain`, `industry`, `headquarters`. |
| `industry` | string (multi) | Exact match on `industry`. Values come from facets. |
| `hiring_status` | `HiringStatus` (multi) | |
| `research_depth` | `ResearchDepth` | |
| `india_presence` | `IndiaPresence` (multi) | |
| `min_priority` | int 0–10 | `priority_score >= n`. |
| `has_open_opportunities` | bool | |
| `discovered_from_company_id` | int | |
| `sort` | `priority_score`, `name`, `last_researched_at`, `created_at`, `updated_at`, `contacts_count`, `open_opportunities_count` | Default `-priority_score`. |

→ `200 Paginated<CompanySummary>`.

### `GET /api/companies/facets`
→ `200 CompanyFacets`. Counts are over all companies and ignore other filters.

### `GET /api/companies/{id}`
→ `200 CompanyDetail` | `404`.

### `PATCH /api/companies/{id}`
Body `CompanyUpdate`. Only provided keys are applied. Every changed field writes `field_changes` (`user`). Research-written fields are added to `locked_fields`. `priority_score: null` removes the lock and recomputes. `website` changes recompute `domain`, and a domain that another company owns returns `409 conflict`. `unlock_fields` removes names from `locked_fields` (unknown names are ignored). → `200 CompanyDetail`.

### `DELETE /api/companies/{id}`
Cascades as described in DATABASE.md §7. → `204` | `404`.

### `GET /api/companies/{id}/history`
Query `page`, `page_size`, `field` (optional). → `200 Paginated<FieldChange>` covering this company, newest first. Changes to its contacts and opportunities are not included; fetch those from their own history endpoints.

### `POST /api/companies/{id}/research`
Re-research. Errors: `503` (no key), `429`, `409 research_already_active`. Creates a job with `origin="rerun"`, `target_company_id=id`, `input_text` = `website` if known else `name`, and `input_type` set to `company_website` or `company_name`. → `202 ResearchJobSummary`.

---

## 8. Contacts and opportunities

### `GET /api/contacts`
Query:

| Param | Type | Notes |
|---|---|---|
| `q` | string | Over `full_name`, `designation`, `department`, company `name`, `professional_email`. |
| `company_id` | int | |
| `role_category` | `RoleCategory` (multi) | |
| `department` | string | Case-insensitive substring. |
| `email_status` | `VerificationStatus` (multi) | |
| `outreach_status` | `OutreachStatus` (multi) | |
| `outreach_priority` | `OutreachPriority` (multi) | |
| `min_relevance` | int 0–10 | |
| `top_only` | bool | `recommended_rank IS NOT NULL`. |
| `has_email` | bool | `email_status != not_available`. |
| `follow_up_due` | bool | `next_follow_up_on <= today`. |
| `sort` | `relevance_score`, `full_name`, `company_name`, `designation`, `outreach_status`, `next_follow_up_on`, `last_contacted_on`, `created_at`, `updated_at` | Default `-relevance_score`. |

→ `200 Paginated<ContactSummary>`.

### `GET /api/contacts/facets` → `200 ContactFacets`.
### `GET /api/contacts/{id}` → `200 ContactDetail` | `404`.

### `PATCH /api/contacts/{id}`
Body `ContactUpdate`. Validation:
- `professional_email` must match `^[^@\s]+@[^@\s]+\.[^@\s]+$`.
- If `professional_email` is set to a non-null value, `email_status` is required and ≠ `not_available`, otherwise `422`. If `professional_email` is set to null, `email_status` is forced to `not_available`.
- A user-entered email with `email_status="estimated"` is rejected with `422` (estimates come only from research evidence).
- `linkedin_url` is normalized to `https://www.linkedin.com/in/{slug}` and must contain `/in/`, otherwise `422`. If another contact has that slug → `409 conflict`.

Changing `outreach_status` writes `activity_log` `record_updated`. → `200 ContactDetail`.

### `DELETE /api/contacts/{id}` → `204`. Also recomputes the company's top-3 and priority.
### `GET /api/contacts/{id}/history` → `200 Paginated<FieldChange>`.

### `GET /api/opportunities`
Query:

| Param | Type | Notes |
|---|---|---|
| `q` | string | Over `title`, company `name`, `location`, `description`. |
| `company_id` | int | |
| `domain` | `OpportunityDomain` (multi) | |
| `domain_group` | `DomainGroup` (multi) | Expands to its domains (DATABASE.md §2.3). |
| `status` | `OpportunityStatus` (multi) | |
| `season` | `InternshipSeason` (multi) | |
| `shortlisted` | `true` \| `false` \| `all` | Default `true`. Non-shortlisted rows (relevance < 5) are hidden by default. |
| `application_status` | `ApplicationStatus` (multi) | |
| `min_relevance` | int 0–10 | |
| `deadline_from` / `deadline_to` | date | Inclusive. |
| `has_deadline` | bool | |
| `sort` | `deadline`, `relevance_score`, `title`, `company_name`, `status`, `last_checked_at`, `created_at` | Default `deadline` (NULLs last). |

→ `200 Paginated<OpportunitySummary>`.

### `GET /api/opportunities/facets?shortlisted=true|false|all` → `200 OpportunityFacets`.
### `GET /api/opportunities/{id}` → `200 OpportunityDetail` | `404`.

### `PATCH /api/opportunities/{id}`
Body `OpportunityUpdate`. Setting `status` writes `last_checked_at=now`. Setting `shortlisted` locks it. Changes may trigger a company priority recompute. → `200 OpportunityDetail`.

### `DELETE /api/opportunities/{id}` → `204`. Recomputes company priority.
### `GET /api/opportunities/{id}/history` → `200 Paginated<FieldChange>`.

---

## 9. Outreach (Email Outreach Centre)

In the MVP this is manual tracking only: the app never sends email. Gmail (Phase 4) will write the same tables.

### 9.1 `GET /api/outreach/threads`
Query: `q` (contact name, company name, subject, email), `email_status` (multi), `relationship_status` (multi), `contact_id`, `company_id`, `next_action_due` (bool: `next_action_due_on <= today`), `sort` (`updated_at`, `initial_sent_on`, `next_action_due_on`, `contact_name`, `company_name`; default `-updated_at`). → `200 Paginated<OutreachThreadSummary>`.

### 9.2 `POST /api/outreach/threads`
Body `CreateOutreachThreadRequest`. `404` if the contact is missing. `400 bad_request` if the contact's `outreach_status` is `do_not_contact`. Creates the thread with `email_status="draft"`. → `201 OutreachThreadDetail`.

### 9.3 `GET /api/outreach/threads/{id}` → `200 OutreachThreadDetail`. `PATCH /api/outreach/threads/{id}` (body `UpdateOutreachThreadRequest`) → `200 OutreachThreadDetail`. `DELETE` → `204`.

### 9.4 `POST /api/outreach/threads/{id}/messages`
Body `CreateOutreachMessageRequest`. → `201 OutreachThreadDetail`. Server-side effects (`services/outreach.py::log_message`, reused by Gmail sync in Phase 4). `D = occurred_at` as a date in APP_TIMEZONE.

| `kind` | Allowed when | Thread updates | Contact updates |
|---|---|---|---|
| `initial` | No `initial` message yet | `initial_sent_on=D`, `email_status=sent`, `relationship_status=contacted` if it was `cold`, `next_action="Send follow-up 1"`, `next_action_due_on=D+FOLLOW_UP_1_DAYS` (default 5) | `outreach_status=contacted` (unless replied, meeting_scheduled, not_interested or do_not_contact), `last_contacted_on=D`, `next_follow_up_on=D+FOLLOW_UP_1_DAYS` |
| `follow_up_1` | `initial` exists, no `follow_up_1` | `follow_up_count=1`, `first_follow_up_on=D`, `next_action="Send follow-up 2"`, `next_action_due_on=D+FOLLOW_UP_2_DAYS` (default 7) | `last_contacted_on=D`, `next_follow_up_on=D+FOLLOW_UP_2_DAYS` |
| `follow_up_2` | `follow_up_1` exists, no `follow_up_2` | `follow_up_count=2`, `second_follow_up_on=D`, `next_action="Sequence complete — mark as No response if no reply by D+7"`, `next_action_due_on=D+7`. `email_status` stays `sent`; the user sets `no_response` via PATCH (Phase 4 automates this). | `last_contacted_on=D`, `next_follow_up_on=null` |
| `reply` | `initial` exists | `last_reply_on=D`, `email_status=replied`, `relationship_status=engaged` if it was cold or contacted, `next_action="Respond to reply"`, `next_action_due_on=D+1` | `outreach_status=replied`, `next_follow_up_on=null` |
| `note` | always | none | none |

Violations of "Allowed when" return `400 bad_request`. Sending stops after a reply: once a `reply` exists, `follow_up_*` kinds return `400` with the message "A reply was logged; follow-ups stop on reply." This matches the Phase 4 rule to stop on reply, decline or opt-out. Every message writes `activity_log` `outreach_logged`.

---

## 10. Automation Centre

### `GET /api/automation/queue`
Query `status` (multi, default `pending,queued`), `page`, `page_size`, `sort` (`created_at`, default `-created_at`). → `200 Paginated<QueueItem>`.

### `POST /api/automation/queue/{id}/run`
Requires `status=pending`, otherwise `409 queue_item_not_pending`. Also `503` (no key), `429` and `409 research_already_active`. Creates a job with `origin="queue"`, `target_company_id`, `queue_item_id` and `input_text = item.input_text`. Sets the item to `status=queued` with its `job_id`. → `202 RunQueueItemResponse`.

### `POST /api/automation/queue/{id}/dismiss`
Requires `pending`, otherwise `409 queue_item_not_pending`. → `200 QueueItem` (status `dismissed`). The light company record is kept.

### `GET /api/automation/activity`
Query `kind` (multi), `page`, `page_size` (default 50). Sorted newest first. → `200 Paginated<ActivityEntry>`.

Scheduling endpoints (Phase 5) are **not** part of the MVP. The page shows static "coming in Phase 5" content (ARCHITECTURE.md §5.2, Automation Centre; roadmap §11).

---

## 11. Export

### `GET /api/export/xlsx`
Query `include_unshortlisted` (bool, default `false`). → `200` with
`Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`,
`Content-Disposition: attachment; filename="internship-portal-20261128-1445.xlsx"`.
The workbook follows DATABASE.md §6 exactly. Generated in memory (`BytesIO`). Writes `activity_log` `export_generated`. An empty database still produces a valid workbook with 5 header-only sheets.
Frontend: a plain `<a href="/api/export/xlsx" download>` works because the session cookie is sent automatically.

---

## 12. Endpoint index

| Method | Path | Success | Notes |
|---|---|---|---|
| GET | `/api/health` | 200 | open |
| GET | `/api/auth/status` | 200 | open |
| POST | `/api/auth/login` | 204 | open |
| POST | `/api/auth/logout` | 204 | open |
| GET | `/api/settings` | 200 | |
| GET | `/api/dashboard/overview` | 200 | |
| POST | `/api/research/classify` | 200 | no AI |
| POST | `/api/research/jobs` | 202 | 503 / 429 |
| GET | `/api/research/jobs` | 200 | paginated |
| GET | `/api/research/jobs/{id}` | 200 | poll 2 s |
| GET | `/api/research/jobs/{id}/events` | 200 | `after_id` |
| POST | `/api/research/jobs/{id}/cancel` | 202 | |
| POST | `/api/research/jobs/{id}/retry` | 202 | |
| GET | `/api/companies` | 200 | paginated |
| GET | `/api/companies/facets` | 200 | |
| GET | `/api/companies/{id}` | 200 | |
| PATCH | `/api/companies/{id}` | 200 | |
| DELETE | `/api/companies/{id}` | 204 | |
| GET | `/api/companies/{id}/history` | 200 | paginated |
| POST | `/api/companies/{id}/research` | 202 | |
| GET | `/api/contacts` | 200 | paginated |
| GET | `/api/contacts/facets` | 200 | |
| GET | `/api/contacts/{id}` | 200 | |
| PATCH | `/api/contacts/{id}` | 200 | |
| DELETE | `/api/contacts/{id}` | 204 | |
| GET | `/api/contacts/{id}/history` | 200 | paginated |
| GET | `/api/opportunities` | 200 | paginated |
| GET | `/api/opportunities/facets` | 200 | |
| GET | `/api/opportunities/{id}` | 200 | |
| PATCH | `/api/opportunities/{id}` | 200 | |
| DELETE | `/api/opportunities/{id}` | 204 | |
| GET | `/api/opportunities/{id}/history` | 200 | paginated |
| GET | `/api/outreach/threads` | 200 | paginated |
| POST | `/api/outreach/threads` | 201 | |
| GET | `/api/outreach/threads/{id}` | 200 | |
| PATCH | `/api/outreach/threads/{id}` | 200 | |
| DELETE | `/api/outreach/threads/{id}` | 204 | |
| POST | `/api/outreach/threads/{id}/messages` | 201 | |
| GET | `/api/automation/queue` | 200 | paginated |
| POST | `/api/automation/queue/{id}/run` | 202 | |
| POST | `/api/automation/queue/{id}/dismiss` | 200 | |
| GET | `/api/automation/activity` | 200 | paginated |
| GET | `/api/export/xlsx` | 200 | file |

---

## 13. Frontend data-fetching rules (TanStack Query)

| Query key | Endpoint | `staleTime` | Polling |
|---|---|---|---|
| `["overview"]` | overview | 10 s | 10 s while any job is active |
| `["jobs", params]` | jobs list | 0 | 2 s while any listed job is `queued`/`running`, else off |
| `["job", id]` | job detail | 0 | 2 s while `queued`/`running`, else off |
| `["companies", params]` and the other lists | lists | 30 s | off. Invalidated when a job reaches a terminal status. |
| `["company", id]` and the other details | details | 30 s | off. Invalidated after PATCH. |
| `["settings"]` | settings | 60 s | off |

Mutations (PATCH / POST / DELETE) invalidate the affected detail key, list keys and `["overview"]`. When a polled job changes from active to terminal, the frontend invalidates `["companies"]`, `["contacts"]`, `["opportunities"]`, `["overview"]` and `["queue"]`.
