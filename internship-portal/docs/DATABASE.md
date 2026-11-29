# Internship Portal: Database Design

Status: authoritative for the backend models (`backend/app/models/`) and for the Excel export column order.
Related docs: [ARCHITECTURE.md](ARCHITECTURE.md), [API.md](API.md), [RESEARCH_ENGINE.md](RESEARCH_ENGINE.md).

---

## 1. Engine, dialects and conventions

| Topic | Decision |
|---|---|
| ORM | SQLAlchemy 2.x, declarative `DeclarativeBase` with `Mapped[]` / `mapped_column()` typing. |
| Default database | SQLite file `internship-portal/data/portal.db`. The backend creates the `data/` directory on startup if it is missing. |
| Alternative | Postgres / Supabase via `DATABASE_URL` (e.g. `postgresql+psycopg://user:pass@host:5432/db`). Driver: `psycopg[binary]` (optional extra). |
| Schema creation | `Base.metadata.create_all(engine)` on startup (MVP). No Alembic in the MVP; Alembic is a Phase 3 item. Changing a column after data exists means deleting `portal.db` during development. |
| SQLite pragmas | On every new connection (SQLAlchemy `connect` event): `PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA synchronous=NORMAL;`. Engine arg `connect_args={"check_same_thread": False}`. |
| Sessions | `sessionmaker(bind=engine, expire_on_commit=False)`. API requests use a `get_db()` dependency (one session per request). The worker opens its own session per job step (short transactions; see RESEARCH_ENGINE.md §10). |
| Primary keys | `Integer` autoincrement `id` on every table. |
| Display IDs | Computed, never stored: companies `CMP-{id:06d}`, contacts `CON-{id:06d}`, opportunities `OPP-{id:06d}`, jobs `JOB-{id:06d}`. Used in the API (`display_id`) and in Excel ("Company ID", "Contact ID"). |
| Timestamps | Custom `UTCDateTime` TypeDecorator over `DateTime(timezone=True)`. It always writes aware UTC datetimes and attaches `tzinfo=UTC` on read, because SQLite returns naive values. All `created_at` / `updated_at` columns use `default=utcnow`. `updated_at` also uses `onupdate=utcnow`. |
| Calendar dates | `Date` (deadlines, follow-up dates). "Today" is computed in `APP_TIMEZONE` (default `Asia/Kolkata`). |
| Enums | Python `enum.StrEnum` classes in `backend/app/models/enums.py`, mapped with `sa.Enum(E, native_enum=False, create_constraint=True, length=40, values_callable=lambda e: [m.value for m in e], validate_strings=True)`. This stores the lowercase **value** (e.g. `currently_open`) as VARCHAR with a CHECK constraint on both SQLite and Postgres. |
| Lists / objects | `sa.JSON` (TEXT on SQLite, JSON on Postgres). JSON list columns are `nullable=False, default=list`. Never store `null` in them; always store `[]`. |
| Money / cost | `Numeric(10, 4)` for USD cost estimates. |
| Partial unique indexes | `Index(name, col, unique=True, sqlite_where=<cond>, postgresql_where=<cond>)`. Both dialects support them. |
| Polymorphic references | `record_sources`, `field_changes` and `research_job_results` point at `(entity_type, entity_id)` with no FK. The service layer deletes `record_sources` and `field_changes` rows when it deletes an entity (`services/records.py::delete_entity`). `research_job_results` rows are kept (they hold a label snapshot). |
| Text length | `String(n)` lengths below are enforced by the service layer, which truncates and appends `…` before writing, because SQLite does not enforce them. |
| No seed data | No migration, startup hook or script may insert rows. A fresh database has every table empty. |

---

## 2. Enumerations (canonical values)

The API, the frontend `types.ts` / `labels.ts` and the Excel export all use these exact values and labels. Excel cells show the **label**.

### 2.1 Research input & jobs

| Enum | Value → Label |
|---|---|
| `InputType` | `linkedin_profile_url` → LinkedIn profile URL · `linkedin_job_url` → LinkedIn job URL · `linkedin_company_url` → LinkedIn company URL · `job_posting_url` → Job posting URL · `careers_page_url` → Careers page URL · `company_website` → Company website · `other_url` → Other URL · `company_name` → Company name · `person_name` → Person name · `role_title` → Job role title · `free_text` → Free text |
| `ClassificationMethod` | `rule` → Rule-based · `llm` → AI-classified |
| `ResearchMode` | `target` → Specific target · `discovery` → Role discovery |
| `JobOrigin` | `user` → Submitted · `queue` → Research queue · `rerun` → Re-research · `scheduled` → Scheduled *(Phase 5)* |
| `JobStatus` | `queued` → Queued · `running` → Running · `succeeded` → Completed · `partial` → Completed with warnings · `failed` → Failed · `cancelled` → Cancelled |
| `JobStep` | `queued` → Waiting in queue · `classify` → Classifying input · `research_company` → Researching company & openings · `structure_company` → Structuring company findings · `save_company` → Saving company & openings · `research_people` → Finding relevant people · `structure_people` → Structuring people findings · `save_people` → Saving contacts · `prioritize` → Scoring & prioritising · `queue_similar` → Queueing similar companies · `finalize` → Finishing up |
| `EventLevel` | `info` · `warning` · `error` |
| `QueueStatus` | `pending` → Pending · `queued` → Job queued · `done` → Done · `dismissed` → Dismissed |
| `ResultAction` | `created` → New · `updated` → Updated · `unchanged` → Unchanged |

### 2.2 Companies

| Enum | Value → Label |
|---|---|
| `HiringStatus` | `actively_hiring_interns` → Actively hiring interns · `hiring_other_roles` → Hiring (other roles) · `no_relevant_openings` → No relevant openings found · `unknown` → Unknown |
| `IndiaPresence` | `india_office` → India office · `india_remote_or_covering` → Covers India / remote · `none_found` → No India presence found · `unknown` → Unknown |
| `ResearchDepth` | `full` → Full · `light` → Light (pending full research) |
| `Tristate` | `yes` → Yes · `no` → No · `unknown` → Unknown |

### 2.3 Opportunities

| Enum | Value → Label |
|---|---|
| `OpportunityDomain` | `investment_banking` → Investment Banking · `m_and_a` → M&A · `private_equity` → Private Equity · `venture_capital` → Venture Capital · `consulting` → Consulting · `strategy` → Strategy · `corporate_finance` → Corporate Finance · `equity_research` → Equity Research · `financial_advisory` → Financial Advisory · `transaction_advisory` → Transaction Advisory · `asset_management` → Asset Management · `other_finance` → Other Finance |
| `OpportunityStatus` | `currently_open` → Currently Open · `not_yet_open` → Applications Not Yet Open · `closed` → Closed · `unverified` → Unverified · `networking_only` → Networking Opportunity Only |
| `RoleFamily` | `target` → Target role · `adjacent` → Borderline (finance component) · `excluded` → Out of scope |
| `InternshipSeason` | `summer` → Summer · `winter` → Winter · `off_cycle` → Off-cycle · `rolling` → Rolling / year-round · `unspecified` → Unspecified |
| `Accessibility` | `india` → India · `international_accessible` → International (accessible) · `international_restricted` → International (restricted) |
| `ApplicationStatus` | `not_applied` → Not applied · `saved` → Saved · `applied` → Applied · `interviewing` → Interviewing · `offer` → Offer · `rejected` → Rejected · `withdrawn` → Withdrawn |

