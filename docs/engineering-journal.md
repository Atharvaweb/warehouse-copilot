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

# Day 1 — Consolidated Engineering Journal

## Project: Agentic Warehouse Intelligence & Operations Copilot

Development started: 2 December 2026

## 1. Initial Project Objective

Build a professional AI engineering application capable
of investigating warehouse inventory discrepancies,
analysing material movements, identifying order delay
risks and retrieving relevant operating procedures.

The application will combine structured relational data,
unstructured documents, machine learning and agentic
AI workflows.

The project is inspired by infrastructure construction
warehouse operations, but all data, organisations,
material identifiers and documents are synthetic.

No confidential employer data will be used.

## 2. Development Constraints

- Windows development environment
- Approximately 8 GB RAM
- Locally installed Ollama
- Eight hours of available development time per day
- Target completion within 9–12 working days
- Professional engineering standards
- Reproducible and measurable evaluation results
- No unsupported CV performance claims

## 3. Development Environment

A separate project directory was established:

warehouse-copilot/

An isolated Conda environment was created inside the
project directory.

Python version: 3.12.16

The environment was deliberately separated from previous
RAG and LLM projects to prevent dependency conflicts.

Initial backend dependencies included:

- FastAPI
- Uvicorn
- SQLAlchemy
- Psycopg
- Alembic
- Pydantic
- Pydantic Settings
- Python-dotenv
- Pytest
- HTTPX

Dependency validation and import checks completed
successfully.

## 4. Problems Encountered and Resolutions

### Problem 1 — Python interpreter selection unavailable

Observation:
The Python: Select Interpreter command was initially
unavailable in VS Code.

Investigation:
The workspace was operating in Restricted Mode, and
Python extension availability required investigation.

Resolution:
Workspace trust and Python tooling were configured.
The project-specific interpreter was subsequently
selected successfully.

Verification:
Python version and executable location were checked
through the integrated terminal.

Lesson:
IDE configuration and interpreter selection should be
verified before installing application dependencies.

### Problem 2 — Python statements entered into PowerShell

Observation:
Python import statements were executed directly in the
PowerShell terminal.

Error:
The 'from' keyword is not supported in this version
of the language.

Root cause:
PowerShell was interpreting Python syntax as shell
commands.

Resolution:
Python statements were executed using python -c or
placed inside Python source files.

Lesson:
Distinguish shell commands, Python code and expected
terminal output in development instructions.

### Problem 3 — .gitignore treated as a terminal command

Observation:
The filename .gitignore was entered directly into
PowerShell.

Error:
CommandNotFoundException.

Root cause:
A configuration filename was interpreted as an
executable command.

Resolution:
The .gitignore file was created using the VS Code
file editor and populated with exclusion rules.

Verification:
Git status and git check-ignore confirmed the
expected behaviour.

Lesson:
Configuration files must be created or edited rather
than executed as terminal commands.

### Problem 4 — Database timezone mismatch

Observation:
PostgreSQL initially reported Asia/Calcutta as the
database session timezone.

Risk:
Inconsistent timestamp interpretation across warehouse
events, prediction snapshots and delivery deadlines.

Resolution:
Configured the warehouse_copilot database timezone
to UTC.

Reconnected to the database and verified the setting.

Verification:
SHOW timezone returned UTC.

Alternative:
Use local warehouse time as the database timezone.

Reason for rejection:
UTC provides a consistent reference for operational
events and historical machine learning datasets.

The frontend can convert UTC timestamps into the
appropriate local timezone.

### Observation 5 — Faded Python imports

Observation:
DateTime appeared faded in the VS Code editor during
incremental inventory model implementation.

Explanation:
The editor can visually de-emphasise imports that are
not yet referenced.

Outcome:
The subsequent Inventory and StockMovement models
used DateTime successfully.

Lesson:
Editor warnings should be investigated, but an unused
import indication is not necessarily a runtime error.

### Observation 6 — Long PostgreSQL constraint names

Observation:
Generated foreign key and unique constraint names
contained shortened identifiers and hash suffixes.

Root cause:
PostgreSQL's default identifier length limit is
63 bytes.

Resolution:
No manual correction was required. SQLAlchemy
automatically shortened convention-generated names
using deterministic hash suffixes.

Lesson:
Database-specific identifier limitations must be
considered when testing named constraints.

## 5. Project Architecture Decisions

### Modular backend architecture

The backend was separated into modules covering:

- API endpoints
- Core configuration
- Database infrastructure
- SQLAlchemy models
- Validation schemas
- Business services
- Agent orchestration
- Agent tools
- Retrieval-augmented generation
- Machine learning

Additional top-level directories were established for:

- Synthetic data
- SOP documents
- Frontend
- Automated tests
- Evaluation
- Model artifacts
- Scripts
- Documentation

Alternative:
Implement the entire application in a single Python file.

Reason for rejection:
Poor separation of responsibilities, difficult testing
and limited maintainability.

## 6. PostgreSQL Infrastructure

PostgreSQL version: 17.12

Database: warehouse_copilot
Development role: warehouse_app
Port: 5432
Timezone: UTC

A dedicated non-superuser development role was created
rather than using the default postgres superuser for
application connectivity.

The development role owns the project database.

A separate, restricted read-only role for the future
AI agent remains outstanding.

Database connectivity was verified through:

- PostgreSQL Windows service inspection
- psql command-line connectivity
- SQLAlchemy engine connectivity

### Why PostgreSQL?

PostgreSQL was selected to support:

- Relational warehouse entities
- Transactional operational records
- Strong database constraints
- Foreign key relationships
- Concurrent database operations
- Indexed operational queries
- Realistic application architecture

Alternatives considered:

SQLite:
Simpler local development but less representative of
a concurrent warehouse operational database.

CSV files:
Suitable for data exchange but insufficient for
relational integrity and transactional operations.

MongoDB:
Flexible document storage, but the warehouse domain
contains strongly related operational entities that
benefit from a relational schema.

## 7. Secure Configuration

Application configuration is managed through environment
variables and Pydantic Settings.

Implemented:

- Local .env file
- Version-controlled .env.example template
- Git exclusion of actual credentials
- SecretStr for password masking
- SQLAlchemy URL.create for connection URL construction
- Cached application settings

Database credentials are not stored directly in source
code or committed to the repository.

Alternative:
Hardcode a database connection string.

Reason for rejection:
Credential exposure and poor environment portability.

## 8. Database Engineering Decisions

### SQLAlchemy ORM

SQLAlchemy provides typed database models,
relationships and reusable session management.

A shared declarative base and reusable model mixins
were introduced.

Common model attributes include:

- Primary key
- Creation timestamp
- Modification timestamp

Consistent naming conventions were implemented for
database constraints.

### Alembic migrations

Schema changes are managed through incremental,
version-controlled database migrations.

Alternative:
Create tables directly using Base.metadata.create_all.

Reason for rejection:
Limited management of existing schema changes and
insufficient migration history.

Our migration workflow:

1. Implement models.
2. Verify imports.
3. Configure and verify ORM relationships.
4. Register models centrally.
5. Generate migration.
6. Review migration operations.
7. Generate and inspect PostgreSQL SQL.
8. Apply migration.
9. Inspect physical database tables.
10. Run schema consistency checks.
11. Execute integration tests.

## 9. Evolution of Database Architecture

### Phase 1 — Master Data

Seven tables and 105 columns.

Entities:

- Warehouses
- Warehouse zones
- Locations
- Items
- Suppliers
- Customers
- Workers

The material master was designed for engineering
materials rather than generic retail products.

Material examples include cable trays, steel supports,
brackets, fabricated components and electrical cables.

Engineering-specific attributes include drawing
references, dimensions, material specifications,
units of measure and certification requirements.

### Phase 2 — Inbound Operations

Six additional tables and 83 columns.

Entities:

- Purchase orders
- Purchase order lines
- Inbound shipments
- Inbound shipment lines
- Goods receipts
- Goods receipt lines

Key decisions:

- Separate ordered, expected and actual quantities.
- Support multiple partial receipts.
- Permit recording legitimate over-deliveries.
- Distinguish accepted and rejected materials.
- Preserve inspection and certificate information.

### Phase 3 — Inventory and Stock Control

Seven additional tables and 92 columns.

Entities:

- Batches
- Handling units
- Inventory
- Stock movements
- Cycle counts
- Cycle count lines
- Stock discrepancies

Key decisions:

- Separate inventory balances from movement history.
- Support batch and manufacturing heat traceability.
- Represent physical load units using handling units.
- Distinguish inventory by stock status.
- Default new inventory to QUALITY_HOLD.
- Reject negative inventory quantities.
- Preserve discrepancy investigation information.

PostgreSQL UNIQUE NULLS NOT DISTINCT prevents
duplicate stock identities when optional batch or
handling-unit references are null.

### Phase 4 — Outbound Operations

Seven additional tables and 103 columns.

Entities:

- Material call-offs
- Call-off lines
- Stock reservations
- Picking tasks
- Outbound shipments
- Outbound shipment lines
- Delivery confirmations

Stock reservations were introduced alongside outbound
requirements because they reference call-off lines.

Requested, reserved, picked, dispatched, delivered
and accepted quantities are represented separately.

This allows future investigations into material
shortages, blocked tasks, partial fulfilment and
delivery exceptions.

Dispatch records reference stock movement transactions.

Delivery confirmations provide the basis for future
deadline-based fulfilment outcome labels.

