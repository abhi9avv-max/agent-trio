# AGENT TRIO — The Production Desk

> *"Plan with intelligence. Execute with precision. Verify with confidence."*

AGENT TRIO is an AI-powered event operations platform built for college fest committees, hackathon organisers, and student production teams. It pairs structured AI planning with deterministic financial/schedule verification and a human-in-the-loop Change Impact Engine.

---

## Architecture

| Layer | Stack & Location | Responsibility |
| --- | --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS (`frontend/`) | Editorial Production Desk UI (Warm Ivory `#F4F2EC`, Dark Ink `#242722`, Burnt Orange `#D76543`, Muted Olive `#78816A`, Neutral Stone `#DCD9D0`), responsive tables/cards, and interactive approval workflows. |
| **Backend API** | Python 3.13, FastAPI, Pydantic v2 (`backend/app/`) | Typed REST API (`/api/dashboard`, `/api/events`, Mastermind, Verification, Change Impact), input validation, and environment-based LLM config. |
| **Persistence** | SQLAlchemy + SQLite (`backend/agent_trio.db`) | Persistent storage for `events`, `tasks`, `budget_items`, `milestones`, `checklist_items`, `verification_checks`, `agent_activities`, `proposed_plans`, and `change_proposals`. |
| **AI & Rules** | `google-genai` SDK + Python Rule Engine (`backend/app/services/`) | Structured JSON planning via Gemini (with explicit Deterministic Demo Mode when unconfigured) and strict Python arithmetic/schedule verification. |

---

## Setup Instructions

### 1. Environment Variables
Copy `.env.example` to `.env` at the repository root:
```bash
cp .env.example .env
```
Configure:
- `LLM_PROVIDER=gemini` (or `demo` for deterministic sample mode)
- `GEMINI_API_KEY=<your-key>` (optional — if omitted, Mastermind runs in clearly labelled **Deterministic Demo Mode** and never exposes secrets)
- `GEMINI_MODEL=gemini-2.5-flash`

### 2. Backend Setup
```bash
cd backend
pip install -r requirements.txt
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173/`.

---

## Deploy to Google Cloud Run

The root [Dockerfile](Dockerfile) builds the React + Vite frontend bundle and serves both `/api/*` and the SPA from FastAPI on `$PORT` (`8080`).

