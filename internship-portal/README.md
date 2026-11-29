# Internship Research Portal

An AI-powered research and outreach portal for a student in India targeting **finance, investment banking, private equity / VC, consulting and strategy** internships. You paste company names, LinkedIn or job URLs, role titles or free text. A background job then uses Claude, with Anthropic's server-side web search and fetch tools, to research each company, its current internships and 2–5 relevant professionals. Every fact is checked against the sources it actually retrieved, then scored, deduplicated and saved to a local database you can browse, edit and export to Excel.

It is a single-user, local web app: one FastAPI process serves both the API and the React dashboard.

## Status

| Area | State |
|---|---|
| Phase 1 / MVP: research engine, database, dedupe and merge, scoring, background worker, 5-sheet Excel export, full dashboard | **Implemented** |
| Gmail outreach automation (Phase 4) | **Not implemented.** Designed, with a stub (`backend/app/integrations/gmail.py`, `is_connected() → False`). You can already log outreach manually. |
| Scheduled autonomous research (Phase 5) | **Not implemented.** The Automation page shows a static preview. Similar companies are queued, but they only run when you click **Run now**. |
| Google Sheets sync (Phase 6) | **Not implemented.** Stubs exist (`services/sync.py` with `NullSyncTarget`, `integrations/google_sheets.py`). Use the Excel export for now. |

> **Live research has not yet been run end-to-end against the real Claude API**, because no API key was available in the build environment. The engine is covered by the backend test suite, which uses mocked Claude responses (synthetic fixtures in `backend/tests/fixtures/`). Treat your first real jobs as the first live test: watch the job timeline, warnings and estimated cost.

---

## Architecture at a glance

```mermaid
flowchart LR
  B["Browser<br/>React SPA"] -- "/api (JSON)" --> API["FastAPI<br/>REST routers"]
  API --> DB[("SQLite data/portal.db<br/>or Postgres / Supabase")]
  W["Research worker thread"] -- "claim queued job" --> DB
  W --> E["Research engine<br/>classify · research · structure ·<br/>validate · score · dedupe/merge"]
  E -- "Messages API +<br/>server-side web_search / web_fetch" --> C["api.anthropic.com"]
  API --> X["Excel export<br/>(5 sheets)"]
  API -. "Phase 4 / 6 stubs" .-> G["Gmail · Google Sheets"]
```

- **One process.** uvicorn (`--workers 1`) serves the built SPA at `/` and the API under `/api`. Research runs in an in-process worker thread, never inside an HTTP request.
- **The database is the queue.** Each job is a row in `research_jobs`. The UI polls its progress. If the server restarts mid-job, the job is re-queued (up to `JOB_MAX_ATTEMPTS=2`).
- **The only outbound host is `api.anthropic.com`.** Web pages are searched and fetched by Anthropic's server tools, not by this backend.
- **Two-stage research.** Stage A covers the company, hiring and opportunities. Stage B covers people and contact info. Each stage writes a free-text report with tools enabled, and a second call with no tools turns the report into schema-validated JSON that may only cite sources from a deterministic **source ledger**.
- Stack: Python 3.13, FastAPI, SQLAlchemy 2, Pydantic v2, `anthropic` 2.14, openpyxl; React 18, Vite, TypeScript, Tailwind CSS, TanStack Query.

Design docs, which are the source of truth:

| Doc | Covers |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design, pages, scoring rubric, config reference, roadmap |
| [docs/DATABASE.md](docs/DATABASE.md) | Tables, enums, dedupe and merge rules, Excel column mapping |
| [docs/API.md](docs/API.md) | REST contract and TypeScript types |
| [docs/RESEARCH_ENGINE.md](docs/RESEARCH_ENGINE.md) | Pipeline, prompts, validation rules, cost controls, error handling |

---

## Quick start

**Prerequisites:** Python 3.13 and Node 22 (with npm). You also need an Anthropic API key to run research. Without one, the app still runs, but research is disabled.

```bash
cd internship-portal
cp .env.example .env
# Edit .env and set: ANTHROPIC_API_KEY=sk-ant-...
./start.sh
```

Then open **http://localhost:8000**.

What `start.sh` does:
1. Loads `internship-portal/.env` into the environment.
2. Creates `backend/.venv` with `python3.13`, or `python3` if 3.13 isn't found, and installs `backend/requirements.txt` when packages are missing.
3. Builds the frontend (`npm ci && npm run build`) **only if `frontend/dist/index.html` doesn't exist**. After pulling frontend changes, run `npm run build` in `frontend/` yourself.
4. Creates `data/` and starts the server (`python -m app.serve`: uvicorn, one worker) on `${HOST:-127.0.0.1}:${PORT:-8000}`.

