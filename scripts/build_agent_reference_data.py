import json
import hashlib

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from backend.app.db.readonly import (
    readonly_connection,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "agent_reference_data.json"
)

SOP_DIR = PROJECT_ROOT / "data" / "sops"


def fetch_records(connection, query, parameters=None):

    result = connection.execute(
        text(query),
        parameters or {},
    )

    return [
        dict(row)
        for row in result.mappings()
    ]


def get_warehouses(connection):

    return fetch_records(
        connection,
        """
        SELECT
            warehouse_code,
            name,
            city,
            is_active
        FROM warehouses
        ORDER BY warehouse_code
        """,
    )


def get_inventory_references(connection):

    return fetch_records(
        connection,
        """
        WITH stock_summary AS (
            SELECT
                i.id,
                i.sku,
                i.item_name,
                i.category,
                i.unit_of_measure,
                COUNT(inv.id) AS inventory_positions,
                SUM(inv.on_hand_quantity) AS physical_stock
            FROM items i
            JOIN inventory inv
                ON inv.item_id = i.id
            GROUP BY
                i.id,
                i.sku,
                i.item_name,
                i.category,
                i.unit_of_measure
            HAVING SUM(inv.on_hand_quantity) > 0
        ),
        ranked AS (
            SELECT
                *,
                ROW_NUMBER() OVER (
                    PARTITION BY category
                    ORDER BY sku
                ) AS category_rank
            FROM stock_summary
        )
        SELECT
            sku,
            item_name,
            category,
            unit_of_measure,
            inventory_positions,
            physical_stock
        FROM ranked
        WHERE category_rank <= 5
        ORDER BY category, sku
        LIMIT 40
        """,
    )


def get_movement_references(connection):

    return fetch_records(
        connection,
        """
        WITH movement_summary AS (
            SELECT
                i.sku,
                i.category,
                i.unit_of_measure,
                COUNT(sm.id) AS total_movements,
                MIN(sm.performed_at) AS first_movement_at,
                MAX(sm.performed_at) AS last_movement_at,
                COUNT(*) FILTER (
                    WHERE sm.movement_type = 'RECEIPT'
                ) AS receipt_count,
                COUNT(*) FILTER (
                    WHERE sm.movement_type = 'DISPATCH'
                ) AS dispatch_count
            FROM stock_movements sm
            JOIN items i
                ON i.id = sm.item_id
            GROUP BY
                i.sku,
                i.category,
                i.unit_of_measure
        ),
        ranked AS (
            SELECT
                *,
                ROW_NUMBER() OVER (
                    PARTITION BY category
                    ORDER BY sku DESC
                ) AS category_rank
            FROM movement_summary
        )
        SELECT
            sku,
            category,
            unit_of_measure,
            total_movements,
            first_movement_at,
            last_movement_at,
            receipt_count,
            dispatch_count
        FROM ranked
        WHERE category_rank <= 4
        ORDER BY category, sku
        LIMIT 30
        """,
    )


def get_discrepancy_references(connection):

    return fetch_records(
        connection,
        """
        WITH ranked AS (
            SELECT
                discrepancy_reference,
                severity,
                status,
                variance_quantity,
                root_cause_code,
                detected_at,
                resolved_at,
                ROW_NUMBER() OVER (
                    PARTITION BY severity, status
                    ORDER BY discrepancy_reference
                ) AS sample_rank
            FROM stock_discrepancies
        )
        SELECT
            discrepancy_reference,
            severity,
            status,
            variance_quantity,
            root_cause_code,
            detected_at,
            resolved_at
        FROM ranked
        WHERE sample_rank <= 3
        ORDER BY severity, status, discrepancy_reference
        """,
    )


def get_discrepancy_counts(connection):

    return fetch_records(
        connection,
        """
        SELECT
            severity,
            status,
            COUNT(*) AS discrepancy_count
        FROM stock_discrepancies
        GROUP BY severity, status
        ORDER BY severity, status
        """,
    )


