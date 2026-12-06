from dataclasses import dataclass

from sqlalchemy import select, func

from backend.app.models.outbound import (
    CallOff,
    CallOffLine,
    StockReservation,
    PickingTask,
    OutboundShipment,
    OutboundShipmentLine,
    DeliveryConfirmation,
)

from backend.app.models.intelligence import (
    OrderFeatureSnapshot,
)

from scripts.synthetic.persistence import insert_returning


OUTBOUND_TABLES = (
    CallOff.__table__,
    CallOffLine.__table__,
    StockReservation.__table__,
    PickingTask.__table__,
    OutboundShipment.__table__,
    OutboundShipmentLine.__table__,
    DeliveryConfirmation.__table__,
    OrderFeatureSnapshot.__table__,
)


@dataclass(slots=True)
class OutboundDataReferences:

    call_off_ids: dict

    call_off_line_ids: dict

    reservation_ids: dict

    picking_task_ids: dict

    shipment_ids: dict

    shipment_line_ids: dict

    delivery_confirmation_ids: dict

    feature_snapshot_ids: dict


# --------------------------------------------------
# Persistence helper
# --------------------------------------------------

def insert_records(
    conn,
    model,
    rows,
    identity_columns,
    batch_size,
):

    table = model.__table__

    valid_columns = set(table.columns.keys())

    for row in rows:

        unexpected = set(row) - valid_columns

        if unexpected:
            raise ValueError(
                f"{table.name}: unexpected columns "
                f"{sorted(unexpected)}"
            )

    if not rows:
        return {}

    returned = insert_returning(
        conn,
        table,
        rows,
        returning_columns=(
            *identity_columns,
            "id",
        ),
        batch_size=batch_size,
    )

    references = {}

    for row in returned:

        if len(identity_columns) == 1:

            key = row[identity_columns[0]]

        else:

            key = tuple(
                row[column]
                for column in identity_columns
            )

        references[key] = row["id"]

    if len(references) != len(rows):

        raise RuntimeError(
            f"{table.name}: inserted identity mismatch"
        )

    return references


# --------------------------------------------------
# Main outbound persistence
# --------------------------------------------------