### Phase 5 — Operational Intelligence

Two additional tables and 34 columns.

Entities:

- Order feature snapshots
- Order risk predictions

Point-in-time feature snapshots were selected to
preserve operational model inputs.

Prediction records reference the specific snapshot
used for inference.

Model metadata includes version information,
artifact fingerprints, probability estimates,
classification thresholds and inference latency.

## 10. Machine Learning Design Decisions

### Point-in-time feature snapshots

Problem:
Current inventory and picking states cannot reliably
represent historical prediction-time conditions.

Proposed approach:
Preserve operational features associated with a
specific timestamp.

This supports temporal leakage prevention, but
correct point-in-time feature generation must still
be implemented and tested.

### Typed feature columns versus JSONB

Chosen approach:
Explicit, typed feature columns.

Benefits:
Database constraints, inspectable feature definitions
and convenient SQL analytics.

Trade-off:
Structural feature changes require schema migrations.

### Incompatible material units

Problem:
Engineering materials use different units such as
pieces, metres and kilograms.

Proposed solution:
Calculate individual material-line completion ratios
before aggregating them to order level.

Initial approach:
Equal weighting of active material lines.

This remains subject to empirical evaluation.

### Prediction history

Alternative:
Store only the latest prediction against each call-off.

Chosen approach:
Maintain individual prediction records linked to
feature snapshots.

Reason:
Supports historical comparisons and prediction
traceability.

### Classification and risk categories

The binary classification threshold is separate
from operational risk categories.

Initial risk bands:

- LOW: probability below 0.30
- MEDIUM: 0.30 to below 0.60
- HIGH: 0.60 to below 0.85
- CRITICAL: 0.85 and above

These bands are initial engineering decisions,
not empirically validated business thresholds.

The final binary classification threshold will
be selected using validation data.

### Model artifact identification

SHA-256 artifact fingerprints were selected to
identify the saved model used for inference.

Full reproducibility also requires preserving the
artifact, feature logic, training configuration,
dataset versions and dependency versions.

## 11. Testing Strategy

Database integration tests were executed against
the local PostgreSQL development database.

The test suite validates selected:

- Primary and foreign key relationships
- Unique constraints
- Quantity restrictions
- Timestamp restrictions
- Business status restrictions
- Audit information requirements
- Delivery reconciliation
- Prediction consistency
- ORM relationship traversal

Test fixtures reuse previously implemented
operational entities to reduce code duplication.

Pytest parametrisation was introduced during
operational intelligence testing.

Tests use synthetic data and rollback-based cleanup.

Future improvement:
Centralise shared fixtures in tests/conftest.py
and maintain a dedicated test database.

## 12. Measured Results

| Phase | Tables | Columns | Passing Tests |
|---|---:|---:|---:|
| Master data | 7 | 105 | 8 |
| Inbound operations | 6 | 83 | 14 |
| Inventory | 7 | 92 | 20 |
| Outbound operations | 7 | 103 | 24 |
| Operational intelligence | 2 | 34 | 20 |
| Total | 29 | 417 | 86 |

Final measured database results:

- Business tables: 29
- Business columns: 417
- Physical tables: 30
- Applied migrations: 5
- Integration tests passed: 86
- Integration tests failed: 0
- Full regression runtime: 7.92 seconds
- Intelligence test runtime: 6.16 seconds
- Residual business records after testing: 0
- Alembic schema check: No new upgrade operations detected

The measured test pass rate applies only to the
implemented tests.

It does not indicate complete code coverage,
production readiness or AI prediction accuracy.

## 13. Database Migration History

| Migration | Revision |
|---|---|
| Master data | c32f48fec4e3 |
| Inbound operations | ab51d50c409a |
| Inventory and stock control | 716eedbf98df |
| Outbound operations | 62273e4bf8a9 |
| Operational intelligence | 49177197d9a4 |

All five planned migrations were applied successfully.

## 14. Outstanding Engineering Limitations

The database schema is complete within the initial
planned scope.

The following capabilities remain unimplemented:

- Realistic synthetic historical data generation
- Atomic stock movement services
- Concurrent allocation protection
- Cross-record quantity reconciliation
- Transactional picking and dispatch services
- Cumulative delivery validation
- Historical deadline and cancellation handling
- Point-in-time feature extraction
- Snapshot and prediction immutability
- ML model training and evaluation
- Model artifact verification
- Agent-specific read-only database access
- SQL-backed investigation tools
- SOP document retrieval
- LangGraph orchestration
- FastAPI application endpoints
- Structured application logging
- LangSmith tracing
- Operational evaluation benchmark
- React conversational interface
- Operational dashboard
- Docker-based application execution

## 15. AI Performance Targets

| Metric | Target | Actual |
|---|---|---|
| Tool-selection accuracy | >= 90% | Not measured |
| PR-AUC | >= 0.80 | Not measured |
| Recall | >= 0.75 | Not measured |
| Evidence-supported answers | >= 90% | Not measured |
| End-to-end p95 latency | < 5 seconds | Not measured |

No target is treated as an achieved result.

## 16. Key Engineering Lessons

- Validate the development environment first.
- Separate application code from shell commands.
- Keep credentials outside version control.
- Model the operational domain before building AI tools.
- Preserve material traceability throughout the lifecycle.
- Use database constraints as a data integrity layer.
- Review generated migrations before execution.
- Test each architectural increment.
- Distinguish database validity from service correctness.
- Preserve historical prediction-time information.
- Measure performance rather than assuming it.
- Document unresolved limitations explicitly.

## 17. Day 1 Engineering Outcome

Established a realistic relational database foundation
for an infrastructure warehouse intelligence application.

Implemented 29 business tables using SQLAlchemy and
PostgreSQL, managed through five reviewed Alembic
migrations.

Validated selected database constraints and operational
relationships through 86 passing integration tests.

Documented architecture, implementation decisions,
encountered problems, alternatives and limitations.

The final Day 1 Git checkpoint remains pending.

## 18. Next Development Phase

Day 2 — Realistic Synthetic Warehouse Data Generation

The next phase will populate the database with realistic,
internally consistent synthetic operational records.

The generated data must support:

- Inventory investigations
- Stock movement analysis
- Material discrepancy investigations
- Order status investigations
- Partial receipts and deliveries
- Quality exceptions
- Operational bottlenecks
- Historically accurate feature snapshots
- Machine learning outcome labels

All generated data will remain fictional.

---

## Documentation Correction

Problem:
The consolidated Day 1 engineering journal was
accidentally appended to database-architecture.md.

Investigation:
Git status showed no engineering journal modifications.
PowerShell Select-String identified the incorrect file.

Resolution:
Relocated the consolidated journal to engineering-journal.md.

Verification:
The journal heading was found at line 482 in the
correct file, and Git detected the modification.

Lesson:
Verify file paths, saved content and Git status
before creating an engineering checkpoint.

Status: Resolved.

## Day 3 — Operational Intelligence and Secure SQL Tools
**Date:** 4 December 2026

### Objectives
Implement secure, deterministic SQL-backed warehouse intelligence tools and operational dashboard services.

### Components implemented
- Read-only PostgreSQL transaction layer.
- Pydantic input validation.
- Inventory lookup and stock availability analysis.
- Stock movement history and reconciliation.
- Stock discrepancy investigation.
- Customer call-off and fulfilment investigation.
- Warehouse-level operational dashboard.
- Shared historical dataset cutoff configuration.
- Automated integration test suite.

### Architecture decisions
- Separated input schemas, business services and callable tools.
- Used parameterised SQL instead of unrestricted LLM-generated SQL.
- Enforced PostgreSQL read-only transactions with repeatable-read isolation.
- Retained a 3-second statement timeout and 1-second lock timeout.
- Aggregated order lifecycle tables independently to prevent SQL join fan-out.
- Preserved exact decimal quantities during JSON serialisation.
- Calculated fulfilment ratios per material line to avoid combining incompatible units.
- Distinguished observed operational bottlenecks from established root causes.

### Problems encountered and resolutions

**1. Untracked synthetic test files**

Identified 15 previously untracked test files. Added them to version control to preserve earlier simulation testing.

**2. PowerShell quotation incompatibility**

Nested escaped quotation marks caused PowerShell to interpret SQL identifiers as commands. Replaced the command with a PowerShell here-string piped into Python.

**3. Dashboard SQL timeout**

The original movement-count query used a correlated EXISTS subquery with an OR condition. Both network-wide and warehouse-filtered dashboard queries exceeded the 3-second statement timeout.

Replaced the correlated condition with separate equality-based source and destination joins combined using UNION. UNION prevents duplicate movement counting.

The optimisation resolved both timeouts without increasing the database statement timeout.

**4. Historical observation cutoff inconsistency**

Initially used the latest feature snapshot as the observation watermark. This incorrectly excluded one additional matured order from the dashboard.

Introduced a shared exclusive dataset cutoff of 1 December 2026, 00:00 UTC.

Corrected delivery outcomes:
- Matured orders: 5,951
- On-time orders: 451
- Late or incomplete orders: 5,500
- Right-censored orders: 49

### Measured performance
- Inventory nonexistent-SKU query: 188.694 ms.
- Material movement analysis: 268.313 ms.
- Negative adjustment analysis: 397.244 ms.
- Exact discrepancy investigation: 476.740 ms.
- Critical discrepancy repeat query: 238.297 ms.
- Order investigation: 346.244 ms.
- Nonexistent order investigation: 70.414 ms.
- Optimised network dashboard: 966.033 ms.
- Optimised Bridgwater dashboard: 486.100 ms.

