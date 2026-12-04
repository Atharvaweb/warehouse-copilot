import logging

from decimal import Decimal
from time import perf_counter

from sqlalchemy import text

from backend.app.db.readonly import readonly_connection

from backend.app.schemas.inventory import (
    InventoryLookupInput,
)


logger = logging.getLogger(__name__)


# --------------------------------------------------
# Shared inventory query
# --------------------------------------------------

INVENTORY_QUERY = """
WITH reservation_totals AS (

    SELECT
        inventory_id,

        SUM(
            reserved_quantity
            - consumed_quantity
            - released_quantity
        ) AS reserved_quantity

    FROM stock_reservations

    WHERE status IN (
        'ACTIVE',
        'PARTIALLY_CONSUMED'
    )

    GROUP BY inventory_id
),

active_discrepancies AS (

    SELECT DISTINCT
        cl.inventory_id

    FROM stock_discrepancies d

    JOIN cycle_count_lines cl
        ON cl.id = d.cycle_count_line_id

    WHERE d.resolved_at IS NULL
),

inventory_base AS (

    SELECT

        i.id AS inventory_id,

        m.id AS item_id,

        m.sku,

        m.item_name,

        m.category,

        m.unit_of_measure,

        w.warehouse_code,

        w.name AS warehouse_name,

        w.city,

        z.zone_code,

        z.zone_type,

        l.location_code,

        l.is_pickable,

        l.is_blocked,

        b.batch_number,

        b.expiry_date,

        hu.lpn,

        i.stock_status,

        i.on_hand_quantity,

        COALESCE(
            r.reserved_quantity,
            0
        ) AS reserved_quantity,

        (
            ad.inventory_id IS NOT NULL
        ) AS has_active_discrepancy,

        i.last_movement_at,

        i.last_counted_at,

        (
            i.stock_status = 'AVAILABLE'

            AND l.is_pickable

            AND NOT l.is_blocked

            AND l.is_active

            AND z.is_active

            AND w.is_active

            AND m.is_active

            AND ad.inventory_id IS NULL

        ) AS is_eligible_for_picking

    FROM inventory i

    JOIN items m
        ON m.id = i.item_id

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

    LEFT JOIN reservation_totals r
        ON r.inventory_id = i.id

    LEFT JOIN active_discrepancies ad
        ON ad.inventory_id = i.id

    WHERE {filters}
),

inventory_result AS (

    SELECT

        *,

        CASE

            WHEN is_eligible_for_picking

            THEN GREATEST(
                on_hand_quantity - reserved_quantity,
                0
            )

            ELSE 0

        END AS available_to_pick_quantity,

        CASE

            WHEN NOT is_eligible_for_picking

            THEN on_hand_quantity

            ELSE 0

        END AS restricted_quantity

    FROM inventory_base
)
"""


# --------------------------------------------------
# Parameterised search filters
# --------------------------------------------------

def build_filters(request):

    conditions = []

    parameters = {}

    if request.sku:

        conditions.append(
            "LOWER(m.sku) = LOWER(:sku)"
        )

        parameters["sku"] = request.sku

    if request.search:

        conditions.append(
            """
            (
                STRPOS(
                    LOWER(m.item_name),
                    LOWER(:search)
                ) > 0

                OR STRPOS(
                    LOWER(COALESCE(m.description, '')),
                    LOWER(:search)
                ) > 0

                OR STRPOS(
                    LOWER(m.sku),
                    LOWER(:search)
                ) > 0
            )
            """
        )

        parameters["search"] = request.search

    if request.category:

        conditions.append(
            "LOWER(m.category) = LOWER(:category)"
        )

        parameters["category"] = request.category

    if request.warehouse:

        conditions.append(
            """
            (
                LOWER(w.warehouse_code)
                    = LOWER(:warehouse)

                OR STRPOS(
                    LOWER(w.name),
                    LOWER(:warehouse)
                ) > 0

                OR LOWER(w.city)
                    = LOWER(:warehouse)
            )
            """
        )

        parameters["warehouse"] = request.warehouse

    if not request.include_zero_stock:

        conditions.append(
            "i.on_hand_quantity > 0"
        )

    return (
        " AND ".join(conditions),
        parameters,
    )