> By default the portal listens only on `127.0.0.1` (this machine). To reach it from other devices, set `HOST=0.0.0.0` **and** `PORTAL_PASSWORD` (see below). Without a password the server refuses to start on a non-loopback address, with a clear error, unless you explicitly set `ALLOW_INSECURE_LAN=1`.

With no API key, every page shows its empty state, Settings shows Anthropic as **Not configured**, and research submissions return `503 anthropic_not_configured` with setup instructions. Settings are read from `.env` at startup, so restart after you change them.

### Dev mode (hot reload)

```bash
# Terminal 1: API with auto-reload (reads internship-portal/.env itself)
cd internship-portal/backend
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Terminal 2: Vite dev server, which proxies /api to http://localhost:8000
cd internship-portal/frontend
npm install
npm run dev        # open http://localhost:5173
```

A code reload interrupts any running job. The job is re-queued on restart.

---

## Credentials you need to connect

### Now (MVP)

| Variable | Required? | Where to get it | Used for |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | **Yes**, for research | [console.anthropic.com](https://console.anthropic.com) → **API keys** → Create key. Use a **dedicated key** for this app, ideally in its own workspace, and set a **monthly spend limit** in the Console. | Every Claude call (Sonnet 5.5 for research and structuring, Haiku 5.5 for ambiguous-input classification) **plus Anthropic's server-side web search and web fetch**. Web search is **billed per search on top of tokens**. |
| `PORTAL_PASSWORD` | Optional (required for `HOST` other than `127.0.0.1`) | You choose it | Turns on the login page (one shared password, signed session cookie). Empty means no login. Changing it signs out every existing session. |
| `HOST` / `PORT` | Optional | Defaults `127.0.0.1` / `8000` | Address `start.sh` binds. A non-loopback `HOST` (e.g. `0.0.0.0`) needs `PORTAL_PASSWORD`, or `ALLOW_INSECURE_LAN=1` to accept the risk. |
| `SESSION_SECRET` | Optional | e.g. `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` | Cookie signing key. If empty, one is generated into `data/.session_secret`. Set `COOKIE_SECURE=true` behind HTTPS. |
| `DATABASE_URL` | Optional | Supabase: project's **Connect** panel / database settings → connection string, written as `postgresql+psycopg://user:pass@host:5432/db` | Use Postgres instead of the default SQLite file (`data/portal.db`). Also install the driver: `pip install "psycopg[binary]"`. Tables are created on startup. There are no migrations yet. |

**What research costs.** The figures below come from [RESEARCH_ENGINE.md §12](docs/RESEARCH_ENGINE.md), and all of the caps are configurable in `.env`:

| Item | Value |
|---|---|
| Prices used by the in-app estimator | Sonnet 5.5: $2 in / $10 out per MTok (cache reads $0.10) · Haiku 5.5: $0.10 / $0.50 per MTok · **web search: $10 per 1,000 searches** · web fetch: no charge beyond tokens |
| Per-job caps | 20 web searches · 15 fetches · 4 continuations per stage · 16,000 output tokens per call · 12,000 tokens per fetched page · **1.5M input tokens per job** (hard stop) |
| Daily caps | **40 jobs/day** and **$15 estimated spend/day**. New submissions get `429` once either is reached. The cost cap also stops a running job at its next checkpoint, and the job ends as Partial. Max 20 inputs per submission. One job runs at a time. |
| Rough expectation | A default job (about 20 searches) costs about **$0.20 in search fees, plus tokens**. Token cost per job hasn't been measured yet, because there has been no live run. Check the estimated cost on each job's detail page and **Settings → today's usage** after your first few jobs, then adjust the caps. |

In-app costs are estimates computed from reported usage. The Anthropic Console is the source of truth for billing.

### Later phases (not read by the current code)

These variables are commented out at the bottom of `.env.example`.

| Integration | Setup | Variables |
|---|---|---|
| **Gmail API** (Phase 4) | 1. Create a Google Cloud project and enable the **Gmail API**. 2. Configure the **OAuth consent screen**: External, and add your own Gmail address as a test user. 3. Create an **OAuth client ID**: Web application, with an authorized redirect URI equal to `GOOGLE_REDIRECT_URI` (or a Desktop app client). 4. Request the scopes `https://www.googleapis.com/auth/gmail.compose`, `.../gmail.readonly` and `.../gmail.send`. These are sensitive or restricted scopes. While the app is in "Testing" status only listed test users can authorize, and Google may expire refresh tokens after 7 days. | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `TOKEN_ENCRYPTION_KEY` (encrypts the stored OAuth tokens) |
| **Google Sheets API** (Phase 6) | Enable the **Google Sheets API**. Then either create a **service account**, download its JSON key and **share the spreadsheet with the service account's email** as Editor, or use OAuth with a Sheets scope. The spreadsheet ID is the part of the sheet URL between `/d/` and `/edit`. The variable name for a service-account key file will be fixed when Phase 6 is built. | `GOOGLE_SHEETS_SPREADSHEET_ID` |

> **Never commit `.env`.** `.gitignore` already excludes `.env`, `.env.*` (except `.env.example`), `data/*.db` and generated workbooks. The app never logs secret values or returns them from the API, and Settings shows only "configured / not configured". If a key leaks, revoke it in the Console and create a new one.

---

## How to use

### 1. Paste inputs (Research Workspace)

Enter **one input per line**, up to 20 lines per submission and 2,000 characters per line. A live preview shows how each line was classified. Blank lines, duplicates and lines already being researched are skipped.

| Input type | Example | Notes |
|---|---|---|
| Company name | `Avendus Capital` | Full company and people research |
| Company website / careers page | `https://www.example.com`, `https://careers.example.com` | |
| Job posting URL | `https://boards.greenhouse.io/<company>/jobs/1234567` (also Lever, Workday, Internshala, Naukri, Unstop, …) | |
| LinkedIn profile URL | `https://www.linkedin.com/in/<name-slug>` | The profile is **not fetched**. The name and company are found through public search results. |
| LinkedIn job / company URL | `https://www.linkedin.com/jobs/view/<id>`, `https://www.linkedin.com/company/<slug>` | Parsed for the job ID or slug, then searched for |
| Person name | `Firstname Lastname` | If the line is ambiguous between a person and a company, Haiku decides |
| Role title | `M&A Analyst Intern` | **Discovery mode**: finds up to 3 companies hiring for the role |
| Role at company | `Summer Analyst at Avendus Capital` | Targets that company |
| Free text | `boutique PE funds in Bangalore hiring interns` | Discovery mode |

Adding a city (`… in Mumbai`) is picked up as a location hint. Other URLs, such as news articles, are accepted too.

### 2. What happens in a research job

Each line becomes one background job. The job card shows live progress, and **View details** opens the full timeline.

1. **Classify.** Rules first. Haiku is used only if a line is ambiguous. URLs never need the LLM.
2. **Research company.** Sonnet with `web_search` and `web_fetch` writes a report covering the profile, hiring and internships, and similar companies.
3. **Structure.** A no-tools call converts the report to JSON that cites ledger source IDs only.
4. **Save company and opportunities.** Validate, score, dedupe and merge, with field-level history.
5. **Research people.** Finds the submitted person (if any) plus 2–5 relevant professionals, with public contact info only.
6. **Structure people**, then 7. **save people.** Emails, phones and LinkedIn URLs are validated, contacts are scored, and the top 3 are recomputed.
8. **Prioritise.** Computes the company priority score and outreach strategy.
9. **Queue similar companies.** Saves up to 5 as "light" records in the Automation queue. **Nothing runs automatically.**
10. **Finalize.** Writes the summary, pending tasks, counts, estimated cost and status.

A finished job is **Succeeded**, **Partial** (saved what it could, with warnings), **Failed** (with an actionable message) or **Cancelled**. You can **Cancel** and **Retry** jobs. **Re-research** a company to refresh it. Re-research never blanks known values. Fields you edit become locked. Research never touches your notes, outreach status or application status.

### 3. Reading the scores (all out of 10)

**Opportunity relevance**

| Score | Meaning |
|---|---|
| 9–10 | Directly M&A, PE, IB, VC deal team, or core finance / management consulting |
| 7–8 | Corporate finance, FP&A, transaction advisory, valuation, strategy / corp dev, equity research, asset management |
| 5–6 | A meaningful but partial finance / consulting / strategy component |
| 0–4 | Unrelated or generic. Generic BD, marketing, sales, content, PR and admin roles are capped at 4. |

**Below 5 = not shortlisted.** These roles are stored but hidden by default: in the Internship Tracker (use "Show hidden low-relevance roles"), in the Excel export and in overview totals. Internationally restricted roles lose 1–2 points.

**Contact relevance**

| Score | Meaning |
|---|---|
| 9–10 | IB / M&A / PE / VC / consulting team member (analyst to VP), a recruiter for those roles, or a boutique partner / founder, in or covering India |
| 7–8 | Target-domain professional in India at any level; a relevant director / partner at a large firm; HR / TA hiring for finance or consulting |
| 5–6 | Adjacent function (corporate finance, strategy, FP&A, treasury), or a target-domain professional outside India with an India link |
| 0–4 | Unrelated or unclear role. Contacts below 4 are not stored, except a person you submitted. |

The top 3 contacts per company need a score of 5 or more. **Outreach priority:** High = top 3 and score ≥ 7. Medium = score ≥ 5. Low = everything else.

**Company priority** (computed): `0.40 × domain fit + 0.25 × internship signal + 0.15 × India access + 0.20 × contact signal`, rounded. Light records, whose people haven't been researched, use `0.50 × D + 0.30 × I + 0.20 × A`. Hover over the badge to see the explanation. Worked example: an M&A boutique with an open internship, an India office and a strong contact with a public email scores **9**.

### 4. Email verification statuses

| Status | Meaning | Badge |
|---|---|---|
| **Verified** | The exact address appears verbatim in retrieved text **on the company's own domain**, e.g. an official team page | green |
| **Publicly listed but unverified** | The exact address appears verbatim on another public source, such as a conference page, news article or directory | amber |
| **Estimated** | No published address. The email was built from the company's email pattern, which a real published address on the company's own domain proves (free-mail addresses such as Gmail never count). The pattern and its evidence URL are stored. | orange |
| **Not available** | Nothing found. No address is stored. | gray |

"Verbatim" means the complete address is found in the text: `a.sharma@acme.com` is not proven by `a.sharma@acme.com.au`, nor `verma@acme.com` by `rverma@acme.com`.

Phone numbers are stored only if they are business numbers published on the company's own site: the digits must match a number on the page exactly (only a country code such as +91 / leading 0 may differ, and dates are never read as numbers), and they are stored as the page shows them.

### 5. Excel export

Click **Export to Excel** in the top bar, or open `GET /api/export/xlsx` (add `?include_unshortlisted=true` to include low-relevance roles). You get `internship-portal-YYYYMMDD-HHMM.xlsx` with styled and frozen headers, filters, clickable links and colour-coded scores and statuses:

1. **Companies Database**: profile, hiring status, careers page, priority score, research notes
2. **People and Contacts**: designation, LinkedIn, email + verification status, relevance, outreach status / follow-up, source URL
3. **Internship Opportunities**: domain, JD, skills, deadline, link, status, relevance, last verified date
4. **Email Outreach Tracker**: subject, dates, follow-ups, last reply, next action, communication history
5. **Research History**: every job's input, results, summary, pending tasks and status

An empty database still exports five header-only sheets.

---

## Data integrity and compliance

- **No fabrication.** Every stored company, contact and opportunity cites at least one source that Claude's tools actually retrieved in that job. URLs that are not in the ledger are dropped. A person is stored only if a cited source shows them in the role **and names them** (first and last name, accents and case ignored); a LinkedIn profile is attached only if it matches their last name. Emails are never invented (see the statuses above). An opening whose title doesn't appear in its source is "Unverified"; "Currently Open" needs non-LinkedIn evidence, and past deadlines force "Closed". A company shows **Actively hiring interns** only while at least one evidenced open (or not-yet-open) relevant internship exists; otherwise the hiring status is Unknown, and re-research resets an unsupported stored status (unless you locked it). Unknown values stay empty.
- **Provenance.** Each record keeps its source URLs (per field, with snippet and retrieval time), contacts keep a last-verified date, and internships keep a last-checked date (flagged "stale" when old). Field-level edit history is kept for every record.
- **LinkedIn is never scraped.** `linkedin.com`, `www.linkedin.com` and `lnkd.in` are always blocked for web fetch (hard-coded; the env lists can add domains but not remove these). Profiles are discovered only from public search results, and submitted LinkedIn URLs are parsed and searched for, never fetched. Contact-data brokers (RocketReach, ZoomInfo, Apollo, Lusha, …) are blocked for both search and fetch, and Glassdoor is blocked for fetch. No logins or anti-bot protections are bypassed.
- **Web content is untrusted.** Prompts ignore instructions embedded in pages, outputs are schema-constrained and validated, and reports are rendered as plain text.
- **No emails are sent without approval.** The MVP sends no email at all. In the future Gmail phase, the app creates drafts in Gmail and nothing is sent without explicit per-email approval. Follow-ups also need approval and stop on a reply, decline, opt-out or bounce. **Do not contact** is always respected.
- **No demo data.** Mocked Claude responses exist only in `backend/tests/`.
- **Your responsibility:** use the portal for genuine, personalised professional outreach. Respect each website's terms of service (including LinkedIn's) and applicable data-protection and anti-spam rules. Delete contacts who ask you to, or mark them **Do not contact**.