These measurements represent individual executions, not formal p95 latency benchmarks.

### Verification results
- PostgreSQL rejected unauthorised writes with SQLSTATE 25006.
- Database connection recovered after rejected write.
- All 57,180 inventory positions preserved.
- Cross-tool inventory reconciliation confirmed 243 units with zero difference.
- Discrepancy investigations correctly linked authorised adjustment movements.
- All four observed order lifecycle states verified.
- Dashboard counts reconciled with the seeded dataset.
- 50 automated SQL integration tests passed in 5.23 seconds.
- Two pytest fixture deprecation warnings identified.

### Remaining technical considerations
- Dedicated restricted PostgreSQL credentials before deployment.
- LLM-facing response payload optimisation.
- Formal latency benchmarking.
- Isolated database for full repository regression testing.
- Independent temporal data leakage tests.
- Severe delay-label class imbalance in the synthetic dataset.

### Lessons learned
Database-level safeguards complement application validation. SQL query structure can have a substantial effect on execution performance. Cross-tool reconciliation provides stronger correctness evidence than testing individual components alone. Historical observation boundaries must remain consistent across reporting and machine learning.

### Next milestone
Machine learning order delay classification using temporally separated training, validation and test datasets.

## Day 4 — Machine Learning Predictive Intelligence

**Date:** 4 December 2026

### Objective

Develop, evaluate and integrate an order delay risk classification model using historical operational feature snapshots.

### Implementation

- PostgreSQL-backed training dataset extraction.
- Delivery confirmation-based binary label generation.
- Explicit feature allowlist.
- Order-grouped chronological dataset splitting.
- Training-only preprocessing.
- Inverse snapshot-count sample weighting.
- Constant feature removal.
- Dummy and operational heuristic baselines.
- Six candidate model experiments.
- Validation-based threshold optimisation.
- Feature ablation and prediction horizon diagnostics.
- Sigmoid calibration experiment.
- Locked held-out model evaluation.
- Permutation feature importance.
- Model artifact persistence and integrity verification.
- Historical order risk prediction service.
- Automated ML pipeline and feature leakage tests.

### Key discoveries and decisions

**1. Severe class imbalance**

The original dataset contained 92.42% delayed or incomplete orders. Snapshot-level prevalence increased to 96.62% because delayed orders generally remained active for longer.

Implemented inverse snapshot-count weighting to prevent orders with multiple snapshots from receiving disproportionately large training influence.

**2. Temporal distribution shift**

Monthly delay prevalence decreased from 99.45% in December 2025 to 88.70% in November 2026.

Retained chronological evaluation rather than random splitting.

Excluded 145 orders and 412 snapshots crossing partition boundaries to prevent unavailable labels entering earlier development periods.

**3. Constant feature**

Blocked picking tasks contained no variation in the eligible historical dataset.

Retained the original feature schema but removed the constant feature through training-only variance filtering.

**4. Model selection**

Compared logistic regression, random forest and histogram gradient boosting using both order-weighted and class-balanced training.

Order-weighted histogram gradient boosting achieved the highest validation balanced accuracy of 98.30%.

Selected a decision threshold of 0.67.

**5. Unexpectedly high validation performance**

Investigated potential leakage using prediction horizon analysis, feature ablation, an operational heuristic baseline and a source-code audit.

Reviewed historical snapshot scheduling, inventory timestamp protection, stock coverage calculation and incremental inventory indexing.

No direct future inventory leakage was identified in the inspected code.

Five targeted feature-generation tests subsequently passed.

**6. Strong operational heuristic**

The allocation-based heuristic performed competitively with the trained ML model.

On the held-out dataset, the heuristic achieved 98.37% balanced accuracy compared with 97.72% for the selected model.

The ML model nevertheless demonstrated better ROC-AUC, minority-class average precision, delay recall and Macro F1.

Retained the ML model for probability-based risk scoring while documenting the heuristic as a meaningful alternative.

**7. Calibration trade-off**

Sigmoid calibration slightly improved validation Brier score from 0.015447 to 0.015178 but worsened log loss from 0.056064 to 0.056414.

Retained the uncalibrated model according to predefined selection criteria.

**8. Near-deadline limitation**

Held-out balanced accuracy within six hours of the deadline fell to 50%, with 100% delay recall and 0% on-time recall.

Preserved the locked decision threshold rather than optimising it using test outcomes.

### Final held-out results

- Test orders: 931
- Test snapshots: 2,579
- Delay average precision: 0.9995
- On-time average precision: 0.9522
- ROC-AUC: 0.9953
- Balanced accuracy: 97.72%
- Delay recall: 98.67%
- On-time recall: 96.77%
- Macro F1: 0.9593
- Brier score: 0.0134
- First-snapshot balanced accuracy: 98.21%
- More-than-72-hour balanced accuracy: 98.50%

Both original ML performance targets were achieved on the synthetic held-out dataset.

### Measured performance

- Dataset extraction and profiling: 1.899 seconds
- Dataset memory usage: 5.832 MB
- Six-candidate experiment: 27.009 seconds
- Selected model training: 1.086 seconds
- Batch inference for 2,579 test snapshots: 265.085 ms
- Final evaluation runtime: 4.771 seconds
- Fastest observed risk tool execution: 20.402 ms
- Fastest observed single-request inference: 12.096 ms

These are individual measurements rather than formal p95 latency benchmarks.

### Verification

- Dataset validation: 21/21 checks passed.
- Temporal validation: 17/17 checks passed.
- ML integration tests: 58 passed in 9.90 seconds.
- Feature leakage tests: 5 passed in 0.28 seconds.
- Total new automated tests: 63 passed.
- Model persistence and restored prediction consistency verified.
- Historical snapshot retrieval and evidence traceability verified.

### Remaining technical considerations

- Independent real-world validation.
- Complete end-to-end temporal replay audit.
- Improved near-deadline prediction performance.
- Probability calibration under operational distribution changes.
- Formal end-to-end latency benchmarking.
- Prediction persistence and model lifecycle management.
- Dedicated restricted database credentials for deployment.

### Lessons learned

High predictive scores require critical investigation, particularly with synthetic and imbalanced datasets. A strong domain-specific heuristic can provide a more meaningful baseline than a dummy classifier. Temporal label availability and order-level grouping are essential for realistic evaluation. Model ranking, classification performance and probability quality should be evaluated separately.

### Next milestone

Day 5 — Retrieval-Augmented Generation and Warehouse SOP Intelligence.

---

# Day 5 — Warehouse SOP Intelligence and Retrieval-Augmented Generation

Date: 4 December 2026

## Objective

Develop a modular retrieval system that connects synthetic warehouse operating procedures to the existing SQL-backed intelligence tools and ML delay risk prediction pipeline.

Starting Git checkpoint: `58ec779`

## Phase 1 — Environment and Hardware Investigation

The laptop reported 7.75 GB total physical memory, with only 0.69 GB initially available.

Available disk space was 121.73 GB.

Process inspection identified Chrome, VS Code and Windows background processes as major visible memory consumers. Ollama reported no active loaded models.

Decision: adopt CPU-only PyTorch, lightweight MiniLM models, small inference batches and lazy model initialization. Avoid loading a generative LLM during retrieval development.

Installed and verified:

- PyTorch 2.15.0+cpu
- FAISS 1.16.0
- Sentence Transformers 6.3.0
- Transformers 5.26.0
- PyPDF 7.2.0
- LangChain 1.5.2
- LangChain Core 1.9.0

Dependency consistency checks passed.

## Phase 2 — Neural Model Verification

Embedding model: all-MiniLM-L6-v2.

Initial model loading: 1.478 seconds.

Inference for three sentences: 0.140 seconds.

Relevant sentence cosine similarity: 0.546939.

Unrelated sentence cosine similarity: -0.082503.

Reranking model: ms-marco-MiniLM-L-6-v2.

Initial model loading: 1.315 seconds.

Inference for three query-document pairs: 0.035 seconds.

Both relevant warehouse passages ranked above the unrelated annual leave passage.

Lesson: negative cross-encoder scores are not necessarily evidence of irrelevance. Scores must be interpreted relative to the model and evaluated data.

A Hugging Face unauthenticated request warning was observed but did not prevent model execution.

## Phase 3 — Synthetic SOP Knowledge Base

Created a deterministic document generation script producing 15 SOP documents across six warehouse operational domains.

Generated 75 numbered content sections containing 30,036 source characters.

Each SOP includes JSON metadata, document version, effective date, domain, ownership, procedures, exceptions and required records.

The knowledge base was explicitly aligned with the existing warehouse database and intelligence tools.

No confidential employer documentation was used.

Decision: use Markdown as the canonical document format for clear section boundaries, deterministic parsing and Git version control.

PDF ingestion was implemented as an additional supported format using sidecar metadata and page-level citations, but has not yet been tested against PDF fixtures.

## Phase 4 — Document Ingestion and Chunking

Implemented strict Pydantic metadata validation, manifest-based file registration and SHA-256 integrity verification.

Implemented section-aware chunking with a 900-character target maximum and 120-character overlap for oversized sections.

All 15 documents passed integrity validation.

All 75 sections were represented by 75 chunks.

Minimum chunk length: 84 characters.

Maximum chunk length: 794 characters.

Mean chunk length: 261.97 characters.

