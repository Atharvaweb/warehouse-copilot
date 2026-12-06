from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.engine import Connection

from backend.app.models.warehouse import (
    Warehouse,
    WarehouseZone,
    Location,
)

from backend.app.models.partners import (
    Supplier,
    Customer,
    Worker,
)

from backend.app.models.item import Item


# --------------------------------------------------
# Master data table registry
# --------------------------------------------------

MASTER_TABLES = {
    "warehouses": Warehouse.__table__,
    "warehouse_zones": WarehouseZone.__table__,
    "locations": Location.__table__,
    "items": Item.__table__,
    "suppliers": Supplier.__table__,
    "customers": Customer.__table__,
    "workers": Worker.__table__,
}


# --------------------------------------------------
# Database reference mappings
# --------------------------------------------------

@dataclass(slots=True)
class MasterDataReferences:

    warehouse_ids: dict[str, int]

    zone_ids: dict[tuple[str, str], int]

    location_ids: dict[str, int]

    item_ids: dict[str, int]

    supplier_ids: dict[str, int]

    customer_ids: dict[str, int]

    worker_ids: dict[str, int]


# --------------------------------------------------
# Database safety verification
# --------------------------------------------------

def ensure_empty_master_tables(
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

    for name, table in MASTER_TABLES.items():

        count = conn.execute(
            select(func.count()).select_from(table)
        ).scalar_one()

        if count:

            nonempty_tables[name] = count

    if nonempty_tables:

        raise RuntimeError(
            "Master data insertion requires empty tables. "
            f"Existing records: {nonempty_tables}"
        )


# --------------------------------------------------
# Reusable batch insertion
# --------------------------------------------------

def insert_returning(
    conn: Connection,
    table,
    rows: list[dict],
    returning_columns: tuple[str, ...],
    batch_size: int = 1000,
) -> list[dict]:

    if batch_size <= 0:
        raise ValueError(
            "Batch size must be positive"
        )

    if not rows:
        return []

    columns = [
        table.c[name]
        for name in returning_columns
    ]

    statement = table.insert().returning(
        *columns
    )

    inserted = []

    for start in range(
        0,
        len(rows),
        batch_size,
    ):

        batch = rows[
            start:start + batch_size
        ]

        result = conn.execute(
            statement,
            batch,
        )

        inserted.extend(
            dict(row)
            for row in result.mappings()
        )

    if len(inserted) != len(rows):

        raise RuntimeError(
            f"Insertion count mismatch for {table.name}"
        )

    return inserted


# --------------------------------------------------
# Insert complete master dataset
# --------------------------------------------------

def persist_master_data(
    conn: Connection,
    data: dict,
    batch_size: int = 1000,
) -> MasterDataReferences:

    """
    Insert generated master data and resolve logical
    reference codes into PostgreSQL primary keys.

    Transaction ownership remains with the caller.
    """

    if not conn.in_transaction():

        raise RuntimeError(
            "An explicit transaction is required"
        )

    ensure_empty_master_tables(conn)

    # ----------------------------------------------
    # 1. Warehouses
    # ----------------------------------------------

    warehouse_rows = insert_returning(
        conn,
        MASTER_TABLES["warehouses"],
        data["warehouses"],
        ("id", "warehouse_code"),
        batch_size,
    )

    warehouse_ids = {
        row["warehouse_code"]: row["id"]
        for row in warehouse_rows
    }

    warehouse_codes = {
        value: key
        for key, value in warehouse_ids.items()
    }

    # ----------------------------------------------
    # 2. Items
    # ----------------------------------------------

    item_rows = insert_returning(
        conn,
        MASTER_TABLES["items"],
        data["items"],
        ("id", "sku"),
        batch_size,
    )

    item_ids = {
        row["sku"]: row["id"]
        for row in item_rows
    }

    # ----------------------------------------------
    # 3. Suppliers
    # ----------------------------------------------

    supplier_rows = insert_returning(
        conn,
        MASTER_TABLES["suppliers"],
        data["suppliers"],
        ("id", "supplier_code"),
        batch_size,
    )

    supplier_ids = {
        row["supplier_code"]: row["id"]
        for row in supplier_rows
    }

    # ----------------------------------------------
    # 4. Customers
    # ----------------------------------------------

    customer_rows = insert_returning(
        conn,
        MASTER_TABLES["customers"],
        data["customers"],
        ("id", "customer_code"),
        batch_size,
    )

    customer_ids = {
        row["customer_code"]: row["id"]
        for row in customer_rows
    }

    # ----------------------------------------------
    # 5. Warehouse zones
    # ----------------------------------------------

    resolved_zones = []

    for original in data["warehouse_zones"]:

        row = original.copy()

        warehouse_code = row.pop(
            "warehouse_code"
        )

        row["warehouse_id"] = (
            warehouse_ids[warehouse_code]
        )

        resolved_zones.append(row)

    zone_rows = insert_returning(
        conn,
        MASTER_TABLES["warehouse_zones"],
        resolved_zones,
        ("id", "warehouse_id", "zone_code"),
        batch_size,
    )

    zone_ids = {
        (
            warehouse_codes[row["warehouse_id"]],
            row["zone_code"],
        ): row["id"]
        for row in zone_rows
    }

    # ----------------------------------------------
    # 6. Locations
    # ----------------------------------------------

    resolved_locations = []

    for original in data["locations"]:

        row = original.copy()

        warehouse_code = row.pop(
            "warehouse_code"
        )

        zone_code = row.pop(
            "zone_code"
        )

        row["zone_id"] = zone_ids[
            (warehouse_code, zone_code)
        ]

        resolved_locations.append(row)

    location_rows = insert_returning(
        conn,
        MASTER_TABLES["locations"],
        resolved_locations,
        ("id", "location_code"),
        batch_size,
    )

    location_ids = {
        row["location_code"]: row["id"]
        for row in location_rows
    }

    # ----------------------------------------------
    # 7. Workers
    # ----------------------------------------------

    resolved_workers = []

    for original in data["workers"]:

        row = original.copy()

        warehouse_code = row.pop(
            "warehouse_code"
        )

        row["warehouse_id"] = (
            warehouse_ids[warehouse_code]
        )

        resolved_workers.append(row)

    worker_rows = insert_returning(
        conn,
        MASTER_TABLES["workers"],
        resolved_workers,
        ("id", "worker_code"),
        batch_size,
    )

    worker_ids = {
        row["worker_code"]: row["id"]
        for row in worker_rows
    }

    # ----------------------------------------------
    # Return reference mappings for future operations
    # ----------------------------------------------

    return MasterDataReferences(
        warehouse_ids=warehouse_ids,
        zone_ids=zone_ids,
        location_ids=location_ids,
        item_ids=item_ids,
        supplier_ids=supplier_ids,
        customer_ids=customer_ids,
        worker_ids=worker_ids,
    )