def get_order_references(connection):

    return fetch_records(
        connection,
        """
        WITH ranked AS (
            SELECT
                co.id,
                co.call_off_number,
                co.status,
                co.priority,
                co.required_delivery_at,
                w.warehouse_code,
                w.name AS warehouse_name,
                ROW_NUMBER() OVER (
                    PARTITION BY co.status
                    ORDER BY co.call_off_number
                ) AS status_rank
            FROM call_offs co
            JOIN warehouses w
                ON w.id = co.warehouse_id
        )
        SELECT
            call_off_number,
            status,
            priority,
            required_delivery_at,
            warehouse_code,
            warehouse_name
        FROM ranked
        WHERE status_rank <= 6
        ORDER BY status, call_off_number
        """,
    )


def get_prediction_references(connection):

    return fetch_records(
        connection,
        """
        WITH latest_snapshots AS (
            SELECT DISTINCT ON (s.call_off_id)
                s.call_off_id,
                s.id AS snapshot_id,
                s.snapshot_at,
                s.deadline_at,
                s.priority,
                s.hours_until_deadline,
                s.active_line_count,
                s.allocation_ratio,
                s.picking_ratio,
                s.dispatch_ratio,
                s.acceptance_ratio,
                s.stock_coverage_ratio,
                s.quality_hold_line_count,
                s.pending_picking_tasks,
                s.blocked_picking_tasks,
                s.overdue_picking_tasks,
                s.warehouse_task_backlog
            FROM order_feature_snapshots s
            WHERE s.snapshot_at < s.deadline_at
              AND s.snapshot_at < '2026-12-01T00:00:00Z'
            ORDER BY
                s.call_off_id,
                s.snapshot_at DESC,
                s.id DESC
        ),
        ranked AS (
            SELECT
                co.call_off_number,
                ls.*,
                ROW_NUMBER() OVER (
                    PARTITION BY ls.priority
                    ORDER BY co.call_off_number DESC
                ) AS priority_rank
            FROM latest_snapshots ls
            JOIN call_offs co
                ON co.id = ls.call_off_id
        )
        SELECT *
        FROM ranked
        WHERE priority_rank <= 5
        ORDER BY priority, call_off_number
        """,
    )


def get_sop_references():

    documents = []

    for path in sorted(SOP_DIR.glob("SOP-*.md")):

        content = path.read_text(
            encoding="utf-8"
        )

        headings = [
            line.strip()
            for line in content.splitlines()
            if line.startswith("## ")
        ]

        documents.append({

            "document_id": path.stem,

            "filename": path.name,

            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest(),

            "headings": headings,

            "original_content": content,
        })

    return documents


def main():

    print(
        "\n========== BUILDING AGENT REFERENCE DATA =========="
    )

    with readonly_connection(
        statement_timeout_ms=3000,
    ) as connection:

        reference_data = {

            "reference_version": "1.0.0",

            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "synthetic_data": True,

            "warehouses":
                get_warehouses(connection),

            "inventory":
                get_inventory_references(connection),

            "stock_movements":
                get_movement_references(connection),

            "discrepancies":
                get_discrepancy_references(connection),

            "discrepancy_counts":
                get_discrepancy_counts(connection),

            "orders":
                get_order_references(connection),

            "prediction_snapshots":
                get_prediction_references(connection),

            "sop_documents":
                get_sop_references(),
        }

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(
            reference_data,
            indent=2,
            default=str,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    for name, records in reference_data.items():

        if isinstance(records, list):

            print(
                f"{name}: {len(records)} records"
            )

    print("\nOutput:", OUTPUT_PATH)

    print(
        "Reference file size:",
        OUTPUT_PATH.stat().st_size,
        "bytes",
    )

    print(
        "SHA256:",
        hashlib.sha256(
            OUTPUT_PATH.read_bytes()
        ).hexdigest(),
    )

    print("\nREFERENCE DATA GENERATION COMPLETED")


if __name__ == "__main__":

    main()