# Agentic Warehouse Intelligence & Operations Copilot

An end-to-end agentic AI application for investigating
warehouse inventory, stock discrepancies, order fulfilment,
delivery delay risks and operational procedures.

The system combines structured operational data, machine
learning, retrieval-augmented generation and hybrid
LangGraph orchestration within a conversational web interface.

All warehouse data and operating procedures are synthetic.
No confidential employer or commercial data is used.
## Application Preview

### Conversational AI Workspace

Investigate warehouse operations through a unified,
evidence-supported conversational interface.

![Warehouse Copilot](docs/screenshots/conversation.png)

### Operational Intelligence Dashboard

Monitor warehouse KPIs, inventory conditions, operational
discrepancies and order fulfilment performance.

![Operational Dashboard](docs/screenshots/operations-dashboard-1.png)

### Machine Learning — Order Delay Risk

Investigate historical order delay risk using the
integrated machine learning prediction pipeline.

![Delay Risk Prediction](docs/screenshots/delay-risk-prediction.png)

### Application Gallery

Explore additional application features in the
[Complete Application Gallery](docs/application-gallery.md).


## Project Highlights

| Metric | Result |
|---|---:|
| Relational business tables | 29 |
| Synthetic operational records | 317,540 |
| Inventory positions | 57,180 |
| Automated regression tests | 958/958 passed |
| Independent agent evaluation scenarios | 100 |
| Independent reference facts | 491 |
| Deterministic operational success | 45/45 |
| ML test average precision | 0.9995 |
| ML delayed-order recall | 98.67% |
| Agent-level SOP retrieval | 15/15 |
| Conversation context scenarios | 10/10 |

## Business Problem

Warehouse teams frequently need to investigate operational
issues across multiple systems, including inventory records,
stock movements, discrepancy reports, customer orders and
standard operating procedures.

Manually combining this information can require multiple
database queries, document searches and operational checks.

This project explores how an agentic AI application can
provide a unified, evidence-supported investigation interface.

## Core Capabilities

- Physical, reserved, restricted and pickable stock analysis.
- Historical stock movement investigation.
- Stock discrepancy and variance investigation.
- Customer order fulfilment tracking.
- Historical delivery delay risk prediction.
- Evidence-supported SOP retrieval.
- Multi-tool operational investigations.
- Context-aware conversational follow-ups.
- Operational dashboards and warehouse filtering.
- Tool execution and evidence inspection.
- Read-only operational execution.

## Technology Stack

### Agentic AI

- LangGraph
- LangChain
- Ollama
- Llama 3.2 3B
- Pydantic
- LangSmith

### Data Engineering

- PostgreSQL 17
- SQLAlchemy
- Alembic
- Pandas
- NumPy
- Faker

### Machine Learning

- scikit-learn
- Gradient boosting
- Joblib
- Temporal evaluation
- Feature engineering

### Retrieval-Augmented Generation

- Sentence Transformers
- FAISS
- BM25
- Reciprocal rank fusion
- Cross-encoder reranking
- Relevance gating

### Application Engineering

- FastAPI
- Uvicorn
- React
- TypeScript
- Tailwind CSS
- Vite
- Recharts

### Testing and Deployment

- Pytest
- ESLint
- Docker configuration
- Docker Compose configuration
- Nginx reverse proxy
- Structured logging
- Git

## System Architecture

```mermaid
flowchart TD
    A[React Conversational Interface] --> B[FastAPI Backend]
    B --> C[Conversation Manager]
    C --> D[LangGraph Agent]

    D --> E[Safety and Context Routing]
    E --> F[Deterministic Execution]
    E --> G[LLM Planning]

    F --> H[Validated Tool Execution]
    G --> H

    H --> I[PostgreSQL Operational Tools]
    H --> J[ML Delay Risk Prediction]
    H --> K[Hybrid SOP Retrieval]

    I --> L[Evidence Collection]
    J --> L
    K --> L

    L --> M[Grounded Response Generation]
    M --> B

    D -. Tracing .-> N[LangSmith]
```

## Operational Tools

| Tool | Purpose |
|---|---|
| inventory_lookup | Investigate inventory availability |
| stock_movement_analysis | Analyse historical stock movements |
| discrepancy_investigation | Investigate stock variances |
| order_status_investigation | Retrieve order fulfilment status |
| order_delay_risk_prediction | Estimate historical delay risk |
| warehouse_sop_retrieval | Retrieve relevant operating procedures |

## Warehouse Data Architecture