**Domain groups** (used by the Overview dashboard):

| Group key | Label | Domains |
|---|---|---|
| `finance` | Finance | `investment_banking`, `corporate_finance`, `equity_research`, `financial_advisory`, `asset_management`, `other_finance` |
| `m_and_a` | M&A | `m_and_a`, `transaction_advisory` |
| `private_equity` | PE / VC | `private_equity`, `venture_capital` |
| `consulting` | Consulting | `consulting` |
| `strategy` | Strategy | `strategy` |

### 2.4 Contacts

| Enum | Value → Label |
|---|---|
| `VerificationStatus` | `verified` → Verified · `public_unverified` → Publicly listed but unverified · `estimated` → Estimated · `not_available` → Not available |
| `RoleCategory` | `investment_banking` → Investment Banking · `m_and_a` → M&A · `private_equity` → Private Equity · `venture_capital` → Venture Capital · `consulting` → Consulting · `strategy` → Strategy / Corp Dev · `corporate_finance` → Corporate Finance / FP&A · `investment_management` → Investment / Asset Management · `equity_research` → Equity Research · `talent_acquisition` → Talent Acquisition / HR · `leadership` → Leadership / Founder · `other` → Other |
| `Seniority` | `analyst` → Analyst · `associate` → Associate · `manager` → Manager / Consultant · `vp` → VP / Senior Manager · `director` → Director / Principal · `partner` → Partner / MD · `founder` → Founder / CXO · `hr_ta` → HR / Talent Acquisition · `other` → Other |
| `Confidence` | `high` → High · `medium` → Medium · `low` → Low |
| `OutreachPriority` | `high` → High · `medium` → Medium · `low` → Low |
| `OutreachStatus` | `not_contacted` → Not contacted · `planned` → Planned · `contacted` → Contacted · `replied` → Replied · `meeting_scheduled` → Meeting scheduled · `not_interested` → Not interested · `do_not_contact` → Do not contact |

What each `VerificationStatus` means (enforced in code; see RESEARCH_ENGINE.md §8):

| Status | Rule |
|---|---|
| `verified` | The exact address appears verbatim in text retrieved during research, **and** the source page is on the company's own registrable domain (or the email's own domain). Example: an official team page. |
| `public_unverified` | The exact address appears verbatim in retrieved text from any other public source, such as a conference page, news or a directory. |
| `estimated` | No published address for this person. Built from the company email pattern, which a real published address at the same domain proves. `email_pattern` and `email_source_url` (the URL of the pattern evidence) must be set. |
| `not_available` | Nothing found. `professional_email` is `NULL`. |

### 2.5 Outreach (schema exists in MVP; Gmail automation in Phase 4)

| Enum | Value → Label |
|---|---|
| `EmailStatus` | `draft` → Draft · `approved` → Approved · `sent` → Sent · `replied` → Replied · `no_response` → No response · `bounced` → Bounced · `declined` → Declined · `opted_out` → Opted out |
| `RelationshipStatus` | `cold` → Cold · `contacted` → Contacted · `engaged` → Engaged · `warm` → Warm · `referral_offered` → Referral offered · `closed` → Closed |
| `MessageDirection` | `outbound` · `inbound` |
| `MessageKind` | `initial` → Initial email · `follow_up_1` → Follow-up 1 · `follow_up_2` → Follow-up 2 · `reply` → Reply · `note` → Note |
| `MessageStatus` | `draft` · `approved` · `sent` · `received` · `logged` |

### 2.6 Provenance & history

| Enum | Values |
|---|---|
| `EntityType` | `company` · `contact` · `opportunity` |
| `ChangeSource` | `research` · `user` · `system` |
| `SourceType` | `official_site` → Official site · `careers_page` → Careers page · `job_board` → Job board · `news` → News · `linkedin_search_result` → LinkedIn (search result) · `directory` → Directory · `filing` → Filing / regulator · `user_input` → User input · `other` → Other |
| `ActivityKind` | `job_submitted` · `job_started` · `job_finished` · `job_cancelled` · `job_requeued` · `queue_item_added` · `queue_item_run` · `queue_item_dismissed` · `record_updated` · `record_deleted` · `export_generated` · `outreach_logged` |

---

## 3. Tables

Legend: **N** = nullable. "Default" applies to both ORM and DB. FK actions are `ON DELETE …`.

