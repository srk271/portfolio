# Internship Research Desk: artifact db schema

The claude.ai artifact (`artifact/index.html`) keeps all data in its `db` capability. The page reads everything live with `onSnapshot`; the scheduled research worker (`WORKER_PROMPT.md`) writes research results with the ArtifactData tool. The user is the only viewer and owner.

Domain model, enum values and Excel columns follow `docs/DATABASE.md` (§2 enums, §5 merge rules, §6 Excel), scoring follows `docs/ARCHITECTURE.md` §7, evidence rules follow `docs/RESEARCH_ENGINE.md` §3 and §8.

## Conventions

| Topic | Rule |
|---|---|
| Paths | Collections have an odd number of segments (`companies`), documents an even number (`companies/avendus.com`). All collections are top level. |
| Ids | Stable, derived from dedupe keys (below), so the worker can upsert idempotently. Segment characters: `a-z 0-9 . _ - ~ : @ +` only, never `.` alone, at most 180 bytes. |
| `slug(s)` | NFKD, drop accents, lowercase, `&` to `and`, every run of characters outside `[a-z0-9]` to `-`, trim `-`, cut to 60 characters. |
| Text | Plain strings. Unknown means `null` or the field is absent. Never store placeholders such as "Not found", "N/A", "unknown" in text fields. |
| Lists | Always arrays, `[]` when empty, never `null`. Ordered union on merge, existing items first, max 30 items (5 for announcements). |
| Enums | Store the snake_case **value** from DATABASE.md §2 (e.g. `currently_open`). The page shows the label ("Currently Open"). Unknown enum: the documented default. |
| Dates | Calendar dates as `YYYY-MM-DD` in Asia/Kolkata (`deadline`, `last_verified`, `next_follow_up_on`). |
| Timestamps | ISO 8601 UTC strings (`2026-11-29T10:15:00Z`): `created_at`, `updated_at`, `*_at`. |
| Scores | Integers 0-10 or `null`, each with a `*_explanation` sentence. |
| Provenance | Every company, contact and opportunity carries `source_urls` (array of `https://` URLs actually retrieved, at least one) and `last_verified` (date the worker last confirmed the record with a source). Optional `sources`: `[{url, title, field, source_type, snippet, retrieved_at}]`, max 25, where `field` is `*` or the field the source supports and `source_type` is a DATABASE.md `SourceType` value. |
| User-owned fields | Written only by the page, never by research: companies `notes`; contacts `outreach_status`, `last_contacted_on`, `next_follow_up_on`, `notes`; opportunities `application_status`, `notes`. The worker sets their defaults only when it creates a doc. |
| `locked_fields` | Array of field names the user edited (the page adds `shortlisted` when the user overrides it). The worker never writes a locked field. |
| Merge | Never overwrite a non-empty value with an empty one (`null`, `""`, `[]`, `unknown`, `unverified`). Email/phone status rank: verified 4 > public_unverified 3 > estimated 2 > not_available 1; replace only with an equal or higher rank. |
| Capacity | 25,000 documents per artifact. Activity is one document per worker run (lines inside), pruned to the newest 60. |

## Dedupe keys and ids

| Collection | Id | Notes |
|---|---|---|
| `companies` | Registrable domain of the official website, lowercase, no `www.` (e.g. `avendus.com`). Without a domain: `slug(normalized_name)` (e.g. `avendus-capital`). | Domain ids always contain a dot, name ids never do. Before minting, match existing docs by `domain`, then by `normalized_name` (DATABASE.md §4.4). Once created, an id never changes: a company first stored by name keeps its name id and gets `domain` filled in later. Job boards, ATS and social domains (DATABASE.md §4.2 list) never count as a company domain. |
| `contacts` | `li-` + LinkedIn slug (lowercase, percent-encoded, with `%` written as `~`; for old `pub/` slugs replace `/` with `~`). Without LinkedIn: `{company_id}__{slug(normalized full name)}`. An imported connection with no profile URL: `conn__{slug(normalized company name) or "no-company"}__{slug(full name)}`. | Match by `linkedin_slug` first, then same `company_id` + `normalized_name`. A contact first stored without LinkedIn keeps its id when a slug is found later. |
| `opportunities` | `{company_id}__{slug(normalized_title)}` | `normalized_title` per DATABASE.md §4.1 (years removed, "internship" to "intern"). |
| `outreach` | `{contact_id}__{kind}` with `kind` = `initial`, `follow_up_1` or `follow_up_2` | Created by the page only. |
| `queue` | Page: `q-{base36 ms}-{4 random}`. Worker suggestions: `sug-{company_id}`. Worker re-checks: `m-{company_id}`. Companies picked from connections: `c-{slug(normalized company name)}`. | |
| `imports` | `imp-{base36 ms}` | One per LinkedIn connections import. |
| `history` | `h-{queue_id}-{attempt}` | One per research attempt. |
| `activity` | `run-{YYYYMMDD}T{HHMM}Z` | One per worker run. |
| `config` | `config/profile`, `config/worker` | Two fixed docs. |

