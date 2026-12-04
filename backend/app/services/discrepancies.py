import json
import logging

from time import perf_counter

from sqlalchemy import text

from backend.app.db.readonly import readonly_connection

from backend.app.schemas.discrepancies import (
    DiscrepancyInput,
)

from backend.app.services.inventory import (
    serialise_record,
)


logger = logging.getLogger(__name__)


DISCREPANCY_QUERY = """
WITH discrepancy_data AS (

    SELECT

        d.id AS discrepancy_id,

        d.discrepancy_reference,

        d.status,

        d.severity,

        d.variance_quantity,

        d.detected_at,

        d.resolved_at,

        d.root_cause_code,

        d.investigation_notes,

        d.resolution_notes,

        d.assigned_worker_id,

        d.resolved_by_worker_id,

        (
            d.resolved_at IS NULL
        ) AS is_unresolved,

        cl.id AS cycle_count_line_id,

        row_to_json(cl)::text AS count_evidence,

        i.id AS inventory_id,

        item.sku,

        item.item_name,

        item.unit_of_measure,

        item.category,

        w.warehouse_code,

        w.name AS warehouse_name,

        w.city,

        l.location_code,

        b.batch_number,

        hu.lpn,

        i.stock_status AS current_stock_status,

        i.on_hand_quantity AS current_on_hand_quantity,

        i.last_counted_at,

        i.last_movement_at,

        m.id AS adjustment_movement_id,

        m.movement_reference AS adjustment_reference,

        m.movement_type AS adjustment_type,

        m.quantity AS adjustment_quantity,

        m.performed_at AS adjustment_at,

        m.reason_code AS adjustment_reason,

        CASE

            WHEN m.movement_type = 'ADJUSTMENT_IN'
                THEN m.quantity

            WHEN m.movement_type = 'ADJUSTMENT_OUT'
                THEN -m.quantity

            ELSE NULL

        END AS signed_adjustment_quantity,

        CASE

            WHEN d.resolved_at IS NOT NULL

            THEN EXTRACT(
                EPOCH FROM (
                    d.resolved_at - d.detected_at
                )
            ) / 3600

            ELSE NULL

        END AS resolution_hours

    FROM stock_discrepancies d

    JOIN cycle_count_lines cl
        ON cl.id = d.cycle_count_line_id

    JOIN inventory i
        ON i.id = cl.inventory_id

    JOIN items item
        ON item.id = i.item_id

    JOIN locations l
        ON l.id = i.location_id

    JOIN warehouse_zones z
        ON z.id = l.zone_id

    JOIN warehouses w
        ON w.id = z.warehouse_id

    LEFT JOIN batches b
        ON b.id = i.batch_id

    LEFT JOIN handling_units hu
        ON hu.id = i.handling_unit_id

    LEFT JOIN stock_movements m
        ON m.id = d.adjustment_movement_id

    WHERE {filters}
)
"""


# --------------------------------------------------
# Validated parameterised filters
# --------------------------------------------------

def build_discrepancy_filters(request):

    conditions = []

    parameters = {}

    simple_filters = {

        "discrepancy_reference":
            "d.discrepancy_reference",

        "sku":
            "item.sku",

        "severity":
            "d.severity",

        "status":
            "d.status",

        "root_cause_code":
            "d.root_cause_code",
    }

    for field, column in simple_filters.items():

        value = getattr(request, field)

        if value is not None:

            conditions.append(
                f"LOWER({column}) = LOWER(:{field})"
            )

            parameters[field] = value

    if request.warehouse:

        conditions.append(
            """
            (
                LOWER(w.warehouse_code)
                    = LOWER(:warehouse)

                OR LOWER(w.city)
                    = LOWER(:warehouse)

                OR STRPOS(
                    LOWER(w.name),
                    LOWER(:warehouse)
                ) > 0
            )
            """
        )

        parameters["warehouse"] = request.warehouse

    if request.unresolved_only:

        conditions.append(
            "d.resolved_at IS NULL"
        )

    return " AND ".join(conditions), parameters


# --------------------------------------------------
# Evidence conversion
# --------------------------------------------------

def serialise_discrepancy(row):

    record = serialise_record(row)

    record["count_evidence"] = json.loads(
        record["count_evidence"],
        parse_float=str,
    )

    return record


# --------------------------------------------------
# Main investigation service
# --------------------------------------------------

