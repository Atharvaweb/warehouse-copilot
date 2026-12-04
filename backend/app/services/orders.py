import logging

from decimal import Decimal
from time import perf_counter

from sqlalchemy import text
from backend.app.core.dataset import DATASET_END

from backend.app.db.readonly import readonly_connection

from backend.app.schemas.orders import (
    OrderInvestigationInput,
)

from backend.app.services.inventory import (
    serialise_record,
)


logger = logging.getLogger(__name__)


ZERO = Decimal("0")
ONE = Decimal("1")


ORDER_QUERY = """
SELECT

    c.id AS call_off_id,

    c.call_off_number,

    c.project_reference,

    c.work_package_reference,

    c.delivery_destination,

    c.requested_at,

    c.required_delivery_at,

    c.planned_dispatch_at,

    c.priority,

    c.status,

    c.customer_id,

    c.coordinator_worker_id,

    w.warehouse_code,

    w.name AS warehouse_name,

    w.city

FROM call_offs c

JOIN warehouses w
    ON w.id = c.warehouse_id

WHERE LOWER(c.call_off_number)
    = LOWER(:call_off_number)
"""


LINE_QUERY = """
WITH target_lines AS (

    SELECT *

    FROM call_off_lines

    WHERE call_off_id = :call_off_id
),

reservation_totals AS (

    SELECT

        r.call_off_line_id,

        COUNT(*) AS reservation_count,

        SUM(
            r.reserved_quantity
            - r.released_quantity
        ) AS allocated_quantity,

        SUM(
            r.reserved_quantity
            - r.consumed_quantity
            - r.released_quantity
        ) AS outstanding_reserved_quantity,

        SUM(
            r.consumed_quantity
        ) AS consumed_quantity,

        SUM(
            r.released_quantity
        ) AS released_quantity

    FROM stock_reservations r

    JOIN target_lines l
        ON l.id = r.call_off_line_id

    GROUP BY r.call_off_line_id
),

picking_totals AS (

    SELECT

        r.call_off_line_id,

        COUNT(*) AS picking_task_count,

        COUNT(*) FILTER (
            WHERE p.status = 'COMPLETED'
        ) AS completed_tasks,

        COUNT(*) FILTER (
            WHERE p.status = 'BLOCKED'
        ) AS blocked_tasks,

        COUNT(*) FILTER (
            WHERE p.status IN (
                'PENDING',
                'ASSIGNED',
                'IN_PROGRESS'
            )
        ) AS pending_tasks,

        SUM(
            p.picked_quantity
        ) AS picked_quantity

    FROM picking_tasks p

    JOIN stock_reservations r
        ON r.id = p.reservation_id

    JOIN target_lines l
        ON l.id = r.call_off_line_id

    GROUP BY r.call_off_line_id
),

dispatch_totals AS (

    SELECT

        r.call_off_line_id,

        SUM(
            sl.dispatched_quantity
        ) AS dispatched_quantity,

        COUNT(
            DISTINCT sl.outbound_shipment_id
        ) AS shipment_count

    FROM outbound_shipment_lines sl

    JOIN picking_tasks p
        ON p.id = sl.picking_task_id

    JOIN stock_reservations r
        ON r.id = p.reservation_id

    JOIN target_lines l
        ON l.id = r.call_off_line_id

    GROUP BY r.call_off_line_id
),

delivery_totals AS (

    SELECT

        r.call_off_line_id,

        SUM(
            d.delivered_quantity
        ) AS delivered_quantity,

        SUM(
            d.accepted_quantity
        ) AS accepted_quantity,

        SUM(
            d.rejected_quantity
        ) AS rejected_quantity,

        SUM(
            d.accepted_quantity
        ) FILTER (
            WHERE d.delivered_at <= :deadline
        ) AS accepted_by_deadline

    FROM delivery_confirmations d

    JOIN outbound_shipment_lines sl
        ON sl.id = d.outbound_shipment_line_id

    JOIN picking_tasks p
        ON p.id = sl.picking_task_id

    JOIN stock_reservations r
        ON r.id = p.reservation_id

    JOIN target_lines l
        ON l.id = r.call_off_line_id

    GROUP BY r.call_off_line_id
)

SELECT

    l.id AS call_off_line_id,

    l.line_number,

    i.sku,

    i.item_name,

    i.unit_of_measure,

    l.status,

    l.requested_quantity,

    l.cancelled_quantity,

    (
        l.requested_quantity
        - l.cancelled_quantity
    ) AS required_quantity,

    COALESCE(
        r.reservation_count, 0
    ) AS reservation_count,

    COALESCE(
        r.allocated_quantity, 0
    ) AS allocated_quantity,

    COALESCE(
        r.outstanding_reserved_quantity, 0
    ) AS outstanding_reserved_quantity,

    COALESCE(
        r.consumed_quantity, 0
    ) AS consumed_quantity,

    COALESCE(
        r.released_quantity, 0
    ) AS released_quantity,

    COALESCE(
        p.picking_task_count, 0
    ) AS picking_task_count,

    COALESCE(
        p.completed_tasks, 0
    ) AS completed_tasks,

    COALESCE(
        p.pending_tasks, 0
    ) AS pending_tasks,

    COALESCE(
        p.blocked_tasks, 0
    ) AS blocked_tasks,

    COALESCE(
        p.picked_quantity, 0
    ) AS picked_quantity,

    COALESCE(
        s.dispatched_quantity, 0
    ) AS dispatched_quantity,

    COALESCE(
        s.shipment_count, 0
    ) AS shipment_count,

    COALESCE(
        d.delivered_quantity, 0
    ) AS delivered_quantity,

    COALESCE(
        d.accepted_quantity, 0
    ) AS accepted_quantity,

    COALESCE(
        d.rejected_quantity, 0
    ) AS rejected_quantity,

    COALESCE(
        d.accepted_by_deadline, 0
    ) AS accepted_by_deadline

FROM target_lines l

JOIN items i
    ON i.id = l.item_id

LEFT JOIN reservation_totals r
    ON r.call_off_line_id = l.id

LEFT JOIN picking_totals p
    ON p.call_off_line_id = l.id

LEFT JOIN dispatch_totals s
    ON s.call_off_line_id = l.id

LEFT JOIN delivery_totals d
    ON d.call_off_line_id = l.id

ORDER BY l.line_number
"""


