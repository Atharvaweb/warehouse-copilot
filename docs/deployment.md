# Warehouse Copilot — Deployment Guide

## 1. Deployment Status

The application has been developed and tested locally on
Windows using Python 3.12, PostgreSQL 17, Node.js 24
and Ollama.

Docker deployment configuration has been prepared and
statically validated.

Container builds and runtime execution remain unverified
because of Windows WSL and virtualisation service issues.

## 2. Deployment Architecture

The proposed Docker Compose deployment contains:

- PostgreSQL 17 database service.
- Python 3.12 FastAPI backend.
- React frontend served by Nginx.
- Host-based Ollama inference.
- Optional LangSmith cloud observability.
- Persistent PostgreSQL and Hugging Face cache volumes.
- Read-only machine learning and RAG artifact mounts.

## 3. Security Design

- Backend container runs as a non-root user.
- Application ports are bound to localhost.
- Database credentials are supplied through environment variables.
- Generated artifacts and secrets are excluded from Git.
- Operational SQL tools use read-only transactions.
- Only synthetic operational data is supported.
- LangSmith tracing is disabled by default in Docker.

The application does not implement authentication and must
not be exposed directly to the public internet.

## 4. Deployment Prerequisites

- Docker Engine or Docker Desktop.
- Docker Compose V2.
- Ollama installed on the host.
- llama3.2:3b model available.
- Sufficient memory for the application and local inference.
- Generated ML, RAG and database artifacts.

## 5. Environment Configuration

Copy the environment template:

    Copy-Item .env.docker.example .env.docker

Replace the placeholder database password with a secure
password.

Optionally configure LangSmith tracing and an API key.

Never commit .env.docker or real credentials.

## 6. Database Snapshot

Backup location:

    artifacts/database/warehouse_copilot.dump

Database version: PostgreSQL 17.12

Archive format: CUSTOM

Compression: gzip

Archive size: 6934981 bytes

Catalogue entries: 312

SHA256:

    B8D4A4EB68091973CEC1E8D74FF388D8527DA81F9152BAFB612E11AF5CDCECB6

The backup was generated using pg_dump without ownership
or privilege restoration requirements.

The archive catalogue was verified with pg_restore.

Full restoration remains unverified.

## 7. Start PostgreSQL

    docker compose --env-file .env.docker up -d postgres

Check the database service:

    docker compose --env-file .env.docker ps

## 8. Restore the Database

These commands are intended for a fresh, empty Docker
database only.

Copy the backup into the database container:

    docker compose --env-file .env.docker cp artifacts/database/warehouse_copilot.dump postgres:/tmp/warehouse_copilot.dump

Restore schema and records:

    docker compose --env-file .env.docker exec postgres sh -c 'pg_restore --exit-on-error --single-transaction --no-owner --no-privileges -U "$POSTGRES_USER" -d "$POSTGRES_DB" /tmp/warehouse_copilot.dump'

Do not run migrations before restoring a complete
schema-and-data snapshot into an empty database.

Inspect the restored schema:

    docker compose --env-file .env.docker exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt"'

Do not restore over an existing populated database.

## 9. Configure Ollama

The backend container connects to:

    http://host.docker.internal:11434

The required model is:

    llama3.2:3b

Host inference must be reachable from the Docker network.

Ollama listener configuration and firewall restrictions
may require adjustment depending on the host environment.

Do not expose the Ollama service to untrusted networks.

Container-to-host connectivity remains unverified.

## 10. Required Application Artifacts

The following generated artifacts must exist locally:

- artifacts/ml/models/delay_model_candidate.joblib
- artifacts/ml/reports/final_test_metrics.json
- artifacts/rag/index/chunks.json
- artifacts/rag/index/manifest.json
- artifacts/rag/index/vectors.faiss

Artifacts are mounted read-only into the backend container.

Generated artifacts are excluded from Git and must be
regenerated or transferred separately.

The first RAG execution may require downloading pretrained
embedding and reranking models from Hugging Face.

## 11. Build and Start the Application

Validate the resolved Compose configuration:

    docker compose --env-file .env.docker config --quiet

Build application images:

    docker compose --env-file .env.docker build

Start the application:

    docker compose --env-file .env.docker up -d

Inspect running services:

    docker compose --env-file .env.docker ps

Inspect backend logs:

    docker compose --env-file .env.docker logs backend

## 12. Application URLs

Frontend:

    http://localhost:8080

Backend API:

    http://localhost:8000

Swagger documentation:

    http://localhost:8000/docs

Health:

    http://localhost:8000/health

Readiness:

    http://localhost:8000/ready

A successful health check establishes API availability.
Readiness checks dependent components and must also be
inspected before accepting deployment.

## 13. Frontend Reverse Proxy

The frontend uses a build-time relative API base URL:

    /backend

Nginx forwards backend requests to:

    http://backend:8000/

The backend remains independent of the frontend build.

## 14. LangSmith Observability

Optional tracing is supported through:

- LANGSMITH_TRACING
- LANGSMITH_API_KEY
- LANGSMITH_ENDPOINT
- LANGSMITH_AGENT_ID
- LANGSMITH_AGENT_ENVIRONMENT

The registered agent identifier is:

    warehouse-copilot

Do not configure LANGSMITH_PROJECT simultaneously with
agent-based destination variables.

This caused an EnvAddressError during integration testing.

Removing the conflicting project variable restored
successful trace delivery.

Local operational tracing was verified across the
20-scenario development suite.

Separate LLM invocation trace verification remains pending.

## 15. Resource Management

Initial container resource limits:

- PostgreSQL: 768 MB.
- Backend: 2500 MB.
- Frontend: 128 MB.
- Backend CPU allocation: 2 cores.
- Uvicorn workers: 1.
- Concurrent investigations: 1.

These values are provisional and require runtime validation.

The local development laptop has approximately 8 GB RAM.

Ollama remains outside Docker to simplify model management
and reduce virtualisation-related overhead.

## 16. Known Deployment Limitations

Local Docker execution was blocked by Windows system
configuration problems.

Observed conditions:

- Hardware virtualisation enabled.
- Virtual Machine Platform enabled.
- Windows Subsystem for Linux enabled.
- Hypervisor present.
- Hypervisor launch configuration set to Auto.
- Host Compute Service unavailable.
- Host Network Service unavailable.
- DISM repair failed with error 0x800f0915.

Further Windows repair was deferred to prioritise project
completion and avoid unnecessary operating system changes.

The following remain unverified:

- Linux dependency resolution.
- Docker image builds.
- Database restoration inside Docker.
- Container networking.
- Ollama connectivity from containers.
- Linux ML artifact compatibility.
- Runtime resource consumption.
- Complete containerised end-to-end execution.

## 17. Validation Summary

Static deployment validation passed:

- 14 required files present and nonempty.
- Compose YAML parsing.
- Three service definitions.
- Database configuration.
- Frontend API routing configuration.
- Read-only artifact mounts.
- LangSmith configuration.
- Persistent volume definitions.

These checks establish configuration completeness,
not successful container execution.

## 18. Stop the Application

    docker compose --env-file .env.docker down

This preserves named persistent volumes.

Avoid deleting volumes unless database removal is intended.
