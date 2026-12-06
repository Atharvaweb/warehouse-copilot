from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.engine import Connection

from backend.app.models.inventory import (
    Batch,
    HandlingUnit,
    Inventory,
    StockMovement,
)

from scripts.synthetic.persistence import (
    MasterDataReferences,
    insert_returning,
)

from scripts.synthetic.inbound_persistence import (
    InboundDataReferences,
)

from scripts.synthetic.ledger import (
    InventoryPositionKey,
)

from scripts.synthetic.simulation import (
    WarehouseSimulation,
)


# --------------------------------------------------
# Inventory table registry
# --------------------------------------------------

INVENTORY_TABLES = {
    "batches": Batch.__table__,
    "handling_units": HandlingUnit.__table__,
    "inventory": Inventory.__table__,
    "stock_movements": StockMovement.__table__,
}


# --------------------------------------------------
# Inventory database reference mappings
# --------------------------------------------------

@dataclass(slots=True)
class InventoryDataReferences:

    batch_ids: dict[str, int]

    handling_unit_ids: dict[str, int]

    inventory_ids: dict[
        InventoryPositionKey, int
    ]

    movement_ids: dict[str, int]


# --------------------------------------------------
# Database safety verification
# --------------------------------------------------

def ensure_empty_inventory_tables(
    conn: Connection,
) -> None:

    database_name = conn.exec_driver_sql(
        "SELECT current_database()"
    ).scalar_one()

    if database_name not in {"warehouse_copilot", "warehouse_copilot_test"}:

        raise RuntimeError(
            f"Unexpected database: {database_name}"
        )

    nonempty_tables = {}

    for name, table in INVENTORY_TABLES.items():

        count = conn.execute(
            select(func.count()).select_from(table)
        ).scalar_one()

        if count:

            nonempty_tables[name] = count

    if nonempty_tables:

        raise RuntimeError(
            "Inventory insertion requires empty tables. "
            f"Existing records: {nonempty_tables}"
        )


# --------------------------------------------------
# Complete inventory persistence
# --------------------------------------------------