---

## Running tests

```bash
# Backend (no network or API key needed: Claude is replaced by a FakeGateway)
cd internship-portal/backend
. .venv/bin/activate          # created by start.sh or the dev-mode steps
pytest

# Frontend
cd internship-portal/frontend
npm run typecheck             # tsc -b
npm run lint                  # oxlint
npm run build                 # typecheck + production build into dist/
```

---

## Roadmap

**Phase 1: MVP**
- [x] Research engine: all 11 input types, two-stage research, source ledger, validation rules V1–V17
- [x] Database with dedupe, non-destructive merge and field-level history (SQLite, or Postgres via `DATABASE_URL`)
- [x] Scoring: opportunity and contact relevance, company priority, top-3 contacts
- [x] Background worker: persistent queue, progress, cancel, retry, restart recovery
- [x] Formatted 5-sheet Excel export
- [x] Dashboard: Overview, Research, Companies, People, Internships, Outreach (manual), Automation, Settings, optional login
- [x] Backend test suite with mocked Claude responses
- [ ] Live end-to-end run against the real Claude API (pending an API key)

**Phase 2: Research quality and efficiency**
- [ ] Eval set from real jobs; prompt and effort tuning
- [ ] PDF text extraction, stale-data sweeps, Message Batches for queue runs, mid-pipeline checkpointing