### 3.1 `companies`

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `name` | String(255) | no | | Official name (display). |
| `normalized_name` | String(255) | no | | `normalize_company_name(name)` (§4.1). |
| `domain` | String(255) | yes | | Registrable domain of `website`, e.g. `examplecapital.in` (§4.2). `NULL` if unknown or if the website is a job board, ATS or social site. |
| `website` | String(500) | yes | | Official website URL. |
| `linkedin_url` | String(500) | yes | | Company LinkedIn page. Only set when the URL appeared in search results. |
| `industry` | String(255) | yes | | Free text, e.g. "Investment Banking & Advisory". |
| `company_size` | String(100) | yes | | Free text, e.g. "51–200 employees". |
| `headquarters` | String(255) | yes | | "City, Country". |
| `office_locations` | JSON list[str] | no | `[]` | India offices first. |
| `description` | Text | yes | | 2–4 sentences. |
| `core_business` | Text | yes | | |
| `relevant_departments` | JSON list[str] | no | `[]` | Teams relevant to the target domains. |
| `finance_divisions` | JSON list[str] | no | `[]` | Finance / consulting / strategy divisions. |
| `india_presence` | Enum `IndiaPresence` | no | `unknown` | |
| `hiring_status` | Enum `HiringStatus` | no | `unknown` | |
| `internship_availability` | Text | yes | | Human summary, e.g. "Summer analyst programme (applications open until 2027-01-15); off-cycle not advertised". |
| `runs_internship_program` | Enum `Tristate` | no | `unknown` | |
| `careers_url` | String(1000) | yes | | |
| `recent_announcements` | JSON list[obj] | no | `[]` | `[{"title": str, "date": "YYYY-MM-DD" \| "", "url": str}]`, max 5. |
| `recruitment_updates` | JSON list[obj] | no | `[]` | Same shape, max 5. |
| `domain_fit_score` | Integer | yes | | 0–10, from Claude (rubric in ARCHITECTURE.md §7). |
| `domain_fit_explanation` | Text | yes | | |
| `priority_score` | Integer | yes | | 0–10, computed (RESEARCH_ENGINE.md §9.3). |
| `priority_explanation` | Text | yes | | |
| `outreach_strategy` | Text | yes | | Company-level strategy from the people stage. |
| `research_notes` | Text | yes | | AI research notes (Excel "Research Notes"). |
| `notes` | Text | yes | | The user's private notes. Research never writes this field. |
| `research_depth` | Enum `ResearchDepth` | no | `light` | Becomes `full` after a job runs both the company and people stages for it. |
| `discovered_from_company_id` | Integer FK `companies.id` | yes | | `SET NULL`. Set for similar companies. |
| `discovered_by_job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. The job that created the row. |
| `locked_fields` | JSON list[str] | no | `[]` | Field names the user edited. Research merges skip them (§5). |
| `first_researched_at` | UTCDateTime | yes | | Set when research creates the row (Excel "Research Date"). |
| `last_researched_at` | UTCDateTime | yes | | Last time a job touched the row. |
| `created_at` | UTCDateTime | no | now | |
| `updated_at` | UTCDateTime | no | now | onupdate now (Excel "Last Updated"). |

Indexes and constraints:

| Name | Definition |
|---|---|
| `uq_companies_domain` | UNIQUE (`domain`) WHERE `domain IS NOT NULL` |
| `ix_companies_normalized_name` | (`normalized_name`), not unique (§4.4 explains why) |
| `ix_companies_priority` | (`priority_score`) |
| `ix_companies_hiring_status` | (`hiring_status`) |
| `ix_companies_industry` | (`industry`) |
| `ck_companies_priority_range` | CHECK (`priority_score IS NULL OR priority_score BETWEEN 0 AND 10`) |
| `ck_companies_fit_range` | CHECK (`domain_fit_score IS NULL OR domain_fit_score BETWEEN 0 AND 10`) |

Relationships: `contacts`, `opportunities` and `queue_items` use `cascade="all, delete-orphan", passive_deletes=True`.

### 3.2 `contacts`

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `company_id` | Integer FK `companies.id` | no | | `CASCADE`. |
| `full_name` | String(200) | no | | |
| `normalized_name` | String(200) | no | | `normalize_person_name()` (§4.1). |
| `designation` | String(255) | yes | | Current title. |
| `department` | String(255) | yes | | Team / practice, free text. |
| `role_category` | Enum `RoleCategory` | no | `other` | Used by filters. |
| `seniority` | Enum `Seniority` | no | `other` | |
| `location` | String(255) | yes | | |
| `linkedin_url` | String(500) | yes | | Canonical form `https://www.linkedin.com/in/{slug}`. |
| `linkedin_slug` | String(200) | yes | | Lowercase slug. The dedupe key. |
| `professional_email` | String(320) | yes | | |
| `email_status` | Enum `VerificationStatus` | no | `not_available` | Excel "Email Verification Status". |
| `email_source_url` | String(1000) | yes | | Where the address was seen. For `estimated`, the URL of the pattern evidence. |
| `email_pattern` | String(100) | yes | | e.g. `{first}.{last}@examplecapital.in`. Required when `estimated`. |
| `phone` | String(50) | yes | | Public business number only. |
| `phone_status` | Enum `VerificationStatus` | no | `not_available` | `estimated` is never allowed for phones. |
| `phone_source_url` | String(1000) | yes | | |
| `other_contacts` | JSON list[obj] | no | `[]` | `[{"label": str, "value": str, "url": str}]`, e.g. a personal website or X profile. |
| `background` | Text | yes | | Professional background summary (Excel "Professional Background"). |
| `previous_experience` | JSON list[str] | no | `[]` | |
| `education` | JSON list[str] | no | `[]` | |
| `why_relevant` | Text | yes | | |
| `recruitment_relevance` | Text | yes | | |
| `outreach_approach` | Text | yes | | Recommended approach for this person. |
| `relevance_score` | Integer | yes | | 0–10. |
| `relevance_explanation` | Text | yes | | |
| `role_current_confidence` | Enum `Confidence` | no | `medium` | |
| `recommended_rank` | Integer | yes | | 1–3 for the company's top-3 contacts, else `NULL` (RESEARCH_ENGINE.md §9.4). |
| `outreach_priority` | Enum `OutreachPriority` | no | `low` | Derived (RESEARCH_ENGINE.md §9.4). |
| `outreach_status` | Enum `OutreachStatus` | no | `not_contacted` | User-owned. |
| `last_contacted_on` | Date | yes | | User-owned (Phase 4: synced from Gmail). |
| `next_follow_up_on` | Date | yes | | User-owned (Phase 4: automated). |
| `is_submitted_input` | Boolean | no | `false` | True if the user submitted this person. |
| `source_url` | String(1000) | no | | Primary evidence that the person holds the role. Required. |
| `last_verified_at` | UTCDateTime | no | | Last job that re-confirmed the person with a valid source. |
| `discovered_by_job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. |
| `notes` | Text | yes | | User notes. |
| `locked_fields` | JSON list[str] | no | `[]` | |
| `created_at` / `updated_at` | UTCDateTime | no | now | |

Indexes and constraints:

| Name | Definition |
|---|---|
| `uq_contacts_linkedin_slug` | UNIQUE (`linkedin_slug`) WHERE `linkedin_slug IS NOT NULL` |
| `ix_contacts_company_name` | (`company_id`, `normalized_name`), not unique (§4.4) |
| `ix_contacts_company` | (`company_id`) |
| `ix_contacts_relevance` | (`relevance_score`) |
| `ix_contacts_outreach_status` | (`outreach_status`) |
| `ix_contacts_email_status` | (`email_status`) |
| `ck_contacts_relevance_range` | CHECK (`relevance_score IS NULL OR relevance_score BETWEEN 0 AND 10`) |
| `ck_contacts_rank_range` | CHECK (`recommended_rank IS NULL OR recommended_rank BETWEEN 1 AND 3`) |
| `ck_contacts_estimated_has_pattern` | CHECK (`email_status <> 'estimated' OR (email_pattern IS NOT NULL AND email_source_url IS NOT NULL)`) |
| `ck_contacts_email_presence` | CHECK (`(email_status = 'not_available') = (professional_email IS NULL)`) |

### 3.3 `opportunities`

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `company_id` | Integer FK `companies.id` | no | | `CASCADE`. |
| `title` | String(300) | no | | |
| `normalized_title` | String(300) | no | | `normalize_title()` (§4.1). |
| `domain` | Enum `OpportunityDomain` | no | | |
| `role_family` | Enum `RoleFamily` | no | `target` | |
| `description` | Text | yes | | JD summary, ≤ 4,000 chars. |
| `qualifications` | Text | yes | | |
| `required_skills` | JSON list[str] | no | `[]` | |
| `preferred_education` | Text | yes | | |
| `location` | String(255) | yes | | |
| `duration` | String(100) | yes | | e.g. "8–10 weeks". |
| `stipend` | String(150) | yes | | Free text as published, e.g. "₹60,000/month", "Unpaid", "Not disclosed". |
| `deadline` | Date | yes | | Exact deadline only. |
| `deadline_text` | String(100) | yes | | Non-exact timing, e.g. "Rolling", "Mid-January". |
| `application_url` | String(1000) | yes | | |
| `application_url_key` | String(1000) | yes | | `normalize_url(application_url)`, only if the URL is **posting-specific** (§4.3). The dedupe key. |
| `status` | Enum `OpportunityStatus` | no | `unverified` | Excel "Hiring Status". |
| `status_evidence` | Text | yes | | The quote or sentence that justifies the status. |
| `season` | Enum `InternshipSeason` | no | `unspecified` | |
| `accessibility` | Enum `Accessibility` | no | `india` | |
| `relevance_score` | Integer | yes | | 0–10. |
| `relevance_explanation` | Text | yes | | |
| `shortlisted` | Boolean | no | `false` | `relevance_score >= 5` unless the user locked the field. Rows with `false` are hidden by default in the UI and in Excel. |
| `application_status` | Enum `ApplicationStatus` | no | `not_applied` | User-owned. |
| `source_url` | String(1000) | no | | Primary evidence. |
| `last_checked_at` | UTCDateTime | no | | Last time a job **confirmed** the status (Excel "Last Verified Date"). |
| `discovered_by_job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. |
| `notes` | Text | yes | | User notes. |
| `locked_fields` | JSON list[str] | no | `[]` | |
| `created_at` / `updated_at` | UTCDateTime | no | now | |