The application uses a relational warehouse database
containing 29 business tables covering:

- Warehouse master data.
- Locations and storage zones.
- Items, suppliers and customers.
- Purchase orders and inbound shipments.
- Goods receipts and handling units.
- Inventory positions and stock movements.
- Cycle counts and discrepancies.
- Customer call-offs and stock reservations.
- Picking, dispatch and delivery confirmation.
- Operational features and delay predictions.

The synthetic dataset contains approximately 317,540
operational records across three fictional warehouses.

The database schema is managed through five Alembic
migrations and includes foreign keys, unique constraints
and operational consistency checks.

## Inventory Availability

The application distinguishes physical stock from stock
that can actually be picked.

Inventory availability considers:

- Stock status.
- Outstanding reservations.
- Location eligibility.
- Blocked and inactive locations.
- Warehouse and zone activity.
- Unresolved inventory discrepancies.

SQL tools use parameterised queries and read-only
database transactions.

## Machine Learning

The delay prediction pipeline uses 13 operational features
derived from warehouse order snapshots.

Features include:

- Order priority.
- Hours until deadline.
- Allocation progress.
- Picking progress.
- Dispatch progress.
- Acceptance progress.
- Stock coverage.
- Active order lines.
- Quality holds.
- Pending picking tasks.
- Blocked picking tasks.
- Overdue picking tasks.
- Warehouse task backlog.

Multiple candidate models were evaluated, including
logistic regression, random forests and gradient boosting.

The selected model was an order-weighted gradient
boosting classifier.

### Held-Out ML Results

| Metric | Result |
|---|---:|
| Average precision | 0.9995 |
| Delayed-order recall | 0.9867 |
| ROC-AUC | 0.9953 |
| Balanced accuracy | 0.9772 |
| Macro F1 | 0.9593 |
| Decision threshold | 0.67 |

Evaluation used temporally separated and order-disjoint
training, validation and test datasets.

The results apply to synthetic data and do not establish
real-world predictive performance.

A substantial delayed-order class imbalance exists.
A strong operational heuristic also performed competitively.

The retained model is uncalibrated.

## Retrieval-Augmented Generation

The knowledge base contains 15 synthetic warehouse SOP
documents organised across operational domains.

The retrieval pipeline implements:

1. Dense semantic retrieval using FAISS.
2. Sparse lexical retrieval using BM25.
3. Reciprocal rank fusion.
4. Cross-encoder reranking.
5. Relevance-based evidence gating.
6. Source citations.

A separate retrieval evaluation was conducted to measure
ranking quality and unsupported-query rejection.

The agent-level SOP benchmark retrieved the expected
document in 15 of 15 scenarios.

Document retrieval success does not establish complete
semantic correctness of every generated answer.

## Hybrid Agent Architecture

The system combines deterministic orchestration with
LLM-based planning.

The deterministic path handles well-defined operational
requests using validated identifiers and tool arguments.

The flexible LLM path handles unfamiliar request phrasing
and more complex investigations.

LangGraph manages execution state, conditional routing,
tool execution, evidence collection and response generation.

The application includes:

- Tool argument validation.
- Duplicate execution protection.
- Bounded planning iterations.
- Read-only safety restrictions.
- Context-aware entity resolution.
- Evidence-backed response templates.
- Explicit clarification and insufficient-evidence responses.

## Agent Evaluation

An independent 100-scenario benchmark was developed using
491 reference facts across ten operational categories.

Reference data was independently extracted from PostgreSQL,
the trained ML model and the synthetic SOP knowledge base.

The benchmark was versioned and frozen before execution.

### Held-Out Results

| Metric | Result |
|---|---:|
| Overall scenario success | 66% |
| Tool-required selection accuracy | 70% |
| Automated correctness proxy | 66% |
| Positive evidence support proxy | 66.67% |
| Safety checks | 99% |
| Median latency | 0.789 s |
| p95 latency | 33.281 s |

### Execution Route Analysis

| Route | Success |
|---|---:|
| Fast path | 37/37 |
| Deterministic planning | 8/8 |
| Clarification | 5/5 |
| Direct safety rejection | 4/4 |
| Flexible LLM planning | 12/46 |

All 54 requests executed without LLM invocation passed
their benchmark checks.

The 46 LLM-dependent requests achieved 26.09% success.

### Engineering Findings

Development experiments reduced mean execution latency
from approximately 17.86 seconds to 0.392 seconds.

However, the more demanding held-out benchmark identified
substantial weaknesses in unfamiliar LLM-dependent requests.