def persist_inventory_data(
    conn: Connection,
    simulation: WarehouseSimulation,
    master_refs: MasterDataReferences,
    inbound_refs: InboundDataReferences,
    batch_size: int = 1000,
) -> InventoryDataReferences:

    """
    Persist the completed inventory simulation.

    Resolve logical identifiers into database IDs.
    Preserve historical zero-balance positions.
    Leave transaction ownership with the caller.
    """

    if not conn.in_transaction():

        raise RuntimeError(
            "An explicit transaction is required"
        )

    if not simulation.started:

        raise RuntimeError(
            "Simulation must be executed before persistence"
        )

    if simulation.scheduler.failed_event is not None:

        raise RuntimeError(
            "Cannot persist a failed simulation"
        )

    if simulation.scheduler.pending_count:

        raise RuntimeError(
            "Simulation contains pending events"
        )

    if not simulation.ledger.validate_balances():

        raise RuntimeError(
            "Invalid stock ledger balances"
        )

    if not simulation.storage_allocator.validate_capacity():

        raise RuntimeError(
            "Invalid storage capacity"
        )

    ensure_empty_inventory_tables(conn)

    # ----------------------------------------------
    # 1. Material batches
    # ----------------------------------------------

    resolved_batches = []

    for original in simulation.batches.values():

        row = original.copy()

        sku = row.pop("sku")

        supplier_code = row.pop("supplier_code")

        row["item_id"] = (
            master_refs.item_ids[sku]
        )

        row["supplier_id"] = (
            master_refs.supplier_ids[supplier_code]

            if supplier_code is not None

            else None
        )

        resolved_batches.append(row)

    batch_rows = insert_returning(
        conn,
        INVENTORY_TABLES["batches"],
        resolved_batches,
        ("id", "batch_number"),
        batch_size,
    )

    batch_ids = {
        row["batch_number"]: row["id"]
        for row in batch_rows
    }

    # ----------------------------------------------
    # 2. Handling units
    # ----------------------------------------------

    resolved_handling_units = []

    for original in simulation.handling_units.values():

        row = original.copy()

        location_code = row.pop(
            "current_location_code"
        )

        row["current_location_id"] = (
            master_refs.location_ids[location_code]

            if location_code is not None

            else None
        )

        resolved_handling_units.append(row)

    handling_rows = insert_returning(
        conn,
        INVENTORY_TABLES["handling_units"],
        resolved_handling_units,
        ("id", "lpn"),
        batch_size,
    )

    handling_unit_ids = {
        row["lpn"]: row["id"]
        for row in handling_rows
    }

    # ----------------------------------------------
    # 3. Inventory positions
    # ----------------------------------------------

    resolved_inventory = []

    logical_keys_by_identity = {}

    for original in (
        simulation.ledger.inventory_records()
    ):

        row = original.copy()

        sku = row.pop("sku")

        location_code = row.pop("location_code")

        batch_number = row.pop("batch_number")

        lpn = row.pop("lpn")

        logical_key = InventoryPositionKey(
            sku=sku,
            location_code=location_code,
            batch_number=batch_number,
            lpn=lpn,
            stock_status=row["stock_status"],
        )

        row["item_id"] = (
            master_refs.item_ids[sku]
        )

        row["location_id"] = (
            master_refs.location_ids[location_code]
        )

        row["batch_id"] = (
            batch_ids[batch_number]

            if batch_number is not None

            else None
        )

        row["handling_unit_id"] = (
            handling_unit_ids[lpn]

            if lpn is not None

            else None
        )

        database_identity = (
            row["item_id"],
            row["location_id"],
            row["batch_id"],
            row["handling_unit_id"],
            row["stock_status"],
        )

        if database_identity in logical_keys_by_identity:

            raise ValueError(
                "Duplicate inventory identity"
            )

        logical_keys_by_identity[
            database_identity
        ] = logical_key

        # Retain both positive and zero balances.

        resolved_inventory.append(row)

    inventory_rows = insert_returning(
        conn,
        INVENTORY_TABLES["inventory"],
        resolved_inventory,
        (
            "id",
            "item_id",
            "location_id",
            "batch_id",
            "handling_unit_id",
            "stock_status",
        ),
        batch_size,
    )

    inventory_ids = {}

    for row in inventory_rows:

        identity = (
            row["item_id"],
            row["location_id"],
            row["batch_id"],
            row["handling_unit_id"],
            row["stock_status"],
        )

        logical_key = (
            logical_keys_by_identity[identity]
        )

        inventory_ids[logical_key] = row["id"]

    # ----------------------------------------------
    # 4. Historical stock movements
    # ----------------------------------------------

    resolved_movements = []

    for original in simulation.ledger.movements:

        row = original.copy()

        sku = row.pop("sku")

        source_key = row.pop(
            "source_inventory_key"
        )

        destination_key = row.pop(
            "destination_inventory_key"
        )

        worker_code = row.pop(
            "performed_by_worker_code"
        )

        receipt_line_key = row.pop(
            "goods_receipt_line_key"
        )

        row["item_id"] = (
            master_refs.item_ids[sku]
        )

        row["source_inventory_id"] = (
            inventory_ids[source_key]

            if source_key is not None

            else None
        )

        row["destination_inventory_id"] = (
            inventory_ids[destination_key]

            if destination_key is not None

            else None
        )

        row["performed_by_worker_id"] = (
            master_refs.worker_ids[worker_code]
        )

        row["goods_receipt_line_id"] = (
            inbound_refs.receipt_line_ids[
                receipt_line_key
            ]

            if receipt_line_key is not None

            else None
        )

        resolved_movements.append(row)

    movement_rows = insert_returning(
        conn,
        INVENTORY_TABLES["stock_movements"],
        resolved_movements,
        ("id", "movement_reference"),
        batch_size,
    )

    movement_ids = {
        row["movement_reference"]: row["id"]
        for row in movement_rows
    }

    # ----------------------------------------------
    # Verify reference mapping completeness
    # ----------------------------------------------

    if len(batch_ids) != len(resolved_batches):

        raise RuntimeError(
            "Incomplete batch reference mapping"
        )

    if len(handling_unit_ids) != len(
        resolved_handling_units
    ):

        raise RuntimeError(
            "Incomplete handling unit reference mapping"
        )

    if len(inventory_ids) != len(resolved_inventory):

        raise RuntimeError(
            "Incomplete inventory reference mapping"
        )

    if len(movement_ids) != len(resolved_movements):

        raise RuntimeError(
            "Incomplete movement reference mapping"
        )

    return InventoryDataReferences(
        batch_ids=batch_ids,
        handling_unit_ids=handling_unit_ids,
        inventory_ids=inventory_ids,
        movement_ids=movement_ids,
    )