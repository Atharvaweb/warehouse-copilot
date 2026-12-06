from dataclasses import dataclass

from sqlalchemy import select, func
from sqlalchemy.engine import Connection

from backend.app.models.inventory import (
    CycleCount,
    CycleCountLine,
    StockDiscrepancy,
)

from scripts.synthetic.persistence import (
    MasterDataReferences,
    insert_returning,
)

from scripts.synthetic.inventory_persistence import (
    InventoryDataReferences,
)


COUNT_TABLES = {
    "cycle_counts": CycleCount.__table__,
    "cycle_count_lines": CycleCountLine.__table__,
    "stock_discrepancies": StockDiscrepancy.__table__,
}


@dataclass(slots=True)
class CountDataReferences:

    cycle_count_ids: dict[str, int]

    cycle_count_line_ids: dict[
        tuple[str, int], int
    ]

    discrepancy_ids: dict[str, int]


# --------------------------------------------------
# Persist historical counting operations
# --------------------------------------------------

def persist_count_data(
    conn: Connection,
    simulation,
    master_refs: MasterDataReferences,
    inventory_refs: InventoryDataReferences,
    batch_size: int = 1000,
) -> CountDataReferences:

    # 1. Transaction and database safety

    if not conn.in_transaction():
        raise RuntimeError(
            "Count persistence requires an active transaction"
        )

    if batch_size <= 0:
        raise ValueError(
            "Batch size must be positive"
        )

    database_name = conn.exec_driver_sql(
        "SELECT current_database()"
    ).scalar_one()

    if database_name not in {"warehouse_copilot", "warehouse_copilot_test"}:
        raise RuntimeError(
            "Unexpected target database"
        )

    if not simulation.started:
        raise ValueError(
            "Simulation has not started"
        )

    scheduler_summary = simulation.scheduler.summary()

    if (
        scheduler_summary["failed"]
        or scheduler_summary["pending_events"] != 0
    ):
        raise ValueError(
            "Simulation did not complete successfully"
        )

    coordinator = simulation.cycle_count_coordinator

    if coordinator is None:
        raise ValueError(
            "Cycle counting is not enabled"
        )

    if not coordinator.registry.validate_state():
        raise ValueError(
            "Invalid discrepancy registry"
        )

    if not simulation.ledger.validate_balances():
        raise ValueError(
            "Invalid stock ledger"
        )

    if not simulation.storage_allocator.validate_capacity():
        raise ValueError(
            "Invalid storage capacity"
        )

    # Protect existing database records.

    for name, table in COUNT_TABLES.items():

        count = conn.execute(
            select(func.count()).select_from(table)
        ).scalar_one()

        if count != 0:
            raise RuntimeError(
                f"Target table is not empty: {name}"
            )

    # 2. Prepare and resolve cycle count headers

    header_rows = []

    for original in coordinator.cycle_counts.values():

        row = original.copy()

        warehouse_code = row.pop("warehouse_code")

        worker_code = row.pop(
            "assigned_worker_code"
        )

        row["warehouse_id"] = (
            master_refs.warehouse_ids[warehouse_code]
        )

        row["assigned_worker_id"] = (
            master_refs.worker_ids[worker_code]
            if worker_code is not None
            else None
        )

        header_rows.append(row)

    header_table = COUNT_TABLES["cycle_counts"]

    inserted_headers = insert_returning(
        conn,
        header_table,
        header_rows,
        ("count_reference", "id"),
        batch_size=batch_size,
    )

    cycle_count_ids = {
        row["count_reference"]: row["id"]
        for row in inserted_headers
    }

    if len(cycle_count_ids) != len(header_rows):
        raise RuntimeError(
            "Cycle count insertion count mismatch"
        )

    # 3. Prepare and resolve cycle count lines

    line_rows = []

    for original in coordinator.cycle_count_lines.values():

        row = original.copy()

        count_reference = row.pop(
            "count_reference"
        )

        inventory_key = row.pop(
            "inventory_key"
        )

        worker_code = row.pop(
            "counted_by_worker_code"
        )

        row["cycle_count_id"] = (
            cycle_count_ids[count_reference]
        )

        row["inventory_id"] = (
            inventory_refs.inventory_ids[inventory_key]
        )

        row["counted_by_worker_id"] = (
            master_refs.worker_ids[worker_code]
            if worker_code is not None
            else None
        )

        line_rows.append(row)

    line_table = COUNT_TABLES["cycle_count_lines"]

    inserted_lines = insert_returning(
        conn,
        line_table,
        line_rows,
        ("cycle_count_id", "line_number", "id"),
        batch_size=batch_size,
    )

    references_by_id = {
        row_id: reference
        for reference, row_id in cycle_count_ids.items()
    }

    cycle_count_line_ids = {
        (
            references_by_id[row["cycle_count_id"]],
            row["line_number"],
        ): row["id"]

        for row in inserted_lines
    }

    if len(cycle_count_line_ids) != len(line_rows):
        raise RuntimeError(
            "Cycle count line insertion count mismatch"
        )

    # 4. Prepare and resolve discrepancy records

    discrepancy_rows = []

    for original in coordinator.registry.records.values():

        row = original.copy()

        line_key = row.pop(
            "cycle_count_line_key"
        )

        assigned_worker_code = row.pop(
            "assigned_worker_code"
        )

        resolved_worker_code = row.pop(
            "resolved_by_worker_code"
        )

        movement_reference = row.pop(
            "adjustment_movement_reference"
        )

        row["cycle_count_line_id"] = (
            cycle_count_line_ids[line_key]
        )

        row["assigned_worker_id"] = (
            master_refs.worker_ids[assigned_worker_code]
            if assigned_worker_code is not None
            else None
        )

        row["resolved_by_worker_id"] = (
            master_refs.worker_ids[resolved_worker_code]
            if resolved_worker_code is not None
            else None
        )

        row["adjustment_movement_id"] = (
            inventory_refs.movement_ids[movement_reference]
            if movement_reference is not None
            else None
        )

        # Never persist hidden simulation truth.

        if (
            "actual_physical_quantity" in row
            or "latent_root_cause" in row
        ):
            raise ValueError(
                "Hidden simulation truth cannot be persisted"
            )

        discrepancy_rows.append(row)

    discrepancy_table = COUNT_TABLES[
        "stock_discrepancies"
    ]

    inserted_discrepancies = insert_returning(
        conn,
        discrepancy_table,
        discrepancy_rows,
        ("discrepancy_reference", "id"),
        batch_size=batch_size,
    )

    discrepancy_ids = {
        row["discrepancy_reference"]: row["id"]
        for row in inserted_discrepancies
    }

    if len(discrepancy_ids) != len(discrepancy_rows):
        raise RuntimeError(
            "Discrepancy insertion count mismatch"
        )

    # Transaction commit or rollback belongs
    # to the calling application.

    return CountDataReferences(

        cycle_count_ids=cycle_count_ids,

        cycle_count_line_ids=cycle_count_line_ids,

        discrepancy_ids=discrepancy_ids,
    )