Indexes and constraints:

| Name | Definition |
|---|---|
| `uq_opportunities_app_url_key` | UNIQUE (`application_url_key`) WHERE `application_url_key IS NOT NULL` |
| `ix_opportunities_company_title` | (`company_id`, `normalized_title`), not unique |
| `ix_opportunities_status` | (`status`) |
| `ix_opportunities_domain` | (`domain`) |
| `ix_opportunities_deadline` | (`deadline`) |
| `ix_opportunities_shortlisted_rel` | (`shortlisted`, `relevance_score`) |
| `ck_opportunities_relevance_range` | CHECK (`relevance_score IS NULL OR relevance_score BETWEEN 0 AND 10`) |

"Stale" (computed in the API, not stored): `status = 'currently_open' AND last_checked_at < now − 30 days`.

### 3.4 `record_sources` (provenance per record and field)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `entity_type` | Enum `EntityType` | no | | |
| `entity_id` | Integer | no | | |
| `field` | String(64) | no | `"*"` | `*` = evidence that the record exists. Otherwise the field the source supports (`website`, `professional_email`, `email_pattern`, `phone`, `status`, `linkedin_url`, …). |
| `url` | String(1000) | no | | Normalized URL (§4.3). |
| `title` | String(500) | yes | | |
| `source_type` | Enum `SourceType` | no | `other` | Classified at save time (RESEARCH_ENGINE.md §6.3). |
| `snippet` | Text | yes | | ≤ 500 chars: the cited or quoted text that supports the field. |
| `page_age` | String(64) | yes | | As reported by web search, e.g. "March 3, 2026". |
| `retrieved_at` | UTCDateTime | no | | When the job saw it. |
| `job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. |
| `created_at` | UTCDateTime | no | now | |

Constraints: `uq_record_sources` UNIQUE (`entity_type`, `entity_id`, `field`, `url`). Index `ix_record_sources_entity` (`entity_type`, `entity_id`). On re-research, an existing row with the same unique key gets `retrieved_at`, `snippet` and `job_id` refreshed.

### 3.5 `field_changes` (field-level history)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `entity_type` | Enum `EntityType` | no | | |
| `entity_id` | Integer | no | | |
| `field` | String(64) | no | | Column name. |
| `old_value` | JSON | yes | | JSON-encoded previous value. `null` if previously empty. |
| `new_value` | JSON | yes | | |
| `change_source` | Enum `ChangeSource` | no | | `research`, `user` (PATCH) or `system` (recomputed scores and ranks). |
| `job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. |
| `changed_at` | UTCDateTime | no | now | |

Index `ix_field_changes_entity` (`entity_type`, `entity_id`, `changed_at`).

Tracked fields: every business column of `companies`, `contacts` and `opportunities`. Excluded: `id`, `normalized_*`, `*_key`, `linkedin_slug`, `locked_fields`, `created_at`, `updated_at`, `last_researched_at`, `last_verified_at`, `last_checked_at`, `first_researched_at`. Row creation is **not** written field by field. One row with `field="*"`, `old_value=null` and `new_value="created"` is written instead.

### 3.6 `research_jobs` (persistent queue + research history)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `batch_id` | String(36) | no | | UUID4 shared by all lines of one submission. |
| `input_text` | Text | no | | The raw line (trimmed, ≤ 2,000 chars). |
| `normalized_input` | String(1000) | no | | Lowercased and whitespace-collapsed. URLs use `normalize_url`. Used to reject duplicate active jobs. |
| `input_type` | Enum `InputType` | no | | Rule-based at submission; may be refined by the LLM in step `classify`. |
| `classification_method` | Enum `ClassificationMethod` | no | `rule` | |
| `classification` | JSON obj | no | `{}` | `{"company_name","person_name","role_title","location_hint","url","linkedin_slug","linkedin_job_id","name_guess","confidence","explanation"}`. Strings may be `""`. |
| `mode` | Enum `ResearchMode` | no | `target` | `discovery` for `role_title` / `free_text` inputs that name no company. |
| `origin` | Enum `JobOrigin` | no | `user` | |
| `target_company_id` | Integer FK `companies.id` | yes | | `SET NULL`. Set for re-research and queue runs. |
| `queue_item_id` | Integer FK `research_queue.id` | yes | | `SET NULL`. |
| `status` | Enum `JobStatus` | no | `queued` | |
| `current_step` | Enum `JobStep` | no | `queued` | |
| `progress_percent` | Integer | no | `0` | 0–100. |
| `current_message` | String(500) | yes | | Latest human-readable progress line. |
| `attempts` | Integer | no | `0` | Incremented on each claim. |
| `cancel_requested` | Boolean | no | `false` | |
| `worker_id` | String(64) | yes | | `"{hostname}:{pid}:{thread}"`. |
| `summary` | Text | yes | | AI research summary (Excel "Research Summary"). |
| `pending_tasks` | JSON list[str] | no | `[]` | |
| `warnings` | JSON list[str] | no | `[]` | Validation drops, budget stops and similar. |
| `error_code` | String(64) | yes | | See RESEARCH_ENGINE.md §11 (job error codes). |
| `error_message` | Text | yes | | |
| `report_company` | Text | yes | | Raw Markdown report from stage `research_company`. |
| `report_people` | Text | yes | | Raw Markdown report from stage `research_people`. |
| `ledger` | JSON list[obj] | no | `[]` | Source ledger without full page text: `[{"id":"S1","url","title","kinds":[...],"source_type","page_age","retrieved_at","snippets":[...]}]`. |
| `companies_found` | Integer | no | `0` | Companies created or updated. |
| `contacts_found` | Integer | no | `0` | |
| `opportunities_found` | Integer | no | `0` | |
| `model` | String(64) | yes | | Main model used. |
| `input_tokens` | BigInteger | no | `0` | Summed over every API call in the job. |
| `output_tokens` | BigInteger | no | `0` | |
| `cache_creation_input_tokens` | BigInteger | no | `0` | |
| `cache_read_input_tokens` | BigInteger | no | `0` | |
| `web_search_requests` | Integer | no | `0` | From `usage.server_tool_use.web_search_requests`. |
| `web_fetch_requests` | Integer | no | `0` | From `usage.server_tool_use.web_fetch_requests`. |
| `estimated_cost_usd` | Numeric(10,4) | yes | | RESEARCH_ENGINE.md §12.3. |
| `created_at` | UTCDateTime | no | now | Excel "Research Date". |
| `started_at` | UTCDateTime | yes | | First claim. |
| `finished_at` | UTCDateTime | yes | | |
| `heartbeat_at` | UTCDateTime | yes | | Updated at every progress write. |
| `updated_at` | UTCDateTime | no | now | |