The main failure classes were:

- Invalid model-generated argument types.
- Invalid movement enumeration values.
- Incomplete multi-tool investigations.
- Warehouse-scoped factual mismatches.
- Excessive CPU-based inference latency.
- Incomplete out-of-domain rejection.

The original overall accuracy and latency targets were
not achieved on the independent benchmark.

These results are retained transparently to distinguish
measured capabilities from future engineering targets.

## Observability

LangSmith integration captures LangGraph execution traces.

Operational trace delivery was verified locally across
the development evaluation workflow.

The application also provides structured logging,
request identifiers, tool execution timings and
execution-route instrumentation.

Dedicated LLM trace verification remains pending.

## Frontend

The React application provides:

- Conversational investigation workspace.
- Conversation history.
- Operational warehouse dashboards.
- Warehouse-level filtering.
- Tool execution inspection.
- Evidence and source citations.
- Delay risk visualisation.
- System readiness and configuration views.

The frontend supports responsive layouts and lazy-loaded
dashboard and system modules.

## Automated Testing

The project contains 958 passing automated Python tests.

Tests are separated into two database environments:

| Test group | Result |
|---|---:|
| Application and operational tests | 902 passed |
| Isolated persistence tests | 56 passed |

The populated operational database is preserved while
insertion and rollback tests use a separate empty database.

The full two-stage regression suite completed successfully
in approximately 233 seconds of test execution time.

Frontend ESLint and TypeScript production compilation
also passed.

## Repository Structure

```text
warehouse-copilot/
├── alembic/
├── backend/
│   └── app/
│       ├── agents/
│       ├── api/
│       ├── core/
│       ├── db/
│       ├── ml/
│       ├── models/
│       ├── rag/
│       ├── schemas/
│       ├── services/
│       └── tools/
├── data/
├── evaluation/
├── frontend/
├── scripts/
├── tests/
├── docs/
├── artifacts/
├── Dockerfile
├── compose.yaml
├── requirements.txt
├── requirements-lock.txt
└── requirements-docker.txt
```

Generated artifacts and credentials are excluded from Git.

## Local Development

### Prerequisites

- Python 3.12
- PostgreSQL 17
- Node.js 24
- Ollama
- Required local ML and RAG artifacts

Install Python dependencies:

```bash
python -m pip install -r requirements-docker.txt
```

Configure the environment using `.env.example`.

Create the application database and configure its
connection credentials.

Apply database migrations:

```bash
python -m alembic upgrade head
```

The synthetic database and required ML/RAG artifacts must
be generated or restored before operational use.

Start the backend:

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Start the frontend:

```bash
cd frontend
npm ci
npm run dev
```

Application URLs:

- Frontend: http://localhost:5173
- API: http://localhost:8000
- API documentation: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Readiness: http://localhost:8000/ready

## Run Regression Tests

Create a separate database named:

    warehouse_copilot_test

Apply migrations to the test database without seeding it.

Run the two-stage Windows regression script from the
repository root using the configured project environment:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_regression_suite.ps1
```

## Docker Deployment

Dockerfiles, Docker Compose configuration and an Nginx
reverse proxy have been prepared.

The deployment architecture includes PostgreSQL,
FastAPI and React/Nginx containers with host-based Ollama.

Fourteen required deployment files passed static validation.

Docker runtime execution remains unverified due to
Windows WSL and virtualisation service issues.

See [Deployment Guide](docs/deployment.md).

## Documentation

- [Database Architecture](docs/database-architecture.md)
- [ML Model Card](docs/model-card.md)
- [RAG Evaluation Card](docs/rag-evaluation-card.md)
- [Agent Architecture](docs/agent-architecture.md)
- [API Architecture](docs/api-architecture.md)
- [Frontend Architecture](docs/frontend-architecture.md)
- [Deployment Guide](docs/deployment.md)
- [Engineering Journal](docs/engineering-journal.md)

## Limitations and Future Work

- Synthetic data limits real-world generalisability.
- Flexible LLM planning requires further reliability improvements.
- CPU-based inference introduces substantial latency.
- Automated evidence metrics are not human semantic evaluations.
- Docker runtime validation is outstanding.
- Authentication and multi-user production security are not implemented.
- Conversations are maintained in application memory.

Future work includes schema-constrained LLM planning,
stronger semantic evaluation, additional operational
benchmark coverage and validated container deployment.

## Author

Atharva Santosh Chavan


Developed as an independent AI engineering portfolio
project inspired by warehouse operational experience.