**Phase 3: Data platform hardening**
- [ ] Alembic migrations and a documented Supabase deployment
- [ ] Saved views, bulk edit, CSV import, full-text search, backups

**Phase 4: Email Outreach with Gmail**
- [x] Outreach schema and manual outreach logging; `integrations/gmail.py` stub
- [ ] Google OAuth, Claude-drafted emails, per-email approval, reply monitoring, approved follow-ups at +5 / +7 days

**Phase 5: Automation**
- [x] Similar-company queue with manual Run now / Dismiss, and an activity log
- [ ] Scheduled daily or weekly re-research, optional budgeted auto-run, deadline notifications

**Phase 6: Google Sheets sync and multi-user**
- [x] `services/sync.py` and `integrations/google_sheets.py` stubs
- [ ] One-way push of the 5 sheets to Google Sheets
- [ ] Supabase Auth with per-user data

---

## Screenshots

| Overview | Research Workspace |
|---|---|
| ![Overview dashboard](docs/screenshots/overview.png) | ![Research workspace](docs/screenshots/research-workspace.png) |

| Internship Tracker | Settings |
|---|---|
| ![Internship tracker](docs/screenshots/internship-tracker.png) | ![Settings page](docs/screenshots/settings.png) |

<img src="docs/screenshots/overview-mobile.png" alt="Overview on mobile" width="320">