## `companies/{id}`

| Field | Type | Notes / Excel column |
|---|---|---|
| `name` | string | Company Name |
| `normalized_name` | string | DATABASE.md §4.1 |
| `domain` | string / null | Registrable domain |
| `website` | url / null | Official Website (`https://host` root) |
| `linkedin_url` | url / null | Only when it appeared in search results |
| `industry` | string / null | Industry |
| `company_size` | string / null | e.g. "51-200 employees" |
| `headquarters` | string / null | Headquarters, "City, Country" |
| `office_locations` | string[] | Office Locations, India first |
| `description` | string / null | Company Description, 2-4 sentences |
| `core_business` | string / null | |
| `relevant_departments` | string[] | Relevant Departments (union with `finance_divisions`) |
| `finance_divisions` | string[] | |
| `india_presence` | enum | `india_office`, `india_remote_or_covering`, `none_found`, `unknown` (default) |
| `hiring_status` | enum | Hiring Status: `actively_hiring_interns`, `hiring_other_roles`, `no_relevant_openings`, `unknown` (default) |
| `hiring_status_evidence` | string / null | Quote that justifies a non-unknown status |
| `hiring_status_source_url` | url / null | |
| `internship_availability` | string / null | Internship Availability |
| `runs_internship_program` | enum | `yes`, `no`, `unknown` |
| `careers_url` | url / null | Careers Page |
| `recent_announcements` | `[{title, date, url}]` | Max 5, newest first |
| `recruitment_updates` | `[{title, date, url}]` | Max 5 |
| `domain_fit_score` / `domain_fit_explanation` | int / string | ARCHITECTURE.md §7.3 |
| `priority_score` / `priority_explanation` | int / string | Priority Score, RESEARCH_ENGINE.md §9.3 formula |
| `top_contact_ids` | string[] | Up to 3 contact ids in rank order (§9.4) |
| `outreach_strategy` | string / null | Who to contact first and why (2-4 sentences) |
| `research_notes` | string / null | Research Notes |
| `notes` | string / null | User-owned |
| `research_depth` | enum | `light` (default; similar companies) or `full` (people researched). Never downgraded. |
| `discovered_from` | company id / null | Set for similar companies |
| `discovered_from_reason` | string / null | Why it is similar |
| `similar_company_ids` | string[] | Companies suggested from this one |
| `source_urls`, `sources`, `last_verified` | | Provenance |
| `first_researched_at` | timestamp | Research Date |
| `last_researched_at` | timestamp | |
| `last_queue_id` | string / null | Queue item that last touched it |
| `locked_fields` | string[] | |
| `created_at` / `updated_at` | timestamp | Last Updated = `updated_at` |

## `contacts/{id}`