TASK_QUERY = """
SELECT

    p.id AS picking_task_id,

    p.task_reference,

    r.reservation_reference,

    l.line_number,

    p.status,

    p.required_quantity,

    p.picked_quantity,

    p.scheduled_start_at,

    p.due_at,

    p.started_at,

    p.completed_at,

    p.exception_reason

FROM picking_tasks p

JOIN stock_reservations r
    ON r.id = p.reservation_id

JOIN call_off_lines l
    ON l.id = r.call_off_line_id

WHERE l.call_off_id = :call_off_id

ORDER BY p.scheduled_start_at, p.id

LIMIT 101
"""


SHIPMENT_QUERY = """
SELECT

    s.id AS shipment_id,

    s.shipment_number,

    sl.id AS shipment_line_id,

    l.line_number AS call_off_line_number,

    s.status,

    s.carrier_name,

    s.tracking_reference,

    s.planned_dispatch_at,

    s.actual_dispatch_at,

    s.expected_delivery_at,

    sl.dispatched_quantity,

    d.id AS delivery_confirmation_id,

    d.confirmation_reference,

    d.delivery_status,

    d.delivered_at,

    d.accepted_quantity,

    d.rejected_quantity,

    d.exception_reason

FROM outbound_shipment_lines sl

JOIN outbound_shipments s
    ON s.id = sl.outbound_shipment_id

JOIN picking_tasks p
    ON p.id = sl.picking_task_id

JOIN stock_reservations r
    ON r.id = p.reservation_id

JOIN call_off_lines l
    ON l.id = r.call_off_line_id

LEFT JOIN delivery_confirmations d
    ON d.outbound_shipment_line_id = sl.id

WHERE l.call_off_id = :call_off_id

ORDER BY s.planned_dispatch_at, sl.id, d.id

LIMIT 101
"""


# --------------------------------------------------
# Deterministic operational investigation
# --------------------------------------------------

def analyse_line(row):

    required = row["required_quantity"]

    blockers = []

    if required <= ZERO:

        return blockers

    if row["allocated_quantity"] < required:

        blockers.append("INCOMPLETE_ALLOCATION")

    if row["blocked_tasks"] > 0:

        blockers.append("BLOCKED_PICKING_TASK")

    if row["picked_quantity"] < row["allocated_quantity"]:

        blockers.append("PICKING_INCOMPLETE")

    if row["dispatched_quantity"] < row["picked_quantity"]:

        blockers.append("DISPATCH_INCOMPLETE")

    if row["delivered_quantity"] < row["dispatched_quantity"]:

        blockers.append("DELIVERY_NOT_CONFIRMED")

    if row["rejected_quantity"] > ZERO:

        blockers.append("DELIVERY_REJECTION_RECORDED")

    return blockers


def calculate_progress(lines, field):

    active_lines = [

        row for row in lines

        if row["required_quantity"] > ZERO
    ]

    if not active_lines:

        return None

    ratios = [

        min(
            ONE,

            max(
                ZERO,
                row[field] / row["required_quantity"],
            ),
        )

        for row in active_lines
    ]

    return str(
        (
            sum(ratios, ZERO)
            / Decimal(len(ratios))
        ).quantize(Decimal("0.000001"))
    )


# --------------------------------------------------
# Main order investigation service
# --------------------------------------------------

