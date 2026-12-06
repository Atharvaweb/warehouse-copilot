import hashlib
import json

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from backend.app.db.readonly import (
    readonly_connection,
)


ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data" / "evaluation"

REFERENCE_PATH = (
    DATA_DIR / "agent_reference_data.json"
)

OUTPUT_PATH = (
    DATA_DIR / "agent_reference_supplement.json"
)


INVENTORY_MOVEMENT_SQL = text("""
    SELECT
        i.sku,
        i.category,
        i.unit_of_measure,

        COUNT(sm.id) AS total_movements,

        MIN(sm.performed_at)
            AS first_movement_at,

        MAX(sm.performed_at)
            AS last_movement_at,

        COUNT(sm.id) FILTER (
            WHERE sm.movement_type = 'RECEIPT'
        ) AS receipt_count,

        COUNT(sm.id) FILTER (
            WHERE sm.movement_type = 'DISPATCH'
        ) AS dispatch_count

    FROM items i

    LEFT JOIN stock_movements sm
        ON sm.item_id = i.id

    WHERE i.sku = :sku

    GROUP BY
        i.sku,
        i.category,
        i.unit_of_measure
""")


SNAPSHOT_ORDER_SQL = text("""
    SELECT
        co.call_off_number,
        co.status,
        co.priority,
        co.required_delivery_at,
        w.warehouse_code,
        w.name AS warehouse_name

    FROM call_offs co

    JOIN warehouses w
        ON w.id = co.warehouse_id

    WHERE co.call_off_number = :number
""")


def serialize(value):

    if isinstance(value, datetime):
        return value.isoformat()

    return str(value)


def main():

    reference = json.loads(
        REFERENCE_PATH.read_text(
            encoding="utf-8"
        )
    )

    movement_references = []

    order_references = []

    print(
        "\n========== SUPPLEMENTARY "
        "REFERENCE EXTRACTION =========="
    )

    with readonly_connection(
        statement_timeout_ms=3000
    ) as connection:

        for record in reference["inventory"]:

            sku = record["sku"]

            result = connection.execute(

                INVENTORY_MOVEMENT_SQL,

                {"sku": sku},

            ).mappings().one()

            movement_references.append(
                dict(result)
            )

            print(
                "Material:",
                sku,
                "| movements:",
                result["total_movements"],
            )

        for record in reference[
            "prediction_snapshots"
        ]:

            number = record["call_off_number"]

            result = connection.execute(

                SNAPSHOT_ORDER_SQL,

                {"number": number},

            ).mappings().one()

            order_references.append(
                dict(result)
            )

            print(
                "Order:",
                number,
                "| status:",
                result["status"],
            )

    inventory_skus = {

        row["sku"]

        for row in reference["inventory"]
    }

    movement_skus = {

        row["sku"]

        for row in movement_references
    }

    snapshot_orders = {

        row["call_off_number"]

        for row in reference[
            "prediction_snapshots"
        ]
    }

    actual_orders = {

        row["call_off_number"]

        for row in order_references
    }

    assert inventory_skus == movement_skus

    assert snapshot_orders == actual_orders

    assert len(movement_references) == 30

    assert len(order_references) == 20

    assert len(movement_skus) == 30

    assert len(actual_orders) == 20

    payload = {

        "reference_version": "1.1.0-supplement",

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "synthetic_data": True,

        "original_reference_sha256":
            hashlib.sha256(
                REFERENCE_PATH.read_bytes()
            ).hexdigest(),

        "reference_method":
            "Independent read-only SQL extraction",

        "inventory_movement_references":
            movement_references,

        "snapshot_order_references":
            order_references,
    }

    OUTPUT_PATH.write_text(

        json.dumps(
            payload,
            indent=2,
            default=serialize,
            ensure_ascii=False,
        ),

        encoding="utf-8",
    )

    print(
        "\n========== SUPPLEMENT "
        "SUMMARY =========="
    )

    print(
        "Inventory movement references:",
        len(movement_references),
    )

    print(
        "Snapshot order references:",
        len(order_references),
    )

    print(
        "Inventory movement coverage:",
        len(inventory_skus & movement_skus),
        "/",
        len(inventory_skus),
    )

    print(
        "Prediction order coverage:",
        len(snapshot_orders & actual_orders),
        "/",
        len(snapshot_orders),
    )

    print(
        "Materials without movements:",
        sum(
            row["total_movements"] == 0
            for row in movement_references
        ),
    )

    print(
        "SHA256:",
        hashlib.sha256(
            OUTPUT_PATH.read_bytes()
        ).hexdigest(),
    )

    print("Output:", OUTPUT_PATH)

    print(
        "\nSUPPLEMENTARY REFERENCE "
        "EXTRACTION COMPLETED"
    )


if __name__ == "__main__":

    main()
