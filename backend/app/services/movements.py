import logging

from time import perf_counter

from sqlalchemy import text

from backend.app.db.readonly import readonly_connection

from backend.app.schemas.movements import StockMovementInput

from backend.app.services.inventory import serialise_record


logger = logging.getLogger(__name__)


MOVEMENT_QUERY = """
WITH movement_data AS (

    SELECT

        m.id AS movement_id,

        m.movement_reference,

        m.movement_type,

        item.sku,

        item.item_name,

        item.unit_of_measure,

        m.quantity,

        m.performed_at,

        m.performed_by_worker_id,

        m.reference_type,

        m.reference_number,

        m.reason_code,

        m.notes,

        m.goods_receipt_line_id,

        src.id AS source_inventory_id,

        dst.id AS destination_inventory_id,

        sl.location_code AS source_location,

        dl.location_code AS destination_location,

        sw.warehouse_code AS source_warehouse,

        dw.warehouse_code AS destination_warehouse,

        sw.city AS source_city,

        dw.city AS destination_city,

        src.stock_status AS source_stock_status,

        dst.stock_status AS destination_stock_status,

        sb.batch_number AS source_batch,

        db.batch_number AS destination_batch,

        sh.lpn AS source_lpn,

        dh.lpn AS destination_lpn,

        CASE

            WHEN src.id IS NULL
                THEN m.quantity

            WHEN dst.id IS NULL
                THEN -m.quantity

            ELSE 0

        END AS net_warehouse_stock_change

    FROM stock_movements m

    JOIN items item
        ON item.id = m.item_id

    LEFT JOIN inventory src
        ON src.id = m.source_inventory_id

    LEFT JOIN inventory dst
        ON dst.id = m.destination_inventory_id

    LEFT JOIN locations sl
        ON sl.id = src.location_id

    LEFT JOIN locations dl
        ON dl.id = dst.location_id

    LEFT JOIN warehouse_zones sz
        ON sz.id = sl.zone_id

    LEFT JOIN warehouse_zones dz
        ON dz.id = dl.zone_id

    LEFT JOIN warehouses sw
        ON sw.id = sz.warehouse_id

    LEFT JOIN warehouses dw
        ON dw.id = dz.warehouse_id

    LEFT JOIN batches sb
        ON sb.id = src.batch_id

    LEFT JOIN batches db
        ON db.id = dst.batch_id

    LEFT JOIN handling_units sh
        ON sh.id = src.handling_unit_id

    LEFT JOIN handling_units dh
        ON dh.id = dst.handling_unit_id

    WHERE {filters}
)
"""


def build_movement_filters(request):

    conditions = []

    parameters = {}

    simple_filters = {

        "sku": "item.sku",

        "movement_reference": "m.movement_reference",

        "movement_type": "m.movement_type",

        "reference_number": "m.reference_number",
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
                LOWER(sw.warehouse_code)
                    = LOWER(:warehouse)

                OR LOWER(dw.warehouse_code)
                    = LOWER(:warehouse)

                OR LOWER(sw.city)
                    = LOWER(:warehouse)

                OR LOWER(dw.city)
                    = LOWER(:warehouse)

                OR STRPOS(
                    LOWER(sw.name),
                    LOWER(:warehouse)
                ) > 0

                OR STRPOS(
                    LOWER(dw.name),
                    LOWER(:warehouse)
                ) > 0
            )
            """
        )

        parameters["warehouse"] = request.warehouse

    if request.batch_number:

        conditions.append(
            """
            (
                LOWER(sb.batch_number)
                    = LOWER(:batch_number)

                OR LOWER(db.batch_number)
                    = LOWER(:batch_number)
            )
            """
        )

        parameters["batch_number"] = request.batch_number

    if request.lpn:

        conditions.append(
            """
            (
                LOWER(sh.lpn) = LOWER(:lpn)

                OR LOWER(dh.lpn) = LOWER(:lpn)
            )
            """
        )

        parameters["lpn"] = request.lpn

    if request.start_at is not None:

        conditions.append(
            "m.performed_at >= :start_at"
        )

        parameters["start_at"] = request.start_at

    if request.end_at is not None:

        conditions.append(
            "m.performed_at < :end_at"
        )

        parameters["end_at"] = request.end_at

    return " AND ".join(conditions), parameters


def analyse_stock_movements(
    request: StockMovementInput,
) -> dict:

    started = perf_counter()

    filters, parameters = build_movement_filters(
        request
    )

    query = MOVEMENT_QUERY.format(
        filters=filters
    )

    parameters.update({

        "limit": request.limit,

        "offset": request.offset,

        "summary_limit": 31,
    })

    summary_query = text(
        query
        + """
        SELECT

            sku,

            item_name,

            unit_of_measure,

            movement_type,

            COUNT(*) AS movement_count,

            SUM(quantity) AS moved_quantity,

            SUM(
                net_warehouse_stock_change
            ) AS net_stock_change

        FROM movement_data

        GROUP BY

            sku,

            item_name,

            unit_of_measure,

            movement_type

        ORDER BY

            movement_count DESC,

            sku,

            movement_type

        LIMIT :summary_limit
        """
    )

    detail_query = text(
        query
        + """
        SELECT *

        FROM movement_data

        ORDER BY

            performed_at DESC,

            movement_id DESC

        LIMIT :limit

        OFFSET :offset
        """
    )

    count_query = text(
        query
        + """
        SELECT

            COUNT(*) AS total_movements,

            MIN(performed_at) AS first_movement_at,

            MAX(performed_at) AS last_movement_at

        FROM movement_data
        """
    )

    with readonly_connection() as conn:

        summaries = [

            serialise_record(row)

            for row in conn.execute(
                summary_query,
                parameters,
            ).mappings()
        ]

        movements = [

            serialise_record(row)

            for row in conn.execute(
                detail_query,
                parameters,
            ).mappings()
        ]

        statistics = serialise_record(

            conn.execute(
                count_query,
                parameters,
            ).mappings().one()
        )

    total_movements = statistics["total_movements"]

    elapsed_ms = round(
        (perf_counter() - started) * 1000,
        3,
    )

    result = {

        "tool": "stock_movement_analysis",

        "status": (
            "success"
            if total_movements > 0
            else "no_results"
        ),

        "filters": request.model_dump(
            mode="json",
            exclude_none=True,
        ),

        "statistics": statistics,

        "summary": summaries[:30],

        "summary_truncated": len(summaries) > 30,

        "movements": movements,

        "pagination": {

            "total_movements": total_movements,

            "returned_movements": len(movements),

            "limit": request.limit,

            "offset": request.offset,

            "has_more": (
                request.offset + len(movements)
                < total_movements
            ),
        },

        "evidence": {

            "source": "warehouse_copilot",

            "tables": [
                "stock_movements",
                "items",
                "inventory",
                "locations",
                "warehouse_zones",
                "warehouses",
                "batches",
                "handling_units",
            ],

            "movement_ids": [

                row["movement_id"]

                for row in movements
            ],

            "movement_references": [

                row["movement_reference"]

                for row in movements
            ],
        },

        "execution_ms": elapsed_ms,
    }

    logger.info(
        "stock_movement_analysis_completed",
        extra={
            "total_movements": total_movements,
            "execution_ms": elapsed_ms,
        },
    )

    return result