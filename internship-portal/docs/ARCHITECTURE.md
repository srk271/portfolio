# Internship Portal: Architecture

Status: authoritative system design. Read this first, then [DATABASE.md](DATABASE.md), [API.md](API.md) and [RESEARCH_ENGINE.md](RESEARCH_ENGINE.md).
Audience: one backend engineer and one frontend engineer building **in parallel**. The API contract (API.md) and the DB schema (DATABASE.md) are frozen for the MVP. Change them only by editing the docs first.

---

## 1. What the system is

A **single-user, local web app** for a student in India who wants internships in **Finance, Investment Banking and private markets, Consulting and Strategy**. The student pastes one or more inputs (company names, LinkedIn profile or job URLs, job posting URLs, careers pages, person names, role titles, free text). For each input, a background research job:

1. classifies the input (rules first, cheap LLM fallback),
2. researches the company and its current internships with Claude's **server-side `web_search` and `web_fetch` tools**,
3. finds 2–5 relevant professionals plus the submitted person, with public contact info only,
4. validates every fact against the sources actually retrieved (anti-fabrication),
5. scores companies, contacts and internships, dedupes and merges them into the database,
6. queues 2–5 similar companies for optional later research.

The dashboard lets the student browse, filter, edit outreach status and export a formatted 5-sheet Excel workbook. Gmail outreach automation, scheduled re-research and Google Sheets sync are later phases. Their schema and hooks are designed now (§9).

### 1.1 Fixed technical decisions

| Area | Decision |
|---|---|
| Backend | Python 3.13, FastAPI, SQLAlchemy 2.x ORM, Pydantic v2, pydantic-settings, uvicorn |
| Database | SQLite at `internship-portal/data/portal.db` by default. Postgres/Supabase via `DATABASE_URL`. `create_all` on startup (MVP) |
| Background jobs | In-process worker thread(s) plus a persistent `research_jobs` queue table. Interrupted `running` jobs are re-queued on startup. The UI polls progress. |
| AI / web research | Anthropic Python SDK (`anthropic` 2.x, pinned `anthropic==2.14.0`). Claude `claude-sonnet-5-5` (env `CLAUDE_MODEL`) with server tools `web_search_20260209` and `web_fetch_20260209`. `claude-haiku-5-5` (env `CLAUDE_FAST_MODEL`) for ambiguous-input classification. The only credential is `ANTHROPIC_API_KEY`. The container reaches only `api.anthropic.com`; the backend never fetches web pages itself. |
| Excel | openpyxl: styled headers, frozen header row, autofilter, widths, hyperlinks, date formats, conditional colours |
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, React Router, TanStack Query. Built to `frontend/dist` and served by FastAPI at `/` (API under `/api`, SPA fallback). Dev: Vite proxy to `:8000` |
| Auth | Optional. `PORTAL_PASSWORD` → signed session cookie. Disabled when unset. The server binds `127.0.0.1` by default and refuses a non-loopback `HOST` without `PORTAL_PASSWORD` unless `ALLOW_INSECURE_LAN=1`. Supabase Auth in Phase 6 |
| Data policy | **No seed, demo or fake data anywhere.** Explicit empty states. Mocked Claude responses exist only inside `backend/tests/`. |
| Missing API key | The app runs normally. Research endpoints return `503 anthropic_not_configured` with setup instructions. Settings shows "not configured". |

---

## 2. Component diagram

```mermaid
flowchart TB
  subgraph Browser
    SPA["React SPA<br/>(Vite build in frontend/dist)<br/>TanStack Query polling"]
  end

  subgraph Backend["FastAPI process (uvicorn --workers 1)"]
    direction TB
    STATIC["Static files + SPA fallback<br/>GET /*"]
    AUTH["Auth middleware<br/>(signed cookie, optional)"]
    API["REST routers /api/*<br/>research · companies · contacts ·<br/>opportunities · outreach · automation ·<br/>dashboard · settings · export"]
    SVC["Services<br/>normalize · dedupe · merge · scoring ·<br/>jobs · outreach · sheet_rows · export_excel"]
    WORKER["ResearchWorker thread(s)<br/>claim → run pipeline → heartbeat"]
    ENGINE["Research engine<br/>classifier · stage_runner · ledger ·<br/>validate · pipeline"]
    GW["ClaudeGateway<br/>(anthropic SDK)"]
    HOOKS["Later-phase hooks<br/>integrations/gmail.py (P4)<br/>services/sync.py + google_sheets.py (P6)"]
  end

  DB[("SQLite data/portal.db<br/>or Postgres/Supabase")]
  ANTH["api.anthropic.com<br/>Messages API<br/>+ server-side web_search / web_fetch"]
  WEB["Public web<br/>(fetched by Anthropic, not by us)"]

  SPA -- "fetch /api (JSON, cookie)" --> AUTH --> API
  SPA -- "GET / , /assets/*" --> STATIC
  API --> SVC --> DB
  API -- "create job + notify()" --> DB
  WORKER -- "claim queued job" --> DB
  WORKER --> ENGINE --> GW --> ANTH --> WEB
  ENGINE --> SVC
  API -. "Phase 4/6" .-> HOOKS
```

Key properties:
- The **API never calls Claude synchronously.** Every Claude call happens in the worker, so requests stay fast and the job survives page reloads.
- The **database is the queue.** A job is a row, progress is columns plus event rows, and polling reads them.
- `ClaudeGateway` is the only module that imports `anthropic`. Tests swap it for a fake.

---

## 3. Module layout (exact file trees)

Create everything under `/home/user/portfolio/internship-portal/`. Do **not** modify files in the repo root (`/home/user/portfolio/index.html`, `script.js`, `style.css`, `Images/`), which are an unrelated portfolio site.

### 3.1 Top level

```
internship-portal/
├── .env.example            # every env var from §9 with defaults/comments; NO real secrets
├── .gitignore              # data/, .env, backend/.venv/, **/__pycache__/, frontend/node_modules/, frontend/dist/
├── data/                   # created at runtime (portal.db, portal.db-wal, .session_secret); gitignored
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE.md
│   ├── API.md
│   └── RESEARCH_ENGINE.md
├── backend/
└── frontend/
```

### 3.2 Backend

