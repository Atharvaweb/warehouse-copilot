import hashlib
import json

from pathlib import Path
from decimal import Decimal
from datetime import datetime, timezone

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
    DATA_DIR / "agent_inventory_availability_references.json"
)


REFERENCE_SQL = text("""
    SELECT
        m.sku,
        w.warehouse_code,
        w.name AS warehouse_name,

        COUNT(*) AS inventory_positions,

        SUM(i.on_hand_quantity)
            AS physical_stock,

        SUM(
            COALESCE(r.outstanding, 0)
        ) AS reserved_stock,

        SUM(
            CASE
                WHEN eligibility.can_pick
                THEN 0
                ELSE i.on_hand_quantity
            END
        ) AS restricted_stock,

        SUM(
            CASE
                WHEN eligibility.can_pick
                THEN GREATEST(
                    i.on_hand_quantity
                    - COALESCE(r.outstanding, 0),
                    0
                )
                ELSE 0
            END
        ) AS available_to_pick

    FROM inventory i

    JOIN items m
        ON m.id = i.item_id

    JOIN locations l
        ON l.id = i.location_id

    JOIN warehouse_zones z
        ON z.id = l.zone_id

    JOIN warehouses w
        ON w.id = z.warehouse_id

    LEFT JOIN LATERAL (

        SELECT SUM(
            sr.reserved_quantity
            - sr.consumed_quantity
            - sr.released_quantity
        ) AS outstanding

        FROM stock_reservations sr

        WHERE sr.inventory_id = i.id

        AND sr.status IN (
            'ACTIVE',
            'PARTIALLY_CONSUMED'
        )

    ) r ON TRUE

    CROSS JOIN LATERAL (

        SELECT (

            i.stock_status = 'AVAILABLE'

            AND l.is_pickable

            AND NOT l.is_blocked

            AND l.is_active

            AND z.is_active

            AND w.is_active

            AND m.is_active

            AND NOT EXISTS (

                SELECT 1

                FROM stock_discrepancies d

                JOIN cycle_count_lines cl
                    ON cl.id = d.cycle_count_line_id

                WHERE cl.inventory_id = i.id

                AND d.resolved_at IS NULL
            )

        ) AS can_pick

    ) eligibility

    WHERE m.sku = :sku

    AND i.on_hand_quantity > 0

    GROUP BY
        m.sku,
        w.warehouse_code,
        w.name

    ORDER BY w.warehouse_code
""")


QUANTITY_FIELDS = [

    "physical_stock",

    "reserved_stock",

    "restricted_stock",

    "available_to_pick",
]


def serialize(value):

    if isinstance(value, Decimal):

        return str(value)

    raise TypeError(
        f"Unsupported type: {type(value)}"
    )


def main():

    reference = json.loads(
        REFERENCE_PATH.read_text(
            encoding="utf-8"
        )
    )

    results = []

    print(
        "\n========== INDEPENDENT INVENTORY "
        "AVAILABILITY REFERENCES =========="
    )

    with readonly_connection(
        statement_timeout_ms=3000
    ) as connection:

        for material in reference["inventory"]:

            sku = material["sku"]

            rows = [

                dict(row)

                for row in connection.execute(

                    REFERENCE_SQL,

                    {"sku": sku},

                ).mappings()
            ]

            network = {

                field: sum(

                    (
                        Decimal(str(row[field]))
                        for row in rows
                    ),

                    Decimal("0"),
                )

                for field in QUANTITY_FIELDS
            }

            network["inventory_positions"] = sum(

                row["inventory_positions"]

                for row in rows
            )

            assert abs(

                network["physical_stock"]

                - Decimal(
                    str(material["physical_stock"])
                )

            ) <= Decimal("0.001"), (
                f"Physical stock mismatch for {sku}"
            )

            for row in rows:

                physical = row["physical_stock"]

                reserved = row["reserved_stock"]

                restricted = row["restricted_stock"]

                available = row["available_to_pick"]

                assert physical >= 0

                assert reserved >= 0

                assert 0 <= restricted <= physical

                assert 0 <= available <= (
                    physical - restricted
                )

            results.append({

                "sku": sku,

                "category": material["category"],

                "network": network,

                "warehouses": rows,
            })

            print(

                sku,

                "| physical:",
                network["physical_stock"],

                "| available:",
                network["available_to_pick"],

                "| restricted:",
                network["restricted_stock"],
            )

    assert len(results) == 30

    payload = {

        "reference_version": "1.0.0",

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "synthetic_data": True,

        "source_reference_sha256":
            hashlib.sha256(
                REFERENCE_PATH.read_bytes()
            ).hexdigest(),

        "reference_method":
            "Independent SQL with correlated "
            "reservation aggregation and discrepancy "
            "existence checks",

        "materials": results,
    }

    OUTPUT_PATH.write_text(

        json.dumps(

            payload,

            indent=2,

            default=serialize,
        ),

        encoding="utf-8",
    )

    print("\n========== REFERENCE SUMMARY ==========")

    print("Material references:", len(results))

    print(
        "Warehouse-level references:",
        sum(
            len(row["warehouses"])
            for row in results
        ),
    )

    print(
        "Materials with restricted stock:",
        sum(
            row["network"]["restricted_stock"] > 0
            for row in results
        ),
    )

    print(
        "Materials with reservations:",
        sum(
            row["network"]["reserved_stock"] > 0
            for row in results
        ),
    )

    print(
        "Materials with no available stock:",
        sum(
            row["network"]["available_to_pick"] == 0
            for row in results
        ),
    )

    print("Physical stock reconciliation: PASSED")

    print(
        "SHA256:",
        hashlib.sha256(
            OUTPUT_PATH.read_bytes()
        ).hexdigest(),
    )

    print("Output:", OUTPUT_PATH)

    print(
        "\nINVENTORY AVAILABILITY "
        "REFERENCE EXTRACTION COMPLETED"
    )


if __name__ == "__main__":

    main()