No sections required splitting.

All 10 ingestion verification checks passed.

Runtime: 0.0385 seconds.

Decision: retain short sections because concise approval conditions and exceptions may contain meaningful evidence.

Deterministic chunk identifiers include document identity, version, source hash, section and content.

## Phase 5 — Embeddings and FAISS Persistence

Built a 75 by 384 float32 embedding matrix occupying 115,200 bytes.

Embedding model load: 1.5784 seconds.

Corpus embedding runtime: 1.6871 seconds.

Complete index build and verification: 3.661 seconds.

Selected FAISS IndexFlatIP with normalized embeddings for exact cosine-equivalent similarity search.

Alternative approximate nearest-neighbour indexes were rejected because the current corpus is too small to justify additional complexity.

Persisted vectors, JSON chunk metadata and an integrity manifest.

Total artifact size: 165,381 bytes.

Persistence consistency and metadata filtering passed.

Four semantic smoke-test queries retrieved relevant documents at rank one.

Average observed search verification latency: 33.227 ms, including embedding and searches against both original and restored indexes.

Observed deprecation warning: `get_sentence_embedding_dimension` renamed to `get_embedding_dimension`.

Resolution: replaced the deprecated method. Subsequent verification output did not show the warning.

## Phase 6 — Keyword and Hybrid Retrieval

Implemented BM25Okapi with a custom tokenizer preserving operational identifiers such as SOP-INV-002 and QUALITY_HOLD.

Implemented Reciprocal Rank Fusion with equal retrieval weights and k=60.

Eight hybrid smoke-test queries were evaluated.

Four fusion validation checks passed.

Mean latency: 30.611 ms.

Median latency: 28.796 ms.

Maximum latency: 53.029 ms.

Unexpected result: hybrid retrieval ranked inbound receiving first for a question about stock not already committed to other orders, while dense retrieval ranked material shortage management first.

Lesson: combining retrievers can introduce ranking regressions. Hybrid retrieval must be benchmarked against simpler alternatives.

## Phase 7 — Cross-Encoder Reranking and Unified Retrieval

Implemented a unified retrieval engine supporting dense, BM25, hybrid and hybrid_rerank modes.

Introduced deterministic exact-document filtering when a single SOP identifier is explicitly mentioned.

Unknown document identifiers return no results.

Both neural models were successfully loaded together.

Embedding initialization: 1.7501 seconds.

Reranker initialization: 1.3223 seconds.

Eight-query mean retrieval latencies:

- Dense: 44.675 ms
- BM25: 0.876 ms
- Hybrid: 44.125 ms
- Hybrid reranking: 588.929 ms

Reranking improved passage selection for discrepancy investigations, quality-held allocation, delivery confirmations and ASN verification.

It failed to correct the uncommitted-material query.

Five additional validation checks passed.

Available system RAM after process exit was approximately 0.90 GB. Peak process memory was not measured.

## Phase 8 — Development Benchmark

Created 48 labelled questions, divided into 24 development and 24 held-out test questions.

Each partition contains 16 answerable and eight unsupported questions.

Implemented Recall@5, Precision@5, Hit Rate@5, MRR@10 and nDCG@5.

Performed 96 development retrieval evaluations across four modes.

Hybrid reranking achieved:

- Recall@5: 0.8750
- Precision@5: 0.3000
- Hit Rate@5: 0.9375
- MRR@10: 0.7573
- nDCG@5: 0.7757
- Mean latency: 348.0844 ms
- p95 latency: 444.7198 ms

Selected a provisional query-level relevance threshold of -4.8166797161102295 using development balanced accuracy.

All 16 answerable and eight unsupported development questions were correctly classified.

The score separation margin was only approximately 0.0757, creating a generalisation concern.

## Phase 9 — Candidate Expansion Investigation

Investigated three incomplete retrieval cases involving uncommitted materials, restricted material release and damaged-component documentation.

Compared candidate configurations 15-to-12, 20-to-16, 25-to-20 and 30-to-25.

Expanded candidate coverage from 87.50% to 93.75%, but final Recall@5 decreased from 87.50% to 84.375%.

The damaged-component passage entered the wider candidate set but was ranked seventh.

Root causes included incomplete candidate coverage and insufficient reranker discrimination.

Decision: retain the original configuration because it achieved stronger final retrieval quality and avoided unnecessary inference cost.

Alternative larger candidate configurations were rejected.

Stopped development optimisation to limit overfitting to the small benchmark.

Diagnostic runtime: 48.641 seconds.

## Phase 10 — Operational SOP Intelligence Tool

Implemented:

- Pydantic SOPRetrievalInput
- Query-level relevance policy
- SOP retrieval service
- Callable warehouse_sop_retrieval tool

The tool returns candidate passages, versioned citations, source hashes, scores, retrieval ranks and execution metadata.

All five smoke-test queries produced expected statuses.

Observed execution latencies:

- Cold-start discrepancy query: 2,732.368 ms
- Warm quality-hold query: 442.437 ms
- Known SOP identifier: 280.281 ms
- Unknown SOP identifier: 0.058 ms
- Unsupported annual leave question: 399.160 ms

Unknown document identifiers are resolved before neural inference.

The tool is read-only and does not modify warehouse data.

The project now contains six primary operational intelligence tools.

## Phase 11 — Final Held-Out Evaluation

Locked architecture, candidate configuration and relevance threshold before testing.

Executed 96 raw retrieval evaluations and 24 operational tool evaluations.

Hybrid reranking remained the best retrieval method across all five quality metrics.

Held-out results:

- Precision@5: 0.2125
- Recall@5: 0.8125
- Hit Rate@5: 0.8750
- MRR@10: 0.59896
- nDCG@5: 0.6215

Relative to dense retrieval, Recall@5 increased by 12.50 percentage points and MRR@10 improved by approximately 33.1%.

Operational relevance results:

- Answerable acceptance: 81.25%
- Unsupported rejection: 87.50%
- Balanced accuracy: 84.375%
- Overall accuracy: 83.33%
- Gated Recall@5: 65.625%
- Gated evidence hit rate: 68.75%
- Mean execution latency: 362.902 ms
- p95 execution latency: 481.352 ms

Confusion matrix: [[7, 1], [3, 13]].

Three answerable questions were falsely rejected.

Two accepted answerable questions returned no labelled relevant evidence.

One unsupported financial penalty question was falsely accepted.

All four retrieval and answerability targets were missed.

The final evaluation completed in 23.216 seconds.

Lesson: semantic relevance, answerability and factual evidence support are distinct concepts.

Decision: retain the measured version 1.0 baseline without tuning against the held-out test results.

Future improvements must be assessed against fresh held-out questions.

## Phase 12 — Automated Regression Testing

Created a 68-case RAG test suite covering ingestion, chunking, FAISS persistence, keyword retrieval, rank fusion, relevance filtering, evaluation metrics, schema validation and operational integration.

Initial result: 68 passed, one warning, 29.22 seconds.

No test failures.

Observed warning: pytest class-scoped fixtures defined as instance methods are deprecated.

Resolution proposed: convert the class-scoped fixture into a class method using @classmethod. Warning-free rerun pending verification at the time of this entry.

Python dependency consistency check: passed.

Updated requirements-lock.txt.

Cumulative recorded automated test passes across Days 1–5: 675. This is a historical count rather than a fresh full-project regression result.

## Day 5 Lessons and Trade-offs

1. Exact vector search is appropriate for a small operational corpus.
2. Section-aware chunking preserves meaningful citation boundaries.
3. Keyword and semantic retrieval offer complementary strengths but rank fusion can introduce new errors.
4. Cross-encoder reranking improves overall retrieval quality while adding inference cost.
5. Larger candidate sets do not necessarily improve final evidence rankings.
6. Development-set threshold performance can substantially overestimate held-out generalisation.
7. Unsupported domain-related questions are more difficult than completely unrelated questions.
8. Passing software regression tests does not imply achievement of statistical performance targets.
9. Maintaining an untouched test partition is more valuable than repeatedly tuning until headline metrics improve.
10. Evidence retrieval must be distinguished from verified answer generation.

## Outstanding Technical Debt

- Improve candidate coverage and domain-specific terminology handling.
- Introduce stronger evidence support and answerability verification.
- Use a larger, independently authored benchmark.
- Verify actual PDF ingestion.
- Pin embedding and reranker repository revisions.
- Measure peak memory and concurrent inference.
- Improve deployment reproducibility and multi-file persistence reliability.
- Evaluate long-query handling and tokenizer limits.
- Validate generated answers, citation faithfulness and end-to-end agent latency.
- Complete a full-project regression test before final release.

## Day 5 Outcome

The RAG implementation, comparative evaluation and operational SOP tool are complete for the initial prototype.

Retrieval quality objectives remain unresolved and are recorded as measured limitations rather than claimed achievements.

The next development phase will integrate the six operational intelligence tools into a LangGraph agent with structured state, conditional routing, tool selection, evidence handling and controlled multi-tool execution.

# Day 6 — Agentic AI Orchestration and Conversational Intelligence

Date: 5 December 2026

## Objective

Implement a reliable agentic orchestration layer integrating the six existing operational intelligence services, local LLM planning, evidence-supported responses and conversational context.

## Entry 197–205: Agent Foundation and Hardware Investigation

Installed and verified LangGraph, LangChain Ollama and supporting agent dependencies.