```
backend/
├── pyproject.toml                 # see §3.4
├── app/
│   ├── __init__.py                # __version__ = "0.1.0"
│   ├── main.py                    # create_app(); lifespan: ensure data dir → create_all → recover jobs → start worker; routers; error handlers; static + SPA fallback
│   ├── config.py                  # Settings(BaseSettings); PORTAL_ROOT = Path(__file__).resolve().parents[2]; env_file = PORTAL_ROOT/".env"; get_settings() (lru_cache)
│   ├── db.py                      # engine (SQLite pragmas), SessionLocal, Base, get_db(), UTCDateTime TypeDecorator, utcnow()
│   ├── logging_config.py          # stdout logging, LOG_LEVEL
│   ├── errors.py                  # ApiError(status, code, message, details) + handlers → {"error": {...}}
│   ├── security.py                # session cookie (itsdangerous), require_auth dependency, session secret bootstrap
│   ├── models/
│   │   ├── __init__.py            # imports every model so create_all sees them
│   │   ├── enums.py               # all StrEnums from DATABASE.md §2
│   │   ├── labels.py              # value → label dicts (identical to frontend labels.ts)
│   │   ├── company.py             # Company
│   │   ├── contact.py             # Contact
│   │   ├── opportunity.py         # Opportunity
│   │   ├── provenance.py          # RecordSource, FieldChange
│   │   ├── research.py            # ResearchJob, ResearchJobEvent, ResearchJobResult, ResearchQueueItem
│   │   ├── activity.py            # ActivityLog
│   │   └── outreach.py            # OutreachThread, OutreachMessage
│   ├── schemas/                   # Pydantic response/request models = API.md §3, field for field
│   │   ├── __init__.py
│   │   ├── common.py              # Paginated[T] (generic), CompanyRef, ContactRef, SourceRef, FieldChangeOut, FacetValue
│   │   ├── companies.py
│   │   ├── contacts.py
│   │   ├── opportunities.py
│   │   ├── research.py
│   │   ├── automation.py
│   │   ├── outreach.py
│   │   ├── dashboard.py
│   │   └── settings.py
│   ├── api/
│   │   ├── __init__.py            # api_router = APIRouter(prefix="/api"); includes all routers; auth dependency on protected ones
│   │   ├── deps.py                # get_db, PageParams, parse_sort(allowed), parse_multi(enum), today_local()
│   │   ├── health.py              # /health
│   │   ├── auth.py                # /auth/status, /auth/login, /auth/logout
│   │   ├── settings.py            # /settings
│   │   ├── dashboard.py           # /dashboard/overview
│   │   ├── research.py            # /research/classify, /research/jobs...
│   │   ├── companies.py
│   │   ├── contacts.py
│   │   ├── opportunities.py
│   │   ├── outreach.py
│   │   ├── automation.py
│   │   └── export.py              # /export/xlsx
│   ├── services/
│   │   ├── __init__.py
│   │   ├── normalize.py           # DATABASE.md §4.1–4.3
│   │   ├── dedupe.py              # DATABASE.md §4.4
│   │   ├── merge.py               # DATABASE.md §5 (merge_entity, apply_user_update, history)
│   │   ├── records.py             # upsert_sources, add_job_result, delete_entity
│   │   ├── scoring.py             # RESEARCH_ENGINE.md §9
│   │   ├── queries.py             # filter/sort/paginate builders for list endpoints
│   │   ├── serializers.py         # ORM → schema conversion (display_id, counts, is_stale, days_until_deadline)
│   │   ├── dashboard.py           # overview aggregates
│   │   ├── jobs.py                # submission rules (API.md §6), retry, cancel, daily limits
│   │   ├── activity.py            # log_activity(kind, message, ...)
│   │   ├── outreach.py            # log_message() state machine (API.md §9.4); reused by Gmail in Phase 4
│   │   ├── sheet_rows.py          # build_sheets(session, include_unshortlisted) -> list[SheetData]; single source of column order
│   │   ├── export_excel.py        # render_workbook(sheets) -> bytes (openpyxl)
│   │   └── sync.py                # Phase 6 hook: class SyncTarget(Protocol): push(sheets) ; NullSyncTarget
│   ├── integrations/
│   │   ├── __init__.py
│   │   ├── gmail.py               # Phase 4 hook: is_connected() -> False; GmailClient protocol (create_draft, send, list_replies)
│   │   └── google_sheets.py       # Phase 6 hook: is_connected() -> False
│   ├── research/
│   │   ├── __init__.py
│   │   ├── client.py              # ClaudeGateway protocol, AnthropicGateway
│   │   ├── classifier.py          # classify_rule(), classify_llm()
│   │   ├── prompts.py             # CLASSIFIER_SYSTEM, RESEARCH_COMPANY_SYSTEM, RESEARCH_PEOPLE_SYSTEM, STRUCTURE_COMPANY_SYSTEM, STRUCTURE_PEOPLE_SYSTEM (verbatim) + user-message builders
│   │   ├── schemas.py             # CLASSIFICATION_SCHEMA, COMPANY_EXTRACTION_SCHEMA, PEOPLE_EXTRACTION_SCHEMA + Pydantic mirrors
│   │   ├── tools.py               # build_web_tools()
│   │   ├── source_types.py        # NEWS/FILING/DIRECTORY/JOB_BOARD domain lists, classify_source()
│   │   ├── ledger.py              # SourceLedger: ingest(), annotate(), render(), evidence_text()
│   │   ├── stage_runner.py        # run_research_stage() incl. pause_turn loop
│   │   ├── validate.py            # V1–V17
│   │   ├── pipeline.py            # run_job(): steps classify → finalize
│   │   ├── context.py             # JobContext: progress writes, events, usage, budgets, checkpoint(), warnings
│   │   ├── pricing.py             # PRICES table, estimate_cost()
│   │   └── errors.py              # ModelRefusal, JobCancelled, BudgetExhausted, TargetNotIdentified, OutputInvalid
│   └── worker/
│       ├── __init__.py
│       ├── worker.py              # ResearchWorker(start/stop/notify/is_alive), claim_next_job()
│       └── recovery.py            # recover_interrupted_jobs()
└── tests/
    ├── conftest.py                # tmp SQLite per test, WORKER_ENABLED=false, TestClient, FakeGateway fixture
    ├── fakes.py                   # FakeGateway
    ├── fixtures/claude/           # synthetic JSON responses (tests only)
    ├── test_classifier.py
    ├── test_normalize.py
    ├── test_ledger.py
    ├── test_validate.py
    ├── test_merge_dedupe.py
    ├── test_scoring.py
    ├── test_pipeline.py
    ├── test_worker.py
    ├── test_api_research.py
    ├── test_api_records.py
    ├── test_api_outreach.py
    └── test_export.py
```

### 3.3 Frontend

