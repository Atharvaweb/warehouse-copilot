# Engineering Journal

## Project: Agentic Warehouse Intelligence & Operations Copilot

Start Date: 02 December 2026
Development Target: 9-12 working days
Daily Commitment: 8 hours

---

## Entry 001 - Project Inception

### Problem Statement
Warehouse operational teams need to investigate inventory
discrepancies, order delays, stock movements and operating
procedures across multiple information sources.

### Proposed Solution
Build an agentic AI copilot integrating structured warehouse
data, document retrieval and predictive machine learning.

### Constraints
- Windows laptop with 8 GB RAM.
- Local Ollama inference.
- Limited development timeframe.
- No confidential employer data.
- All performance claims must be empirically validated.

### Performance Targets
- Tool selection accuracy: >= 90%.
- PR-AUC: >= 0.80.
- Recall: >= 0.75.
- Evidence-supported answers: >= 90%.
- p95 response latency: < 5 seconds.

These are targets, not achieved results.

---

## Entry 002 - Development Environment

### Decision
Use Python 3.12 in an isolated Conda environment.

### Rationale
Reduce dependency compatibility risks and prevent conflicts
with existing AI projects.

### Alternative
Reuse the existing Python 3.13 environment.

### Outcome
Python 3.12.16 installed and verified successfully.

### Issue 001 - Interpreter Selection Unavailable

Observed:
VS Code did not display the Python interpreter command.
Restricted Mode was active.

Resolution:
Trusted the workspace and reloaded VS Code.

Result:
Interpreter selection became available and the correct
environment was verified.

Root cause was not independently isolated.

Status: Resolved.

---

## Entry 003 - Application Architecture

### Decision
Adopt a modular monolith architecture.

### Alternative
Microservices architecture.

### Rationale
Reduce infrastructure complexity and resource consumption
while maintaining clear separation of responsibilities.

### Implementation
Created dedicated directories for:
- API endpoints
- Configuration
- Database
- Models
- Schemas
- Services
- Agents
- Tools
- RAG
- Machine learning
- Frontend
- Testing
- Evaluation
- Documentation

### Outcome
Directory structure created successfully.

---

## Entry 004 - Version Control

### Decision
Use Git with a main branch.

### Repository Strategy
Exclude virtual environments, credentials, generated data,
model artifacts and runtime logs.

### Rationale
Maintain a secure, lightweight and reproducible repository.

### Issue 002 - CommandNotFoundException

Cause:
The .gitignore filename was entered as a PowerShell command.

Resolution:
Created the configuration file through VS Code Explorer.

Impact:
No damage to the application.

Status: Resolved.

---

## Entry 005 - Python Package Initialisation

### Decision
Use explicit Python packages with __init__.py files.

### Alternative
Implicit namespace packages.

### Rationale
Predictable package discovery and conventional organisation.

### Issue 003 - ReservedKeywordNotAllowed

Cause:
Example Python import syntax was executed directly
inside PowerShell.

Resolution:
Used the Python interpreter to execute Python code.

Process Improvement:
Clearly distinguish terminal commands, source code
and illustrative examples in development instructions.

### Verification
All 12 package initialisation files were created.

Test command:
python -c "import backend.app; print('Backend package imported successfully')"

Actual result:
Backend package imported successfully.

Status: Passed.

---

## Current Project Status

- Development environment: Complete.
- Folder architecture: Complete.
- Git initialisation: Complete.
- Python packages: Complete.
- Database implementation: Pending.
- Agent implementation: Pending.
- Performance evaluation: Pending.
---

## Entry 006 - Backend Dependency Installation

### Implementation
Installed FastAPI, Uvicorn, SQLAlchemy, Psycopg,
Alembic, Pydantic Settings, Pytest and HTTPX.

### Decision
Install dependencies incrementally rather than installing
the entire AI technology stack immediately.

### Rationale
Simplify dependency conflict isolation and debugging.

### Verification
- pip check: No broken requirements found.
- All core backend imports successful.
- Installed versions recorded in requirements.txt.

Status: Complete.

---

## Entry 007 - PostgreSQL Infrastructure

### Decision
Use PostgreSQL 17 with a native Windows installation.

### Alternative
Run PostgreSQL through Docker from the beginning.

### Rationale
Reduce initial infrastructure overhead on an 8 GB laptop.

### Verified Configuration
- PostgreSQL version: 17.12
- Host: localhost
- Port: 5432
- Database: warehouse_copilot
- Application role: warehouse_app
- Encoding: UTF-8

### Security
Created a dedicated non-superuser database account.

A separate read-only role for agent tools is planned.

### Warning Encountered
Windows console code page differs from PostgreSQL
client console expectations.

Impact:
No connectivity failure.

### Issue 004 - Database Timezone

Observed:
Database timezone was Asia/Calcutta.

Resolution:
Changed the project database timezone to UTC.

Verification:
Reconnected and successfully verified UTC.

Design Decision:
Use timezone-aware timestamps internally and local
timezone conversion for presentation.

Status: Resolved.

---