Indexes: `ix_jobs_status_created` (`status`, `created_at`), `ix_jobs_batch` (`batch_id`), `ix_jobs_target_company` (`target_company_id`), `ix_jobs_normalized_input` (`normalized_input`), `ix_jobs_created` (`created_at`).
CHECK: `progress_percent BETWEEN 0 AND 100`.

### 3.7 `research_job_events` (step log for UI polling)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | Monotonic. The frontend polls with `after_id`. |
| `job_id` | Integer FK `research_jobs.id` | no | | `CASCADE`. |
| `level` | Enum `EventLevel` | no | `info` | |
| `step` | Enum `JobStep` | no | | |
| `message` | String(1000) | no | | e.g. "Searched: \"Example Capital careers internship\"", "Fetched https://…/careers". |
| `progress_percent` | Integer | yes | | |
| `created_at` | UTCDateTime | no | now | |

Index `ix_job_events_job` (`job_id`, `id`). Cap: at most 300 events per job. Further `info` events are dropped; `warning` and `error` events are always kept.

### 3.8 `research_job_results` (job → entities it touched)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `job_id` | Integer FK `research_jobs.id` | no | | `CASCADE`. |
| `entity_type` | Enum `EntityType` | no | | |
| `entity_id` | Integer | no | | Not an FK. The row survives entity deletion. |
| `action` | Enum `ResultAction` | no | | |
| `entity_label` | String(500) | no | | Snapshot: company → name; contact → "Full Name (Company)"; opportunity → "Title — Company". |
| `created_at` | UTCDateTime | no | now | |

Constraint `uq_job_results` UNIQUE (`job_id`, `entity_type`, `entity_id`).

### 3.9 `research_queue` (pending research for similar / light companies)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `company_id` | Integer FK `companies.id` | no | | `CASCADE`. |
| `input_text` | String(1000) | no | | What a job will receive: the website if known, else the name. |
| `reason` | Text | yes | | e.g. "Similar to Example Capital: mid-market M&A boutique with a Mumbai office". |
| `suggested_by_job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. |
| `status` | Enum `QueueStatus` | no | `pending` | |
| `job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. Set when "Run now" creates a job. |
| `created_at` / `updated_at` | UTCDateTime | no | now | |

Constraints: `uq_queue_company_active` UNIQUE (`company_id`) WHERE `status IN ('pending','queued')`. Index `ix_queue_status_created` (`status`, `created_at`).
Lifecycle: `pending` → (Run now) `queued` → (job finishes `succeeded`/`partial`) `done`. If the job finishes `failed`/`cancelled`, the item goes back to `pending` with `job_id` kept. `pending` → (Dismiss) `dismissed`. Queue items are **never** run automatically in the MVP.

### 3.10 `activity_log` (Automation Centre activity feed)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `kind` | Enum `ActivityKind` | no | | |
| `message` | String(1000) | no | | Human-readable. |
| `entity_type` | Enum `EntityType` | yes | | |
| `entity_id` | Integer | yes | | |
| `job_id` | Integer FK `research_jobs.id` | yes | | `SET NULL`. |
| `created_at` | UTCDateTime | no | now | |

Index `ix_activity_created` (`created_at`).

### 3.11 `outreach_threads` (Email Outreach Tracker rows)

MVP: manual logging only (API.md §9). Phase 4: Gmail drafts, approved sends and reply monitoring write the same rows.

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `contact_id` | Integer FK `contacts.id` | no | | `CASCADE`. |
| `email_address` | String(320) | yes | | Defaults to the contact's `professional_email` at creation. |
| `subject` | String(500) | yes | | |
| `initial_sent_on` | Date | yes | | |
| `email_status` | Enum `EmailStatus` | no | `draft` | |
| `follow_up_count` | Integer | no | `0` | 0–2. |
| `first_follow_up_on` | Date | yes | | |
| `second_follow_up_on` | Date | yes | | |
| `last_reply_on` | Date | yes | | Excel "Last Reply". |
| `next_action` | String(300) | yes | | e.g. "Send follow-up 1". |
| `next_action_due_on` | Date | yes | | |
| `relationship_status` | Enum `RelationshipStatus` | no | `cold` | |
| `gmail_thread_id` | String(128) | yes | | Phase 4. |
| `created_at` / `updated_at` | UTCDateTime | no | now | |

Indexes: `ix_threads_contact` (`contact_id`), `ix_threads_status` (`email_status`), `uq_threads_gmail_thread` UNIQUE (`gmail_thread_id`) WHERE NOT NULL.

### 3.12 `outreach_messages` (Communication History)

| Column | Type | N | Default | Notes |
|---|---|---|---|---|
| `id` | Integer PK | | auto | |
| `thread_id` | Integer FK `outreach_threads.id` | no | | `CASCADE`. |
| `direction` | Enum `MessageDirection` | no | | Derived from `kind`: `reply` → inbound; all others → outbound. |
| `kind` | Enum `MessageKind` | no | | |
| `status` | Enum `MessageStatus` | no | | Manual log: outbound → `sent`, inbound → `received`, note → `logged`. |
| `subject` | String(500) | yes | | |
| `body` | Text | yes | | |
| `occurred_at` | UTCDateTime | no | | When it was sent or received. |
| `approved_at` | UTCDateTime | yes | | Phase 4 (explicit approval before send). |
| `gmail_message_id` | String(128) | yes | | Phase 4. |
| `gmail_draft_id` | String(128) | yes | | Phase 4. |
| `created_at` | UTCDateTime | no | now | |