# --------------------------------------------------
# JSON-compatible response conversion
# --------------------------------------------------

def serialise_record(record):

    result = {}

    for key, value in record.items():

        if isinstance(value, Decimal):

            result[key] = str(value)

        elif hasattr(value, "isoformat"):

            result[key] = value.isoformat()

        else:

            result[key] = value

    return result


# --------------------------------------------------
# Main inventory lookup service
# --------------------------------------------------

def lookup_inventory(
    request: InventoryLookupInput,
) -> dict:

    started = perf_counter()

    filters, parameters = build_filters(request)

    query = INVENTORY_QUERY.format(
        filters=filters
    )

    summary_query = text(
        query
        + """
        SELECT

            item_id,

            sku,

            item_name,

            category,

            unit_of_measure,

            warehouse_code,

            warehouse_name,

            COUNT(*) AS inventory_positions,

            SUM(
                on_hand_quantity
            ) AS on_hand_quantity,

            SUM(
                reserved_quantity
            ) AS reserved_quantity,

            SUM(
                restricted_quantity
            ) AS restricted_quantity,

            SUM(
                available_to_pick_quantity
            ) AS available_to_pick_quantity

        FROM inventory_result

        GROUP BY

            item_id,
            sku,
            item_name,
            category,
            unit_of_measure,
            warehouse_code,
            warehouse_name

        ORDER BY

            sku,
            warehouse_code

        LIMIT :summary_limit
        """
    )

    detail_query = text(
        query
        + """
        SELECT *

        FROM inventory_result

        ORDER BY

            sku,

            warehouse_code,

            available_to_pick_quantity DESC,

            location_code,

            inventory_id

        LIMIT :limit

        OFFSET :offset
        """
    )

    count_query = text(
        query
        + """
        SELECT COUNT(*)

        FROM inventory_result
        """
    )

    parameters = {

        **parameters,

        "limit": request.limit,

        "offset": request.offset,

        "summary_limit": 101,
    }

    with readonly_connection() as conn:

        summaries = [

            serialise_record(row)

            for row in conn.execute(
                summary_query,
                parameters,
            ).mappings()
        ]

        details = [

            serialise_record(row)

            for row in conn.execute(
                detail_query,
                parameters,
            ).mappings()
        ]

        total_positions = conn.execute(
            count_query,
            parameters,
        ).scalar_one()

    elapsed_ms = round(
        (perf_counter() - started) * 1000,
        3,
    )

    summary_truncated = len(summaries) > 100

    summaries = summaries[:100]

    result = {

        "tool": "inventory_lookup",

        "status": (
            "success"
            if total_positions > 0
            else "no_results"
        ),

        "filters": request.model_dump(
            exclude_none=True
        ),

        "summary": summaries,

        "summary_truncated": summary_truncated,

        "positions": details,

        "pagination": {

            "total_positions": total_positions,

            "returned_positions": len(details),

            "limit": request.limit,

            "offset": request.offset,

            "has_more": (
                request.offset + len(details)
                < total_positions
            ),
        },

        "evidence": {

            "source": "warehouse_copilot",

            "tables": [

                "items",
                "inventory",
                "locations",
                "warehouse_zones",
                "warehouses",
                "batches",
                "handling_units",
                "stock_reservations",
                "stock_discrepancies",
                "cycle_count_lines",
            ],

            "inventory_ids": [

                row["inventory_id"]

                for row in details
            ],
        },

        "execution_ms": elapsed_ms,
    }

    logger.info(
        "inventory_lookup_completed",
        extra={
            "total_positions": total_positions,
            "returned_positions": len(details),
            "execution_ms": elapsed_ms,
        },
    )

    return result