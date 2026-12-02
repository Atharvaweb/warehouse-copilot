# Warehouse Copilot — Database Architecture

## 1. Overview

The Warehouse Intelligence & Operations Copilot uses
PostgreSQL as its relational operational data foundation.

The database represents a fictional infrastructure
construction warehouse handling engineering materials,
including cable trays, steel supports, brackets, electrical
cables, fasteners and fabricated components.

All operational records, identifiers, organisations and
documents used by the project are synthetic.

No confidential employer data is used.

## 2. Technology Stack

- PostgreSQL 17
- Python 3.12
- SQLAlchemy ORM
- Psycopg 3
- Alembic
- Pydantic Settings
- Pytest

## 3. Database Configuration

- Database: warehouse_copilot
- Application role: warehouse_app
- Default port: 5432
- Timezone: UTC
- Business tables: 29
- Business columns: 417
- Physical tables: 30, including alembic_version
- Applied migrations: 5

Database credentials are managed through environment
variables and excluded from version control.

The application uses a dedicated non-superuser database
role that owns the development database.

## 4. Architecture Principles

- Relational data normalisation
- Separation of master and transactional data
- Explicit foreign key relationships
- Database-level business constraints
- Consistent constraint naming conventions
- UTC-based operational timestamps
- Decimal quantities for engineering materials
- Indexed operational query patterns
- Incremental schema migrations
- Traceable material movement records
- Point-in-time machine learning feature snapshots
- Versioned model prediction persistence

## 5. Database Domains

| Domain | Tables | Columns |
|---|---:|---:|
| Master data | 7 | 105 |
| Inbound operations | 6 | 83 |
| Inventory and stock control | 7 | 92 |
| Outbound operations and reservations | 7 | 103 |
| Operational intelligence | 2 | 34 |
| Total | 29 | 417 |

## 6. Master Data

| Table | Purpose |
|---|---|
| warehouses | Warehouse facilities |
| warehouse_zones | Functional warehouse areas |
| locations | Physical storage and operational locations |
| items | Engineering material specifications |
| suppliers | Material suppliers |
| customers | Material recipients and installation teams |
| workers | Synthetic warehouse personnel |

The item master supports engineering-specific material
attributes, drawing references, physical dimensions,
units of measure and certificate requirements.

## 7. Inbound Operations

| Table | Purpose |
|---|---|
| purchase_orders | Supplier purchase orders |
| purchase_order_lines | Individual ordered materials |
| inbound_shipments | Advance shipping notices |
| inbound_shipment_lines | Expected shipment materials |
| goods_receipts | Actual receiving transactions |
| goods_receipt_lines | Received quantities and quality outcomes |

Inbound operations distinguish ordered, expected,
received, accepted and rejected material quantities.

This supports partial receipts, over-delivery recording,
certificate validation and inspection requirements.

## 8. Inventory and Stock Control

| Table | Purpose |
|---|---|
| batches | Manufacturing batch and heat traceability |
| handling_units | Pallets, crates and physical load units |
| inventory | Current stock positions |
| stock_movements | Material movement ledger |
| cycle_counts | Physical stock counting tasks |
| cycle_count_lines | Individual physical count results |
| stock_discrepancies | Inventory variance investigations |

Inventory positions distinguish materials, storage
locations, batches, handling units and stock statuses.

PostgreSQL UNIQUE NULLS NOT DISTINCT is used to prevent
duplicate inventory identities when optional batch or
handling-unit references are null.

Inventory quantities cannot be negative.

Stock movements preserve an auditable record of
operational material movement.

## 9. Outbound Operations and Reservations

| Table | Purpose |
|---|---|
| call_offs | Construction material requests |
| call_off_lines | Individual material requirements |
| stock_reservations | Allocation of inventory |
| picking_tasks | Physical material collection tasks |
| outbound_shipments | Transport and dispatch records |
| outbound_shipment_lines | Individual dispatched materials |
| delivery_confirmations | Actual delivery acceptance outcomes |

The architecture separates requested, reserved, picked,
dispatched, delivered and accepted quantities.