Indexes: `ix_messages_thread` (`thread_id`, `occurred_at`), `uq_messages_gmail_id` UNIQUE (`gmail_message_id`) WHERE NOT NULL.

Thread and contact side effects of logging a message are listed in API.md §9.4.

### 3.13 Later-phase tables (do NOT create in the MVP)

| Table | Phase | Purpose / key columns |
|---|---|---|
| `oauth_credentials` | 4 | `provider` (`google`), `scopes`, `encrypted_refresh_token` (Fernet with `TOKEN_ENCRYPTION_KEY`), `account_email`, `connected_at`. |
| `email_templates` | 4 | `name`, `subject_template`, `body_template`, `kind`. |
| `research_schedules` | 5 | `company_id` (nullable = all full companies), `cadence` (`daily`/`weekly`), `enabled`, `paused_at`, `next_run_at`, `last_run_at`, `max_jobs_per_run`. Scheduled jobs use `origin='scheduled'`. |
| `sheets_sync_state` | 6 | `spreadsheet_id`, `sheet_name`, `last_synced_at`, `last_row_hash` (JSON), `last_error`. |
| `users` + `owner_id` columns | 6 | Multi-user via Supabase Auth. Adds `owner_id UUID` to every business table. |

---

## 4. Normalization and dedupe keys

All functions live in `backend/app/services/normalize.py` and are pure, so they are easy to unit-test.

### 4.1 Names and titles

| Function | Algorithm |
|---|---|
| `normalize_company_name(s)` | NFKD → drop combining marks → lowercase → `&` → ` and ` → replace every char not in `[a-z0-9 ]` with a space → collapse spaces → repeatedly strip one trailing legal-suffix token sequence from this list (longest first): `private limited`, `pvt ltd`, `pvt`, `limited`, `ltd`, `llp`, `llc`, `inc`, `incorporated`, `corp`, `corporation`, `plc`, `co`, `company`, `gmbh`, `ag`, `sa`, `bv`, `pte`, `pty`, `the` (leading only) → trim. Example: "Example Capital Advisors Pvt. Ltd." → `example capital advisors`. Do **not** strip geographic words such as "india". |
| `normalize_person_name(s)` | NFKD → drop combining marks → lowercase → strip honorifics at start (`mr`, `ms`, `mrs`, `dr`, `ca`, `cfa`) and credentials at end (`cfa`, `ca`, `frm`, `mba`, `cpa`, `acca`, `phd`) → remove chars not in `[a-z ]` → collapse spaces → trim. |
| `normalize_title(s)` | Lowercase → remove 4-digit years `20\d\d` → `internship`/`interns` → `intern` → `&` → `and` → `m and a` stays `m and a` → strip chars not in `[a-z0-9 ]` → collapse spaces → trim. Example: "Summer Internship 2027 – M&A Analyst" → `summer intern m and a analyst`. |

### 4.2 Domains

`registrable_domain(url_or_host)`:
1. Parse with `urllib.parse`. If there is no scheme, prepend `https://`. Lowercase the host, strip `www.` and any port.
2. Compute the registrable domain with `tldextract.TLDExtract(suffix_list_urls=())`, which uses the **bundled snapshot and makes no network call**, then `f"{ext.domain}.{ext.suffix}"`.
3. Return `None` if the result is in `NON_COMPANY_DOMAINS`. These are job boards, ATS, social and aggregator sites: `linkedin.com`, `lnkd.in`, `naukri.com`, `indeed.com`, `glassdoor.com`, `glassdoor.co.in`, `internshala.com`, `unstop.com`, `wellfound.com`, `angel.co`, `instahyre.com`, `iimjobs.com`, `hirist.tech`, `foundit.in`, `cutshort.io`, `apna.co`, `greenhouse.io`, `lever.co`, `myworkdayjobs.com`, `workday.com`, `smartrecruiters.com`, `ashbyhq.com`, `icims.com`, `taleo.net`, `successfactors.com`, `breezy.hr`, `zohorecruit.com`, `zohorecruit.in`, `freshteam.com`, `keka.com`, `darwinbox.in`, `google.com`, `facebook.com`, `x.com`, `twitter.com`, `instagram.com`, `youtube.com`, `medium.com`, `crunchbase.com`, `tracxn.com`, `wikipedia.org`.

### 4.3 URLs

`normalize_url(url)`:
1. Require scheme `http`/`https`. Anything else, such as `javascript:` or `mailto:`, gives `None`.
2. Lowercase scheme and host, strip `www.`, drop the default port, drop the fragment.
3. Remove query params whose lowercase key is in `{utm_source, utm_medium, utm_campaign, utm_term, utm_content, gclid, fbclid, ref, refid, trk, trackingid, src, source, lipi, origin}`. Sort the remaining params.
4. Strip a trailing `/` (except for the root path).
5. LinkedIn canonical forms: `/in/{slug}` → `https://linkedin.com/in/{slug}` (lowercase slug, no query). Old-style `/pub/{name}/{a}/{b}/{c}` keeps its whole identity: slug `pub/{name}/{a}/{b}/{c}` → `https://linkedin.com/pub/{name}/{a}/{b}/{c}` (namesakes stay apart; `/pub/dir/…` is a directory, not a profile). `/jobs/view/{anything-}{id}` or `?currentJobId={id}` → `https://linkedin.com/jobs/view/{id}`.

The canonical **stored** `contacts.linkedin_url` is `https://www.linkedin.com/in/{slug}` (with `www.`, for clickability). The normalized form is used only for comparison.

`is_posting_specific(url, company)` returns True when **all** hold:
- The path is not `/` or empty.
- `normalize_url(url) != normalize_url(company.careers_url)`.
- The path does not end in a generic listing segment (`/careers`, `/jobs`, `/openings`, `/internships`, `/opportunities`, `/join-us`, `/students`, `/early-careers`).
- Either the path or query contains a digit run of ≥ 4 or a slug segment with ≥ 3 hyphens, or the host is a known job-board/ATS host (§4.2 list).

Only posting-specific URLs become `opportunities.application_url_key`.

### 4.4 Dedupe / match rules (used by `services/dedupe.py`)

**Company match** (first rule that matches wins):
1. The job has `target_company_id` (re-research or queue run): match that id.
2. Incoming `domain` is not null and a company has the same `domain`: match.
3. A company has the same `normalized_name` **and** (its `domain` is null **or** incoming `domain` is null): match. If incoming has a domain and the match has none, set it.
4. Otherwise create a new company. Same normalized name with a **different** non-null domain counts as a different company. This is why `normalized_name` is not unique.

**Contact match** (scoped to the matched company, except rule 1):
1. Incoming `linkedin_slug` is not null and a contact has the same slug: match if it is in the same company, or — across companies — only if the names also match (equal `normalized_name`, or same first and last token). A cross-company match updates `company_id` (a job change), records it in `field_changes` and adds a job warning. A slug owned by a differently named contact is not a match: the incoming person is matched/created without the LinkedIn URL and a warning names the existing owner.
2. A contact in the same company has the same `normalized_name` **and** (no `linkedin_slug` on either side, **or** equal slugs): match.
3. Otherwise create. Two people with the same name and **different** slugs stay separate.

