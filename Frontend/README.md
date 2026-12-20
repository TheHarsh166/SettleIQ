# SettleIQ Frontend

React + Vite (JavaScript) + Tailwind CSS v4 frontend for **SettleIQ**, integrated with the FastAPI backend (`/api/v1`).

## Pages Implemented
- **Overview** (`src/pages/OverviewPage.jsx`): Live reconciliation KPIs, success rate chart, three-way match coverage, recent exceptions, AI investigations, and recent runs.
- **Payments** (`src/pages/PaymentsPage.jsx`): Payment summary, search/filters, transaction table, slide-over Payment Details drawer, and Initiate Payment modal (`POST /api/v1/payments`).
- **Reconciliation** (`src/pages/ReconciliationPage.jsx`): 2×2 rounded KPI cards, three-way source coverage, runs history, results table with filters/pagination, evidence drawer, and Run Reconciliation modal (`POST /api/v1/reconciliation/runs`).
- **Exceptions** (`src/pages/ExceptionsPage.jsx`): 2×2 KPI cards, exception queue with sorting/filtering, details drawer (sections A–E), lifecycle updates (`PATCH /api/v1/exceptions/{id}`), and AI investigation trigger (`POST /api/v1/investigations`).
- **AI Investigation** (`src/pages/InvestigationsPage.jsx`): LangGraph read-only investigation queue, 3-tab report/evidence/progress drawer, Start Investigation modal (`POST /api/v1/investigations`), and immutable human review (`PATCH /api/v1/investigations/{id}/review`).
- **Policy Assistant** (`src/pages/PolicyAssistantPage.jsx`): Grounded RAG Q&A (`POST /api/v1/policies/ask`) with expandable page citations and PDF Policy Documents library (`POST /api/v1/policies/upload`, `DELETE /api/v1/policies/{id}`).
- **Analytics & Evaluation** (`src/pages/AnalyticsPage.jsx`): Reconciliation performance, exception analytics, AI investigation evaluation (`GET /api/v1/analytics/overview`, `GET /api/v1/investigations`), synthetic evaluation summary, and JSON report export.

## Running Locally
```bash
npm install
npm run dev
```
The Vite dev server proxies `/api` and `/health` to `http://127.0.0.1:8000`.