def investigate_order(
    request: OrderInvestigationInput,
) -> dict:

    started = perf_counter()

    with readonly_connection() as conn:

        order = conn.execute(
            text(ORDER_QUERY),
            {
                "call_off_number":
                    request.call_off_number,
            },
        ).mappings().one_or_none()

        if order is None:

            return {

                "tool": "order_status_investigation",

                "status": "no_results",

                "call_off_number":
                    request.call_off_number,

                "execution_ms": round(
                    (perf_counter() - started) * 1000,
                    3,
                ),
            }

        parameters = {

            "call_off_id":
                order["call_off_id"],

            "deadline":
                order["required_delivery_at"],
        }

        lines = [

            dict(row)

            for row in conn.execute(
                text(LINE_QUERY),
                parameters,
            ).mappings()
        ]

        tasks = [

            serialise_record(row)

            for row in conn.execute(
                text(TASK_QUERY),
                parameters,
            ).mappings()
        ]

        shipments = [

            serialise_record(row)

            for row in conn.execute(
                text(SHIPMENT_QUERY),
                parameters,
            ).mappings()
        ]

        observed_through = DATASET_END

    active_lines = [

        row for row in lines

        if row["required_quantity"] > ZERO
    ]

    fully_delivered = bool(active_lines) and all(

        row["accepted_quantity"]
        >= row["required_quantity"]

        for row in active_lines
    )

    fulfilled_by_deadline = bool(active_lines) and all(

        row["accepted_by_deadline"]
        >= row["required_quantity"]

        for row in active_lines
    )

    if not active_lines:

        deadline_outcome = "NOT_APPLICABLE"

    elif fulfilled_by_deadline:

        deadline_outcome = "ON_TIME"

    elif (
        observed_through is None

        or order["required_delivery_at"] >= observed_through
    ):

        deadline_outcome = "NOT_YET_OBSERVABLE"

    else:

        deadline_outcome = "LATE_OR_INCOMPLETE"

    progress = {

        "allocation_ratio":
            calculate_progress(
                lines,
                "allocated_quantity",
            ),

        "picking_ratio":
            calculate_progress(
                lines,
                "picked_quantity",
            ),

        "dispatch_ratio":
            calculate_progress(
                lines,
                "dispatched_quantity",
            ),

        "acceptance_ratio":
            calculate_progress(
                lines,
                "accepted_quantity",
            ),
    }

    findings = []

    for line in lines:

        blockers = analyse_line(line)

        if blockers:

            findings.append({

                "call_off_line_id":
                    line["call_off_line_id"],

                "line_number":
                    line["line_number"],

                "sku":
                    line["sku"],

                "observed_bottlenecks":
                    blockers,
            })

    elapsed_ms = round(
        (perf_counter() - started) * 1000,
        3,
    )

    result = {

        "tool": "order_status_investigation",

        "status": "success",

        "order": serialise_record(order),

        "statistics": {

            "total_lines": len(lines),

            "active_lines": len(active_lines),

            "fully_delivered": fully_delivered,

            "deadline_outcome": deadline_outcome,

            "observed_through": (

                observed_through.isoformat()

                if observed_through is not None

                else None
            ),
        },

        "progress": progress,

        "lines": [

            serialise_record(row)

            for row in lines
        ],

        "findings": findings,

        "picking_tasks": tasks[:100],

        "picking_tasks_truncated":
            len(tasks) > 100,

        "shipments": shipments[:100],

        "shipments_truncated":
            len(shipments) > 100,

        "evidence": {

            "source": "warehouse_copilot",

            "tables": [

                "call_offs",
                "call_off_lines",
                "warehouses",
                "items",
                "stock_reservations",
                "picking_tasks",
                "outbound_shipments",
                "outbound_shipment_lines",
                "delivery_confirmations",
                "order_feature_snapshots",
            ],

            "call_off_id":
                order["call_off_id"],

            "call_off_line_ids": [

                row["call_off_line_id"]

                for row in lines
            ],

            "picking_task_ids": [

                row["picking_task_id"]

                for row in tasks[:100]
            ],

            "shipment_ids": sorted({

                row["shipment_id"]

                for row in shipments[:100]
            }),
        },

        "execution_ms": elapsed_ms,

        "interpretation_notes": [

            "Progress ratios are averages of "
            "individual material-line ratios.",

            "Incomplete allocation does not "
            "independently prove a stock shortage.",

            "Recorded bottlenecks are not "
            "independently established root causes.",

            "Deadline outcomes use a conservative "
            "observed-data watermark, not wall-clock time.",

            "This tool investigates recorded outcomes; "
            "it does not predict future delay risk.",
        ],
    }

    logger.info(
        "order_investigation_completed",
        extra={
            "call_off_id": order["call_off_id"],
            "execution_ms": elapsed_ms,
        },
    )

    return result