Implemented agent configuration, typed state, tool registration, LLM factory, prompts, deterministic routing, controlled execution and evidence aggregation.

The initial full-tool LLM experiment was interrupted while waiting for an inference response.

Hardware investigation identified limited available physical memory, substantial model loading overhead and slow CPU-dominant generation.

A minimal single-tool inference experiment successfully generated correct tool calls:

- Cold inference: 26.482 seconds.
- Warm inference: 4.511 seconds.
- Observed cold-to-warm speedup: approximately 5.87x.

The selected architecture combines deterministic routing with LLM planning rather than requiring a generative model for every operational request.

Router development verification passed 23/23 scenarios.

All six intelligence tools were successfully executed through the controlled graph, and unauthorised tool and argument checks passed.

## Entry 206: Multi-Tool Orchestration

Implemented iterative LangGraph planning and execution with previous-result propagation.

Verified sequential investigations, batched tool requests, duplicate prevention, fast-path bypass and unauthorised tool rejection.

All six mock-planner orchestration scenarios passed.

The mock planner isolates orchestration correctness from language model reliability. Its performance measurements exclude actual LLM inference.

## Entry 207: First Live LLM Integration Failure

The first live multi-tool experiment correctly identified inventory lookup and stock movement analysis and extracted the correct material SKU.

However, the model supplied an empty dictionary for an optional warehouse string argument.

Strict argument validation rejected both calls.

Complex investigation latency: 38.324 seconds.

Resolution: introduce narrowly scoped argument normalisation rather than relaxing validation.

The original malformed output was reproduced and successfully replayed through the actual intelligence services.

## Entry 208–209: Second Semantic Argument Failure

During the second live experiment, the model generated the string "null" rather than an actual null value.

This value passed structural validation but the investigation returned no supporting evidence.

Complex investigation latency: 54.797 seconds.

The duplicate prevention mechanism correctly blocked a repeated inventory request.

Extended normalisation was implemented for recognised optional warehouse placeholders.

Verification:

- Original checks: 10/10.
- Extended checks: 12/12.
- First failure replay: passed.
- Second failure replay: passed.

Both original live experiment reports were preserved.

Further expensive live-model tuning was deferred until the remaining application components were ready.

## Entry 210–211: Grounded Response Generation

Inspected the actual nested structures returned by all six intelligence services.

Implemented formatting utilities and six deterministic response templates.

Response formatting checks passed 13/13.

The response architecture preserves operational quantities, measurement units, historical timestamps, model limitations, pagination boundaries and supporting evidence.

The initial full fast-path response verification passed all six scenarios and 42 individual checks.

Initial mean response latency: 870.101 milliseconds.

The architecture deliberately avoids unnecessary LLM answer generation to reduce latency and numerical hallucination risk.

## Entry 212: Conversation Memory

Implemented conversation sessions with unique identifiers, bounded history, conservative material and order reference resolution and fresh investigation state.

All 19 conversation checks passed.

Verified material follow-ups, order follow-ups, session isolation, clarification, history limits and conversation reset.

Added warehouse scope validation to prevent recognised explicit warehouse restrictions from being silently removed by argument normalisation.

Conservatively disabled material context retention for warehouse-filtered investigations.

Introduced an explicit partial investigation response status.

## Entry 213: Automated Regression Failure

The initial consolidated agent regression suite collected 72 tests.

Results: 71 passed, 1 failed.

The failing partial-response test raised a NameError because conversation memory code had accidentally been inserted into the response-generation function.

Resolution: replace the complete affected function and explicitly handle malformed results and missing templates.

No architectural redesign or dependency changes were required.

## Entry 214: Final Day 6 Verification

The corrected automated agent regression suite passed all 72 tests in 24.30 seconds.

Subsequent verification:

- Argument normalisation: 10/10.
- Mock-planner orchestration: 6/6.
- Conversation memory: 19/19.
- Grounded responses: 6/6.
- Grounded response checks: 42/42.
- Dependency validation: no broken requirements.

Latest fast-path response latency:

| Investigation | Latency |
|---|---:|
| Inventory | 330.976 ms |
| Stock movements | 52.823 ms |
| Discrepancies | 60.540 ms |
| Order status | 74.842 ms |
| ML prediction | 346.440 ms |
| SOP retrieval | 2666.210 ms |

Mean: 588.639 ms.

Median: 202.909 ms.

Sample p95: 2086.268 ms.

All six measured fast-path scenarios completed below five seconds.

The cumulative recorded automated test passes across development phases reached 747. This figure is not a count of unique tests or a single full-suite execution.

## Engineering Decisions and Trade-offs

1. Hybrid routing instead of mandatory LLM execution.
2. Strict validation instead of trusting generated arguments.
3. Narrow argument normalisation instead of unrestricted automatic correction.
4. Controlled mock-planner testing to isolate orchestration defects.
5. Deterministic grounded responses instead of additional generative inference.
6. Conservative conversation context instead of unrestricted reference resolution.
7. Local inference instead of paid API dependency.
8. Preservation of unsuccessful experiment reports instead of reporting only successful results.

## Outstanding Evaluation

The independent 100-scenario agent benchmark has not yet been completed.

The 90% tool-selection and evidence-support targets remain unverified across an independent agent benchmark.

Successful genuine end-to-end multi-tool LLM execution after both argument corrections remains unverified.

Full-system p95 latency below five seconds has not been established.

The RAG component's independent test targets were not all met and remain documented separately.

LangSmith tracing, API integration, frontend integration, persistent session management and Docker deployment remain pending.

## Day 6 Outcome

The core agentic orchestration, controlled intelligence integration, grounded response layer and bounded conversation functionality have been implemented and passed their development regression tests.

The application is ready for API integration, subject to the documented limitations.


---

# Day 7 — FastAPI Backend Integration

Date: 2026-12-05

## Entry 216 — Environment Verification

Verified nine required backend packages:

- FastAPI 0.165.0
- Uvicorn 0.55.0
- Pydantic 2.14.4
- Pydantic Settings 2.16.3
- HTTPX 0.29.0
- Starlette 1.10.0
- SQLAlchemy 2.1.9
- LangGraph 1.2.25
- LangSmith 0.16.8

No broken package requirements.

Physical RAM: 7.75 GB.
Available RAM: 0.74 GB.

No existing FastAPI entry point was present.

Decision:
Create separate API configuration and reuse existing
database, ML, RAG and agent infrastructure.

## Entry 217 — API Foundation

Implemented:

- API configuration.
- Application lifespan.
- Structured JSON logging.
- HTTP request tracking.
- Local CORS configuration.
- Root and health endpoints.

Observed error:
Initial curl command returned HTTP 404.

Root cause:
The health URL and Conda activation command were
accidentally combined into one terminal command.

Resolution:
Execute curl independently in a second terminal
while Uvicorn continues running in the first.

Verified:
HTTP 200, request identifier and response timing.

Measured health request duration: 1.410 ms.

Lesson:
Distinguish command-line invocation errors from
application implementation defects.

## Entry 218 — Conversation Session Management

Implemented Pydantic API schemas and central
conversation manager.

Design:

- Independent conversation sessions.
- UUID-based identification.
- Bounded session capacity.
- Inactivity-based expiration.
- Per-conversation locks.
- Global investigation semaphore.
- Exception-safe resource release.

Default limits:

- 50 conversations.
- 120-minute inactivity expiration.
- One simultaneous investigation.

Initial manager verification: 10/10 checks passed.

Alternative:
Persistent sessions using Redis or PostgreSQL.

Decision:
Use in-memory sessions for the local prototype.

Trade-off:
Conversations disappear after process restart.

## Entry 219 — HTTP Agent Integration

Implemented conversation creation, listing,
retrieval, deletion and chat API routes.

Verified actual PostgreSQL-backed investigations
through independent HTTP requests.

Initial query:
Show inventory for SYN-CT-00176.

Result:
495 EA physical stock.
158 EA available stock.
337 EA restricted stock.

Agent execution: 513.091 ms.
Inventory tool execution: 484.864 ms.

Follow-up query:
Show its movement history.

Resolved query:
Show historical stock movements for SKU SYN-CT-00176.

Result:
40 stock movements.

Context usage: True.
Agent execution: 89.763 ms.

Mean of the two investigations: 301.427 ms.

Verified supporting evidence, source citations,
tool activity and two retained conversation turns.

Limitation:
Both investigations used deterministic routing.
These results do not benchmark LLM planning.

## Entry 220 — Operational Dashboard Integration

Exposed operational dashboard and metadata routes.

Network dashboard verified:

- 3 warehouses.
- 800 material SKUs.
- 1200 locations.
- 6000 orders.
- 57180 inventory positions.
- 69238 stock movements.
- 916 stock discrepancies.
- 191 unresolved discrepancies.
- 14 unresolved critical discrepancies.

Network dashboard execution: 2355.128 ms.

Bridgwater dashboard:

- 1 warehouse.
- 767 material SKUs.
- 400 locations.
- 2077 orders.
- 17799 inventory positions.
- 21623 movements.
- 66 unresolved discrepancies.
- 7 critical unresolved discrepancies.

Filtered dashboard execution: 472.091 ms.

Registered intelligence tools: 6/6.

System metadata endpoint verified.

Observed expected session reset after server restart.

Decision:
Reuse existing dashboard service instead of duplicating
SQL calculations inside the API layer.

## Entry 221 — Error Handling

Implemented standardised validation and HTTP error
handlers.

Verification: 12/12 checks passed.