| Field | Type | Notes / Excel column |
|---|---|---|
| `company_id` | string / null | Company (name looked up). `null` for an imported connection whose company isn't on the desk yet; the worker links it later. |
| `company_name` | string / null | Company as written in the LinkedIn export; used for display and linking when `company_id` is null |
| `full_name` / `normalized_name` | string | Full Name. The name must appear in a cited source. |
| `designation` | string / null | Designation |
| `department` | string / null | Department |
| `role_category` | enum | `investment_banking`, `m_and_a`, `private_equity`, `venture_capital`, `consulting`, `strategy`, `corporate_finance`, `investment_management`, `equity_research`, `talent_acquisition`, `leadership`, `other` |
| `seniority` | enum | `analyst`, `associate`, `manager`, `vp`, `director`, `partner`, `founder`, `hr_ta`, `other` |
| `location` | string / null | Location |
| `linkedin_url` / `linkedin_slug` | url / string | LinkedIn URL, canonical `https://www.linkedin.com/in/{slug}`, only from search results |
| `professional_email` | string / null | Professional Email. `null` when `email_status` is `not_available`. |
| `email_status` | enum | Email Verification Status: `verified`, `public_unverified`, `estimated`, `not_available` |
| `email_source_url` | url / null | Where the address was seen; for `estimated`, the pattern evidence URL |
| `email_evidence` | string / null | Exact quote containing the address (or the pattern proof address) |
| `email_pattern` | string / null | e.g. `{first}.{last}@firm.com`; required for `estimated` |
| `phone` / `phone_status` / `phone_source_url` | | Contact Number; business numbers from the company's own site only; never `estimated` |
| `other_contacts` | `[{label, value, url}]` | |
| `background` | string / null | Professional Background |
| `previous_experience` / `education` | string[] | Appended to Professional Background in Excel |
| `why_relevant` / `recruitment_relevance` / `outreach_approach` | string / null | |
| `relevance_score` / `relevance_explanation` | int / string | Relevance Score, ARCHITECTURE.md §7.2. Below 4 is not stored (except the submitted person). |
| `role_current_confidence` | enum | `high`, `medium`, `low` |
| `recommended_rank` | 1-3 / null | Top-3 rank |
| `outreach_priority` | enum | Outreach Priority: `high`, `medium`, `low` |
| `outreach_status` | enum | User-owned. `not_contacted` (default), `planned`, `contacted`, `replied`, `meeting_scheduled`, `not_interested`, `do_not_contact` |
| `last_contacted_on` / `next_follow_up_on` | date / null | User-owned |
| `is_submitted_input` | bool | The user submitted this person |
| `source_url` | url | Source URL: primary evidence of the role |
| `maintenance_flag` / `flagged_at` | string / timestamp | Set by the daily maintenance pass, e.g. "Top-3 contact not yet approached" |
| `is_connection` | bool | The student's 1st-degree LinkedIn connection, imported from their own LinkedIn data export |
| `connected_on` | date / null | "Connected On" from the export |
| `connection_imported_at` / `import_batch_id` | timestamp / string | Import metadata (`imports/{import_batch_id}`) |
| `import_fields` | string[] | Fields whose values came from the export (`full_name`, `designation`, `company_name`, `linkedin_url`, `professional_email`, `connected_on`) |
| `email_origin` | `"linkedin_export"` / null | The email came from the export. Always stored with `email_status: "public_unverified"` and `email_evidence: "Shared by this connection in your LinkedIn data export"`; never `verified`. |
| `source_type` / `source_label` | string | Imported connections: `"user_input"` and "Your LinkedIn connections export (imported YYYY-MM-DD)" |
| `relevance_provisional` | bool | The score is a local keyword guess from title and company (explanation "Provisional, from job title only") |
| `relevance_match` | string | Which keyword rule matched, e.g. "Deal or investment role" |
| `relevance_scored_by` | `"claude-page"` / null | Set when the user refined the score with "Score with Claude" (title and company only) |
| `source_urls`, `sources`, `last_verified` | | Provenance |
| `notes` | string / null | User-owned |
| `locked_fields`, `created_at`, `updated_at` | | |

## `opportunities/{id}`

