# SettleIQ — AI-Powered Payment Reconciliation & Investigation Platform

SettleIQ is a full-stack B2B fintech platform that performs **three-way payment reconciliation** (Internal Ledger ↔ PayU Gateway ↔ Settlement CSVs), manages **reconciliation exceptions**, answers policy questions via **pgvector RAG**, and runs a **read-only LangGraph AI Investigation Agent** with **human-in-the-loop review**.

---

## Architecture & Tech Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL (Neon + `pgvector`), Pydantic v2, `uv`, Pytest
- **AI / RAG**: Google Gemini (`text-embedding-004` 768-dim embeddings + `gemini-2.5-flash`), LangChain (`langchain-text-splitters`, `langchain-google-genai`), LangGraph (`StateGraph`, `ToolNode`), PyMuPDF (`fitz`)
- **Frontend**: React 19, Vite 6 (JavaScript), Tailwind CSS v4

---

## Project Structure

```text
SettleIQ/
├── Backend/
│   ├── alembic/                  # Database migrations (including pgvector + InvestigationRun)
│   ├── app/
│   │   ├── agents/investigation/ # LangGraph State, 6 read-only evidence tools, Graph + safeguards
│   │   ├── api/v1/               # FastAPI routers (payments, reconciliation, exceptions, policies, investigations, analytics)
│   │   ├── core/config.py        # Pydantic Settings (.env)
│   │   ├── db/                   # SQLAlchemy engine, session, declarative Base
│   │   ├── models/               # SQLAlchemy 2.0 models (Payment, Settlement, Exception, Policy, InvestigationRun)
│   │   ├── schemas/              # Pydantic v2 request/response & structured report schemas
│   │   ├── services/             # Business logic, ingestion, RAG QA, reconciliation engine, investigation lifecycle
│   │   └── main.py               # FastAPI app + CORS + health probes
│   ├── tests/                    # Pytest suites (reconciliation, policy RAG, LangGraph agent, evaluation)
│   ├── .env.example
│   └── pyproject.toml
├── Frontend/
│   ├── src/
│   │   ├── api/client.js         # Typed/structured API client with VITE_API_BASE_URL support
│   │   ├── components/           # Modals, Drawers, TopBarActions, Analytics sections
│   │   ├── pages/                # Overview, Payments, Reconciliation, Exceptions, AI Investigation, Policy Assistant, Analytics, Settings
│   │   ├── App.jsx               # Dynamic sidebar, live badges, workspace switcher, routing
│   │   └── index.css             # Tailwind v4 @theme Stitch design tokens
│   ├── .env.example
│   ├── vite.config.js            # Vite + Tailwind v4 + /api proxy to :8000
│   └── package.json
└── README.md
```

---

## Local Development

### 1. Backend
```powershell
cd Backend
cp .env.example .env   # Fill in DATABASE_URL (Neon) and GEMINI_API_KEY
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

### 2. Frontend
```powershell
cd Frontend
npm install
npm run dev
```
Open `http://localhost:5173` (Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`).

---

## Testing

```powershell
cd Backend
uv run python -m pytest tests/test_policy_pipeline.py tests/test_policy_qa.py tests/test_investigation_agent.py tests/test_investigation_lifecycle_and_review.py tests/test_investigation_evaluation.py -v
```

```powershell
cd Frontend
npm run build
```

---

## Deployment Guide

- **Database**: Neon PostgreSQL with `vector` (`pgvector`) extension enabled via Alembic migration `d9ea761bcea6`.
- **Backend (Render / Railway / Fly.io)**:
  - Root directory: `Backend`
  - Build command: `uv sync`
  - Start command: `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  - Env vars: `DATABASE_URL`, `GEMINI_API_KEY`, `PAYU_MERCHANT_KEY`, `PAYU_MERCHANT_SALT`
- **Frontend (Vercel / Netlify)**:
  - Root directory: `Frontend`
  - Build command: `npm run build`
  - Output directory: `dist`
  - Env var: `VITE_API_BASE_URL=https://<your-backend-domain>/api/v1`
