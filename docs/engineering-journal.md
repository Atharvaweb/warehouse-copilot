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