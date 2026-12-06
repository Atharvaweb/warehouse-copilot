from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.engine import Connection

from backend.app.models.inbound import (
    PurchaseOrder,
    PurchaseOrderLine,
    InboundShipment,
    InboundShipmentLine,
    GoodsReceipt,
    GoodsReceiptLine,
)

from scripts.synthetic.persistence import (
    MasterDataReferences,
    insert_returning,
)


# --------------------------------------------------
# Inbound table registry
# --------------------------------------------------

INBOUND_TABLES = {
    "purchase_orders": PurchaseOrder.__table__,
    "purchase_order_lines": PurchaseOrderLine.__table__,
    "inbound_shipments": InboundShipment.__table__,
    "inbound_shipment_lines": InboundShipmentLine.__table__,
    "goods_receipts": GoodsReceipt.__table__,
    "goods_receipt_lines": GoodsReceiptLine.__table__,
}


# --------------------------------------------------
# Inbound reference mappings
# --------------------------------------------------

@dataclass(slots=True)
class InboundDataReferences:

    purchase_order_ids: dict[str, int]

    purchase_order_line_ids: dict[
        tuple[str, int], int
    ]

    shipment_ids: dict[str, int]

    shipment_line_ids: dict[
        tuple[str, int], int
    ]

    receipt_ids: dict[str, int]

    receipt_line_ids: dict[
        tuple[str, int], int
    ]


# --------------------------------------------------
# Database safety verification
# --------------------------------------------------