## Entry 008 - Secure Application Configuration

### Implementation
Created:
- .env
- .env.example
- backend/app/core/config.py
- backend/app/db/session.py

### Engineering Decisions
- Pydantic Settings for typed configuration.
- SecretStr for password masking.
- SQLAlchemy URL.create for connection URL construction.
- Cached settings instance.
- Shared synchronous SQLAlchemy engine.
- Independent request-scoped database sessions.
- Connection pooling and connection health checks.
- Transaction rollback and session cleanup.

### Alternatives Considered
- Hardcoded credentials.
- Direct os.getenv configuration.
- Asynchronous SQLAlchemy.

### Rationale
Improve configuration validation, security,
maintainability and transaction management.

### Verification
- .env excluded from Git.
- Password masking verified.
- Python-to-PostgreSQL connectivity successful.
- Correct database, application user and UTC confirmed.

Status: Complete.

---

## Entry 009 - Reusable Database Infrastructure

### Implementation
Created:
- backend/app/db/base.py
- backend/app/db/mixins.py

### Engineering Decisions
- Shared SQLAlchemy Declarative Base.
- Explicit database constraint naming conventions.
- Reusable BIGINT identity primary keys.
- Reusable timezone-aware timestamp columns.

### Rationale
Reduce duplicated code and improve migration consistency.

### Known Limitation
SQLAlchemy onupdate does not automatically handle
arbitrary updates performed directly through raw SQL.

Status: Verified.

---

## Entry 010 - Domain-Driven Architecture Evolution

### Original Approach
Generic industrial warehouse catalogue.

### Revised Approach
Fictional infrastructure construction materials warehouse.

### Motivation
Represent realistic engineering materials and operational
processes relevant to large construction projects.

### Material Categories
- Cable trays and cable ladders.
- Structural steel and metalwork.
- Fasteners and fixings.
- Pipework and mechanical components.
- Electrical materials.
- Installation supports.

### Design Refinement
Expanded the proposed item model from 19 to 30 columns.

Added engineering attributes including:
- Material type and grade.
- Surface finish.
- Physical dimensions.
- Technical specification.
- Drawing reference and revision.
- Certification requirements.

### Operational Refinement
Outbound orders represent material call-offs.
Customers represent contractors, installation teams
and project work packages.

### Scope Decisions
- Standard and batch-level tracking supported.
- Full serial-number tracking deferred.
- Full ERP and nuclear quality assurance excluded.

### Data Governance
All records, codes, drawings and procedures are fictional.
No confidential employer data is used.

---

## Entry 011 - Master Data Implementation

### Implemented Tables
- warehouses: 10 columns
- warehouse_zones: 9 columns
- locations: 18 columns
- items: 30 columns
- suppliers: 14 columns
- customers: 14 columns
- workers: 10 columns

### Verified Totals
- Business tables: 7
- Business columns: 105

### Engineering Decisions
- Normalised relational schema.
- Separate business identifiers and primary keys.
- Composite unique constraints.
- Exact decimal measurements.
- Foreign key restrictions.
- Business check constraints.
- Targeted secondary indexes.
- Active status flags.
- Fictional worker identifiers.

### Verification
All model imports and ORM relationship checks passed.

---

## Entry 012 - First Database Migration

### Technology
Alembic.

### Alternative
SQLAlchemy create_all or manually executed DDL.

### Rationale
Maintain reproducible and version-controlled schema evolution.

### Migration Revision
c32f48fec4e3

### Process
1. Centralised model registration.
2. Configured secure database connectivity.
3. Generated migration automatically.
4. Reviewed migration operations.
5. Generated and reviewed offline PostgreSQL SQL.
6. Applied migration.
7. Inspected physical database tables.
8. Executed Alembic schema comparison.

### Verified Results
- 7 physical business tables.
- 105 business columns.
- 1 Alembic migration tracking table.
- 6 explicit secondary indexes.
- No new upgrade operations detected.

### Known Limitation
Downgrading the initial migration would remove its
tables and their contents.

Status: Complete.

---

## Entry 013 - Database Integration Testing

### Testing Strategy
Use real PostgreSQL integration tests rather than
mocking the database or substituting SQLite.

### Test Isolation
Independent database sessions and transaction rollback.

### Test File
tests/test_master_data.py

### Actual Results
- Total tests: 8
- Passed: 8
- Failed: 0
- Execution time: 2.21 seconds

### Verified Business Rules
- Valid material insertion.
- Unique SKU enforcement.
- Positive engineering dimensions.
- Supported units of measurement.
- Hazardous material handling instructions.
- Drawing revision traceability.
- Foreign key integrity.
- Positive warehouse floor area.

### Cleanup Verification
- Items: 0 records.
- Warehouses: 0 records.
- Workers: 0 records.

### Engineering Improvement
Validate specific database constraint names instead of
accepting any generic integrity error.

### Known Limitations
Tests currently run against the local development
database using rollback isolation.

A dedicated test database is planned.

These results verify selected database business rules,
not the complete application or AI performance targets.

Status: All 8 tests passed.