| Field | Type | Notes / Excel column |
|---|---|---|
| `company_id` | string | Company |
| `title` / `normalized_title` | string | Internship Title |
| `domain` | enum | Domain: `investment_banking`, `m_and_a`, `private_equity`, `venture_capital`, `consulting`, `strategy`, `corporate_finance`, `equity_research`, `financial_advisory`, `transaction_advisory`, `asset_management`, `other_finance` |
| `role_family` | enum | `target`, `adjacent`, `excluded` |
| `description` | string / null | Job Description (max 4,000 chars) |
| `qualifications` / `preferred_education` | string / null | Qualifications |
| `required_skills` | string[] | Required Skills |
| `location` / `duration` / `stipend` | string / null | As published |
| `deadline` | date / null | Application Deadline (exact dates only) |
| `deadline_text` | string / null | "Rolling", "Mid-January" |
| `application_url` | url / null | Application Link |
| `status` | enum | Hiring Status: `currently_open`, `not_yet_open`, `closed`, `unverified` (default), `networking_only` |
| `status_evidence` / `status_source_url` | string / url | Quote and page that justify the status |
| `season` | enum | `summer`, `winter`, `off_cycle`, `rolling`, `unspecified` |
| `accessibility` | enum | `india`, `international_accessible`, `international_restricted` |
| `relevance_score` / `relevance_explanation` | int / string | Relevance Score, ARCHITECTURE.md §7.1 (excluded roles capped at 4) |
| `shortlisted` | bool | `relevance_score >= 5` unless locked. `false` rows are hidden by default in the page and in Excel. |
| `application_status` | enum | User-owned. `not_applied` (default), `saved`, `applied`, `interviewing`, `offer`, `rejected`, `withdrawn` |
| `source_url` | url | Primary evidence |
| `source_urls`, `sources`, `last_verified` | | Last Verified Date = `last_verified` (date the status was last confirmed) |
| `notes`, `locked_fields`, `created_at`, `updated_at` | | |

The page shows a "stale" chip when `status = currently_open` and `last_verified` is more than 30 days old.

## `outreach/{id}` (page only)