def ensure_empty_inbound_tables(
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

    for name, table in INBOUND_TABLES.items():

        count = conn.execute(
            select(func.count()).select_from(table)
        ).scalar_one()

        if count:

            nonempty_tables[name] = count

    if nonempty_tables:

        raise RuntimeError(
            "Inbound insertion requires empty tables. "
            f"Existing records: {nonempty_tables}"
        )


# --------------------------------------------------
# Complete inbound persistence
# --------------------------------------------------

def persist_inbound_data(
    conn: Connection,
    data: dict,
    master_refs: MasterDataReferences,
    batch_size: int = 1000,
) -> InboundDataReferences:

    """
    Persist procurement and inbound operations.

    Resolve logical references into actual database IDs.
    Preserve original generated records.
    Leave transaction ownership with the caller.
    """

    if not conn.in_transaction():

        raise RuntimeError(
            "An explicit transaction is required"
        )

    ensure_empty_inbound_tables(conn)

    # ----------------------------------------------
    # 1. Purchase orders
    # ----------------------------------------------

    resolved_orders = []

    for original in data["purchase_orders"]:

        row = original.copy()

        supplier_code = row.pop("supplier_code")
        warehouse_code = row.pop("warehouse_code")

        row["supplier_id"] = (
            master_refs.supplier_ids[supplier_code]
        )

        row["warehouse_id"] = (
            master_refs.warehouse_ids[warehouse_code]
        )

        resolved_orders.append(row)

    order_rows = insert_returning(
        conn,
        INBOUND_TABLES["purchase_orders"],
        resolved_orders,
        ("id", "po_number"),
        batch_size,
    )

    purchase_order_ids = {
        row["po_number"]: row["id"]
        for row in order_rows
    }

    purchase_order_numbers = {
        value: key
        for key, value in purchase_order_ids.items()
    }

    # ----------------------------------------------
    # 2. Purchase order lines
    # ----------------------------------------------

    resolved_order_lines = []

    for original in data["purchase_order_lines"]:

        row = original.copy()

        po_number = row.pop("po_number")
        sku = row.pop("sku")

        row["purchase_order_id"] = (
            purchase_order_ids[po_number]
        )

        row["item_id"] = (
            master_refs.item_ids[sku]
        )

        resolved_order_lines.append(row)

    order_line_rows = insert_returning(
        conn,
        INBOUND_TABLES["purchase_order_lines"],
        resolved_order_lines,
        ("id", "purchase_order_id", "line_number"),
        batch_size,
    )

    purchase_order_line_ids = {
        (
            purchase_order_numbers[
                row["purchase_order_id"]
            ],
            row["line_number"],
        ): row["id"]

        for row in order_line_rows
    }

    # ----------------------------------------------
    # 3. Inbound shipments
    # ----------------------------------------------

    resolved_shipments = []

    for original in data["inbound_shipments"]:

        row = original.copy()

        supplier_code = row.pop("supplier_code")
        warehouse_code = row.pop("warehouse_code")

        row["supplier_id"] = (
            master_refs.supplier_ids[supplier_code]
        )

        row["warehouse_id"] = (
            master_refs.warehouse_ids[warehouse_code]
        )

        resolved_shipments.append(row)

    shipment_rows = insert_returning(
        conn,
        INBOUND_TABLES["inbound_shipments"],
        resolved_shipments,
        ("id", "asn_number"),
        batch_size,
    )

    shipment_ids = {
        row["asn_number"]: row["id"]
        for row in shipment_rows
    }

    shipment_numbers = {
        value: key
        for key, value in shipment_ids.items()
    }

    # ----------------------------------------------
    # 4. Inbound shipment lines
    # ----------------------------------------------

    resolved_shipment_lines = []

    for original in data["inbound_shipment_lines"]:

        row = original.copy()

        asn_number = row.pop("asn_number")

        po_number = row.pop("po_number")

        po_line_number = row.pop(
            "po_line_number"
        )

        row["inbound_shipment_id"] = (
            shipment_ids[asn_number]
        )

        row["purchase_order_line_id"] = (
            purchase_order_line_ids[
                (po_number, po_line_number)
            ]
        )

        resolved_shipment_lines.append(row)

    shipment_line_rows = insert_returning(
        conn,
        INBOUND_TABLES["inbound_shipment_lines"],
        resolved_shipment_lines,
        ("id", "inbound_shipment_id", "line_number"),
        batch_size,
    )

    shipment_line_ids = {
        (
            shipment_numbers[
                row["inbound_shipment_id"]
            ],
            row["line_number"],
        ): row["id"]

        for row in shipment_line_rows
    }

    # ----------------------------------------------
    # 5. Goods receipts
    # ----------------------------------------------

    resolved_receipts = []

    for original in data["goods_receipts"]:

        row = original.copy()

        asn_number = row.pop("asn_number")

        worker_code = row.pop(
            "received_by_worker_code"
        )

        location_code = row.pop(
            "receiving_location_code"
        )

        row["inbound_shipment_id"] = (
            shipment_ids[asn_number]
        )

        row["received_by_worker_id"] = (
            master_refs.worker_ids[worker_code]
        )

        row["receiving_location_id"] = (
            master_refs.location_ids[location_code]
        )

        resolved_receipts.append(row)

    receipt_rows = insert_returning(
        conn,
        INBOUND_TABLES["goods_receipts"],
        resolved_receipts,
        ("id", "grn_number"),
        batch_size,
    )

    receipt_ids = {
        row["grn_number"]: row["id"]
        for row in receipt_rows
    }

    receipt_numbers = {
        value: key
        for key, value in receipt_ids.items()
    }

    # ----------------------------------------------
    # 6. Goods receipt lines
    # ----------------------------------------------

    resolved_receipt_lines = []

    for original in data["goods_receipt_lines"]:

        row = original.copy()

        grn_number = row.pop("grn_number")

        asn_number = row.pop("asn_number")

        asn_line_number = row.pop(
            "asn_line_number"
        )

        inspector_code = row.pop(
            "inspected_by_worker_code"
        )

        row["goods_receipt_id"] = (
            receipt_ids[grn_number]
        )

        row["inbound_shipment_line_id"] = (
            shipment_line_ids[
                (asn_number, asn_line_number)
            ]
        )

        row["inspected_by_worker_id"] = (
            master_refs.worker_ids[inspector_code]
            if inspector_code is not None
            else None
        )

        resolved_receipt_lines.append(row)

    receipt_line_rows = insert_returning(
        conn,
        INBOUND_TABLES["goods_receipt_lines"],
        resolved_receipt_lines,
        ("id", "goods_receipt_id", "line_number"),
        batch_size,
    )

    receipt_line_ids = {
        (
            receipt_numbers[
                row["goods_receipt_id"]
            ],
            row["line_number"],
        ): row["id"]

        for row in receipt_line_rows
    }

    # ----------------------------------------------
    # Return reusable database reference mappings
    # ----------------------------------------------

    return InboundDataReferences(
        purchase_order_ids=purchase_order_ids,
        purchase_order_line_ids=purchase_order_line_ids,
        shipment_ids=shipment_ids,
        shipment_line_ids=shipment_line_ids,
        receipt_ids=receipt_ids,
        receipt_line_ids=receipt_line_ids,
    )