**Opportunity match** (scoped to the matched company):
1. Incoming `application_url_key` is not null and an opportunity has the same key: match.
2. Same company and same `normalized_title`, and if both sides have an `application_url_key`, the keys are equal: match.
3. Otherwise create.

**Within-job dedupe**: before matching against the DB, merge duplicate entities inside one job's extraction with the same keys. Keep the entity with more valid source IDs and union its list fields.

---

## 5. Update / merge rules (re-research never destroys known data)

`services/merge.py::merge_entity(existing, incoming, job_id) -> ResultAction`:

| Rule | Behaviour |
|---|---|
| Empty incoming | `None`, `""`, `[]` and enum `unknown` never overwrite an existing value. |
| Locked fields | Fields in `existing.locked_fields` are skipped entirely. Derived fields are not recomputed while their parent is locked: company `normalized_name` (← `name`) and `domain` (← `website`), contact `normalized_name` (← `full_name`) and `linkedin_slug` (← `linkedin_url`), opportunity `normalized_title` (← `title`) and `application_url_key` (← `application_url`). Editing a company's website locks `domain` too. |
| User-owned fields | `notes`, `outreach_status`, `last_contacted_on`, `next_follow_up_on` and `application_status` are never written by research. |
| Scalars / text | A non-empty incoming value that differs replaces the existing one. One `field_changes` row (`research`) is written. |
| JSON lists | Ordered union with case-insensitive, whitespace-trimmed dedupe. Existing items come first, then new ones. Capped at 30 items (5 for `recent_announcements` / `recruitment_updates`, newest first by `date`). A change row is written only if the list grew. |
| Weak vs strong status | Opportunity `status`: an incoming `unverified` never replaces an existing confirmed status (`currently_open`, `not_yet_open`, `closed`, `networking_only`). Company `hiring_status`: an incoming `unknown` is ignored; instead, after each save the stored value is reconciled against saved evidence (RESEARCH_ENGINE.md F6) and set back to `unknown` (system change row) when nothing supports it any more, unless locked. `last_checked_at` updates only when incoming status ≠ `unverified`. |
| Deadline passed | After merge, if `status='currently_open'` and `deadline < today` (APP_TIMEZONE), set `status='closed'` (`system` change). |
| Email | Rank `verified`=4 > `public_unverified`=3 > `estimated`=2 > `not_available`=1. Incoming replaces existing only if incoming rank ≥ existing rank. If ranks are equal and addresses differ, keep the existing one and add a job warning ("Conflicting email for X; kept existing"). Phone follows the same rules (no `estimated`). |
| Scores | `relevance_score`, `domain_fit_score` and their explanations are overwritten by each new research (unless locked). `priority_score`, `recommended_rank`, `outreach_priority` and `shortlisted` are recomputed after every merge (`system` change rows) unless locked. |
| Research depth | `light` → `full` only. Never downgraded. |
| Timestamps | `last_researched_at` (company) and `last_verified_at` (contact) are set to now for every entity the job touched with valid evidence. |
| Sources | Insert `record_sources` rows (upsert on the unique key). |
| Result row | Write `research_job_results` with `created` / `updated` (any field changed) / `unchanged`. |

User edits (PATCH) write `field_changes` with `change_source='user'`. Research-written fields edited by the user are added to `locked_fields`. Clients can remove locks with `unlock_fields` (API.md).

---

## 6. Excel workbook mapping (exact column order)

Builder: `backend/app/services/sheet_rows.py` produces `SheetData(name, headers, rows, column_specs)` for each sheet. `services/export_excel.py` renders it with openpyxl. Phase 6 Google Sheets sync reuses `sheet_rows.py` unchanged, so column order has **one** source of truth.

File name: `internship-portal-{YYYYMMDD-HHMM}.xlsx` (APP_TIMEZONE). Sheet names are exactly as below, in this order. There are no extra sheets.

Formatting applied to **every** sheet:
- Header row: bold white text (`FFFFFF`) on fill `1F3864`, centre/wrap alignment, height 30.
- `ws.freeze_panes = "A2"`. `ws.auto_filter.ref` covers `A1:{last_col}{max(last_row, 1)}`.
- Column widths as listed. Text columns with width ≥ 40 use `wrap_text=True`, vertical top.
- Dates are written as Python `date` objects with `number_format = "yyyy-mm-dd"`. Datetimes are converted to **naive** APP_TIMEZONE local time with `number_format = "yyyy-mm-dd hh:mm"`. openpyxl rejects tz-aware datetimes.
- Hyperlink cells: `cell.value = url`, `cell.hyperlink = url`, `cell.style = "Hyperlink"`. Only `http(s)://` and `mailto:` targets are allowed. Anything else is written as plain text.
- List values are joined with `"; "`.
- Empty values are written as empty cells, never "None" or "null".
- **Formula-injection guard**: for every string cell whose value starts with `=`, `+`, `-` or `@`, set `cell.data_type = "s"` after assignment, because openpyxl otherwise stores it as a formula.
- Strip characters matched by `openpyxl.cell.cell.ILLEGAL_CHARACTERS_RE`. Truncate to 32,000 chars.
- Conditional formatting is applied over each score/status column range `X2:X{last_row}` (skipped when there are no data rows):

| Rule set | Condition → Fill |
|---|---|
| `SCORE` (0–10 ints) | `CellIsRule('between', ['9','10'])` → `C6EFCE` · `between 7–8` → `E2F0D9` · `between 5–6` → `FFEB9C` · `between 0–4` → `FFC7CE` |
| `VERIFICATION` | `FormulaRule` with formula `$X2="Verified"` → `C6EFCE` · `"Publicly listed but unverified"` → `FFEB9C` · `"Estimated"` → `FCE4D6` · `"Not available"` → `EDEDED` |
| `OPP_STATUS` | `"Currently Open"` → `C6EFCE` · `"Applications Not Yet Open"` → `DDEBF7` · `"Unverified"` → `FFEB9C` · `"Networking Opportunity Only"` → `E4DFEC` · `"Closed"` → `EDEDED` |
| `JOB_STATUS` | `"Completed"` → `C6EFCE` · `"Completed with warnings"` → `FFEB9C` · `"Failed"` → `FFC7CE` · `"Cancelled"` → `EDEDED` |
| `OUTREACH` | `"Replied"`/`"Meeting scheduled"` → `C6EFCE` · `"Contacted"` → `DDEBF7` · `"Not interested"`/`"Do not contact"` → `EDEDED` |

Export query parameter `include_unshortlisted` (default `false`) controls sheet 3 only.

### 6.1 Sheet 1: `Companies Database`