| Field | Type | Notes / Excel column |
|---|---|---|
| `contact_id` / `company_id` | string | |
| `contact_name`, `company_name`, `designation` | string | Snapshots at draft time (Contact Name, Company, Designation) |
| `email_address` | string / null | Email Address (the contact's stored email) |
| `email_verification` | enum | Copy of the contact's `email_status` at draft time |
| `kind` | enum | `initial`, `follow_up_1`, `follow_up_2` |
| `variant` | enum | `hr`, `ib`, `pe`, `consultant`, `founder`, `partner`, `hiring_manager`, `senior_finance` |
| `subject` / `body` | string | Email Subject; body is plain text |
| `email_status` | enum | Email Status: `draft` (new), `approved` (user approved), then user-logged `sent`, `replied`, `no_response`, `bounced`, `declined`, `opted_out` |
| `relationship_status` | enum | `cold`, `contacted`, `engaged`, `warm`, `referral_offered`, `closed` |
| `initial_sent_on`, `first_follow_up_on`, `second_follow_up_on`, `last_reply_on` | date / null | Logged by the user after sending outside the page |
| `follow_up_count` | int 0-2 | |
| `next_action` / `next_action_due_on` | string / date | Next Action |
| `history` | `[{date, dir, kind, text}]` | Communication History; `dir` is `OUT`, `IN` or `NOTE` |
| `generated_at` / `generated_by` | timestamp / `"claude-page"` | When the page's Claude wrote the draft |
| `user_edited` | bool | The user changed subject or body |
| `approved_at` | timestamp / null | |
| `gmail_draft_id`, `gmail_thread_id`, `gmail_draft_url`, `gmail_draft_created_at` | | Set when the user clicks "Create Gmail draft". A draft is created, never sent. |
| `created_at` / `updated_at` | timestamp | |

## `queue/{id}`

| Field | Type | Notes |
|---|---|---|
| `input_text` | string | The raw line (max 2,000 chars) |
| `normalized_input` | string | Lowercase, whitespace collapsed; URLs without scheme, `www.`, tracking params and trailing `/`. Used to skip duplicates. |
| `input_type` | enum | DATABASE.md `InputType`, rule-classified by the page |
| `classification` | object | `{confidence: high|medium|low, candidates: [], company_hint, person_hint, role_hint, url}` |
| `mode` | enum | `target` or `discovery` |
| `origin` | enum | `user`, `suggested` (worker suggestion), `rerun` (user re-research), `maintenance`, `connections` (a company the user picked from their connections; created as `suggested`) |
| `status` | enum | `suggested` (worker suggestion, not auto-researched), `queued`, `running`, `done`, `failed`, `dismissed` |
| `step` | enum | DATABASE.md `JobStep` (`queued`, `classify`, `research_company`, ..., `finalize`) |
| `progress` | int 0-100 | |
| `progress_message` | string | Latest human-readable line, e.g. "Searching careers pages (6 searches)" |
| `attempts` | int | Incremented by the worker on each claim |
| `target_company_id` | string / null | Re-research and promoted suggestions |
| `suggested_by_company_id` / `reason` | string / null | For `suggested` items |
| `batch_id` | string | Lines submitted together |
| `run_id` / `history_id` | string / null | Last worker run and history doc |
| `result_summary` | string / null | One-paragraph summary when done/failed |
| `result_company_ids`, `result_contact_ids`, `result_opportunity_ids` | string[] | Records created or updated |
| `warnings` / `pending_tasks` | string[] | |
| `error_message` | string / null | For `failed` |
| `created_at`, `updated_at`, `started_at`, `finished_at` | timestamp | |

## `history/{id}` (Research History sheet)

`queue_id`, `run_id`, `attempt`, `input_text`, `input_type`, `researched_at` (Research Date), `status` (`succeeded` = Completed, `partial` = Completed with warnings, `failed`, `cancelled`), `summary` (Research Summary), `error_message`, `pending_tasks[]` (Pending Tasks), `warnings[]`, `companies` / `contacts` / `opportunities` as `[{id, label, action}]` with `action` = `created`, `updated` or `unchanged` (Companies Discovered, Contacts Discovered as "Full Name (Company)", Opportunities Found as "Title — Company"), `searches_used`, `fetches_used`.

## `imports/{id}` (LinkedIn connections imports, page only)

`file_name`, `mode` (`relevant` or `all`), `rows_in_file`, `rows_relevant`, `rows_selected`, `rows_done`, `rows_written`, `rows_skipped`, `status` (`running`, `done`, `cancelled`, `stopped`), `started_at`, `finished_at`, `updated_at`. The CSV itself is read in the browser and never stored or uploaded; only the selected rows become `contacts`. Re-running an import skips contacts that already exist unless it adds a missing field.

## `activity/{id}`

One doc per worker run: `run_id`, `source` (`worker`), `started_at`, `finished_at`, `lines: [{at, kind, message, entity_type, entity_id}]` (max 200). `kind` values: `run_started`, `run_finished`, `item_started`, `item_finished`, `item_failed`, `company_created`, `company_updated`, `contact_created`, `contact_updated`, `opportunity_created`, `opportunity_updated`, `opportunity_closed`, `suggestion_added`, `maintenance`, `warning`. The worker keeps the newest 60 run docs and deletes older ones.

## `config/profile` (edited in the page's Profile view)

`name`, `college`, `degree`, `year`, `location`, `interests` (array of domain-group keys: `finance`, `m_and_a`, `private_equity`, `consulting`, `strategy`), `target_roles`, `cv_highlights` (plain text, one highlight per line), `linkedin_url`, `signature`, `updated_at`. Used only to personalise outreach drafts; the worker may read `interests` to break ties but never writes this doc.

## `config/worker`

| Field | Written by | Notes |
|---|---|---|
| `trigger_id` | orchestrator / worker | Id of the scheduled task "Internship Research Worker" (the page falls back to `list_triggers` by name) |
| `trigger_name` | worker | `Internship Research Worker` |
| `schedule_text` | worker | Human text, e.g. "Every day at 07:40 IST, and on demand" |
| `state` | worker | `idle` or `running` |
| `current_run_id` | worker | While running |
| `last_run_started_at` / `last_run_at` | worker | Start and finish timestamps |
| `last_run_status` | worker | `succeeded`, `partial`, `failed`, `nothing_to_do` |
| `last_run_summary` | worker | One line |
| `next_run_hint` / `next_run_at` | worker | Human text and optional timestamp |
| `heartbeat_at` | worker | Updated at each queue-item progress write |
| `last_maintenance_at` | worker | Last daily maintenance pass |
| `last_fire_requested_at` | page | When the user pressed "Research now" |
| `updated_at` | both | |