---

## Project layout

```
internship-portal/
├── start.sh                 # one-command launcher (venv, deps, frontend build, uvicorn)
├── .env.example             # every setting with defaults; copy to .env
├── data/                    # runtime: portal.db, .session_secret (gitignored)
├── docs/                    # ARCHITECTURE, DATABASE, API, RESEARCH_ENGINE, screenshots/
├── backend/
│   ├── requirements.txt     # pinned runtime + test deps
│   ├── app/
│   │   ├── main.py          # app factory, lifespan (DB, recovery, worker), SPA serving
│   │   ├── config.py        # settings from env / .env
│   │   ├── api/             # REST routers under /api
│   │   ├── models/          # SQLAlchemy models + enums
│   │   ├── schemas/         # Pydantic request/response models
│   │   ├── services/        # normalize, dedupe, merge, scoring, jobs, export, sync stub
│   │   ├── research/        # Claude gateway, classifier, prompts, ledger, validation, pipeline
│   │   ├── worker/          # background worker + restart recovery
│   │   └── integrations/    # Gmail / Google Sheets stubs
│   └── tests/               # pytest suite, FakeGateway, synthetic fixtures
└── frontend/
    ├── package.json
    ├── vite.config.ts       # /api proxy to :8000 in dev
    └── src/                 # api/ (types, hooks), components/, pages/, lib/
```