Rows: all companies, sorted by `priority_score` DESC NULLS LAST, then `name`.

| # | Header | Source | Format | Width |
|---|---|---|---|---|
| A | Company ID | `CMP-{id:06d}` | text | 12 |
| B | Company Name | `name` | text | 30 |
| C | Official Website | `website` | hyperlink | 32 |
| D | Industry | `industry` | text | 24 |
| E | Company Description | `description` | wrap | 60 |
| F | Headquarters | `headquarters` | text | 22 |
| G | Office Locations | `office_locations` joined | wrap | 30 |
| H | Relevant Departments | `relevant_departments` + `finance_divisions` (union) joined | wrap | 36 |
| I | Hiring Status | label of `hiring_status` | text | 24 |
| J | Internship Availability | `internship_availability` | wrap | 40 |
| K | Careers Page | `careers_url` | hyperlink | 32 |
| L | Research Date | `first_researched_at` (fallback `created_at`) | date | 14 |
| M | Last Updated | `updated_at` | date | 14 |
| N | Priority Score | `priority_score` | int, `SCORE` | 10 |
| O | Research Notes | `research_notes`. If `research_depth='light'`, prefix "[Light research — full research pending] ". If `notes`, append "\n\nMy notes: {notes}". | wrap | 60 |

### 6.2 Sheet 2: `People and Contacts`

Rows: all contacts, sorted by company priority DESC NULLS LAST, then company name, then `recommended_rank` ASC NULLS LAST, then `relevance_score` DESC.

| # | Header | Source | Format | Width |
|---|---|---|---|---|
| A | Contact ID | `CON-{id:06d}` | text | 12 |
| B | Full Name | `full_name` | text | 24 |
| C | Company | company `name` | text | 26 |
| D | Designation | `designation` | text | 28 |
| E | Department | `department` | text | 22 |
| F | LinkedIn URL | `linkedin_url` | hyperlink | 36 |
| G | Professional Email | `professional_email` | hyperlink `mailto:` | 30 |
| H | Contact Number | `phone` | text | 18 |
| I | Email Verification Status | label of `email_status` | text, `VERIFICATION` | 26 |
| J | Professional Background | `background`. If `previous_experience` or `education` exist, append "\nExperience: …" / "\nEducation: …" | wrap | 50 |
| K | Location | `location` | text | 20 |
| L | Relevance Score | `relevance_score` | int, `SCORE` | 10 |
| M | Outreach Priority | label of `outreach_priority`, plus " (Top {rank})" if `recommended_rank` | text | 16 |
| N | Outreach Status | label of `outreach_status` | text, `OUTREACH` | 18 |
| O | Last Contacted | `last_contacted_on` | date | 14 |
| P | Next Follow-up Date | `next_follow_up_on` | date | 16 |
| Q | Source URL | `source_url` | hyperlink | 36 |

### 6.3 Sheet 3: `Internship Opportunities`

Rows: `shortlisted = true` (all rows if `include_unshortlisted=true`), sorted by status order (`currently_open`, `not_yet_open`, `unverified`, `networking_only`, `closed`), then `deadline` ASC NULLS LAST, then `relevance_score` DESC.

| # | Header | Source | Format | Width |
|---|---|---|---|---|
| A | Company | company `name` | text | 26 |
| B | Internship Title | `title` | text | 32 |
| C | Domain | label of `domain` | text | 20 |
| D | Job Description | `description` | wrap | 60 |
| E | Required Skills | `required_skills` joined | wrap | 36 |
| F | Qualifications | `qualifications`. If `preferred_education`, append "\nPreferred education: …" | wrap | 40 |
| G | Location | `location` | text | 20 |
| H | Duration | `duration` | text | 14 |
| I | Stipend | `stipend` | text | 16 |
| J | Application Deadline | `deadline` as a date if set, else `deadline_text` as text | date / text | 18 |
| K | Application Link | `application_url` | hyperlink | 36 |
| L | Hiring Status | label of `status` | text, `OPP_STATUS` | 24 |
| M | Relevance Score | `relevance_score` | int, `SCORE` | 10 |
| N | Last Verified Date | `last_checked_at` | date | 16 |

### 6.4 Sheet 4: `Email Outreach Tracker`

Rows: all `outreach_threads`, sorted by `updated_at` DESC. A header-only sheet is valid (empty state).

| # | Header | Source | Format | Width |
|---|---|---|---|---|
| A | Contact Name | contact `full_name` | text | 24 |
| B | Company | company `name` | text | 26 |
| C | Designation | contact `designation` | text | 26 |
| D | Email Address | `email_address` | hyperlink `mailto:` | 30 |
| E | Email Subject | `subject` | wrap | 40 |
| F | Initial Email Date | `initial_sent_on` | date | 14 |
| G | Email Status | label of `email_status` | text | 14 |
| H | Follow-up Count | `follow_up_count` | int | 10 |
| I | First Follow-up Date | `first_follow_up_on` | date | 16 |
| J | Second Follow-up Date | `second_follow_up_on` | date | 16 |
| K | Last Reply | `last_reply_on` | date | 14 |
| L | Next Action | `next_action`, plus " (due YYYY-MM-DD)" if `next_action_due_on` | wrap | 30 |
| M | Relationship Status | label of `relationship_status` | text | 18 |
| N | Communication History | Messages ordered by `occurred_at`. One line each: `"{YYYY-MM-DD} {OUT\|IN\|NOTE} {kind label}: {subject or first 80 chars of body}"`, joined with "\n" | wrap | 60 |

### 6.5 Sheet 5: `Research History`

Rows: all `research_jobs`, sorted by `created_at` DESC.

| # | Header | Source | Format | Width |
|---|---|---|---|---|
| A | Input Provided | `input_text` | wrap | 40 |
| B | Input Type | label of `input_type` | text | 20 |
| C | Research Date | `created_at` | datetime | 18 |
| D | Companies Discovered | `research_job_results` (company) labels joined; "" if none | wrap | 36 |
| E | Contacts Discovered | contact labels joined | wrap | 40 |
| F | Opportunities Found | opportunity labels joined | wrap | 40 |
| G | Research Summary | `summary`; if `failed`, `"Failed: {error_message}"` | wrap | 60 |
| H | Pending Tasks | `pending_tasks` as `"• item"` lines | wrap | 40 |
| I | Research Status | label of `status` | text, `JOB_STATUS` | 22 |

---

## 7. Data deletion and privacy

- `DELETE` on a company cascades to its contacts, opportunities, queue items and their outreach threads/messages (DB FKs). The service then deletes `record_sources` and `field_changes` rows for every deleted entity id and writes one `activity_log` row (`record_deleted`).
- Contacts with `outreach_status='do_not_contact'` are kept, so they are not re-added as new. Phase 4 automation must never email them.
- Only professional, publicly listed information is stored (RESEARCH_ENGINE.md §3). There are no personal mobile numbers or home addresses, and no data from contact-data brokers.
