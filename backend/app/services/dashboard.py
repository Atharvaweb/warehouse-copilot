import logging

from time import perf_counter

from sqlalchemy import text

from backend.app.db.readonly import readonly_connection
from backend.app.schemas.dashboard import DashboardInput
from backend.app.services.inventory import serialise_record
from backend.app.core.dataset import DATASET_END

logger = logging.getLogger(__name__)


WAREHOUSE_CTE = """
WITH selected_warehouses AS (

    SELECT id, warehouse_code, name, city

    FROM warehouses

    WHERE is_active

    AND (
        CAST(:warehouse AS TEXT) IS NULL

        OR LOWER(warehouse_code) = LOWER(:warehouse)

        OR LOWER(city) = LOWER(:warehouse)

        OR STRPOS(
            LOWER(name),
            LOWER(:warehouse)
        ) > 0
    )
),

selected_inventory AS (

    SELECT i.*

    FROM inventory i

    JOIN locations l
        ON l.id = i.location_id

    JOIN warehouse_zones z
        ON z.id = l.zone_id

    JOIN selected_warehouses w
        ON w.id = z.warehouse_id
),

selected_orders AS (

    SELECT c.*

    FROM call_offs c

    JOIN selected_warehouses w
        ON w.id = c.warehouse_id
),

selected_discrepancies AS (

    SELECT d.*

    FROM stock_discrepancies d

    JOIN cycle_count_lines cl
        ON cl.id = d.cycle_count_line_id

    JOIN selected_inventory i
        ON i.id = cl.inventory_id
)
"""


OVERVIEW_QUERY = WAREHOUSE_CTE + """
SELECT

    (
        SELECT COUNT(*)
        FROM selected_warehouses
    ) AS warehouses,

    (
        SELECT COUNT(*)
        FROM locations l
        JOIN warehouse_zones z
            ON z.id = l.zone_id
        JOIN selected_warehouses w
            ON w.id = z.warehouse_id
    ) AS storage_locations,

    (
        SELECT COUNT(DISTINCT item_id)
        FROM selected_inventory
    ) AS material_skus,

    (
        SELECT COUNT(*)
        FROM selected_inventory
    ) AS inventory_positions,

    (
        SELECT COUNT(*)
        FROM selected_inventory
        WHERE on_hand_quantity > 0
    ) AS positive_stock_positions,

    (
        SELECT COUNT(*)
        FROM selected_orders
    ) AS customer_orders,

    (
        SELECT COUNT(*)
        FROM selected_discrepancies
    ) AS stock_discrepancies,

    (
        SELECT COUNT(*)
        FROM selected_discrepancies
        WHERE resolved_at IS NULL
    ) AS unresolved_discrepancies,

    (
        SELECT COUNT(*)
        FROM selected_discrepancies
        WHERE resolved_at IS NULL
        AND severity = 'CRITICAL'
    ) AS unresolved_critical_discrepancies,

    (
        SELECT COUNT(*)
        FROM (

            SELECT m.id

            FROM stock_movements m

            JOIN selected_inventory i
                ON i.id = m.source_inventory_id

            UNION

            SELECT m.id

            FROM stock_movements m

            JOIN selected_inventory i
                ON i.id = m.destination_inventory_id

        ) AS matched_movements

    ) AS stock_movements
"""


ORDER_STATUS_QUERY = WAREHOUSE_CTE + """
SELECT

    status,

    COUNT(*) AS order_count

FROM selected_orders

GROUP BY status

ORDER BY order_count DESC, status
"""


DISCREPANCY_QUERY = WAREHOUSE_CTE + """
SELECT

    severity,

    COUNT(*) AS total,

    COUNT(*) FILTER (
        WHERE resolved_at IS NULL
    ) AS unresolved,

    COUNT(*) FILTER (
        WHERE resolved_at IS NOT NULL
    ) AS resolved

FROM selected_discrepancies

GROUP BY severity

ORDER BY CASE severity

    WHEN 'CRITICAL' THEN 1
    WHEN 'HIGH' THEN 2
    WHEN 'MEDIUM' THEN 3
    ELSE 4

END
"""


PICKING_QUERY = WAREHOUSE_CTE + """
SELECT

    p.status,

    COUNT(*) AS task_count

FROM picking_tasks p

JOIN stock_reservations r
    ON r.id = p.reservation_id

JOIN call_off_lines l
    ON l.id = r.call_off_line_id

JOIN selected_orders c
    ON c.id = l.call_off_id

GROUP BY p.status

ORDER BY task_count DESC, p.status
"""


INVENTORY_STATUS_QUERY = WAREHOUSE_CTE + """
SELECT

    stock_status,

    COUNT(*) AS inventory_positions

FROM selected_inventory

WHERE on_hand_quantity > 0

GROUP BY stock_status

ORDER BY inventory_positions DESC
"""