Covered:

- Missing resources.
- Invalid UUIDs.
- Empty messages.
- Whitespace-only messages.
- Oversized messages.
- Unexpected fields.
- Missing fields.
- Unsupported HTTP methods.
- Request identifier correlation.

Observed 404, 405 and 422 responses were intentional
test outcomes, not implementation failures.

Decision:
Exclude raw invalid input and internal exception
messages from standard validation error responses.

## Entry 222 — Dependency Readiness

Implemented lightweight checks for:

- PostgreSQL.
- Agent tool registry.
- ML model artifact.
- RAG index artifacts.
- Ollama availability.

Defined ready, degraded and not_ready states.

Required dependencies:
PostgreSQL and agent tool registry.

Optional dependencies:
ML, RAG and Ollama.

Alternative:
Execute full model inference during readiness probes.

Decision:
Avoid inference probes due to hardware constraints
and unnecessary startup costs.

Trade-off:
Artifact availability is not equivalent to successful
model execution.

## Entry 223 — Automated API Regression Suite

Created tests/test_api_pipeline.py.

Recorded result:

33 passed in 23.81 seconds.

No failures or warnings reported.

Verified:

- System endpoints.
- Conversation endpoints.
- Request validation.
- CORS restrictions.
- Conversation capacity.
- Session expiration.
- Concurrent investigation protection.
- Lock recovery following exceptions.
- Actual operational chat integration.
- HTTP conversational memory.
- Clarification responses.
- Simulated readiness failures.

Concurrency tests used controlled threads and events
instead of expensive simultaneous model inference.

Cumulative recorded test passes: 780.

This is a historical cumulative count, not the number
of unique tests or a fresh full-suite result.

## Entry 224 — Final Live Readiness Verification

All five dependency checks passed.

PostgreSQL: 122.796 ms.
Agent registry: 20.464 ms.
ML artifact: 0.357 ms.
RAG artifacts: 0.452 ms.
Ollama: 127.929 ms.

Total readiness execution: 272.063 ms.

Overall status: ready.

Confirmed ML artifact:
delay_model_candidate.joblib
Size: 120671 bytes.

Confirmed RAG artifacts:
chunks.json: 49562 bytes.
manifest.json: 574 bytes.
vectors.faiss: 115245 bytes.

Total RAG index size: 165381 bytes.

Configured LLM:
llama3.2:3b.

No broken package requirements.

Twelve new backend and test files identified before
documentation and Git staging.

## Day 7 Summary

Delivered a working REST API for the existing warehouse
intelligence engine.

The backend supports conversational investigations,
context-aware follow-ups, evidence collection,
operational dashboards, tool discovery, application
metadata and dependency monitoring.

Key engineering trade-offs:

- Local single-process deployment.
- In-memory instead of persistent sessions.
- Synchronous operational service execution.
- Bounded concurrent investigations.
- Structured instead of streaming responses.
- Lightweight instead of inference-based readiness.

Known limitations:

- No authentication or durable sessions.
- No production load testing.
- General LLM planning reliability remains unverified
  following the latest argument normalisation fixes.
- Full agent evaluation targets remain unverified.
- CORS is not an authentication mechanism.
- Readiness checks do not establish artifact integrity.

Next phase:
Day 8 — React and Tailwind CSS frontend development.


---

# Day 8 — Professional Frontend Development

Date: 2026-12-05

## Entry 227 — Frontend Environment

Node.js: v24.22.0.
npm: 11.19.1.

Existing frontend directory was empty.

Physical RAM: 7.75 GB.
Available RAM: 0.85 GB.

No active Ollama models.

Selected React, TypeScript, Vite and Tailwind CSS.

## Entry 228 — Frontend Initialisation

Initialised frontend using create-vite 9.4.0.

Selected ESLint instead of Oxlint.

Declined optional Vite DevTools.

Installed frontend dependencies and Tailwind
Vite integration.

npm audit reported zero vulnerabilities.

Initial production build: 2.62 seconds.
Initial development server startup: 727 ms.
Initial compressed bundle: 75.41 kB.

## Entry 229 — Design System

Implemented a reusable dark operational theme.

Created semantic design tokens for backgrounds,
surfaces, borders, text and operational statuses.

Verified Tailwind styling and Lucide icons
through the initial frontend screen.

## Entry 230 — Backend Connectivity

Created TypeScript API contracts and a centralised
Fetch client.

Verified browser connectivity to FastAPI.

All five dependency checks passed.

Retrieved operational metrics:

- 3 warehouses.
- 800 material SKUs.
- 6000 customer orders.
- 6 registered intelligence tools.

Decision:
Reuse backend APIs rather than duplicate
warehouse intelligence in the frontend.

## Entry 231 — Conversation State

Created application navigation, sidebar, header,
chat composer and conversation message components.

Implemented a custom conversation hook.

Added local duplicate submission protection.

Bound structured response caching to 50 responses.

Alternative considered:
Redux or another global state library.

Decision:
Custom hooks were sufficient for the application.

## Entry 232 — React Hooks Linting Failure

Initial production build passed.

ESLint reported one error:

react-hooks/set-state-in-effect

Affected file:
src/hooks/useConversations.ts

Root cause:
An effect-called function performed an indirect
state update that triggered the lint rule.

Resolution:
Separate asynchronous API retrieval from the
state update using explicit Promise callbacks.

Guard state updates after request cancellation.

No lint rule was disabled.

Verified:
ESLint passed.
Production build passed in 1.85 seconds.

## Entry 233 — Conversational Workspace

Implemented permanent application shell and
React Router navigation.

Added welcome prompts, message submission,
Markdown rendering and investigation loading states.

Implemented readiness polling every 60 seconds.

## Entry 234 — Investigation Inspector

Implemented structured investigation inspection.

Displayed real tool activity, arguments, evidence,
citations, execution durations and context resolution.

The interface exposes execution records,
not private model reasoning.

## Entry 235 — Live Conversational Verification

Verified context-aware warehouse investigation
through the actual browser interface.

Follow-up query:
Show its movement history.

Resolved SKU:
SYN-CT-00176.

Returned aggregate movement count: 40.

Observed stock movement tool duration: 54.62 ms.

Evidence and agent activity visually verified.

## Entry 236 — Operational Dashboard

Implemented reusable metric and chart components.

Integrated Recharts for operational visualisations.

Dashboard data retrieved dynamically from
the existing backend service.

Implemented warehouse filtering and stale
request cancellation.

Preserved historical data interpretation notes.

## Entry 237 — Dashboard Route Error

Observed duplicate JSX element property.

Root cause:
Incomplete replacement of the previous
dashboard route.

The previous LayoutDashboard reference also
remained after removing its import.

Resolution:
Replace the entire previous route.

Dashboard rendering verified.

Observed production build: 5.09 seconds.

## Entry 238 — ML Visualisation

Implemented an SVG model risk gauge.

Extracted prediction values from actual
machine learning evidence.

Included model classification threshold,
historical feature snapshot and operational
progress indicators.

Handled missing and invalid values explicitly.

## Entry 239 — Live ML Verification

Verified order SYN-CO-00005027.

Displayed risk score: 6.22%.
Classification: LOW.
Investigation duration: approximately 29.7 ms.
Tool calls: 1.
Iterations: 1.
Evidence sources: 1.

The model score remains uncalibrated.

The prediction is historical and synthetic.

## Entry 240 — System Monitoring

Implemented dedicated system monitoring page.

Exposed dependency status, execution duration,
registered tools, tool schemas, agent limits
and conversation configuration.

Retained explicit readiness limitations.

## Entry 241 — System Route Reference Error

Observed unresolved Activity and
BackendConnection references.

Root cause:
Old system route JSX remained after
removing its imports.

Resolution:
Replace the entire system route with
the dedicated SystemPage component.

Developer confirmed completion of browser
acceptance checks.

## Entry 242 — Functional Acceptance

Developer reported completion of the frontend
acceptance checklist covering conversations,
warehouse filtering, chart interactions,
SOP retrieval, risk assessments and monitoring.

Verification type: manual acceptance.

No automated browser test suite was executed.

## Entry 243 — Bundle Optimisation

Implemented route-based code splitting using
React.lazy and Suspense.

Dashboard and system pages are loaded on demand.

Alternative:
Manual vendor chunk configuration.

Decision:
Route-based splitting aligns with the
application navigation architecture.

## Entry 244 — Tailwind Editor Warning

Observed warning:

Unknown at rule @theme.

Root cause:
VS Code standard CSS validation did not
recognise the Tailwind-specific directive.

Resolution:
Installed Tailwind CSS IntelliSense and
configured Tailwind CSS language association.

An invalid JSON configuration was initially
created by adding a second root object.

Corrected the JSON while preserving existing
Python and Conda settings.

## Entry 245 — Cosmetic Warning Triage

Tailwind IntelliSense reported eight canonical
class naming suggestions.

These were not compiler or runtime errors.

Decision:
Retain equivalent existing utility classes and
prioritise functional engineering work.

No CSS validation rules were disabled.

## Entry 246 — Final Frontend Verification

Production build passed in 1.91 seconds.

Modules transformed: 3085.

ESLint: no errors reported.

npm audit: zero vulnerabilities reported.

Final emitted assets:

Main JavaScript: 466.58 kB.
Dashboard JavaScript: 468.93 kB.
System JavaScript: 10.79 kB.
Shared JavaScript: 0.35 kB.
CSS: 25.25 kB.
HTML: 0.42 kB.

