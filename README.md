## Bark Lead Agent (PoC)

This project is a proof-of-concept AI agent that automates the pipeline for turning **Bark.com “Buyer Requests” leads** into **ranked leads** and **personalized proposals**.

### What it does
1. **Scrape leads from Bark.com (after login)** using Playwright (async).
2. **Analyze and score leads** using an LLM (OpenAI via LangChain) with **strict JSON output**.
3. **Generate proposals** for leads with score **> 0.8** (3 paragraphs) that reference real lead details.
4. **Store results** in PostgreSQL.
5. **Process jobs in the background** using Celery + Redis.
6. **Expose results via FastAPI endpoints** (and a minimal React UI for triggering and viewing).

> Note: Only run this against accounts and data you are authorized to access. Scraping may trigger anti-bot defenses (captcha/2FA). This PoC is intended for authorized demo/testing on your own account.

### Tech Stack
- **Frontend**: React.js (minimal PoC)
- **Backend**: Python + FastAPI
- **Scraping**: Playwright (Python, async)
- **AI Integration**: OpenAI API + LangChain (structured output)
- **Database**: PostgreSQL
- **ORM**: SQLAlchemy
- **Background Jobs**: Celery + Redis
- **Config & Env**: python-dotenv / `pydantic-settings`
- **Logging**: Python standard `logging`

---

## System Architecture (High Level)
- **FastAPI API**
  - `POST /scrape-leads` enqueues a Celery task.
  - `POST /process-leads` enqueues a Celery task.
  - `GET /leads` returns stored leads.
- **Celery Worker**
  - `scrape_leads_task`: runs the Bark scraper and upserts leads into the DB.
  - `process_leads_task`: scores unscored leads and generates proposals for high scorers.
- **DB**
  - Stores lead metadata (`title/description/budget/location`) and AI results (`score/score_reason/proposal_text`).
- **LLM**
  - Scoring returns strict JSON: `{"score": float, "reason": "..."}`.
  - Proposal returns 3 paragraphs (prompted to reference multiple lead details).

---

## Quickstart

### Prerequisites
- Python 3.11+
- Node.js 18+
- Docker Desktop

### 1) Start Postgres + Redis + pgAdmin
Run this once to bring up all database components:
```bash
docker compose up -d
```
How to access:
- PostgreSQL: `localhost:5432`
- pgAdmin web UI: `http://localhost:5050`

pgAdmin login:
- Username: `PGADMIN_DEFAULT_EMAIL` `admin@example.com`
- Password: `PGADMIN_DEFAULT_PASSWORD` `change-me`
These come from your root `.env` / environment variables (documented in `.env.example`).

### 2) Backend setup
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
playwright install
copy ..\.env.example .env
```
Edit `backend/.env` and set:
- `OPENAI_API_KEY`
- `BARK_EMAIL`
- `BARK_PASSWORD`

Important demo behavior:
- If Bark login fails (captcha/2FA/selector changes) the PoC can fall back to **mock leads** so the scoring/proposal pipeline can still be demonstrated.
- This is controlled by `scrape_mock_on_failure` in `backend/app/settings.py` (default: `True`).

### 3) Run migrations (creates tables)
```bash
alembic upgrade head
```

### 4) Run FastAPI
```bash
uvicorn app.main:app --reload
```
API base URL:
- `http://localhost:8000`

### 5) Run Celery worker
In another terminal:
```bash
cd backend
.venv\Scripts\activate
celery -A app.worker.celery_app worker -l INFO
```
On Windows, the worker is configured to use a `solo` pool for reliability.

### 6) Frontend 
```bash
cd frontend
npm install
npm run dev
```
Frontend uses:
- `VITE_API_BASE` (default `http://localhost:8000`)

---

## API Endpoints

### `POST /scrape-leads`
Enqueues scraping of Bark buyer requests.

It returns:
```json
{ "task_id": "..." }
```

### `POST /process-leads`
Enqueues AI scoring + proposal generation for leads where `score IS NULL`.

Returns:
```json
{ "task_id": "..." }
```

### `GET /tasks/{task_id}`
Checks Celery task status so the UI can refresh only after processing is finished.

Returns:
```json
{ "task_id": "...", "state": "SUCCESS|FAILURE|PENDING|STARTED|...", "result": "...", "error": "..." }
```

### `GET /leads`
Returns all stored leads (including score and proposal text if available).

---

## Viewing Stored Data in PostgreSQL

### Option A: pgAdmin (website)
1) Open `http://localhost:5050`
2) Login using pgAdmin defaults from `.env.example`
3) Connect to the `bark_agent` PostgreSQL instance (host `postgres`, port `5432` inside Docker; pgAdmin typically auto-configures)
4) Browse:
   - Database: `bark_agent`
   - Table: `leads`

### Option B: psql (CLI)

#### Open psql
```powershell
docker exec -it bark_agent_postgres psql -U postgres -d bark_agent
```
This opens an interactive SQL shell inside the container.

#### List tables
```sql
\dt
```

#### View leads (latest first)
```sql
SELECT
  id,
  title,
  budget,
  location,
  score,
  score_reason,
  created_at
FROM leads
ORDER BY created_at DESC;
```

#### View a single lead (including proposal text)
```sql
SELECT *
FROM leads
WHERE id = 1;
```

#### View only high quality leads
```sql
SELECT id, title, budget, location, score, created_at
FROM leads
WHERE score > 0.8
ORDER BY created_at DESC;
```

#### Exit psql
```sql
\q
```

---

## Demo: Delete/Reset Leads (So you can re-scrape new ones)

For demonstration you typically want a clean slate so you can see new rows appear.

### Reset all leads (recommended for PoC demos)
Run:
```powershell
docker exec -it bark_agent_postgres psql -U postgres -d bark_agent -c "TRUNCATE TABLE leads RESTART IDENTITY;"
```
Explanation:
- `TRUNCATE` removes all rows from `leads`
- `RESTART IDENTITY` resets the autoincrement `id` counter back to 1

After resetting:
1) Click `Scrape Leads` in the UI (or call `/scrape-leads`)
2) Click `Process Leads`
3) Click `Refresh`

---

## Common Issues & Troubleshooting

### 1) Bark login shows captcha/2FA
If login cannot complete, the scraper will fall back to mock leads (so the AI and proposal pipeline still demonstrate).
Log indicators include messages like:
- `Still on login page after submit; possible captcha/2FA.`

### 2) Scrape finds zero leads
This can happen if:
- UI selectors changed
- listing page layout differs by locale/account state

### 3) OpenAI errors (quota / rate limits)
Logs may show:
- `429 insufficient_quota`
- `429 Too Many Requests`

### 4) For viewing data in database
        Then to view the leads table:

        In the left sidebar, expand Servers → local → Databases → bark_agent
        Expand Schemas → public
        Click Tables
        Find and open leads
        To run the example query in pgAdmin:

        Go to the leads table → Query Tool (or right-click leads → Select Rows), then run:

        SELECT id, title, budget, location, score, score_reason, created_at
        FROM leads
        ORDER BY created_at DESC;

When this happens, processing may rely on fallback heuristic scoring so the worker does not crash (PoC demo continuity).


