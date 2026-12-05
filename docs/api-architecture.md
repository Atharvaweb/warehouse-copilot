
# Warehouse Copilot — API Architecture

## 1. Overview

The FastAPI backend exposes a unified REST interface for
the Warehouse Intelligence & Operations Copilot.

It integrates:

- PostgreSQL-backed operational intelligence.
- LangGraph agentic orchestration.
- Historical order delay risk prediction.
- Evidence-supported SOP retrieval.
- Context-aware conversation management.
- Operational dashboard analytics.
- Dependency readiness monitoring.

The application operates on synthetic historical data
and supports read-only warehouse investigations.

## 2. Architecture

React and Tailwind frontend (planned)
    |
    | HTTP / JSON
    v
FastAPI application
    |
    +-- Request tracking middleware
    +-- Input validation
    +-- Structured error handling
    +-- Conversation session manager
    |
    +-- LangGraph agent
    |     |
    |     +-- Deterministic routing
    |     +-- LLM-based planning
    |     +-- Validated tool execution
    |     +-- Evidence collection
    |     +-- Grounded response generation
    |
    +-- Operational dashboard service
    +-- Dependency readiness service
    +-- System metadata service
          |
          +-- PostgreSQL
          +-- Scikit-learn model
          +-- FAISS and BM25 retrieval
          +-- Ollama

## 3. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | Application metadata |
| GET | /health | Process liveness |
| GET | /ready | Dependency readiness |
| POST | /api/v1/conversations | Create conversation |
| GET | /api/v1/conversations | List conversations |
| GET | /api/v1/conversations/{id} | Retrieve conversation |
| DELETE | /api/v1/conversations/{id} | Delete conversation |
| POST | /api/v1/chat | Execute investigation |
| GET | /api/v1/dashboard | Operational metrics |
| GET | /api/v1/tools | Registered intelligence tools |
| GET | /api/v1/system/info | System configuration |

Interactive OpenAPI documentation is available at /docs.

## 4. Conversation Management

Each conversation maintains an independent agent session,
context and bounded conversation history.

Default limits:

- Maximum active conversations: 50
- Inactivity expiration: 120 minutes
- Maximum history messages: 12
- Maximum retained conversation turns: 6
- Maximum concurrent investigations: 1
- Maximum user query length: 2000 characters

Conversation storage is in-memory.

Sessions are not retained across application restarts.

Expired sessions are removed lazily during manager access.

## 5. Concurrency Protection

A registry-level reentrant lock protects conversation
creation, lookup, expiration and deletion.

Individual conversation locks prevent simultaneous
investigations from modifying the same session.

A bounded semaphore limits simultaneous investigations
across all sessions.

Deletion and detailed retrieval are rejected while a
conversation is actively processing.

Locks and investigation slots are released in finally
blocks, including when investigations raise exceptions.

These protections were verified using controlled
multithreaded tests.

## 6. API Contracts

Pydantic request models validate:

- Conversation UUIDs.
- Required fields.
- Message length.
- Whitespace-only messages.
- Unexpected request fields.

Structured chat responses include:

- Request identifier.
- Conversation identifier.
- Original and resolved queries.
- Context usage indicator.
- Grounded conversational answer.
- Investigation status.
- Supporting evidence.
- Source citations.
- Tool execution activity.
- Warnings and errors.
- Investigation latency.

The frontend can render these fields independently.

## 7. Error Handling

Standardised API errors use an error envelope containing:

- Machine-readable error code.
- Human-readable message.
- Request identifier.
- Validation details, where applicable.

Expected HTTP statuses include:

- 400: Invalid request.
- 404: Resource not found.
- 405: Unsupported method.
- 409: Conversation busy.
- 422: Request validation failure.
- 429: Conversation capacity reached.
- 500: Unexpected processing failure.
- 503: Investigation capacity unavailable.

Raw invalid input values and internal exceptions are
excluded from standard validation error responses.

CORS middleware responses and OpenAPI error schemas
may require further contract standardisation.

## 8. Observability

Structured JSON logs record:

- UTC timestamps.
- Logging level.
- Request identifier.
- HTTP method and path.
- Response status.
- Processing duration.
- Application lifecycle events.

HTTP middleware exposes:

- X-Request-ID
- X-Response-Time-Ms

HTTP request identifiers and agent investigation
identifiers are distinct.

Agent execution latency is not equivalent to complete
browser-to-backend response latency.

LangSmith tracing is planned for the evaluation phase.

## 9. Dependency Readiness

GET /health verifies process liveness.

GET /ready checks five dependencies.

Required dependencies:

- PostgreSQL.
- Agent tool registry.

Optional dependencies:

- ML model artifact.
- RAG index artifacts.
- Ollama server and configured model availability.

Readiness states:

- ready: All checks passed; HTTP 200.
- degraded: Optional dependency unavailable; HTTP 200.
- not_ready: Required dependency unavailable; HTTP 503.

Artifact checks verify non-empty file presence only.

The readiness service does not execute model inference
or establish model integrity.

Deterministic SQL investigations may remain usable
when Ollama is unavailable.

Readiness status is informational and does not
automatically gate all investigation requests.

## 10. Development Security

The backend binds to 127.0.0.1 during local development.

Allowed frontend origins:

- http://localhost:5173
- http://127.0.0.1:5173

Database intelligence uses existing read-only SQL
transactions and validated operational tools.

Authentication and user-level authorisation are not
implemented.

CORS restrictions are not an authentication mechanism.

The API must not be exposed publicly without additional
security controls.

## 11. Hardware-Aware Design

Development environment:

- Python 3.12.16
- Windows
- Intel Core i5-1135G7
- 7.75 GB physical RAM

Available RAM at the start of Day 7 was 0.74 GB.

Design decisions:

- Single Uvicorn worker.
- Bounded conversation storage.
- One concurrent investigation by default.
- Lightweight dependency checks.
- No unnecessary model loading during readiness.
- Reuse existing intelligence services.

Blocking operational services are exposed through
synchronous FastAPI endpoints.

## 12. Measured Results

Date: 2026-12-05

| Measurement | Result |
|---|---:|
| Health request | 1.410 ms |
| Inventory investigation | 513.091 ms |
| Inventory tool execution | 484.864 ms |
| Context-aware movement investigation | 89.763 ms |
| Mean of two investigation measurements | 301.427 ms |
| Network dashboard service | 2355.128 ms |
| Filtered dashboard service | 472.091 ms |
| Dependency readiness service | 272.063 ms |
| API regression tests | 33/33 |
| API regression execution time | 23.81 seconds |

These measurements are individual development
observations, not production load-test results.

The two chat investigations used deterministic routing.

They do not establish general LLM performance or the
final 100-scenario agent latency target.

## 13. Verified Operational Integration

The inventory investigation for SYN-CT-00176 returned:

- Physical stock: 495 EA.
- Available stock: 158 EA.
- Restricted stock: 337 EA.
- Reserved stock: 0 EA.

A subsequent HTTP request asked for its movement history.

The conversation manager resolved the material SKU and
the investigation returned 40 stock movement records
in its aggregate summary.

The two investigation turns were retained successfully
within the same conversation.

The dashboard returned:

- 3 warehouses.
- 800 material SKUs.
- 1200 storage locations.
- 6000 customer orders.
- 57180 inventory positions.
- 69238 stock movements.
- 916 stock discrepancies.
- 191 unresolved discrepancies.
- 14 unresolved critical discrepancies.

The Bridgwater filter returned 2077 customer orders.

All operational figures describe synthetic data.

## 14. Alternatives and Trade-offs

### In-memory versus persistent conversations

In-memory storage was selected for the local prototype
to avoid additional persistence infrastructure.

Redis or PostgreSQL-backed sessions would be preferable
for multi-worker deployments and durable history.

### Synchronous versus asynchronous services

Existing SQL and inference services are synchronous.

Synchronous FastAPI endpoints permit integration
without rewriting the underlying service layer.

A dedicated job queue would be preferable for long-running
production investigations.

### Concurrent inference versus bounded execution

One concurrent investigation was selected due to
hardware limitations.

This improves resource predictability but restricts
throughput.

### Lightweight readiness versus inference probes

Lightweight checks reduce startup and monitoring costs.

They cannot guarantee successful inference or complete
operational correctness.

### Structured versus streaming responses

Complete structured JSON responses simplify frontend
integration and evidence rendering.

Streaming or server-sent events could improve perceived
latency during long investigations.

## 15. Remaining Limitations

- No authentication or multi-user authorisation.
- No persistent conversation storage.
- No distributed concurrency coordination.
- No streaming responses.
- No production load or stress testing.
- No complete model-integrity readiness checks.
- Database statement timeout does not guarantee a
  bounded connection establishment time.
- General LLM planning reliability remains limited.
- Final held-out agent benchmark remains outstanding.
- React frontend, LangSmith and Docker remain pending.

## 16. Verification

The permanent API regression suite is located at:

tests/test_api_pipeline.py

Execute:

python -m pytest tests/test_api_pipeline.py -v

Day 7 recorded result:

33 passed in 23.81 seconds.

Cumulative recorded test passes across Days 1-7: 780.

The cumulative figure includes historical regression
runs and does not represent 780 unique test cases.
