# Warehouse Copilot — Frontend Architecture

## 1. Overview

The frontend provides an integrated operational
intelligence workspace for the Warehouse Intelligence
& Operations Copilot.

It connects to the existing FastAPI backend through
versioned REST endpoints.

The application contains three primary workspaces:

- Conversational warehouse investigations.
- Operational analytics dashboard.
- System monitoring and capability discovery.

## 2. Technology Stack

- Node.js 24.22.0
- npm 11.19.1
- React 19.3.1
- TypeScript 6.0.3
- Vite 8.4.1
- Tailwind CSS 4.3.5
- Lucide React 1.88.0
- Recharts 3.11.3
- React Router 7.18.7
- React Markdown 10.1.0
- Remark GFM 4.0.1
- ESLint 10.16.0

## 3. Frontend Architecture

src/
    api/
        client.ts
    types/
        api.ts
    hooks/
        useConversations.ts
        useSystemStatus.ts
    components/
        layout/
        chat/
        dashboard/
        evidence/
        risk/
        common/
    pages/
        CopilotPage.tsx
        DashboardPage.tsx
        SystemPage.tsx
    App.tsx
    index.css

The application separates API communication,
state management, reusable UI components,
visualisations and page-level orchestration.

## 4. Application Navigation

Routes:

- / : Conversational Copilot.
- /dashboard : Operational analytics.
- /system : System monitoring.

React Router manages client-side navigation.

Conversation state is maintained within the
shared application workspace.

Dashboard and system pages use React.lazy
and Suspense for route-based code splitting.

## 5. API Integration

A centralised Fetch-based API client provides:

- Typed request and response contracts.
- HTTP error handling.
- Backend connectivity error handling.
- AbortSignal support.
- Empty HTTP 204 response handling.
- Readiness HTTP 503 response handling.
- Configurable backend base URL.

The default development API address is:

http://127.0.0.1:8000

Frontend configuration uses VITE_API_BASE_URL.

TypeScript contracts provide compile-time
type checking, not runtime response validation.

Automatic POST retries are deliberately avoided
to prevent duplicate investigations.

## 6. Conversational Interface

The Copilot supports:

- New investigation creation.
- Suggested warehouse queries.
- Free-text questions.
- Markdown response rendering.
- Context-aware follow-up questions.
- Conversation history.
- Conversation deletion.
- Investigation loading states.
- Structured error feedback.
- Supporting evidence inspection.

The maximum query length is 2000 characters.

The frontend displays the six most recent
conversation turns, matching backend history limits.

## 7. Conversation State Management

A custom React hook manages:

- Conversation summaries.
- Active conversation identifier.
- Displayed investigation turns.
- Pending user queries.
- Error states.
- Investigation operation locks.
- Structured response caching.

A synchronous ref-based operation lock prevents
duplicate local submissions.

The backend remains authoritative for session
management and investigation concurrency.

Structured responses are cached in browser memory,
with a maximum of 50 cached responses.

This cache is not persistent.

Refreshing the browser removes cached structured
evidence, while backend conversation text may
remain available until expiration or restart.

## 8. Evidence and Agent Activity

The investigation inspector exposes:

- Investigation identifier.
- Execution duration.
- Iteration count.
- Tool call count.
- Tool arguments.
- Tool execution status.
- Tool execution duration.
- Supporting source data.
- Evidence identifiers.
- Citations.
- Context resolution.
- Warnings and limitations.

The inspector displays recorded execution events,
not private model reasoning.

## 9. Operational Dashboard

Dashboard metrics are retrieved from the
PostgreSQL-backed FastAPI dashboard service.

Supported visualisations include:

- Operational KPI cards.
- Order fulfilment bar charts.
- Inventory status donut charts.
- Resolved and unresolved discrepancy charts.
- Historical delivery performance.
- Picking task status counts.

Warehouse filtering supports the three
synthetic warehouse identifiers.

Obsolete dashboard requests are cancelled
when filters change.

Inventory positions are explicitly distinguished
from material quantities.

Delivery performance excludes censored orders
whose deadlines exceed the observed dataset.

All operational metrics describe synthetic
historical data.

## 10. ML Risk Visualisation

Machine learning evidence is rendered through
a specialised risk assessment component.

The component displays:

- Historical model risk score.
- Risk classification.
- Classification decision threshold.
- Hours until deadline.
- Allocation progress.
- Picking progress.
- Dispatch progress.
- Stock coverage.
- Quality-held material lines.
- Warehouse task backlog.
- Historical snapshot timestamp.
- Model version.
- Operational indicators.

A lightweight SVG gauge visualises the score.

Missing or invalid prediction values are handled
explicitly rather than replaced with invented data.

The score is uncalibrated and must not be interpreted
as a guaranteed probability of future delay.

Operational indicators are not causal explanations.

## 11. System Monitoring

The system monitoring page exposes:

- Dependency readiness.
- Required and optional dependencies.
- Dependency execution durations.
- Registered intelligence tools.
- Inspectable tool input schemas.
- Agent configuration.
- Conversation limits.
- Implemented capabilities.
- Readiness limitations.

The application header checks readiness every
60 seconds after the previous check completes.

Overlapping readiness polling is avoided.

Readiness does not guarantee successful model
inference or complete artifact integrity.

## 12. Design System

The interface uses a dark operational theme with
reusable Tailwind CSS design tokens.

The layout contains:

- Responsive navigation sidebar.
- Application header.
- Central conversational workspace.
- Investigation inspector panel.
- Responsive dashboard cards.

The design prioritises readable operational data,
consistent colours and explicit investigation status.

No additional heavyweight UI framework is required.

## 13. Performance Optimisation

Dashboard and monitoring pages are lazy-loaded.

Final production build measurements:

| Asset | Original kB | Gzip kB |
|---|---:|---:|
| Main application | 466.58 | 144.74 |
| Dashboard | 468.93 | 132.15 |
| System monitoring | 10.79 | 3.00 |
| Shared chunk | 0.35 | 0.24 |
| CSS | 25.25 | 5.78 |
| HTML | 0.42 | 0.29 |
| Total | 972.32 | 286.20 |

Production build: 1.91 seconds.

Modules transformed: 3085.

Dashboard and monitoring page chunks account for
approximately 50.7% of total emitted JavaScript.

An exact before-and-after initial download reduction
was not established because the complete
pre-optimisation baseline was not recorded.

## 14. Verification

Verified through browser screenshots:

- Frontend-to-backend connectivity.
- Five available backend dependencies.
- Dynamic PostgreSQL dashboard metrics.
- Context-aware conversational investigation.
- Supporting database evidence.
- Agent tool activity inspection.
- Low-risk ML score visualisation.

Observed movement tool execution: 54.62 ms.

Verified low-risk order: SYN-CO-00005027.
Displayed risk score: 6.22%.
Investigation execution: approximately 29.7 ms.

Remaining browser acceptance checks were
reported complete by the developer.

These checks are manual acceptance tests,
not an automated browser regression suite.

Final quality checks:

- TypeScript compilation passed.
- Production build passed.
- ESLint passed.
- npm audit reported zero vulnerabilities.
- node_modules and dist excluded from Git.

## 15. Alternatives and Trade-offs

### TypeScript versus JavaScript

TypeScript provides stronger compile-time API
contracts at the cost of additional type definitions.

### Native Fetch versus Axios

Native Fetch avoids another dependency and meets
the current HTTP integration requirements.

### Custom hooks versus Redux

Custom hooks provide sufficient shared state
management for the current application scope.

A dedicated state-management library may become
useful if the application grows substantially.

### Memory cache versus persistent evidence

In-memory caching simplifies local development.

Persistent investigation records would be preferable
for long-term operational auditing.

### Route splitting versus a single bundle

Route-based splitting reduces initially required
page code but introduces deferred loading on
first navigation.

### SVG versus another gauge library

An SVG risk gauge avoids introducing another
charting dependency.

## 16. Known Limitations

- No authentication or multi-user authorisation.
- No persistent conversation evidence storage.
- No streaming agent responses.
- No automated browser regression suite.
- No runtime validation of all API responses.
- Browser cancellation does not guarantee
  cancellation of backend execution.
- General LLM planning reliability remains limited.
- Final agent evaluation remains outstanding.
- Cosmetic Tailwind editor suggestions retained.
- Docker deployment remains pending.

## 17. Local Development

Start the backend from the project root:

python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

Start the frontend from the frontend directory:

npm install
npm run dev

Frontend:

http://127.0.0.1:5173

Backend API documentation:

http://127.0.0.1:8000/docs

Quality checks:

npm run lint
npm run build
npm audit

This is a local demonstration application using
synthetic historical warehouse data.
