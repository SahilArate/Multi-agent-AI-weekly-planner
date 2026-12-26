<div align="center">

<svg width="860" height="160" viewBox="0 0 860 160" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="hbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f0c29"/>
      <stop offset="50%" stop-color="#302b63"/>
      <stop offset="100%" stop-color="#24243e"/>
    </linearGradient>
    <linearGradient id="hline" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#8B5CF6"/>
    </linearGradient>
  </defs>
  <rect width="860" height="160" rx="16" fill="url(#hbg)"/>
  <rect y="0" width="860" height="4" rx="2" fill="url(#hline)"/>
  <rect y="156" width="860" height="4" rx="2" fill="url(#hline)"/>
  <text x="430" y="72" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="42" font-weight="800" fill="#FFFFFF" letter-spacing="2">🧠 WeeklyAI</text>
  <text x="430" y="108" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="15" fill="#94A3B8">Multi-Agent AI Weekly Planner · LangGraph · FastAPI · Next.js</text>
  <text x="430" y="138" text-anchor="middle" font-family="Courier New,monospace" font-size="12" fill="#3B82F6">{ parallel agents · self-correcting plans · hybrid RAG memory · live streaming }</text>
</svg>

<br/>

[![CI](https://github.com/SahilArate/Multi-agent-AI-weekly-planner/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/SahilArate/Multi-agent-AI-weekly-planner/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-Visit%20App-3b82f6?style=for-the-badge&logo=vercel&logoColor=white)](https://multi-agent-ai-weekly-planner.vercel.app)
[![GitHub](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/SahilArate/Multi-agent-AI-weekly-planner)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://multi-agent-ai-weekly-planner-production.up.railway.app/docs)
[![License](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](LICENSE)

</div>

---

## 🤖 What is WeeklyAI?

WeeklyAI turns plain-English goals into a **validated weekly schedule**. A LangGraph workflow runs specialized AI agents in parallel, a code-based validator checks the result and sends it back for fixes when it breaks the rules, and a RAG memory makes each new plan aware of what you did and said in past weeks. Every step streams to your browser live.

> Type: *"Study DSA 2 hours daily, gym 3x a week, work on project 3 hours daily"*
> → Watch the agents work in real time → Get a conflict-free weekly calendar, usually in well under 30 seconds.

<!-- Add a demo GIF here once recorded:  ![Demo](docs/demo.gif) -->

---

## Architecture
┌──────────────────────────────────────────────────────────────────────┐
│  FRONTEND · Next.js 14 · TypeScript · Tailwind · Zustand             │
│  Landing · Plan · Today · Templates · Analytics · Chat · Dashboard   │
└───────────────────────────────────┬──────────────────────────────────┘
                                    │
                                    │  REST + WebSocket · JWT login token
                                    │
┌───────────────────────────────────▼──────────────────────────────────┐
│  BACKEND · FastAPI (async)                                           │
│  Auth (JWT) · Per-user rate limits · Input limits · Generic errors   │
│  /api/plan  /api/chat  /api/feedback  /api/memories  /api/ws/plan    │
└───────────┬───────────────────────┬───────────────────────┬──────────┘
            │                       │                       │
 ┌──────────▼──────────┐ ┌──────────▼──────────┐ ┌──────────▼──────────┐
 │ LANGGRAPH WORKFLOW  │ │ RAG MEMORY          │ │ SUPABASE            │
 │                     │ │                     │ │                     │
 │ Parallel start:     │ │ Hybrid search:      │ │ Auth (JWT)          │
 │  Goal · Calendar    │ │  vector (meaning)   │ │ Postgres:           │
 │  Energy · Memory    │ │  keyword (exact)    │ │  plans              │
 │    ▼                │ │  merged by RRF      │ │  user_memories      │
 │ Balance → Planner   │ │                     │ │   vector + tsvector │
 │    ▼                │ │ Gemini embeddings   │ │ Row Level Security  │
 │ Validator (code)    │ │ 768 dimensions      │ │ Storage: avatars    │
 │ retry up to 3x      │ │ Keyword fallback    │ │                     │
 └──────────┬──────────┘ └──────────┬──────────┘ └─────────────────────┘
            │                       │
 ┌──────────▼──────────┐ ┌──────────▼──────────┐
 │ GROQ LLM            │ │ GEMINI API          │
 │ openai/gpt-oss-120b │ │ embeddings          │
 │ structured output   │ │ (or OpenAI)         │
 └─────────────────────┘ └─────────────────────┘

## ✨ What makes it different

| | |
|---|---|
| **LLMs for language, code for logic** | LLMs are unreliable at time arithmetic. The LLM only extracts busy blocks from text; free slots, hour totals, colors and sorting are computed by tested Python code. |
| **Self-correcting plans** | A plain-code validator checks every plan for overlaps, events outside free time, overloaded days and goal-hour mismatches. Problems go back to the Planner with exact details, for up to 3 attempts. |
| **Parallel multi-agent graph** | Goal, Calendar, Energy and Memory agents run at the same time on a LangGraph `StateGraph`. Dependent agents wait for exactly what they need. |
| **Hybrid RAG memory** | pgvector semantic search plus Postgres keyword search, merged with Reciprocal Rank Fusion. If the embedding service is down, keyword search still works. |
| **Fails safe** | Memory is best-effort: any memory failure is logged and the plan is still generated. |
| **Secure by default** | Login required on all AI routes, per-user rate limits, input length limits, Row Level Security, generic client-side errors. |

---

## 🏗️ Architecture

### System overview

```mermaid
flowchart LR
    U["Browser<br/>Next.js 14 + TypeScript"] -->|"REST + WebSocket (JWT)"| API["FastAPI backend"]
    API -->|"verify token"| AUTH["Supabase Auth"]
    API --> G["LangGraph workflow<br/>5 agents + validator"]
    G -->|"structured output"| LLM["Groq LLM<br/>gpt-oss-120b"]
    G -->|"hybrid search"| MEM["RAG memory service"]
    MEM -->|"embed text"| EMB["Gemini embeddings"]
    MEM --> DB[("Supabase Postgres<br/>plans + user_memories")]
    API --> DB
```

### The planning workflow (LangGraph)

```mermaid
flowchart TD
    S([Start]) --> GA["Goal Agent<br/>parse goals"]
    S --> CA["Calendar Agent<br/>find free slots"]
    S --> EA["Energy Agent<br/>peak hours"]
    S --> MA["Memory Agent<br/>hybrid RAG search"]
    GA --> BA["Balance Agent<br/>check workload"]
    CA --> BA
    BA --> PA["Planner Agent<br/>build the schedule"]
    EA --> PA
    MA --> PA
    PA --> V{"Validator<br/>plain code"}
    V -->|"issues and attempts left"| PA
    V -->|"valid or max attempts"| E([Final plan])
```

The validator's complaints are passed back to the Planner as feedback, for example *"Monday: 'Gym' (13:00-15:00) is not inside a free slot"*. If all attempts still have issues, the best attempt is returned together with the remaining issues.

### RAG memory lifecycle

```mermaid
flowchart LR
    subgraph Write["Write path"]
        SP["Save plan or send feedback"] --> TXT["Build memory text"]
        TXT --> EMB1["Embed with Gemini"]
        EMB1 --> STORE[("user_memories<br/>vector 768 + tsvector")]
    end
    subgraph Read["Read path"]
        Q["New plan request"] --> HS["Hybrid search"]
        STORE --> HS
        HS --> CTX["Top memories in the Planner prompt"]
    end
```

### Hybrid search (semantic + keyword)

```mermaid
flowchart LR
    Q["Query text"] --> E["Embedding"]
    Q --> K["Keyword query<br/>Postgres full-text"]
    E --> V["Vector rank<br/>cosine similarity"]
    K --> W["Keyword rank<br/>ts_rank"]
    V --> R["Reciprocal Rank Fusion"]
    W --> R
    R --> T["Top K memories"]
```

Semantic search finds *"workout"* when the memory says *"gym"*. Keyword search finds exact terms like *"LeetCode"*. Merging both rankings in one SQL function gives better recall than either alone, and keyword search is the fallback when embeddings are unavailable.

---

## 🤖 The agents

| Agent | Role | Where the logic lives |
|---|---|---|
| 🎯 **Goal Agent** | Turns free text into structured goals (hours per week, priority, category) | LLM, validated against a Pydantic schema |
| 📅 **Calendar Agent** | Extracts busy blocks from "College 9am to 3pm Mon-Fri" | LLM extracts, **code computes** free slots and hours |
| ⚡ **Energy Agent** | Maps peak and low energy windows | LLM |
| 🧠 **Memory Agent** | Retrieves relevant memories of past plans and feedback | Hybrid search over pgvector |
| ⚖️ **Balance Agent** | Checks daily load and life-area balance | LLM |
| 📋 **Planner Agent** | Produces the final schedule from all inputs | LLM, then **code** validates, colors, sorts and totals |
| ✅ **Validator** | Overlaps, free-slot fit, overload, goal hours | Plain code, unit tested |

All LLM calls go through one helper (`app/core/llm.py`) that returns **validated Pydantic objects** with automatic retries, so there is no hand-written JSON parsing.

---

## 🧰 Features

| Feature | Description |
|---|---|
| 🤖 **Multi-agent planning** | Parallel LangGraph workflow with validator and retry loop |
| ⚡ **Live streaming** | WebSocket streams each agent's progress, including validator retries |
| 📅 **Weekly calendar** | Mon-Sun grid with color-coded, prioritized events |
| 🧠 **RAG memory** | Saved plans become memories that personalize future plans |
| 🗂️ **Memory API** | Users can send feedback and list or delete everything the system remembers about them |
| ✅ **Today's Focus** | Task checklist with Pomodoro timer |
| 📊 **Analytics** | Hours by category, activity by day, plan history |
| 💬 **AI Chat** | Ask about your plan with conversation history; suggests changes |
| 📋 **Templates** | 8 pre-built goal templates |
| 🔐 **Auth** | Supabase email auth with JWT, email verification, saved plans per user |
| 👤 **Profile** | Personal details and profile picture upload |
| 🧪 **Quality** | 53 backend tests, ruff lint, GitHub Actions CI |

### Current behavior and limitations

- **Login is required** to generate a plan, parse goals or use chat.
- The generated events are one weekly schedule; the duration setting (1-52 weeks) controls how long a saved plan is considered active.
- Today's task completion is stored in browser `localStorage`, not in the database.
- Plan chat can suggest changes but does not edit or save plan events.
- The WebSocket streams per-agent status and results, not token-by-token model output.
- Rate limits are kept **in memory**: they reset on restart and are counted per server instance.
- The feedback and memory-management endpoints exist in the API; their frontend screens are not built yet.
- Memory features need `EMBEDDING_API_KEY`. Without it the app still plans, just without memories.

---

## 🛠️ Tech stack

### Frontend
| Tech | Use |
|---|---|
| Next.js 14 (App Router) + TypeScript | UI framework |
| Tailwind CSS | Styling |
| Zustand | Global state |
| Axios + WebSocket API | REST calls and live agent streaming |

### Backend
| Tech | Use |
|---|---|
| FastAPI (async) | REST and WebSocket API |
| LangGraph + LangChain | Agent workflow and structured LLM output |
| Groq (`openai/gpt-oss-120b`, configurable) | LLM inference |
| Gemini embeddings (OpenAI supported) | 768-dimension vectors for memory |
| Supabase | Postgres, Auth, Storage |
| pgvector + Postgres full-text | Hybrid memory search |
| Pydantic + pydantic-settings | Schemas and typed configuration |
| pytest + ruff | Tests and linting |

### Infrastructure
| Tech | Use |
|---|---|
| Vercel | Frontend hosting |
| Railway (or any Python host) | Backend hosting |
| Supabase | Managed database |
| GitHub Actions | CI: backend lint + tests, frontend lint + build |
| Docker | Local development |

> Redis is not used by the application. The Docker Compose file still starts a Redis container; it is not required.

---

## 🧭 Design decisions

| Decision | Why |
|---|---|
| **Validator in code, not another LLM** | Overlaps and hour totals are deterministic problems. Code is exact, free and unit testable. The LLM only has to react to concrete error messages. |
| **Parallel graph** | Goal, Calendar, Energy and Memory don't depend on each other, so they run together and memory retrieval adds no waiting time. |
| **pgvector instead of Pinecone or Qdrant** | Memories are small, per-user and need transactional consistency with auth. One database means Row Level Security, cascade deletes and hybrid search in one SQL function. A dedicated vector database would make sense at tens of millions of vectors. |
| **Hybrid search with RRF** | Semantic search alone misses exact terms; keyword search alone misses synonyms. RRF merges ranks without tuning score scales. |
| **Memory as untrusted data** | Memories are put in the prompt as notes, and the Planner is told never to follow instructions inside them. |
| **Best-effort memory** | A memory outage must never block planning, so every memory call degrades to "no memories". |
| **Token in the first WebSocket message** | Browsers can't set headers on WebSockets, and URL query strings end up in logs. |
| **Service-role writes only** | The `user_memories` table has no insert policy for users, so memories can't be forged with the public anon key. |

---

## 🚀 Getting started

### Prerequisites
- Node.js 18+
- **Python 3.11** (matches production)
- Git
- A [Groq API key](https://console.groq.com/)
- A [Supabase project](https://supabase.com/)
- An embedding key from [Google AI Studio](https://aistudio.google.com/apikey) (free tier) or OpenAI. Optional, but required for memory.

### 1. Clone the repo
```bash
git clone https://github.com/SahilArate/Multi-agent-AI-weekly-planner.git
cd Multi-agent-AI-weekly-planner
```

### 2. Set up the database
In the Supabase SQL Editor, run these files from `backend/sql/` (all are safe to re-run):

1. `profile_setup.sql` (new projects) or `profile_avatar_migration.sql` (existing projects)
2. `user_memories.sql`: pgvector table, indexes, Row Level Security
3. `hybrid_search.sql`: keyword index and hybrid search function

Also create the `plans` table (see [Database schema](#-database-schema)).

### 3. Set up the backend
```bash
cd backend

python -m venv venv
# Windows
venv\Scripts\activate
# Mac/Linux
source venv/bin/activate

pip install -r requirements.txt

cp .env.example .env      # PowerShell: Copy-Item .env.example .env
# Fill in your keys in .env

uvicorn app.main:app --reload --port 8000
```

Backend: `http://localhost:8000` · API docs: `http://localhost:8000/docs`

### 4. Set up the frontend
```bash
cd frontend
npm install
cp .env.example .env.local   # PowerShell: Copy-Item .env.example .env.local
# Fill in your values in .env.local
npm run dev
```

Frontend: `http://localhost:3000`. Run backend and frontend in separate terminals.

### 5. Or run with Docker
Create and fill in `backend/.env` and `frontend/.env.local` first.
```bash
docker-compose up --build
```

---

## 🔑 Environment variables

### Backend (`backend/.env`)
```env
# Required
GROQ_API_KEY=your_groq_api_key
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_supabase_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_role_key
FRONTEND_URL=http://localhost:3000

# RAG memory (the app still plans without it)
EMBEDDING_PROVIDER=gemini        # gemini or openai
EMBEDDING_API_KEY=your_embedding_api_key

# Optional tuning (defaults shown)
LLM_MODEL=openai/gpt-oss-120b
PLAN_MAX_ATTEMPTS=3              # validator retry limit
PLAN_RATE_LIMIT_PER_HOUR=10
CHAT_RATE_LIMIT_PER_HOUR=60
MEMORY_TOP_K=5
MEMORY_MIN_SIMILARITY=0.5
```

### Frontend (`frontend/.env.local`)
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_SUPABASE_URL=your_supabase_project_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
```

Keep `SUPABASE_SERVICE_KEY` and `EMBEDDING_API_KEY` on the backend only. Never put them in a `NEXT_PUBLIC_` variable. Embeddings from different providers are not comparable, so pick one provider and keep it (the database column is fixed at 768 dimensions).

---

## 📡 Backend API

All routes below except `/` and `/health` require `Authorization: Bearer <token>`. The WebSocket takes the token in its first message.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/`, `/health` | Status and health check |
| `POST` | `/api/goals/parse` | Parse goal text into structured goals |
| `POST` | `/api/plan/generate` | Run the full workflow and return JSON (rate limited) |
| `WS` | `/api/ws/plan` | Run the workflow and stream live progress (rate limited) |
| `POST` | `/api/plan/save` | Save a plan; also stores a memory of it |
| `GET` | `/api/plans/me` | List the user's saved plans |
| `POST` | `/api/chat` | Chat with plan context and history (rate limited) |
| `POST` | `/api/feedback` | Save feedback as a memory |
| `GET` | `/api/memories` | List the user's memories |
| `DELETE` | `/api/memories/{id}` | Delete one memory |
| `DELETE` | `/api/memories` | Delete all of the user's memories |
| `POST` | `/api/auth/signup`, `/api/auth/login`, `/api/auth/logout` | Account routes |
| `POST` | `/api/auth/forgot-password`, `/api/auth/reset-password` | Password recovery (the frontend reset page uses the Supabase client) |
| `GET`, `PUT` | `/api/profile` | Read or update the profile |
| `POST`, `DELETE` | `/api/profile/avatar` | Upload or remove the profile picture |

### WebSocket protocol
Send one JSON message after connecting:
```json
{ "token": "<jwt>", "goals": "...", "commitments": "...", "preferences": "..." }
```
Receive a stream of events:
```json
{ "agent": "Calendar Agent", "status": "thinking | done | error | complete", "message": "...", "data": { } }
```
The final `complete` event includes `events`, `week_summary`, `total_hours`, `validation_issues`, `attempts` and `memories_used`.

---

## 📁 Project structure

```
Multi-agent-AI-weekly-planner/
├── .github/workflows/ci.yml       ← CI: lint + tests + build
├── backend/
│   ├── app/
│   │   ├── main.py                ← FastAPI entry point
│   │   ├── agents/                ← goal, calendar, energy, balance, planner + orchestrator.py (LangGraph)
│   │   ├── api/                   ← plan, chat, memory, auth, profile routes
│   │   ├── core/
│   │   │   ├── config.py          ← typed settings
│   │   │   ├── llm.py             ← structured-output LLM helper with retries
│   │   │   ├── scheduling.py      ← free-slot math (pure code)
│   │   │   ├── validation.py      ← schedule validator (pure code)
│   │   │   ├── security.py        ← JWT auth dependency
│   │   │   └── rate_limit.py      ← per-user sliding-window limiter
│   │   ├── rag/
│   │   │   ├── embeddings.py      ← Gemini / OpenAI embeddings client
│   │   │   ├── memory.py          ← save and hybrid-search memories
│   │   │   └── plan_memory.py     ← turn a saved plan into memory text
│   │   └── db/supabase_client.py
│   ├── sql/                       ← profile, user_memories, hybrid_search
│   ├── tests/                     ← 53 pytest tests
│   ├── requirements.txt · requirements-dev.txt
│   ├── ruff.toml · pytest.ini
│   └── Dockerfile · Procfile · runtime.txt
├── frontend/
│   └── src/
│       ├── app/                   ← landing, plan, today, templates, analytics, chat, dashboard, profile, auth pages
│       ├── components/            ← Navbar, AgentStream, WeeklyCalendar
│       └── lib/                   ← api.ts, store.ts, supabase.ts
├── docker-compose.yml
└── README.md
```

---

## 🧪 Testing and CI

```bash
# Backend (from backend/)
pip install -r requirements-dev.txt
ruff check .
pytest -q          # 53 tests, no API keys needed

# Frontend (from frontend/)
npm run lint
npm run build
```

The backend tests replace the LLM, the database and the embedding service with fakes, so they run in seconds and cost nothing. They cover:
- the schedule validator and free-slot math
- the graph's retry loop and live streaming
- the rate limiter and auth dependency
- hybrid search, keyword fallback and memory saving
- the memory API, including per-user scoping of every query

GitHub Actions runs backend lint and tests plus frontend lint and build on every push to `main` and on every pull request.

---

## 🌐 Deployment

1. Create a Supabase project, configure email/password auth, and run the SQL files from `backend/sql/`.
2. Deploy `backend/` to Railway (or any Python host) with the required variables above. Start command:
   ```
   uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```
   Check `<backend-url>/health` after deploying.
3. Deploy `frontend/` to Vercel with `NEXT_PUBLIC_API_URL` (the backend origin), `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY`.
4. **Deploy backend and frontend together.** The plan page sends the login token with the WebSocket request, which older backends don't expect and newer backends require.
5. Add custom frontend domains to the CORS allow-list in `backend/app/main.py`.
6. In Supabase **Authentication → URL Configuration**, set the site URL to your frontend origin and add `<frontend-origin>/reset-password` to the redirect URLs.

<details>
<summary><b>⚠️ Supabase free tier pauses after a week of inactivity</b></summary>

On the free tier, Supabase pauses a project after about a week without activity.

**Symptoms:** signup or login errors, and backend logs showing `[Errno -2] Name or service not known` or `timed out`.

**Fix:** open the Supabase dashboard, click **Restore project**, wait 2 to 3 minutes, then redeploy the backend.

**Prevention:** visit the app weekly, or upgrade to Pro.
</details>

<details>
<summary><b>📧 Email verification and sign-in notes</b></summary>

- Signup confirmation uses the email link configured under Supabase **Authentication → Email Templates**.
- A successful signup response does not prove an email was sent; the app shows a generic message so it doesn't reveal whether an address is registered. Check **Authentication → SMTP Settings** and the email logs, and configure a custom SMTP provider for reliable delivery.
- A 404 from `<backend-url>/health` means `NEXT_PUBLIC_API_URL` isn't pointing at this backend.
- Password login requires the account to exist under **Authentication → Users** in the same project.
</details>

---

## 📊 Database schema

```sql
-- Saved weekly plans
create table if not exists public.plans (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  goals text not null,
  commitments text not null,
  preferences text not null,
  week_start date not null,
  events jsonb not null default '[]'::jsonb,
  week_summary text not null,
  total_hours numeric not null default 0,
  duration_weeks integer not null default 1,
  created_at timestamptz not null default now()
);
```

**`user_memories`** (see `backend/sql/user_memories.sql` and `hybrid_search.sql`):

| Column | Purpose |
|---|---|
| `user_id` | Owner. Row Level Security lets users read and delete only their own rows. |
| `kind` | `plan_summary`, `goal`, `feedback`, `preference` or `completion` |
| `content` | The memory text (max 2000 characters) |
| `embedding` | `vector(768)`, HNSW index with cosine distance |
| `fts` | Generated `tsvector` column, GIN index for keyword search |
| `source_id` | Prevents duplicates, for example one memory per saved plan |

Writes happen only through the backend's service-role key. The search function `hybrid_search_user_memories` can only be called by the service role.

The profile page needs a `profiles` table and a public avatar bucket: run [`backend/sql/profile_setup.sql`](backend/sql/profile_setup.sql) for new projects, or [`profile_avatar_migration.sql`](backend/sql/profile_avatar_migration.sql) to add the missing column to an existing table.

---

## 🗺️ Roadmap

- [ ] Frontend: feedback box after a plan, "What I remember about you" page, Memory panel in the agent stream
- [ ] Store task completion in the database and feed it back as memories
- [ ] Chat that can edit plan events (with a diff preview and undo)
- [ ] Google Calendar sync
- [ ] Redis-backed rate limiting for multi-instance deployments
- [ ] LLM evaluation suite: plan validity rate, latency and cost across a fixed set of prompts
- [ ] Tracing with LangSmith or Langfuse

---

## 👨‍💻 Built by

**Sahil Arate**, Full-Stack Developer & AI Engineer

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0077B5?style=flat-square&logo=linkedin)](https://www.linkedin.com/in/sahil-arate-ba9a14254/)
[![Portfolio](https://img.shields.io/badge/Portfolio-Visit-FF5722?style=flat-square&logo=vercel)](https://sahil-portfolio-orpin.vercel.app)
[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=flat-square&logo=github)](https://github.com/SahilArate)

---

<div align="center">
  <sub>⭐ If you found this useful, drop a star. It keeps me going!</sub>
</div>