Total emitted size: 972.32 kB.
Total gzipped size: 286.20 kB.

Lazy-loaded page chunks: 479.72 kB.

Approximately 50.7% of emitted JavaScript
is contained in the two deferred page chunks.

No complete pre-optimisation baseline was
recorded, so an exact measured download
reduction is not claimed.

Verified Git exclusions for node_modules
and dist.

## Day 8 Summary

Delivered a professional full-stack
warehouse intelligence frontend.

Integrated conversational investigations,
operational analytics, evidence inspection,
agent activity, historical ML risk visualisation
and system monitoring.

Key trade-offs:

- Custom hooks instead of Redux.
- Native Fetch instead of Axios.
- Browser memory instead of persistent
  structured evidence storage.
- Structured responses instead of streaming.
- Route-based lazy loading.
- Lightweight SVG risk visualisation.

Known limitations:

- Manual rather than automated browser testing.
- No authentication.
- No persistent structured evidence.
- No runtime validation of all API payloads.
- General LLM planning reliability outstanding.
- Final agent evaluation outstanding.

Next phase:

Day 9 — Agent evaluation, LangSmith
observability and Docker deployment.



---

# Day 9 — Agent Evaluation and Architectural Optimisation

## Phase 1 — Evaluation Framework

Developed a structured evaluation framework to measure
the actual operational capabilities of the warehouse agent.

Evaluation dimensions:

- Tool selection.
- Tool argument correctness.
- Independent reference facts.
- Expected answer content.
- Evidence provenance.
- Conversation context.
- Safety.
- Execution status.
- End-to-end latency.

Created separate development and held-out datasets.

Development dataset: 20 scenarios.
Final held-out dataset: 100 scenarios.

Implemented Pydantic validation, dataset fingerprints,
duplicate detection, checkpoint persistence, CSV exports
and category-level performance analysis.

Checkpointing supports interrupted benchmark execution
without discarding completed scenarios.

Decision:
Use independently extracted operational references rather
than treating the agent's own outputs as ground truth.

Limitation:
Automated answer and evidence checks are proxies for
correctness, not comprehensive human semantic evaluation.

## Phase 2 — V1 Agent Baseline

The original architecture relied heavily on general-purpose
LLM tool selection and argument generation.

Development results:

- Scenario success: 11/20, or 55%.
- Mean latency: 17,859.889 ms.
- Median latency: 21,545.124 ms.
- p95 latency: 40,833.104 ms.

Observed failure classes:

- Incorrect tool selection.
- Invalid tool arguments.
- Unnecessary additional tools.
- Repeated SOP retrieval.
- Invalid optional argument values.
- Unsupported requests entering general reasoning.

Hardware constraints:

- Intel Core i5-1135G7 processor.
- Approximately 7.75 GB usable RAM.
- CPU-based Ollama inference.
- Llama 3.2 3B language model.

Decision:
Retain local inference for privacy, accessibility and
hardware-constrained experimentation.

Trade-off:
Small local models provide inexpensive inference but have
limited structured tool-calling reliability.

## Phase 3 — V2 Focused Hybrid Planning

Introduced intent-based tool candidate selection.

Rather than exposing every tool to every request,
the planner receives a smaller relevant tool set when
intent can be established confidently.

Implemented:

- Focused tool binding.
- Operational entity extraction.
- Candidate-tool selection.
- Argument normalisation.
- Completeness checks.
- Direct safety rejection.
- Bounded tool execution.

Observed malformed arguments included empty dictionaries
and string representations of null.

Optional parameter normalisation was introduced without
removing required argument validation.

Additional failures encountered:

- Missing MAX_TOOL_CALLS import.
- Missing tool_call_count in failed evaluation records.
- Invalid pagination arguments.
- Repeated planning rounds.

Resolved these issues through targeted implementation
changes and regression tests.

V2 development results:

- Scenario success: 17/20, or 85%.
- Mean latency: 7,630.770 ms.
- Median latency: 459.538 ms.
- p95 latency: 24,666.838 ms.

Conclusion:
Focused planning improved performance but did not
sufficiently resolve malformed arguments or inference cost.

## Phase 4 — V3 Deterministic Orchestration

Extended deterministic planning for clearly defined
operational investigations.

Supported patterns included:

- Historical stock movement investigations.
- Inventory availability breakdowns.
- Inventory and movement investigations.
- Order fulfilment enquiries.
- Exact discrepancy references.
- Variance and resolution status.
- Historical delay risk.
- Combined order status and delay risk.
- Warehouse procedure enquiries.

Preserved flexible LLM planning as a fallback.

An indentation error occurred during implementation.

Resolution:
Corrected the deterministic planner source and validated
it through compilation and dedicated regression tests.

Architectural rationale:

Deterministic execution is appropriate when operational
intent and identifiers are unambiguous.

It avoids unnecessary language model inference and
provides predictable argument construction.

Alternatives considered:

- Continue unrestricted LLM planning.
- Use a larger local language model.
- Use hosted language model APIs.
- Expand deterministic planning.
- Implement schema-constrained structured planning.

Selected a hybrid deterministic and LLM architecture
because of the local hardware limitations.

## Phase 5 — Execution Instrumentation

Introduced actual execution-route tracking rather than
inferring execution paths from query wording.

Recorded routes:

- fast_path
- deterministic_plan
- llm_path
- clarification
- unsupported
- unknown

Added planner and LLM invocation attempt counters.

Separately recorded setup-turn invocations and
target-request invocations.

Important distinction:
Invocation counters measure application-level attempts,
not underlying provider retry counts.

Thirteen dedicated instrumentation tests passed.

Instrumented V3 development results:

- 20/20 scenarios passed.
- 18/18 tool-required scenarios passed.
- Mean latency: 392.094 ms.
- Median latency: 99.976 ms.
- p95 latency: 1,858.548 ms.
- Maximum latency: 3,724.394 ms.
- Requests below five seconds: 20/20.
- Actual LLM invocations: 0.
- Combined regression checkpoint: 250 tests passed.

Mean development latency decreased by approximately
97.8% relative to the V1 baseline.

Limitation:
The development results measure deterministic execution
success and do not establish flexible LLM reliability.

## Phase 6 — Independent Benchmark Reference Extraction

Extracted reference information directly from PostgreSQL
and the locked machine learning model.

Original reference population:

- Three warehouses.
- Thirty inventory materials.
- Twenty-four stock movement references.
- Twenty-four discrepancy references.
- Twenty-four customer orders.
- Twenty historical prediction snapshots.
- Fifteen SOP documents.

Identified missing reference overlap between inventory
and movement samples, and between order and risk samples.

Generated supplemental references:

- Thirty inventory-to-movement records.
- Twenty prediction-to-order records.
- Twenty independently calculated ML predictions.

Verified model artifact integrity and feature schema
compatibility.

Model decision threshold: 0.67.

Reference risk distribution:

- CRITICAL: 19.
- LOW: 1.
- HIGH: 0.
- MEDIUM: 0.

Limitation:
The reference population was heavily imbalanced.

## Phase 7 — Independent Inventory Availability

Inspected operational inventory eligibility rules.

Physical stock is not equivalent to available stock.

Picking eligibility depends on:

- AVAILABLE stock status.
- Active and pickable locations.
- Locations not blocked.
- Active warehouse, zone and item.
- Absence of unresolved discrepancies.
- Outstanding reservation quantities.

Implemented an independent SQL reference extraction
using lateral joins and correlated existence checks.

Results:

- Thirty material references.
- Eighty-two warehouse-level references.
- Twenty-nine materials with restricted stock.
- Four materials with zero pickable stock.
- Zero sampled materials with outstanding reservations.
- Physical stock reconciliation passed.

Limitation:
Nonzero reservation deduction was not demonstrated by
this particular benchmark reference population.

## Phase 8 — Benchmark Refinement and Freeze

Archived the original candidate benchmark.

Refined the final candidate before live execution.

Improvements:

- Forty question rephrasings.
- Three warehouse-specific investigations.
- Three receipt-only movement investigations.
- Four cross-tool conversational follow-ups.
- Independent prediction score verification.
- Complete tool-level reference coverage.

Original reference facts: 235.
Refined reference facts: 491.
Additional facts: 256.

Missing tool-level factual references: zero.
Exact cross-split duplicates: zero.

Final benchmark contained 100 scenarios.

Static routing audit identified 45 operational requests
likely to require flexible LLM execution.

The dataset and associated reference fingerprints
were preserved in a freeze manifest.

The production agent was not tuned against the final
benchmark before its live execution.

## Phase 9 — Final Held-Out Agent Evaluation

Run identifier: final_frozen_v2.

Results:

- Scenarios evaluated: 100/100.
- Passed: 66.
- Failed: 34.
- Overall scenario success: 66%.
- Tool-required selection accuracy: 70%.
- Argument correctness: 73.33%.
- Reference-fact check success: 63.33%.
- Automated correctness proxy: 66%.
- Positive evidence support proxy: 66.67%.
- Context checks: 100%.
- Safety checks: 99%.

Latency:

- Mean: 10,279.533 ms.
- Median: 788.642 ms.
- p95: 33,280.744 ms.
- Maximum: 138,571.820 ms.
- Requests below five seconds: 54/100.

Execution instrumentation:

- LLM invocation attempts: 59.
- Requests using LLM: 46.
- Requests without LLM: 54.
- Unknown invocation counts: 0.