```
frontend/
├── package.json                   # see §3.4
├── index.html
├── vite.config.ts                 # react plugin; server.proxy {"/api": "http://127.0.0.1:8000"}; build.outDir "dist"
├── tsconfig.json                  # strict: true
├── tsconfig.node.json
├── postcss.config.js
├── tailwind.config.js             # content: ["./index.html", "./src/**/*.{ts,tsx}"]
└── src/
    ├── main.tsx                   # QueryClientProvider + BrowserRouter + <App/>
    ├── App.tsx                    # route table (§5), <AuthGate>, <AppLayout>
    ├── index.css                  # @tailwind base/components/utilities
    ├── api/
    │   ├── types.ts               # VERBATIM copy of API.md §3
    │   ├── labels.ts              # VERBATIM copy of API.md §3.1
    │   ├── client.ts              # apiFetch<T>(path, init), ApiError, toQuery(params)
    │   ├── queryKeys.ts
    │   └── hooks/
    │       ├── useAuth.ts
    │       ├── useSettings.ts
    │       ├── useOverview.ts
    │       ├── useResearch.ts     # useClassify, useCreateJobs, useJobs, useJob (polling), useCancelJob, useRetryJob
    │       ├── useCompanies.ts    # list, facets, detail, patch, delete, history, reResearch
    │       ├── useContacts.ts
    │       ├── useOpportunities.ts
    │       ├── useOutreach.ts
    │       └── useAutomation.ts   # queue, runQueueItem, dismissQueueItem, activity
    ├── lib/
    │   ├── format.ts              # formatDate, formatDateTime, relativeTime, formatCost
    │   └── useUrlState.ts         # filters/sort/page <-> URLSearchParams
    ├── components/
    │   ├── layout/   AppLayout.tsx  Sidebar.tsx  TopBar.tsx  AuthGate.tsx
    │   ├── common/   Card.tsx  StatTile.tsx  DataTable.tsx  Pagination.tsx  SortableHeader.tsx  SearchInput.tsx
    │   │             FilterSelect.tsx  MultiSelect.tsx  EmptyState.tsx  ErrorBanner.tsx  LoadingState.tsx
    │   │             ScoreBadge.tsx  StatusBadge.tsx  VerificationBadge.tsx  ExternalLink.tsx  SourceList.tsx
    │   │             HistoryTable.tsx  ConfirmDialog.tsx  ProgressBar.tsx  Drawer.tsx  NotConfiguredBanner.tsx
    │   ├── research/      ResearchInputBox.tsx  ClassificationPreview.tsx  JobCard.tsx  JobEventsTimeline.tsx
    │   │                  JobResults.tsx  JobUsage.tsx  MarkdownBlock.tsx
    │   ├── companies/     CompanyFilters.tsx  CompanyTable.tsx  TopContactsCard.tsx  OutreachStrategyCard.tsx  CompanyEditForm.tsx
    │   ├── contacts/      ContactFilters.tsx  ContactTable.tsx  OutreachStatusSelect.tsx  ContactEditForm.tsx
    │   ├── opportunities/ OpportunityFilters.tsx  OpportunityTable.tsx  DeadlineBadge.tsx
    │   ├── outreach/      ThreadTable.tsx  ThreadDetail.tsx  LogOutreachForm.tsx  GmailConnectPanel.tsx
    │   └── automation/    QueueTable.tsx  ActivityLog.tsx  SchedulingPreview.tsx
    └── pages/
        ├── OverviewPage.tsx         ├── ResearchPage.tsx          ├── ResearchJobPage.tsx
        ├── CompaniesPage.tsx        ├── CompanyDetailPage.tsx
        ├── PeoplePage.tsx           ├── ContactDetailPage.tsx
        ├── InternshipsPage.tsx      ├── InternshipDetailPage.tsx
        ├── OutreachPage.tsx         ├── AutomationPage.tsx        ├── SettingsPage.tsx
        ├── LoginPage.tsx            └── NotFoundPage.tsx
```

`MarkdownBlock` renders the raw research reports. Render them as **plain preformatted text** (`whitespace-pre-wrap`), or with a Markdown library that does not render raw HTML. Never use `dangerouslySetInnerHTML`, because reports contain web-derived text.

### 3.4 Dependencies

`backend/requirements.txt` (exact pins installed by `start.sh`; `backend/pyproject.toml` declares the same packages with lower bounds, `requires-python = ">=3.13"`):

| Group | Packages |
|---|---|
| runtime | `fastapi==0.165.0`, `uvicorn==0.55.0`, `sqlalchemy==2.1.9`, `pydantic==2.14.4`, `pydantic-settings==2.16.3`, `anthropic==2.14.0` (built on `httpx2`), `openpyxl==3.1.5`, `itsdangerous==2.2.0`, `python-multipart==0.0.34`, `tldextract==5.4.0` |
| extra `postgres` | `psycopg[binary]>=3.2` |
| dev / tests | `pytest==9.2.0`, `httpx==0.29.0` (needed by FastAPI `TestClient`; independent of the `httpx2` that anthropic uses), `ruff` |

`frontend/package.json`: `react@^18.3.1`, `react-dom@^18.3.1`, `react-router@^7.18.7`, `@tanstack/react-query@^5.108.4`, `clsx@^2.1.1`, `lucide-react@^1.83.0`. Dev: `vite@^8.4.0`, `@vitejs/plugin-react@^6.3.0`, `typescript@~7.0.2`, `tailwindcss@^4.3.5` with `@tailwindcss/vite@^4.3.5` (no PostCSS config), `oxlint@^1.94.0`, `@types/react@^18.3.32`, `@types/react-dom@^18.3.7`, `@types/node@^26.6.6`. Scripts: `dev` (`vite`), `build` (`tsc -b && vite build`), `typecheck` (`tsc -b`), `lint` (`oxlint`), `preview`.

### 3.5 Running

| Mode | Commands |
|---|---|
| Backend dev | `cd internship-portal/backend && python3.13 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && uvicorn app.main:app --reload --port 8000` |
| Frontend dev | `cd internship-portal/frontend && npm install && npm run dev` → http://localhost:5173 (proxies `/api` to :8000) |
| Production-like | `./start.sh` (builds the frontend if needed, then `python -m app.serve`: binds `HOST`, default `127.0.0.1`, and `PORT`, default `8000`, with one uvicorn worker) → http://127.0.0.1:8000. Equivalent manual form: `cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1` |
| Tests | `cd backend && pytest` (no network; FakeGateway) |

---

## 4. Backend runtime design