This distinction supports partial fulfilment, operational
exceptions and delivery delay investigations.

## 10. Operational Intelligence

| Table | Purpose |
|---|---|
| order_feature_snapshots | Point-in-time model input features |
| order_risk_predictions | Versioned model prediction outputs |

Feature snapshots preserve operational information
associated with a particular prediction timestamp.

Prediction records reference the exact feature snapshot
used for inference.

Prediction metadata includes:

- Model name
- Model version
- SHA-256 artifact fingerprint
- Prediction timestamp
- Delay probability
- Classification threshold
- Predicted class
- Operational risk level
- Inference latency

The schema supports historical model comparisons and
prediction traceability.

The existence of these tables does not independently
guarantee temporal leakage prevention or reproducibility.
These properties require additional application logic.

## 11. Logical Material Lifecycle

```mermaid
flowchart TD
    A[Purchase Order] --> B[Inbound Shipment]
    B --> C[Goods Receipt]
    C --> D[Quality Inspection]
    D --> E[Inventory Position]
    E --> F[Stock Reservation]
    G[Material Call-off] --> F
    F --> H[Picking Task]
    H --> I[Outbound Shipment]
    I --> J[Delivery Confirmation]

    E --> K[Cycle Count]
    K --> L[Stock Discrepancy]

    C --> M[Stock Movement Ledger]
    H --> M
    I --> M

    E --> N[Feature Engineering]
    G --> N
    F --> N
    H --> N
    I --> N
    N --> O[Feature Snapshot]
    O --> P[ML Classifier]
    P --> Q[Risk Prediction]
```

This diagram describes the logical operational lifecycle.
It is not a complete physical foreign key diagram.

The feature engineering and ML classifier components
represent planned application functionality.

## 12. Core Entity Relationships

```mermaid
erDiagram
    WAREHOUSES ||--o{ WAREHOUSE_ZONES : contains
    WAREHOUSE_ZONES ||--o{ LOCATIONS : contains

    SUPPLIERS ||--o{ PURCHASE_ORDERS : supplies
    PURCHASE_ORDERS ||--o{ PURCHASE_ORDER_LINES : contains
    ITEMS ||--o{ PURCHASE_ORDER_LINES : identifies

    INBOUND_SHIPMENTS ||--o{ INBOUND_SHIPMENT_LINES : contains
    PURCHASE_ORDER_LINES ||--o{ INBOUND_SHIPMENT_LINES : referenced_by
    INBOUND_SHIPMENTS ||--o{ GOODS_RECEIPTS : received_as
    GOODS_RECEIPTS ||--o{ GOODS_RECEIPT_LINES : contains
    INBOUND_SHIPMENT_LINES ||--o{ GOODS_RECEIPT_LINES : referenced_by

    ITEMS ||--o{ INVENTORY : stocked_as
    LOCATIONS ||--o{ INVENTORY : stores
    BATCHES o|--o{ INVENTORY : identifies
    HANDLING_UNITS o|--o{ INVENTORY : contains

    CYCLE_COUNTS ||--o{ CYCLE_COUNT_LINES : contains
    INVENTORY ||--o{ CYCLE_COUNT_LINES : counted_as

    CUSTOMERS ||--o{ CALL_OFFS : requests
    CALL_OFFS ||--o{ CALL_OFF_LINES : contains
    ITEMS ||--o{ CALL_OFF_LINES : requested_as

    CALL_OFF_LINES ||--o{ STOCK_RESERVATIONS : allocated_through
    INVENTORY ||--o{ STOCK_RESERVATIONS : allocated_from
    STOCK_RESERVATIONS ||--o{ PICKING_TASKS : generates

    OUTBOUND_SHIPMENTS ||--o{ OUTBOUND_SHIPMENT_LINES : contains
    PICKING_TASKS ||--o{ OUTBOUND_SHIPMENT_LINES : dispatched_through
    OUTBOUND_SHIPMENT_LINES ||--o{ DELIVERY_CONFIRMATIONS : confirmed_by

    CALL_OFFS ||--o{ ORDER_FEATURE_SNAPSHOTS : observed_at
    ORDER_FEATURE_SNAPSHOTS ||--o{ ORDER_RISK_PREDICTIONS : evaluated_by
```

