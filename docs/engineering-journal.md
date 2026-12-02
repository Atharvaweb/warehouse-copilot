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
- Performance evaluation: Pending.sgit add .