def investigate_discrepancies(
    request: DiscrepancyInput,
) -> dict:

    started = perf_counter()

    filters, parameters = build_discrepancy_filters(
        request
    )

    query = DISCREPANCY_QUERY.format(
        filters=filters
    )

    parameters.update({

        "limit": request.limit,

        "offset": request.offset,
    })

    statistics_query = text(
        query
        + """
        SELECT

            COUNT(*) AS total_discrepancies,

            COUNT(*) FILTER (
                WHERE is_unresolved
            ) AS unresolved_discrepancies,

            COUNT(*) FILTER (
                WHERE NOT is_unresolved
            ) AS resolved_discrepancies,

            COUNT(*) FILTER (
                WHERE adjustment_movement_id
                    IS NOT NULL
            ) AS adjusted_discrepancies,

            COUNT(*) FILTER (
                WHERE severity = 'CRITICAL'
            ) AS critical_discrepancies,

            ROUND(
                AVG(resolution_hours),
                2
            ) AS average_resolution_hours

        FROM discrepancy_data
        """
    )

    severity_query = text(
        query
        + """
        SELECT

            severity,

            status,

            COUNT(*) AS discrepancy_count

        FROM discrepancy_data

        GROUP BY severity, status

        ORDER BY

            CASE severity
                WHEN 'CRITICAL' THEN 1
                WHEN 'HIGH' THEN 2
                WHEN 'MEDIUM' THEN 3
                ELSE 4
            END,

            status
        """
    )

    causes_query = text(
        query
        + """
        SELECT

            COALESCE(
                root_cause_code,
                'NOT_ESTABLISHED'
            ) AS root_cause_code,

            COUNT(*) AS discrepancy_count

        FROM discrepancy_data

        GROUP BY 1

        ORDER BY discrepancy_count DESC, 1

        LIMIT 20
        """
    )

    detail_query = text(
        query
        + """
        SELECT *

        FROM discrepancy_data

        ORDER BY

            is_unresolved DESC,

            CASE severity
                WHEN 'CRITICAL' THEN 1
                WHEN 'HIGH' THEN 2
                WHEN 'MEDIUM' THEN 3
                ELSE 4
            END,

            detected_at DESC,

            discrepancy_id DESC

        LIMIT :limit

        OFFSET :offset
        """
    )

    with readonly_connection() as conn:

        statistics = serialise_record(

            conn.execute(
                statistics_query,
                parameters,
            ).mappings().one()
        )

        severity_breakdown = [

            serialise_record(row)

            for row in conn.execute(
                severity_query,
                parameters,
            ).mappings()
        ]

        root_causes = [

            serialise_record(row)

            for row in conn.execute(
                causes_query,
                parameters,
            ).mappings()
        ]

        discrepancies = [

            serialise_discrepancy(row)

            for row in conn.execute(
                detail_query,
                parameters,
            ).mappings()
        ]

    total = statistics["total_discrepancies"]

    elapsed_ms = round(
        (perf_counter() - started) * 1000,
        3,
    )

    result = {

        "tool": "discrepancy_investigation",

        "status": (
            "success"
            if total > 0
            else "no_results"
        ),

        "filters": request.model_dump(
            exclude_none=True
        ),

        "statistics": statistics,

        "severity_breakdown": severity_breakdown,

        "root_causes": root_causes,

        "discrepancies": discrepancies,

        "pagination": {

            "total_discrepancies": total,

            "returned_discrepancies":
                len(discrepancies),

            "limit": request.limit,

            "offset": request.offset,

            "has_more": (
                request.offset + len(discrepancies)
                < total
            ),
        },

        "evidence": {

            "source": "warehouse_copilot",

            "tables": [

                "stock_discrepancies",
                "cycle_count_lines",
                "inventory",
                "items",
                "locations",
                "warehouse_zones",
                "warehouses",
                "batches",
                "handling_units",
                "stock_movements",
            ],

            "discrepancy_ids": [

                row["discrepancy_id"]

                for row in discrepancies
            ],

            "cycle_count_line_ids": [

                row["cycle_count_line_id"]

                for row in discrepancies
            ],

            "adjustment_movement_ids": [

                row["adjustment_movement_id"]

                for row in discrepancies

                if row["adjustment_movement_id"]
                    is not None
            ],
        },

        "execution_ms": elapsed_ms,

        "interpretation_notes": [

            "Current inventory is not the historical "
            "inventory balance at discrepancy detection.",

            "A recorded root cause is not an "
            "independently verified causal conclusion.",

            "A missing adjustment does not necessarily "
            "mean the discrepancy remains unresolved.",
        ],
    }

    logger.info(
        "discrepancy_investigation_completed",
        extra={
            "total_discrepancies": total,
            "execution_ms": elapsed_ms,
        },
    )

    return result