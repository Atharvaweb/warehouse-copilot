# Agent Architecture — Warehouse Intelligence & Operations Copilot

## 1. Overview

The Warehouse Intelligence & Operations Copilot is a read-only agentic AI application designed to investigate warehouse operations using structured operational data, machine learning predictions and unstructured operating procedures.

The application uses LangGraph for conditional orchestration and iterative tool execution, LangChain for tool registration and LLM integration, and Ollama for local language model inference.

All operational data and procedures are synthetic.

## 2. Architecture

The application implements a hybrid orchestration strategy consisting of:

- Deterministic routing for recognised operational requests.
- LLM-based planning for complex or multi-tool investigations.
- Controlled tool execution through an explicit registry.
- Iterative planning using previous investigation results.
- Evidence aggregation and provenance tracking.
- Deterministic grounded response generation.
- Bounded conversation history and conservative entity reference resolution.

## 3. Registered Intelligence Tools

| Tool | Purpose |
|---|---|
| inventory_lookup | Inventory availability and stock restrictions |
| stock_movement_analysis | Historical material movement investigation |
| discrepancy_investigation | Stock variances, root causes and investigation status |
| order_status_investigation | Order fulfilment and operational bottlenecks |
| order_delay_risk_prediction | Historical ML-based delay risk assessment |
| warehouse_sop_retrieval | Retrieval of relevant synthetic procedure evidence |

## 4. Execution Flow

User query → Conversation context resolution → Request validation → Intent routing → Deterministic execution or LLM planning → Validated tool execution → Evidence aggregation → Optional iterative planning → Grounded response generation.

## 5. Local Language Model

- Provider: Ollama
- Model: llama3.2:3b
- Context window: 4096 tokens
- Planning output limit: 160 tokens
- Temperature: 0
- Maximum execution iterations: 4
- Maximum tool calls: 6
- Maximum tool calls per iteration: 3

The model is executed locally without paid external inference APIs.

## 6. Reliability and Safety

- Explicit tool allowlist.
- Read-only operational database services.
- Pydantic argument validation.
- Rejection of unknown arguments.
- Controlled normalisation of recognised optional argument placeholders.
- Validation of recognised warehouse restrictions.
- Duplicate tool-call prevention.
- Bounded execution budgets.
- Evidence provenance and citations.
- Rejection of insufficiently relevant SOP evidence.
- Explicit synthetic-data and historical-prediction disclaimers.
- Partial investigation status handling.

These safeguards reduce risk but do not constitute a complete production security guarantee.

## 7. Response Generation

Operational answers are generated from actual structured tool results using six dedicated response templates.

The deterministic response layer preserves quantities, units, recorded statuses, prediction timestamps, model limitations and procedure citations.

Missing values are not automatically converted into zero.

An additional generative LLM answer-synthesis stage is not currently implemented.

## 8. Conversation Management

Each conversation has a unique identifier, bounded history and a conservative operational entity context.

The system supports recognised follow-up questions referring to previous material or order investigations.

Each new investigation uses fresh execution counters, evidence, warnings and errors.

Warehouse-scoped material references are not automatically carried forward when doing so could broaden the investigation scope.

Conversation state is currently maintained in memory.

## 9. Development Verification Results

| Verification | Result |
|---|---|
| Agent pytest regression suite | 72/72 |
| Router development scenarios | 23/23 |
| Multi-tool orchestration scenarios | 6/6 |
| Original argument normalisation checks | 10/10 |
| Extended normalisation checks | 12/12 |
| Observed failure replays | 2/2 |
| Response formatting checks | 13/13 |
| Grounded response scenarios | 6/6 |
| Grounded response validation checks | 42/42 |
| Conversation memory checks | 19/19 |

## 10. Latest Fast-Path Performance

Six development scenarios measured:

- Mean latency: 588.639 ms.
- Median latency: 202.909 ms.
- Sample p95 latency: 2086.268 ms.
- Maximum latency: 2666.210 ms.
- Generative LLM calls: 0.

These measurements are development smoke-test results, not independent benchmark results.

## 11. Engineering Limitations

The local LLM correctly proposed both expected tools in two live multi-tool experiments but generated malformed optional arguments.

Both observed failure patterns were subsequently corrected and verified through controlled replay tests. Successful genuine end-to-end LLM investigation after these corrections remains unverified.

Local LLM planning latency substantially exceeded the five-second target in the live experiments.

Other limitations include rule-based conversation context resolution, in-memory session storage, incomplete semantic argument validation, limited hardware resources and synthetic training and evaluation data.

The independent 100-scenario agent evaluation, LangSmith tracing integration and production deployment validation remain pending.

## 12. Next Development Phase

Integrate the agent into a FastAPI application, implement conversation management endpoints, expose dashboard and investigation data, introduce API-level validation and testing, and prepare the frontend integration.