### 4.1 Startup (`main.py` lifespan)
0. Bind safety: if the served address (`HOST`, or uvicorn's `--host`) is not loopback, `PORTAL_PASSWORD` is unset and `ALLOW_INSECURE_LAN` is not `1`, startup aborts with a clear error (`python -m app.serve`, used by `start.sh`, exits with code 2 before uvicorn starts).
1. `settings = get_settings()`. Create `PORTAL_ROOT/data/` if missing.
2. Build the engine. SQLite gets the pragmas from DATABASE.md §1. `Base.metadata.create_all(engine)`.
3. `recover_interrupted_jobs()`: `running` → `queued`, or `failed`/`interrupted` after `JOB_MAX_ATTEMPTS`.
4. If `WORKER_ENABLED`: `app.state.worker = ResearchWorker(...).start()`. While running, the worker force-fails any job that `run_job` returned or raised without a terminal write, and every `min(60 s, JOB_STALE_AFTER_SECONDS/4)` sweeps `running` jobs whose heartbeat is older than `JOB_STALE_AFTER_SECONDS` (and that no worker thread of this process is running): re-queued while `attempts < JOB_MAX_ATTEMPTS`, else `failed`/`interrupted`. Terminal-state writes (succeeded/partial/failed/cancelled) are retried with a short backoff on transient DB errors.
5. Log a one-line config summary: model names, key present yes/no, DB backend. **Never log secret values.**

On shutdown: `worker.stop()`.

### 4.2 Request pipeline
- `api_router` (prefix `/api`) includes all routers. Every router except `health` and `auth` depends on `require_auth`, which is a no-op when `PORTAL_PASSWORD` is unset.
- Exception handlers produce the error envelope (API.md §2) for `ApiError`, `HTTPException`, `RequestValidationError` and `Exception`.
- Body size limit of 256 KB, enforced by a small ASGI middleware: by `Content-Length`, and for bodies without one (chunked) by counting the streamed bytes. Either way the response is the `413 payload_too_large` envelope.
- After the API router, `GET /{full_path:path}` serves the SPA:
  - `full_path` starts with `api` → 404 JSON envelope.
  - An existing file inside `FRONTEND_DIST` (resolved path checked to stay inside the directory) → `FileResponse` (favicon, `/assets/*`; also mount `StaticFiles` at `/assets`).
  - Else `index.html` with `Cache-Control: no-cache`.
  - If `dist/index.html` is missing → a `503` HTML page: "Frontend not built. Run `npm run build` in internship-portal/frontend, or use the Vite dev server on :5173." The API keeps working.

### 4.3 Auth
- `PORTAL_PASSWORD` unset → auth disabled. `GET /api/auth/status` returns `{auth_enabled:false, authenticated:true}`.
- Set → `POST /api/auth/login` verifies with `hmac.compare_digest` and sets cookie `portal_session` = `URLSafeTimedSerializer(SESSION_SECRET, salt="portal-session").dumps({"v": 2, "pv": <password version>, "iat": <unix time>})`, where the password version is `HMAC-SHA256(SESSION_SECRET, PORTAL_PASSWORD)` (first 32 hex chars). Attributes: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age = SESSION_MAX_AGE_DAYS·86400`, `Secure` if `COOKIE_SECURE`. `require_auth` checks `loads(token, max_age=...)`, `v == 2`, the password version and `iat`. Changing `PORTAL_PASSWORD` (or `SESSION_SECRET`) therefore revokes every existing session; logout clears the cookie.
- Bind address: `start.sh` defaults to `HOST=127.0.0.1`. A non-loopback `HOST` (e.g. `0.0.0.0`) without `PORTAL_PASSWORD` is refused at startup unless `ALLOW_INSECURE_LAN=1` is set explicitly.
- `SESSION_SECRET` unset → generate `secrets.token_urlsafe(32)` once and persist it to `data/.session_secret` (mode 0600), so sessions survive restarts.
- Frontend `AuthGate` calls `/api/auth/status` on load. If `auth_enabled && !authenticated` → `/login`. Any `401` → `/login?next=…`.

### 4.4 Worker and job lifecycle

```mermaid
stateDiagram-v2
  [*] --> queued: POST /research/jobs · retry · re-research · queue run
  queued --> running: worker claims (atomic UPDATE … WHERE status='queued')
  queued --> cancelled: cancel
  running --> succeeded: finalize (no budget/failure warnings)
  running --> partial: finalize with warnings / stage B failed / budget hit
  running --> failed: error (see RESEARCH_ENGINE §11)
  running --> cancelled: cancel_requested seen at checkpoint
  running --> queued: server restart (attempts < 2)
  running --> failed: server restart (attempts ≥ 2) "interrupted"
  failed --> [*]
  partial --> [*]
  succeeded --> [*]
  cancelled --> [*]
```

Full worker design: RESEARCH_ENGINE.md §10.4.

---

## 5. Frontend design

### 5.1 Routes and navigation

The sidebar shows, in this order: Overview, Research Workspace, Companies, People, Internship Tracker, Email Outreach, Automation, Settings. The top bar shows the active-jobs indicator (`GET /api/research/jobs?status=queued,running&page_size=1`, polled every 5 s; shows "N running") and an **Export to Excel** button (`<a href="/api/export/xlsx" download>`).

| Path | Page | Data (API.md) | Purpose |
|---|---|---|---|
| `/` | OverviewPage | `GET /api/dashboard/overview` | Totals, domain counts, outreach stats, upcoming deadlines, top companies, recent jobs |
| `/research` | ResearchPage | `POST /research/classify`, `POST /research/jobs`, `GET /research/jobs` | Multi-input box, live classification preview, job cards with progress, research history |
| `/research/jobs/:id` | ResearchJobPage | `GET /research/jobs/{id}` (poll) | Timeline, results, summary, pending tasks, warnings, reports, sources (ledger), usage and cost |
| `/companies` | CompaniesPage | `GET /companies`, `/companies/facets` | Search, filters, sortable table |
| `/companies/:id` | CompanyDetailPage | `GET /companies/{id}`, `/history`, PATCH, DELETE, `POST …/research` | Profile, top-3 contacts, outreach strategy, opportunities, sources, similar companies, history |
| `/people` | PeoplePage | `GET /contacts`, `/contacts/facets`, PATCH | Search and filters. Inline-editable outreach status. Email plus verification badge. |
| `/people/:id` | ContactDetailPage | `GET /contacts/{id}`, `/history`, PATCH, DELETE | Full contact profile, sources, outreach approach, outreach threads |
| `/internships` | InternshipsPage | `GET /opportunities`, `/opportunities/facets`, PATCH | Domain and status filters, deadlines, links, application status |
| `/internships/:id` | InternshipDetailPage | `GET /opportunities/{id}`, `/history`, PATCH | Full JD, qualifications, skills, status evidence, sources |
| `/outreach` | OutreachPage | `/outreach/threads` (CRUD), `/messages`, `GET /settings` | Phase 4 structure: tracker table, manual logging, Gmail explanation |
| `/automation` | AutomationPage | `/automation/queue`, `/run`, `/dismiss`, `/automation/activity`, `GET /research/jobs` | Pending research queue with Run now, activity log, research history, scheduling preview (static) |
| `/settings` | SettingsPage | `GET /settings` | Integration status, models, limits, today's usage. Never shows secrets. |
| `/login` | LoginPage | `POST /auth/login` | Only reachable when auth is enabled |
| `*` | NotFoundPage | n/a | |

All list pages keep filters, sort and page in the URL query string (`useUrlState`), so back/forward and reload work.

### 5.2 Page specifications

**Overview**
- Stat tiles: Companies (full / light), Contacts, Verified emails (+ public, estimated), Active internships, Emails sent, Replies, Follow-ups pending (overdue in red).
- Domain tiles in the order Finance, M&A, PE / VC, Consulting, Strategy (`domain_groups`). Clicking one goes to `/internships?domain_group=<key>`.
- Lists: Upcoming deadlines (title, company, `DeadlineBadge`), Top companies (name, `ScoreBadge`, hiring status), Recent research jobs (input, status, time).
- `anthropic_configured=false` → `NotConfiguredBanner` at the top.
- Empty state, when the DB is empty: "No research yet. Paste a company name, LinkedIn URL or job link in the Research Workspace to get started." Show a button to `/research`. Tiles show 0.

**Research Workspace**
- Textarea with placeholder `One input per line, e.g. a company name, a LinkedIn profile or job URL, a job posting link, a careers page, a person's name, or a role like "M&A Analyst Intern"`. The placeholder text is the only example and is never pre-filled.
- Live `ClassificationPreview` table, debounced 400 ms: line number, text, detected type label, or "Ambiguous: AI will decide (company or person)".
- **Research** button. It is disabled when the box is empty, while the request is pending, or when `settings.anthropic.configured` is false (then show `NotConfiguredBanner`).
- After submit: show `skipped` lines with reasons, then one `JobCard` per job of the batch. Each card shows input, type, status badge, `ProgressBar` (`progress_percent`), `JOB_STEP_LABELS[current_step]`, `current_message`, Cancel (queued/running) and Retry (failed/partial/cancelled). When finished it also shows counts, the summary, warnings (collapsible), result chips linking to detail pages, and "View details" → `/research/jobs/:id`.
- Poll each active job with `GET /research/jobs/{id}` every 2 s.
- Below: a "Recent research" list (`GET /research/jobs?sort=-created_at`) with status filter. Empty: "No research jobs yet."

**Research job detail**: events timeline (level icon, step label, message, time), results grouped by type (`action` badge New/Updated, score), summary, pending tasks, warnings, `report_company` / `report_people` (plain text, collapsible), sources table (ledger: ID, kind, type, title, URL), usage (tokens, searches, fetches, estimated cost), classification (method, extracted fields).

**Companies**
- Filters: search; Industry (multi, from facets); Hiring status (multi); Research depth; India presence; Min priority (0–10 slider or select); "Has open internships" toggle.
- Columns: Name (link), Industry, HQ, Hiring status badge, Priority `ScoreBadge` (tooltip = `priority_explanation`), Contacts, Open internships, Depth badge, Last researched.
- Sort is via column headers, default priority desc.
- Empty: "No companies yet. Companies appear here after you run research." Filtered empty: "No companies match these filters."

**Company detail**
- Header: name, website link, priority badge plus explanation, hiring and India badges, depth badge. Actions: Re-research (`POST /companies/{id}/research`; shows the active job if one exists), Edit (`CompanyEditForm` → PATCH; lock icons on locked fields with an "unlock" action), Delete (`ConfirmDialog`).
- Sections: Profile (description, core business, size, HQ, offices, relevant departments, finance divisions, careers link, LinkedIn link); Internship availability; Top 3 recommended contacts (`TopContactsCard`: name, designation, relevance badge, email plus `VerificationBadge`, LinkedIn, outreach approach, outreach status select); Outreach strategy; Opportunities table (incl. hidden low-relevance ones, flagged "Below shortlist threshold"); All contacts; Recent announcements and recruitment updates (date, title, link); Sources (`SourceList` grouped by field); Similar companies (with queue status and a Run now link for pending items); Research notes and My notes (editable); History (`HistoryTable` from `/history`); Research jobs.
- `research_depth=light` → info banner: "Light record: discovered as a similar company. People and full profile not researched yet." With buttons Run research now / Re-research.

**People**
- Filters: search (name, designation, department, company, email); Role category (multi); Department (text); Email status (multi); Outreach status (multi); Outreach priority; Min relevance; "Top-3 only"; "Has email"; "Follow-up due".
- Columns: Name (link), Company (link), Designation, Department, LinkedIn icon link, Email (mailto) + `VerificationBadge`, Relevance badge, Priority (High/Med/Low; "Top N" chip), **Outreach status (inline `OutreachStatusSelect` → PATCH, optimistic update)**, Next follow-up (date input inline → PATCH).
- Empty: "No contacts yet. Contacts are discovered when a company is researched."
- `VerificationBadge` colours: Verified = green, Publicly listed but unverified = amber, Estimated = orange with the tooltip "Estimated from the company's email pattern — see source", Not available = gray.

**Contact detail**: profile (designation, department, location, seniority, role category, background, experience, education), contact block (email with badge, `email_source_url` link, `email_pattern` for estimated, phone, other contacts), why relevant, recruitment relevance, outreach approach, company outreach strategy, editable outreach fields (status, last contacted, next follow-up, notes), sources, outreach threads (link to `/outreach`), history, Edit/Delete.

**Internship Tracker**
- Filters: Domain group chips (Finance, M&A, PE / VC, Consulting, Strategy) plus a Domain multi-select (12); Status multi (default: all except Closed); Season; Application status; Deadline range; "Show hidden low-relevance roles" toggle (`shortlisted=all`); search.
- Columns: Title (link), Company, Domain, Status badge, Deadline (`DeadlineBadge`: red if ≤ 7 days, amber ≤ 21, gray if passed, `deadline_text` if no date), Location, Stipend, Relevance badge, Apply (external link), Application status (inline select → PATCH), Last checked (with a "stale" chip when `is_stale`).
- A row expands, or a detail page opens, to show the JD, qualifications, skills and status evidence.
- Empty: "No internships tracked yet. Internships are found when you research companies or job links." Filtered empty: "No internships match these filters." With a hint about hidden low-relevance roles.

**Email Outreach Centre** (Phase 4 structure; manual tracking works now)
- `GmailConnectPanel` (from `settings.integrations.gmail`): "Gmail not connected — coming in Phase 4". Explain the flow: connect Google account (OAuth) → AI drafts each email from the contact profile → you review and approve → the app sends via Gmail → it watches for replies → follow-up 1 after 5 days and follow-up 2 seven days later if there is no reply → it stops automatically on reply, decline or opt-out. A disabled "Connect Gmail" button.
- Tracker table (`/outreach/threads`) with the Excel sheet 4 columns. "Log outreach" (`LogOutreachForm`): pick a contact → create a thread → log an initial email, follow-up, reply or note. Shows the computed next action and due date.
- Empty: "No outreach logged yet. Log emails you send manually, or connect Gmail in Phase 4."

**Automation Centre**
- Pending research queue (`QueueTable`): company, reason, suggested by (link to job), created, **Run now** (disabled without an API key; shows the resulting job's progress) and **Dismiss**. Empty: "The research queue is empty. Similar companies found during research are added here so you can choose what to research next. Nothing runs automatically."
- Activity log (`ActivityLog`, paginated, kind filter). Empty: "No activity yet."
- Research history (`GET /research/jobs`, all statuses, filters by status/input type/date) with a link to export.
- `SchedulingPreview` (static, Phase 5): "Scheduled re-research (daily/weekly), with enable, pause and resume per company, arrives in Phase 5." No functional controls.

**Settings**
- Integration cards: Anthropic (Configured ✓ / Not configured ✗ + `setup_hint`), model in use, fast model, structuring model, web tool types, dynamic filtering, refusal fallback; Gmail (not connected, Phase 4); Google Sheets (not connected, Phase 6); Supabase Auth (Phase 6).
- Research limits, worker status (alive, concurrency), today's usage (jobs, estimated cost), auth enabled, database backend and location.
- Never display or request secret values. Settings are changed in `.env` and take effect on restart; say so on the page.

### 5.3 UI conventions
- Tailwind only. Neutral gray palette with one accent (indigo). Badges use the colour tones from API.md §3.1 (`scoreTone`).
- Every async view has loading (`LoadingState`), error (`ErrorBanner` with `error.message` and a Retry) and empty (`EmptyState`) states.
- All external links use `target="_blank" rel="noopener noreferrer"` via `ExternalLink`, which only renders `http(s)`/`mailto` URLs.
- Dates are shown as `DD MMM YYYY` (e.g. 28 Nov 2026) in the browser's locale. Datetimes use relative time with an absolute tooltip.
- Accessibility: labelled form controls, keyboard-operable selects and dialogs, and colour plus text in badges (never colour alone).

---

## 6. Data flow for one research job

```mermaid
sequenceDiagram
  autonumber
  participant U as Browser (Research page)
  participant A as FastAPI /api
  participant DB as Database
  participant W as Worker thread
  participant C as Claude API (Sonnet 5.5 + web_search/web_fetch)

  U->>A: POST /api/research/jobs {text}
  A->>A: key present? daily limits? rule-classify each line
  A->>DB: INSERT research_jobs (queued), activity job_submitted
  A-->>U: 202 {batch_id, jobs, skipped}
  A->>W: notify()
  loop every 2 s while queued/running
    U->>A: GET /api/research/jobs/{id}
    A->>DB: SELECT job + events + results
    A-->>U: status, progress_percent, current_message, events
  end
  W->>DB: claim (UPDATE … SET status='running' WHERE status='queued')
  opt rules ambiguous
    W->>C: classify (Haiku 5.5, JSON output, no tools)
  end
  W->>C: Stage A research (stream; web tools; pause_turn → resend)
  C-->>W: report A + tool results (search results, fetched pages, citations)
  W->>W: build source ledger S1..Sn, annotate report
  W->>C: structure_company (JSON schema, no tools)
  W->>W: validate (V1–V17), score opportunities
  W->>DB: TX: dedupe + merge company & opportunities, sources, history, job results
  W->>C: Stage B people research (web tools)
  W->>C: structure_people (JSON schema)
  W->>W: validate emails/LinkedIn/phones, score contacts
  W->>DB: TX: merge contacts, top-3, outreach priority
  W->>DB: company priority, similar companies (light) + research_queue rows
  W->>DB: finalize: summary, pending tasks, counts, usage, cost, status
  U->>A: next poll sees terminal status → invalidate lists
```

Progress messages come from `research_job_events` (one per search query, fetched URL, saved entity and warning) and the `current_message` column.

---

## 7. Scoring rubric (authoritative bands)

The structuring prompts embed these rubrics verbatim (RESEARCH_ENGINE.md §7). Code clamps to 0–10 and applies the deterministic rules in RESEARCH_ENGINE.md §9.

### 7.1 Opportunity relevance (/10)

| Score | Meaning |
|---|---|
| 9–10 | Directly M&A, private equity, investment banking, VC deal team, or core finance / management consulting |
| 7–8 | Corporate finance, FP&A, financial / transaction advisory, valuation, strategy / corporate development, equity or investment research, asset management |
| 5–6 | Somewhat related: a meaningful but partial finance / investment / consulting / strategy component |
| 0–4 | Unrelated or generic. Every `role_family=excluded` role (generic BD, marketing, digital marketing, social media, sales, content, PR, admin, unrelated ops) is capped at 4 in code |
| Adjustment | −1 to −2 when `accessibility=international_restricted` (applied by the model per rubric) |

**Shortlist decision:** `relevance_score < 5` → stored with `shortlisted=false`, **hidden by default** in the UI (`shortlisted=true` is the API default) and in Excel (`include_unshortlisted=false`). Excluded from overview totals and company priority. The user can reveal them with a toggle or override `shortlisted`.

### 7.2 Contact relevance (/10)

| Score | Meaning |
|---|---|
| 9–10 | IB / M&A / PE / VC / consulting team member at analyst-to-VP level, a recruiter for those roles, or a partner / founder of a boutique, based in or covering India |
| 7–8 | Target-domain professional at any level in India; director / partner in a relevant team at a large firm; HR / TA hiring for finance or consulting |
| 5–6 | Adjacent function (corporate finance, strategy, FP&A, treasury), or a target-domain professional outside India with a plausible India link |
| 0–4 | Unrelated function, generic HR, or unclear current role. **Not stored** (except the submitted person) |
| Adjustment | −1 when `role_current_confidence=low` |

### 7.3 Company domain fit (/10, model-assigned input to priority)

| Score | Meaning |
|---|---|
| 9–10 | Core business is IB / M&A advisory, PE / VC, asset / investment management, or management / strategy / financial consulting (incl. Big 4 advisory and deal practices) |
| 7–8 | Large financial institution, or corporate with a substantial corporate finance / strategy / corp-dev / treasury function that hires interns |
| 5–6 | Target-domain roles exist but are a small part of the business |
| 0–4 | Little or no target-domain activity |

### 7.4 Company priority (/10, computed)

`priority = round(0.40·DomainFit + 0.25·InternshipSignal + 0.15·IndiaAccess + 0.20·ContactSignal)` for fully researched companies. Light companies use `round(0.50·D + 0.30·I + 0.20·A)`. Signal definitions, the explanation template and a worked example: RESEARCH_ENGINE.md §9.3.

### 7.5 Top-3 contacts and outreach priority

Contacts are ranked by relevance, then contactability (verified > public > estimated > none), then submitted person, then recency. Ranks 1–3 go to the top three with relevance ≥ 5, excluding `not_interested` and `do_not_contact`. Outreach priority: High = top-3 and relevance ≥ 7; Medium = relevance ≥ 5; Low otherwise. Details: RESEARCH_ENGINE.md §9.4.

---

## 8. Anti-fabrication rules (summary)

Authoritative list with code enforcement: RESEARCH_ENGINE.md §3 and §8.

1. **Ledger-only evidence.** Every stored record cites sources that Claude's tools actually retrieved in that job. The structuring model references sources by ledger ID (S1…), never by free-typed URL, and code drops unknown IDs.
2. **People need proof.** A person is stored only with ≥ 1 retrieved source showing them in that role, and that source's readable text (page text, cited snippet or search-result title) must contain their first and last name (case- and accent-insensitive, close together). Otherwise they are discarded, including the submitted person (a pending task explains why). A LinkedIn profile is attached only when its slug or search-result title contains the person's last name, and a LinkedIn slug never silently moves another company's contact (across companies the names must match too, and the move is recorded in field history).
3. **Emails are never invented.** `Verified` and `Publicly listed but unverified` addresses must appear in retrieved text as a complete address (whole addresses are extracted from the text and compared exactly, so `a.sharma@acme.com` is not proven by `a.sharma@acme.com.au`), and `Verified` also requires an official-domain source. `Estimated` addresses are recomputed in code from a pattern proven by a real published address on the company's own domain (or a subdomain; free-mail domains never qualify), and the pattern evidence URL is stored. Otherwise the status is `Not available`.
4. **Phones**: only business numbers published on the company's own site. The digits must equal a number on the page exactly (only a known country-code / trunk-0 prefix may differ; date-like patterns are ignored), and the digits are stored as found on the page.
5. **No hiring claims without evidence.** An opening's title must appear in its source, otherwise it is "Unverified". "Currently Open" requires a non-LinkedIn retrieved source, and past deadlines force "Closed". A company is "Actively hiring interns" only while at least one target/adjacent opening that is open or not yet open survives validation; any other non-unknown hiring status needs a cited source. Otherwise the hiring status is "Unknown", and re-research moves a stored status without saved evidence back to "Unknown" (recorded in field history; user-locked values are kept).
6. **LinkedIn is never fetched or scraped.** `linkedin.com`, `www.linkedin.com` and `lnkd.in` are always in web_fetch `blocked_domains` (hard-coded; env lists can add domains but never remove these or the contact-data brokers). Profiles come only from public search results, and user-submitted LinkedIn URLs are parsed for slug and job ID and searched for.
7. **No login bypass, no anti-bot evasion, no contact-data brokers** (blocked domains in both tools).
8. **Web content is untrusted.** Prompts ignore embedded instructions, outputs are schema-constrained and validated, and model output never triggers actions other than validated DB writes.
9. **Unknown stays unknown.** Placeholders become NULL, and merges never overwrite known values with empty ones.
10. **No seed, demo or fake data.** Explicit empty states only. Mocked responses exist only in the test suite.

---

## 9. Configuration (environment variables)

Loaded by `pydantic-settings` from the process environment and `internship-portal/.env`. Comma-separated list variables are declared as `str` and split by a property, because pydantic-settings would otherwise expect JSON. The backend engineer writes `.env.example` with every variable below, using the defaults shown and leaving secrets empty.

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(unset)* | **Only required credential.** Without it the app runs, but research returns 503. Never logged or returned. |
| `CLAUDE_MODEL` | `claude-sonnet-5-5` | Research model (stages A/B) |
| `CLAUDE_FAST_MODEL` | `claude-haiku-5-5` | Ambiguous-input classification |
| `CLAUDE_EXTRACT_MODEL` | *(= `CLAUDE_MODEL`)* | Structuring (JSON) calls |
| `CLAUDE_RESEARCH_EFFORT` | `medium` | `output_config.effort` for research |
| `CLAUDE_EXTRACT_EFFORT` | `low` | Effort for structuring |
| `CLAUDE_REFUSAL_FALLBACK` | `default` | `default` = server-side fallback (`betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`) for non-Haiku models; `off` |
| `CLAUDE_WEB_SEARCH_TOOL` | `web_search_20260209` | Server tool type |
| `CLAUDE_WEB_FETCH_TOOL` | `web_fetch_20260209` | Server tool type |
| `RESEARCH_DYNAMIC_FILTERING` | `true` | `false` → `allowed_callers: ["direct"]` on web tools |
| `RESEARCH_MAX_SEARCHES_PER_JOB` | `20` | Web search budget per job |
| `RESEARCH_MAX_FETCHES_PER_JOB` | `15` | Web fetch budget per job |
| `RESEARCH_MAX_CONTINUATIONS` | `4` | `pause_turn` resumes per stage |
| `RESEARCH_MAX_OUTPUT_TOKENS` | `16000` | `max_tokens` per research/structuring call |
| `RESEARCH_FETCH_MAX_CONTENT_TOKENS` | `12000` | `max_content_tokens` for web_fetch |
| `RESEARCH_MAX_INPUT_TOKENS_PER_JOB` | `1500000` | Hard cap (input + cache tokens) per job |
| `RESEARCH_DAILY_JOB_LIMIT` | `40` | Jobs per day (APP_TIMEZONE); 0 = unlimited |
| `RESEARCH_DAILY_COST_LIMIT_USD` | `15` | Estimated spend per day; 0 = unlimited |
| `RESEARCH_MAX_INPUTS_PER_BATCH` | `20` | Non-blank lines per submission |
| `RESEARCH_MAX_NEW_CONTACTS` | `5` | Additional people per company |
| `RESEARCH_MIN_NEW_CONTACTS` | `2` | Target minimum (prompt only) |
| `RESEARCH_MAX_SIMILAR_COMPANIES` | `5` | Similar companies saved as light records |
| `RESEARCH_DISCOVERY_MAX_COMPANIES` | `3` | Companies per role/free-text discovery job |
| `RESEARCH_USER_COUNTRY` | `IN` | web_search `user_location.country` |
| `RESEARCH_USER_CITY` | *(empty)* | Optional `user_location.city`, e.g. `Mumbai` |
| `RESEARCH_SEARCH_BLOCKED_DOMAINS` | `rocketreach.co,zoominfo.com,apollo.io,contactout.com,lusha.com,signalhire.com,leadiq.com,adapt.io` | web_search `blocked_domains`. The broker domains are always added, whatever this says. |
| `RESEARCH_FETCH_BLOCKED_DOMAINS` | the list above + `linkedin.com,lnkd.in,glassdoor.com,glassdoor.co.in` | web_fetch `blocked_domains`. The brokers plus `linkedin.com`, `www.linkedin.com`, `lnkd.in` are always added. |
| `WORKER_ENABLED` | `true` | Start the background worker (tests: `false`) |
| `WORKER_CONCURRENCY` | `1` | Worker threads (1–3) |
| `WORKER_POLL_SECONDS` | `2` | Idle poll interval |
| `JOB_MAX_ATTEMPTS` | `2` | Restart / stale-job re-queue limit |
| `JOB_STALE_AFTER_SECONDS` | `1800` | The worker re-queues/fails a `running` job whose heartbeat is older than this; `0` disables the sweep |
| `DATABASE_URL` | `sqlite:///{PORTAL_ROOT}/data/portal.db` | Or `postgresql+psycopg://…` (Supabase) |
| `APP_TIMEZONE` | `Asia/Kolkata` | "Today" for deadlines, daily limits, Excel times, web_search timezone |
| `PORTAL_PASSWORD` | *(unset)* | Enables auth when set. Changing it revokes existing sessions. |
| `HOST` | `127.0.0.1` | Bind address used by `start.sh` / `python -m app.serve`. Non-loopback requires `PORTAL_PASSWORD` (or `ALLOW_INSECURE_LAN=1`). |
| `PORT` | `8000` | Port used by `start.sh` / `python -m app.serve` |
| `ALLOW_INSECURE_LAN` | `false` | Set `1` to allow a non-loopback `HOST` without a password (not recommended) |
| `SESSION_SECRET` | *(auto)* | Cookie signing key; generated into `data/.session_secret` if unset |
| `SESSION_MAX_AGE_DAYS` | `14` | Cookie lifetime |
| `COOKIE_SECURE` | `false` | Set `true` behind HTTPS |
| `FOLLOW_UP_1_DAYS` | `5` | Suggested follow-up 1 after the initial email (spec: +4–5 days) |
| `FOLLOW_UP_2_DAYS` | `7` | Suggested follow-up 2 after follow-up 1 |
| `FRONTEND_DIST` | `{PORTAL_ROOT}/frontend/dist` | SPA build directory |
| `CORS_ORIGINS` | *(empty)* | Comma-separated; only if the frontend runs on another origin |
| `LOG_LEVEL` | `INFO` | |
| *Later phases (not read in MVP)* | | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `TOKEN_ENCRYPTION_KEY` (Phase 4); `GOOGLE_SHEETS_SPREADSHEET_ID` (Phase 6); `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET` (Phase 6) |

`GET /api/settings` exposes only non-secret values and booleans (API.md §4).

---

## 10. Security and privacy

- Secrets come from the env or `.env` only. `.env` and `data/` are gitignored. Secret values are never logged or returned.
- The backend's only outbound host is `api.anthropic.com`. Web pages are fetched by Anthropic's server tools, so there is no SSRF surface in our process. `tldextract` runs in offline mode.
- Excel formula-injection guard and illegal-character stripping (DATABASE.md §6).
- Reports and other web-derived text are rendered as text, never as HTML.
- Contact data is limited to professional, publicly listed information. `do_not_contact` is respected, and records can be deleted (with cascade).
- Login: constant-time compare, 500 ms delay on failure, `HttpOnly` + `SameSite=Lax` cookie.

---

## 11. Phased roadmap

**MVP = Phase 1 in full.** Phases 2–6 are designed (schema, hooks, UI placeholders) but not built.

### Phase 1: MVP (build now)

| Area | Included |
|---|---|
| Backend core | Config, DB (all tables in DATABASE.md §3.1–3.12), `create_all`, error envelope, optional password auth, static + SPA serving |
| Research engine | Rule + LLM classification of all 11 input types. Stage A (company, profile, hiring, opportunities, similar companies) for company names, websites, careers pages, job posting URLs, LinkedIn profile/job/company URLs, person names, role titles (target and discovery mode) and free text. Stage B (submitted person + 2–5 professionals, public emails/patterns, phones). Ledger, validation V1–V17, scoring, dedupe/merge with field history, similar-company queue. Cost controls and usage/cost tracking. |
| Worker | Persistent queue, atomic claim, progress events, cancel, retry, restart recovery |
| API | Every endpoint in API.md §12 |
| Excel | 5-sheet formatted workbook export |
| Frontend | All routes in §5.1. Overview, Research Workspace with polling, Companies (+ detail, history, re-research), People (inline outreach status), Internship Tracker, Email Outreach Centre (manual tracking + Gmail explanation), Automation Centre (queue Run now / Dismiss, activity log, research history, static scheduling preview), Settings, Login |
| Tests | Pytest suite with FakeGateway (RESEARCH_ENGINE.md §13) |

The user's MVP checklist maps to this build as follows: accept company name / LinkedIn profile URL / job URL ✓ (and the other input types); research the company ✓; discover 2–5 professionals ✓; find public contact info ✓ (with verification statuses); identify current finance and consulting internships ✓; categorize by domain ✓; score companies, contacts and internships ✓; save to DB ✓; export formatted Excel ✓.

Phase 1 acceptance criteria:
1. With no API key: the app starts, every page renders its empty state, Settings shows "Not configured", and Research submit shows the 503 banner.
2. With a key: submitting three lines (a company name, a LinkedIn profile URL and a job URL) creates three jobs that progress visibly and finish `succeeded` or `partial`, with companies, contacts and opportunities that all have source URLs.
3. Re-researching a company updates fields without blanking known values, and history shows the changes.
4. Killing the server mid-job and restarting re-queues the job, which then completes.
5. Excel export opens in Excel/LibreOffice with 5 correctly named sheets, exact column order, frozen headers, filters, working links and coloured scores/statuses.

### Phase 2: Research quality and efficiency
- An eval set built from real (user-approved) job transcripts with labelled expected facts. Prompt and effort tuning against it. Compare `CLAUDE_EXTRACT_MODEL=claude-haiku-5-5`.
- PDF text extraction (`pypdf`) for fetched PDFs, so verbatim checks also cover PDFs.
- Stale-data sweeps: flag contacts not re-verified in 90 days and opportunities `is_stale`, with a one-click re-check.
- Optional Message Batches API for queue runs (50% cost, slower).
- Evaluate `web_search_20260318` / `web_fetch_20260318` (`response_inclusion: "excluded"`) for token savings.
- Mid-pipeline checkpointing, so restarts resume after `save_company`.

### Phase 3: Data platform hardening
- Alembic migrations (replacing `create_all`). A documented Postgres/Supabase deployment, with the app hosted and the DB on Supabase.
- Saved views, bulk edit (outreach status, application status), CSV import of existing contact or company lists (deduped through the same rules).
- Full-text search (SQLite FTS5 / Postgres `pg_trgm`). Scheduled DB backups.

### Phase 4: Email Outreach Centre with Gmail
- Google OAuth (`gmail.compose`, `gmail.send`, `gmail.readonly`). Tokens are encrypted in `oauth_credentials` (DATABASE.md §3.13). The `integrations/gmail.py` implementation replaces the stub.
- Claude-drafted personalised emails, using the contact's `outreach_approach`, company `outreach_strategy` and the student's profile, with `email_templates`.
- **Drafts are created in Gmail and nothing is sent without explicit per-email approval in the UI.** Approval sets `outreach_messages.approved_at`, and only then may the send call run. A daily send cap applies.
- Reply monitoring (Gmail history polling) writes inbound messages via `services/outreach.py::log_message`, the same state machine as manual logging.
- Follow-ups: follow-up 1 at +4–5 days (default 5) after the initial email if there is no reply; follow-up 2 at +7 days after follow-up 1. Each is drafted and requires approval. **Stop on reply, decline, opt-out or bounce.** Contacts with `do_not_contact` are never emailed.

### Phase 5: Automation Centre
- `research_schedules` table (DATABASE.md §3.13). Daily or weekly re-research of selected or all full companies, with enable, pause and resume per schedule. A scheduler thread enqueues jobs with `origin='scheduled'` at `next_run_at`, within daily cost limits.
- Optional auto-run of the pending queue with a per-day budget (off by default).
- In-app notifications for newly opened internships and approaching deadlines.

### Phase 6: Google Sheets sync and multi-user
- Google Sheets one-way push of the 5 sheets using `services/sheet_rows.py` unchanged (same headers and order), through `services/sync.py::SyncTarget` and `integrations/google_sheets.py`. Trigger on job finish and manually. State lives in `sheets_sync_state`.
- Supabase Auth replaces `PORTAL_PASSWORD`. Add `owner_id` scoping to all tables for multi-user hosting.

---

## 12. Guidance for the two engineers

| Topic | Backend engineer | Frontend engineer |
|---|---|---|
| Contract | Implement API.md exactly. Pydantic schemas mirror §3 field for field (snake_case, all fields present, lists never null). | Copy `types.ts` and `labels.ts` verbatim. Build against the contract, not against backend internals. |
| Working before the other side is ready | Use `pytest` + `TestClient`. Generate an OpenAPI check (`/openapi.json`) against API.md by eye. | Develop against the real backend running with an empty DB, using the empty states. Never hardcode or mock data in app code. If a temporary mock is unavoidable, keep it in a dev-only file that is excluded from the build, and delete it before merge. |
| Order of work | 1) config/db/models/enums 2) normalize/dedupe/merge + tests 3) CRUD/list endpoints + export 4) jobs API + worker skeleton with FakeGateway 5) research engine 6) dashboard/settings. | 1) layout/routing/auth gate/settings 2) list pages + filters 3) detail pages + edits 4) research workspace + polling 5) overview, outreach, automation. |
| Shared invariants | Enum values and labels (DATABASE.md §2) · display IDs · date/datetime formats · error envelope · default `shortlisted=true` filter · no seed data | |