### Option A — Deploy Directly from Google Cloud Shell (Recommended)
1. Open [Google Cloud Shell](https://shell.cloud.google.com/) and select your GCP project.
2. Clone and deploy in one step:
```bash
git clone https://github.com/abhi9avv-max/agent-trio.git
cd agent-trio
gcloud run deploy agent-trio \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --set-env-vars="LLM_PROVIDER=demo"
```
*(To enable live Gemini planning on Cloud Run, add `--set-env-vars="LLM_PROVIDER=gemini,GEMINI_API_KEY=YOUR_KEY,GEMINI_MODEL=gemini-2.5-flash"` or mount `GEMINI_API_KEY` from Secret Manager.)*

---

## Deploy to Vercel

The repo is configured with [vercel.json](vercel.json), [api/index.py](api/index.py), and [requirements.txt](requirements.txt) to serve the Vite React SPA at `/` and the FastAPI backend at `/api/*`:

1. In Vercel Project Settings → **Build and Deployment**, keep **Root Directory** blank (`.`) and **Framework Preset** as **Other** (or **Vite**).
2. Vercel runs `cd frontend && npm ci && npm run build`, serves `frontend/dist`, and rewrites `/api/(.*)` to `/api/index` (`backend/app/main.py`).
3. *(Optional)* Add `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, and `GEMINI_MODEL=gemini-2.5-flash` in Vercel Project Settings → Environment Variables (defaults to Deterministic Demo Mode).
4. **Note on SQLite on Vercel**: Serverless functions write SQLite to ephemeral `/tmp/agent_trio.db` per container instance; for durable multi-instance persistence in production, set `DATABASE_URL` to a managed Postgres database.

---

## Three-Agent System & Roles

1. **Agent 1 — Mastermind (`backend/app/services/mastermind.py`)**
   - Generates structured JSON plans (`event_strategy`, `tasks`, `budget_allocations`, `preparation_timeline`, `potential_risks`) using Google Gemini (`response_schema=MastermindPlanSchema`) or explicit Demo Mode.
   - Always saves proposals as **Proposed Plans** (`status="pending"`). Tasks and budget items are only committed to SQLite after explicit human approval (`POST /api/events/{id}/mastermind/plans/{plan_id}/approve`), with duplicate-approval protection (`409 Conflict`).

2. **Agent 2 — Workhorse (`backend/app/routers/events.py`, `backend/app/services/change_impact.py`)**
   - Manages operational execution inside the Event Workspace: task CRUD (`Todo`, `In Progress`, `Completed`, `Blocked`), budget expense tracking with overrun warnings, operational checklists, and the **Change Impact Engine** (before-and-after simulations requiring organiser approval before mutating budgets or headcounts).

3. **Agent 3 — Devil's Advocate (`backend/app/services/verification.py`)**
   - **Deterministic Python Rule Engine** (authoritative for all numbers & schedules):
     - `CAP-001`: Expected attendance vs venue capacity
     - `BUD-001` / `BUD-002` / `BUD-003`: Planned & actual totals vs sanctioned budget ceiling
     - `SCH-001` / `SCH-002` / `SCH-003`: Event time window, task deadlines vs event date, milestone overlaps
     - `OWN-001`: Unassigned tasks
     - `PLN-001` / `CHK-001` / `CHK-002`: Plan & checklist readiness
   - **AI Qualitative Review** (strictly separated): Runs via Gemini only when a live API key is configured; never fabricates AI findings in Demo Mode.

---

## Prompt Documentation (Mastermind)

Mastermind sends event metadata (`name`, `event_type`, `event_date`, `start_time`, `end_time`, `venue_name`, `location`, `expected_attendees`, `venue_capacity`, `allocated_budget`, `description`, `special_requirements`, `additional_notes`) to Gemini with `response_mime_type="application/json"` and `response_schema=MastermindPlanSchema`, enforcing:
- 5–7 concrete tasks with priority (`low|medium|high|critical`), `YYYY-MM-DD` deadline, and `owner_role`.
- 4–5 INR budget allocations whose planned sum fits inside `allocated_budget`.
- 3–4 preparation timeline milestones and 2–4 risk/mitigation pairs.

---

## End-to-End Hackathon Demo Workflow

1. **Dashboard Overview (`/`)**: Show active campus productions (`FEST-201`, `HACK-104`, `WORK-089`), INR budget utilization, and prioritised `Requires Organiser Attention` triage items (`CAP-001`, `SCH-003`).
2. **Create Event (`New Event`)**: Register a new event (e.g., *Spring Hack 2026*, ₹1,00,000 budget, 200 attendees / 250 capacity). Opens in `Planning` status with honest empty operational lists.
3. **Mastermind AI (`Event Workspace → Mastermind AI`)**: Click **Generate Event Plan**, inspect the Proposed Plan (clearly tagged Demo Mode or Gemini Live), then click **Approve & Save to Workspace**.
4. **Execution Tracking (`Tasks`, `Budget`, `Checklist`)**: Update task statuses (`In Progress` → `Completed`), record actual spend, and check off checklist items.
5. **Change Impact Engine (`Change Impact Engine`)**: Simulate a sudden `+₹10,000` venue cost spike; inspect before-and-after remaining budget, rebalancing suggestions, and affected tasks, then click **Approve & Apply Changes**.
6. **Independent Verification (`Verification Centre`)**: Click **Run Verification** to execute Devil's Advocate deterministic checks and review separated qualitative AI status.
7. **Audit & Closeout (`Agent Activity` & `Final Report`)**: Inspect the chronological backend audit trail and open **Final Report** for Planned vs Actual variance, completion %, verification sign-off, and print/PDF export.

---

## Known Limitations

- Without a `GEMINI_API_KEY` in `.env`, Mastermind runs in explicit **Deterministic Demo Mode** and Devil's Advocate runs deterministic Python rules only (qualitative AI review is skipped).
- Automated multi-turn LLM retry loops (e.g., auto-correcting Mastermind proposals via repeated Gemini calls) are intentionally omitted in favor of deterministic validation + human-in-the-loop approval for predictable latency and cost control.
- Visual rendering in a live Chrome DevTools session could not be automated in this environment due to Chrome remote debugging being disabled; verified via TypeScript compilation, Vite production build, and automated backend unit/integration tests.