def persist_outbound_data(
    conn,
    simulation,
    master_refs,
    inventory_refs,
    batch_size=1000,
):

    if conn.engine.url.database not in {"warehouse_copilot", "warehouse_copilot_test"}:

        raise RuntimeError(
            "Unexpected target database"
        )

    outbound = simulation.outbound_coordinator

    if outbound is None:

        raise ValueError(
            "Outbound simulation is not enabled"
        )

    if not simulation.started:

        raise ValueError(
            "Simulation has not started"
        )

    if simulation.scheduler.pending_count != 0:

        raise ValueError(
            "Simulation still contains pending events"
        )

    if not outbound.reservation_engine.validate_reservations():

        raise RuntimeError(
            "Invalid stock reservations"
        )

    if not outbound.feature_engine.validate():

        raise RuntimeError(
            "Invalid historical features"
        )

    for table in OUTBOUND_TABLES:

        count = conn.execute(
            select(func.count()).select_from(table)
        ).scalar_one()

        if count:

            raise RuntimeError(
                f"Target table is not empty: {table.name}"
            )

    # ----------------------------------------------
    # 1. Call-off headers
    # ----------------------------------------------

    rows = []

    for original in outbound.orders.values():

        row = original.copy()

        row["customer_id"] = master_refs.customer_ids[
            row.pop("customer_code")
        ]

        row["warehouse_id"] = master_refs.warehouse_ids[
            row.pop("warehouse_code")
        ]

        worker_code = row.pop(
            "coordinator_worker_code"
        )

        row["coordinator_worker_id"] = (

            master_refs.worker_ids[worker_code]

            if worker_code is not None

            else None
        )

        rows.append(row)

    call_off_ids = insert_records(
        conn,
        CallOff,
        rows,
        ("call_off_number",),
        batch_size,
    )

    # ----------------------------------------------
    # 2. Call-off lines
    # ----------------------------------------------

    rows = []

    for lines in outbound.lines_by_order.values():

        for original in lines:

            row = original.copy()

            row["call_off_id"] = call_off_ids[
                row.pop("call_off_number")
            ]

            row["item_id"] = master_refs.item_ids[
                row.pop("sku")
            ]

            rows.append(row)

    returned_line_ids = insert_records(
        conn,
        CallOffLine,
        rows,
        ("call_off_id", "line_number"),
        batch_size,
    )

    call_off_line_ids = {}

    for number, lines in outbound.lines_by_order.items():

        for line in lines:

            line_number = line["line_number"]

            call_off_line_ids[
                (number, line_number)
            ] = returned_line_ids[
                (call_off_ids[number], line_number)
            ]

    # ----------------------------------------------
    # 3. Stock reservations
    # ----------------------------------------------

    rows = []

    for original in (
        outbound.reservation_engine.reservations.values()
    ):

        row = original.copy()

        row["call_off_line_id"] = call_off_line_ids[
            row.pop("call_off_line_key")
        ]

        row["inventory_id"] = inventory_refs.inventory_ids[
            row.pop("inventory_key")
        ]

        row["reserved_by_worker_id"] = (
            master_refs.worker_ids[
                row.pop("reserved_by_worker_code")
            ]
        )

        rows.append(row)

    reservation_ids = insert_records(
        conn,
        StockReservation,
        rows,
        ("reservation_reference",),
        batch_size,
    )

    # ----------------------------------------------
    # 4. Picking tasks
    # ----------------------------------------------

    rows = []

    for original in outbound.picking_engine.tasks.values():

        row = original.copy()

        row["reservation_id"] = reservation_ids[
            row.pop("reservation_reference")
        ]

        row["destination_location_id"] = (
            master_refs.location_ids[
                row.pop("destination_location_code")
            ]
        )

        worker_code = row.pop(
            "assigned_worker_code"
        )

        row["assigned_worker_id"] = (

            master_refs.worker_ids[worker_code]

            if worker_code is not None

            else None
        )

        rows.append(row)

    picking_task_ids = insert_records(
        conn,
        PickingTask,
        rows,
        ("task_reference",),
        batch_size,
    )

    # ----------------------------------------------
    # 5. Outbound shipments
    # ----------------------------------------------

    dispatch = outbound.dispatch_engine

    rows = []

    for original in dispatch.shipments.values():

        row = original.copy()

        row["warehouse_id"] = master_refs.warehouse_ids[
            row.pop("warehouse_code")
        ]

        worker_code = row.pop(
            "dispatched_by_worker_code"
        )

        row["dispatched_by_worker_id"] = (

            master_refs.worker_ids[worker_code]

            if worker_code is not None

            else None
        )

        rows.append(row)

    shipment_ids = insert_records(
        conn,
        OutboundShipment,
        rows,
        ("shipment_number",),
        batch_size,
    )

    # ----------------------------------------------
    # 6. Outbound shipment lines
    # ----------------------------------------------

    rows = []

    for lines in dispatch.shipment_lines.values():

        for original in lines:

            row = original.copy()

            row["outbound_shipment_id"] = shipment_ids[
                row.pop("shipment_number")
            ]

            row["picking_task_id"] = picking_task_ids[
                row.pop("picking_task_reference")
            ]

            row["staging_inventory_id"] = (
                inventory_refs.inventory_ids[
                    row.pop("staging_inventory_key")
                ]
            )

            movement_reference = row.pop(
                "dispatch_movement_reference"
            )

            row["dispatch_movement_id"] = (

                inventory_refs.movement_ids[
                    movement_reference
                ]

                if movement_reference is not None

                else None
            )

            rows.append(row)

    returned_shipment_line_ids = insert_records(
        conn,
        OutboundShipmentLine,
        rows,
        ("outbound_shipment_id", "line_number"),
        batch_size,
    )

    shipment_line_ids = {}

    for number, lines in dispatch.shipment_lines.items():

        for line in lines:

            line_number = line["line_number"]

            shipment_line_ids[
                (number, line_number)
            ] = returned_shipment_line_ids[
                (shipment_ids[number], line_number)
            ]

    # ----------------------------------------------
    # 7. Delivery confirmations
    # ----------------------------------------------

    rows = []

    for original in dispatch.delivery_confirmations.values():

        row = original.copy()

        row["outbound_shipment_line_id"] = (
            shipment_line_ids[
                row.pop("shipment_line_key")
            ]
        )

        row["recorded_by_worker_id"] = (
            master_refs.worker_ids[
                row.pop("recorded_by_worker_code")
            ]
        )

        rows.append(row)

    delivery_confirmation_ids = insert_records(
        conn,
        DeliveryConfirmation,
        rows,
        ("confirmation_reference",),
        batch_size,
    )

    # ----------------------------------------------
    # 8. Historical feature snapshots
    # ----------------------------------------------

    rows = []

    for original in outbound.feature_engine.snapshots.values():

        row = original.copy()

        row["call_off_id"] = call_off_ids[
            row.pop("call_off_number")
        ]

        rows.append(row)

    feature_snapshot_ids = insert_records(
        conn,
        OrderFeatureSnapshot,
        rows,
        (
            "call_off_id",
            "snapshot_at",
            "feature_version",
        ),
        batch_size,
    )

    return OutboundDataReferences(

        call_off_ids=call_off_ids,

        call_off_line_ids=call_off_line_ids,

        reservation_ids=reservation_ids,

        picking_task_ids=picking_task_ids,

        shipment_ids=shipment_ids,

        shipment_line_ids=shipment_line_ids,

        delivery_confirmation_ids=(
            delivery_confirmation_ids
        ),

        feature_snapshot_ids=feature_snapshot_ids,
    )