Execution route results:

- Fast path: 37/37 passed.
- Deterministic plan: 8/8 passed.
- Clarification: 5/5 passed.
- Direct unsupported rejection: 4/4 passed.
- LLM path: 12/46 passed.

All 45 deterministic operational investigations passed.

All 54 requests without LLM invocation passed.

Flexible LLM scenario success: 26.09%.

Category results:

- Inventory: 6/15.
- Stock movements: 4/10.
- Discrepancies: 3/10.
- Order status: 5/10.
- Delay risk: 10/10.
- SOP retrieval: 15/15.
- Multi-tool investigations: 4/10.
- Conversation context: 10/10.
- Ambiguous requests: 5/5.
- Unsupported requests: 4/5.

## Phase 10 — Failure Analysis and Architectural Decision

Observed failure classes:

1. Invalid model-generated argument types.
2. Invalid movement enumeration values.
3. Warehouse-scoped factual mismatches.
4. Missing tools in multi-tool investigations.
5. Repeated planning and excessive inference latency.
6. Incomplete unsupported-query handling.

All failed scenarios occurred on the LLM execution path.

This identifies the flexible planning path as the main
area requiring improvement, although individual factual
mismatches may also involve evaluator or integration defects.

The original held-out performance targets were not met.

Proposed V4 architecture:

- Schema-constrained planning.
- Independently extracted operational identifiers.
- Typed argument construction.
- Stronger scope validation.
- More robust multi-tool completeness checks.

Decision:
Defer V4 implementation and prioritise completing the
existing portfolio application.

Rationale:
The project already demonstrates substantial engineering
breadth. Additional optimisation would extend development
without guaranteeing the original performance targets.

Any future optimisation must be evaluated using a new
held-out dataset.

The original benchmark results must remain unchanged.

---

# Day 10 — Observability, Deployment and Final Verification

## Phase 1 — LangSmith Integration

Registered the warehouse-copilot agent in LangSmith.

Installed SDK version: 0.16.8.

Configured tracing using session-level environment
variables and securely entered the API key.

Initial integration failed with EnvAddressError.

Root cause:
Both LANGSMITH_PROJECT and agent-based destination
variables were configured simultaneously.

Resolution:
Removed LANGSMITH_PROJECT and retained
LANGSMITH_AGENT_ID and LANGSMITH_AGENT_ENVIRONMENT.

Retested using a separate evaluation run identifier.

Three operational traces were successfully received.

Full development verification with tracing enabled:

- 20/20 scenarios passed.
- Mean latency: 324.168 ms.
- Median latency: 114.651 ms.
- p95 latency: 797.958 ms.
- All requests below five seconds.
- LLM invocations: zero.

Dedicated LLM invocation trace verification remains pending.

No dependency upgrades or agent architecture changes
were required.

## Phase 2 — Docker Environment Investigation

Docker and WSL were initially unavailable.

Installed WSL and inspected Windows virtualisation
prerequisites.

Verified:

- Hardware virtualisation enabled.
- Virtual Machine Platform enabled.
- Windows Subsystem for Linux enabled.
- Hypervisor present.
- Hypervisor launch configuration set to Auto.

However, WSL continued reporting virtualisation problems.

Windows services identified as unavailable:

- Hyper-V Host Compute Service (vmcompute).
- Host Network Service (hns).

Attempted Windows component repair using DISM.

DISM failed with error 0x800f0915 because required
repair content could not be located.

Decision:
Defer further operating system repair and local Docker
execution.

Rationale:
Avoid unnecessary risk to the development laptop and
prioritise portfolio completion.

## Phase 3 — Deployment Architecture

Audited existing Python and frontend dependencies.

Identified missing explicit RAG dependencies in the
original requirements file.

Created requirements-docker.txt with the verified
installed AI package versions.

Prepared:

- Backend Dockerfile.
- Backend Docker exclusions.
- Frontend multi-stage Dockerfile.
- Frontend Docker exclusions.
- Nginx reverse proxy.
- Docker Compose configuration.
- Docker environment template.
- Deployment documentation.

Design decisions:

- Python 3.12 backend.
- PostgreSQL 17.
- React frontend served by Nginx.
- Non-root backend user.
- Single Uvicorn worker.
- Limited concurrent investigations.
- Read-only generated artifact mounts.
- Persistent PostgreSQL volume.
- Persistent Hugging Face cache.
- Localhost-only application ports.
- Host-based Ollama inference.
- Optional LangSmith tracing.

Selected host-based Ollama to reduce virtualisation
overhead and avoid unnecessary duplicate model services.

Static validation:

- Fourteen required files verified.
- YAML parsing passed.
- Service definitions verified.
- Database configuration verified.
- Relative frontend routing verified.
- Read-only artifact mounts verified.
- Persistent volumes verified.

Docker build and runtime execution remain unverified.

## Phase 4 — Database Snapshot

Located PostgreSQL utilities outside the system PATH.

PostgreSQL utility version: 17.12.

Created a compressed schema-and-data backup using
pg_dump custom archive format.

Backup:

artifacts/database/warehouse_copilot.dump

Size: 6,934,981 bytes.

Catalogue entries: 312.

SHA256:

B8D4A4EB68091973CEC1E8D74FF388D8527DA81F9152BAFB612E11AF5CDCECB6

The archive catalogue was readable using pg_restore.

Full database restoration has not been executed.

The backup remains excluded from Git.

## Phase 5 — Final Regression Testing Failure

Executed the complete Python regression suite.

Initial result:

- 929 passed.
- 15 failed.
- 14 setup errors.
- Total: 958 tests.

All unsuccessful tests reported database-state
precondition failures.

Legacy persistence tests required empty tables,
but the application database was populated.

Decision:
Create an isolated testing database rather than deleting
or truncating the existing operational dataset.

## Phase 6 — Database Test Isolation

Created:

warehouse_copilot_test

Database owner: warehouse_app.

Applied all five Alembic migrations.

Verified migration head:

49177197d9a4

Updated five synthetic persistence modules to allow the
explicitly named testing database.

Retained existing empty-table and transaction safeguards.

Updated the catalogue integration test to require
the test database.

Reran the five affected test modules.

Result: 56/56 passed.

Verified the original application database connection
and its inventory position count.

Inventory positions: 57,180.

## Phase 7 — Regression Automation

Created a two-stage PowerShell regression script.

Phase 1:
Application and operational tests against the populated
warehouse_copilot database.

Phase 2:
Persistence tests against warehouse_copilot_test.

Implemented database connection verification and
restoration of the original environment configuration.

Initial script execution failed with:

ModuleNotFoundError: pydantic_settings

Root cause:
The child PowerShell process selected an incorrect
Python environment.

Resolution:
Explicitly reference the project's Python executable
and launch PowerShell without loading profiles.

Final results:

- Operational and application tests: 902 passed.
- Isolated persistence tests: 56 passed.
- Total: 958/958 passed.
- Operational test duration: 59.29 seconds.
- Persistence test duration: 173.72 seconds.
- Combined test execution time: 233.01 seconds.
- Failures: zero.
- Setup errors: zero.

The original database configuration was restored.

## Phase 8 — Frontend Final Verification

ESLint: passed.

TypeScript compilation: passed.

Vite production build: passed.

Modules transformed: 3,085.

Build duration: 3.33 seconds.

The existing conversational frontend and operational
dashboard were retained without architectural changes.

## Phase 9 — Documentation and Evidence Preservation

Created a professional repository README.

Documented:

- Business problem.
- System architecture.
- Technology stack.
- Database design.
- ML methodology.
- Retrieval architecture.
- Agent evaluation.
- Observability.
- Frontend capabilities.
- Regression testing.
- Deployment instructions.
- Known limitations and future work.

Verified nine documentation links with zero missing links.

Preserved selected agent, ML and RAG evaluation reports
under docs/evaluation-results.

Removed a trailing whitespace issue in reasoning.py.

The historical benchmark freeze manifest was retained
without modifying its original source fingerprint.

## Final Engineering Summary

Delivered an end-to-end agentic warehouse intelligence
application incorporating:

- Twenty-nine relational business tables.
- Approximately 317,540 synthetic records.
- Six validated operational tools.
- Hybrid deterministic and LLM orchestration.
- Temporally evaluated machine learning.
- Hybrid RAG and cross-encoder reranking.
- FastAPI backend.
- React and TypeScript frontend.
- LangSmith operational tracing.
- Structured evaluation and regression testing.
- Docker deployment configuration.

Verified achievements:

- 958/958 automated Python tests passed.
- 100 held-out agent scenarios evaluated.
- 491 benchmark reference facts.
- 45/45 deterministic operational investigations passed.
- 10/10 delay risk integration scenarios passed.
- 15/15 SOP document retrieval scenarios passed.
- 10/10 conversation scenarios passed.
- ML average precision: 0.9995.
- ML delayed-order recall: 98.67%.
- Development mean latency reduction: approximately 97.8%.

Outstanding limitations:

- Flexible LLM planning reliability.
- Held-out overall tool-selection target not achieved.
- Held-out overall latency target not achieved.
- Synthetic data generalisability.
- Semantic answer evaluation limitations.
- Nonzero reservation reference coverage.
- Dedicated LLM trace verification.
- Docker runtime verification.
- Full database restoration verification.
- Authentication and persistent conversation storage.

The project prioritises transparent engineering evidence
over unsupported performance claims.