DELIVERY_QUERY = WAREHOUSE_CTE + """
,

dataset_watermark AS (

    SELECT CAST(:dataset_end AS TIMESTAMPTZ)
        AS observed_through
),

active_lines AS (

    SELECT

        l.id,

        l.call_off_id,

        l.requested_quantity
            - l.cancelled_quantity AS required_quantity,

        c.required_delivery_at

    FROM call_off_lines l

    JOIN selected_orders c
        ON c.id = l.call_off_id

    WHERE l.requested_quantity > l.cancelled_quantity
),

accepted_quantities AS (

    SELECT

        r.call_off_line_id,

        SUM(d.accepted_quantity) FILTER (

            WHERE d.delivered_at
                <= l.required_delivery_at

        ) AS accepted_by_deadline

    FROM delivery_confirmations d

    JOIN outbound_shipment_lines sl
        ON sl.id = d.outbound_shipment_line_id

    JOIN picking_tasks p
        ON p.id = sl.picking_task_id

    JOIN stock_reservations r
        ON r.id = p.reservation_id

    JOIN active_lines l
        ON l.id = r.call_off_line_id

    GROUP BY r.call_off_line_id
),

order_outcomes AS (

    SELECT

        l.call_off_id,

        l.required_delivery_at,

        BOOL_AND(

            COALESCE(
                a.accepted_by_deadline,
                0
            ) >= l.required_quantity

        ) AS fulfilled_by_deadline

    FROM active_lines l

    LEFT JOIN accepted_quantities a
        ON a.call_off_line_id = l.id

    GROUP BY
        l.call_off_id,
        l.required_delivery_at
)

SELECT

    COUNT(*) FILTER (

        WHERE o.required_delivery_at
            < w.observed_through

    ) AS matured_orders,

    COUNT(*) FILTER (

        WHERE o.required_delivery_at
           < w.observed_through

        AND o.fulfilled_by_deadline

    ) AS on_time_orders,

    COUNT(*) FILTER (

        WHERE o.required_delivery_at
           < w.observed_through

        AND NOT o.fulfilled_by_deadline

    ) AS late_or_incomplete_orders,

    COUNT(*) FILTER (

        WHERE w.observed_through IS NULL

        OR o.required_delivery_at
           >= w.observed_through
           
    ) AS censored_orders,

    MAX(w.observed_through) AS observed_through

FROM order_outcomes o

CROSS JOIN dataset_watermark w
"""


def get_operational_dashboard(
    request: DashboardInput,
) -> dict:

    started = perf_counter()

    parameters = {
        "warehouse": request.warehouse,
        "dataset_end": DATASET_END,
    }

    with readonly_connection() as conn:

        def fetch_one(query):

            return serialise_record(
                conn.execute(
                    text(query),
                    parameters,
                ).mappings().one()
            )

        def fetch_all(query):

            return [
                serialise_record(row)

                for row in conn.execute(
                    text(query),
                    parameters,
                ).mappings()
            ]

        overview = fetch_one(OVERVIEW_QUERY)

        if overview["warehouses"] == 0:

            return {
                "status": "no_results",
                "warehouse": request.warehouse,
            }

        order_statuses = fetch_all(
            ORDER_STATUS_QUERY
        )

        discrepancies = fetch_all(
            DISCREPANCY_QUERY
        )

        picking_tasks = fetch_all(
            PICKING_QUERY
        )

        inventory_statuses = fetch_all(
            INVENTORY_STATUS_QUERY
        )

        delivery = fetch_one(
            DELIVERY_QUERY
        )

    matured = delivery["matured_orders"]

    delivery["on_time_delivery_rate"] = (

        round(
            delivery["on_time_orders"]
            / matured * 100,
            2,
        )

        if matured else None
    )

    delivery["late_or_incomplete_rate"] = (

        round(
            delivery["late_or_incomplete_orders"]
            / matured * 100,
            2,
        )

        if matured else None
    )

    elapsed_ms = round(
        (perf_counter() - started) * 1000,
        3,
    )

    result = {

        "status": "success",

        "warehouse_filter": request.warehouse,

        "overview": overview,

        "order_statuses": order_statuses,

        "discrepancies": discrepancies,

        "picking_tasks": picking_tasks,

        "inventory_statuses": inventory_statuses,

        "delivery_performance": delivery,

        "execution_ms": elapsed_ms,

        "interpretation_notes": [

            "Metrics describe the synthetic "
            "operational dataset.",

            "Inventory status counts represent "
            "positions rather than material quantities.",

            "Delivery performance excludes orders "
            "whose deadlines are beyond the "
            "observed-data watermark.",

            "Movement counts include movements "
            "touching selected warehouses.",
        ],
    }

    logger.info(
        "operational_dashboard_completed",
        extra={
            "execution_ms": elapsed_ms,
        },
    )

    return result