This is a simplified ER diagram highlighting the
principal operational relationships. SQLAlchemy models
and Alembic migrations define the authoritative schema.

## 13. Migration History

| Revision | Domain | Tables Added |
|---|---|---:|
| c32f48fec4e3 | Master data | 7 |
| ab51d50c409a | Inbound operations | 6 |
| 716eedbf98df | Inventory and stock control | 7 |
| 62273e4bf8a9 | Outbound operations | 7 |
| 49177197d9a4 | Operational intelligence | 2 |

Each migration followed this engineering workflow:

1. Implement SQLAlchemy models.
2. Validate ORM imports and relationships.
3. Register models centrally.
4. Generate an Alembic migration.
5. Review migration operations.
6. Generate and inspect PostgreSQL SQL.
7. Apply the migration.
8. Verify physical tables.
9. Check for outstanding schema changes.
10. Execute database integration tests.

## 14. Integration Testing

### Measured Day 1 Results

| Domain | Passed Tests |
|---|---:|
| Master data | 8 |
| Inbound operations | 14 |
| Inventory and stock control | 20 |
| Outbound operations | 24 |
| Operational intelligence | 20 |
| Total | 86 |

Latest full regression execution:

- Tests collected: 86
- Tests passed: 86
- Tests failed: 0
- Test runtime: 7.92 seconds
- Intelligence test runtime: 6.16 seconds
- Remaining business records after testing: 0
- Alembic schema check: No new upgrade operations detected

Results were measured on the local Windows development
environment using Python 3.12.16.

The tests establish the behaviour of the implemented
database constraints and selected ORM relationships.

They do not establish complete warehouse service
correctness or AI model performance.

## 15. Planned Machine Learning Target

The initial order delay classifier will predict whether
a material call-off fails to satisfy its required
material quantities by the applicable delivery deadlines.

Proposed target labels:

- 0: On-time material fulfilment
- 1: Delayed material fulfilment

Historical accepted delivery quantities will contribute
to outcome labelling.

Feature generation must use information available at
the corresponding prediction timestamp.

Quantities expressed in incompatible units of measure
will not be summed directly. Initial order-level
completion features will use mean line-level ratios.

Training and evaluation will use temporally separated
data, with measures to prevent the same call-off from
leaking across dataset partitions.

## 16. AI Performance Targets

| Metric | Target | Status |
|---|---|---|
| Tool-selection accuracy | >= 90% | Not measured |
| PR-AUC | >= 0.80 | Not measured |
| Recall | >= 0.75 | Not measured |
| Evidence-supported answers | >= 90% | Not measured |
| End-to-end p95 latency | < 5 seconds | Not measured |

These figures are engineering targets, not achieved
performance results.

## 17. Known Limitations and Future Work

The initial planned database schema has been implemented
and integration-tested.

The following capabilities remain outstanding:

- Realistic synthetic historical data generation
- Cross-record quantity reconciliation
- Concurrent stock allocation protection
- Atomic stock movement services
- Staged-stock ownership validation
- Transactional picking and dispatch services
- Cumulative delivery validation
- Historical deadline and cancellation handling
- Point-in-time feature extraction
- Snapshot and prediction immutability
- Model training and artifact verification
- Probability calibration and threshold evaluation
- Agent-specific read-only database permissions
- SQL-backed agent tools
- RAG-based SOP retrieval
- LangGraph agent orchestration
- FastAPI endpoints
- LangSmith tracing and evaluation
- React operational dashboard
- Docker-based execution

## 18. Reproducing the Database

After installing dependencies and configuring the local
PostgreSQL database and environment variables:

```powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic check
python -m pytest tests/ -v
```

Integration tests should be executed against an isolated
development or test database, never a production database.

## 19. Development Status

Day 1 establishes the project's relational database
foundation.

Schema implementation and database integration testing
are complete within the initial planned scope.

The broader AI engineering application remains under
development.

All published performance claims must be supported by
recorded evaluation results.

---

