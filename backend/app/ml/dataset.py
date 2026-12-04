import logging

from time import perf_counter

import numpy as np
import pandas as pd

from sqlalchemy import text

from backend.app.db.readonly import (
    readonly_connection,
)

from backend.app.core.dataset import (
    DATASET_START,
    DATASET_END,
)

from backend.app.ml.config import (
    FEATURE_VERSION,
    FEATURE_COLUMNS,
    NUMERICAL_FEATURES,
    RATIO_FEATURES,
    COUNT_FEATURES,
    METADATA_COLUMNS,
    VALID_PRIORITIES,
    TARGET_COLUMN,
)


logger = logging.getLogger(__name__)


# --------------------------------------------------
# Historical labels and point-in-time features
# --------------------------------------------------

DATASET_QUERY = """
WITH matured_orders AS (

    SELECT

        c.id,

        c.call_off_number,

        c.warehouse_id,

        c.requested_at,

        c.required_delivery_at

    FROM call_offs c

    WHERE c.requested_at >= :dataset_start

    AND c.required_delivery_at < :dataset_end

    AND c.status <> 'CANCELLED'
),

active_lines AS (

    SELECT

        l.id,

        l.call_off_id,

        l.requested_quantity
            - l.cancelled_quantity AS required_quantity,

        c.required_delivery_at

    FROM call_off_lines l

    JOIN matured_orders c
        ON c.id = l.call_off_id

    WHERE l.requested_quantity
        > l.cancelled_quantity
),

accepted_quantities AS (

    SELECT

        r.call_off_line_id,

        SUM(
            d.accepted_quantity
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

    WHERE d.delivered_at
        <= l.required_delivery_at

    AND d.delivered_at < :dataset_end

    GROUP BY r.call_off_line_id
),

order_labels AS (

    SELECT

        l.call_off_id,

        CASE

            WHEN BOOL_AND(

                COALESCE(
                    a.accepted_by_deadline,
                    0
                ) >= l.required_quantity

            )

            THEN 0

            ELSE 1

        END AS is_delayed

    FROM active_lines l

    LEFT JOIN accepted_quantities a
        ON a.call_off_line_id = l.id

    GROUP BY l.call_off_id
)

SELECT

    f.id AS feature_snapshot_id,

    f.call_off_id,

    c.call_off_number,

    w.warehouse_code,

    c.requested_at,

    f.snapshot_at,

    f.deadline_at,

    f.feature_version,

    f.priority,

    f.hours_until_deadline,

    f.active_line_count,

    f.allocation_ratio,

    f.picking_ratio,

    f.dispatch_ratio,

    f.acceptance_ratio,

    f.stock_coverage_ratio,

    f.quality_hold_line_count,

    f.pending_picking_tasks,

    f.blocked_picking_tasks,

    f.overdue_picking_tasks,

    f.warehouse_task_backlog,

    labels.is_delayed

FROM order_feature_snapshots f

JOIN matured_orders c
    ON c.id = f.call_off_id

JOIN order_labels labels
    ON labels.call_off_id = f.call_off_id

JOIN warehouses w
    ON w.id = c.warehouse_id

WHERE f.feature_version = :feature_version

AND f.snapshot_at >= :dataset_start

AND f.snapshot_at < :dataset_end

ORDER BY
    c.requested_at,
    f.call_off_id,
    f.snapshot_at
"""


# --------------------------------------------------
# Dataset validation
# --------------------------------------------------

def validate_dataset(
    df: pd.DataFrame,
) -> dict:

    if df.empty:

        raise ValueError(
            "ML dataset is empty"
        )

    required_columns = set(
        METADATA_COLUMNS
        + FEATURE_COLUMNS
        + [TARGET_COLUMN]
    )

    missing_columns = (
        required_columns - set(df.columns)
    )

    if missing_columns:

        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    checks = {}

    checks["no_missing_values"] = (
        not df[list(required_columns)]
        .isna().any().any()
    )

    checks["unique_snapshot_ids"] = (
        df["feature_snapshot_id"].is_unique
    )

    checks["unique_snapshot_identity"] = (
        not df.duplicated(
            subset=[
                "call_off_id",
                "snapshot_at",
                "feature_version",
            ]
        ).any()
    )

    checks["valid_feature_version"] = (
        df["feature_version"]
        .eq(FEATURE_VERSION)
        .all()
    )

    checks["valid_priorities"] = (
        df["priority"]
        .isin(VALID_PRIORITIES)
        .all()
    )

    checks["valid_binary_labels"] = (
        df[TARGET_COLUMN]
        .isin([0, 1])
        .all()
    )

    checks["both_classes_present"] = (
        df[TARGET_COLUMN].nunique() == 2
    )

    checks["consistent_order_labels"] = (
        df.groupby("call_off_id")[TARGET_COLUMN]
        .nunique()
        .le(1)
        .all()
    )

    checks["snapshots_after_request"] = (
        df["snapshot_at"]
        .gt(df["requested_at"])
        .all()
    )

    checks["snapshots_before_deadline"] = (
        df["snapshot_at"]
        .lt(df["deadline_at"])
        .all()
    )

    checks["deadlines_before_cutoff"] = (
        df["deadline_at"]
        .lt(DATASET_END)
        .all()
    )

    checks["snapshots_inside_dataset"] = (
        df["snapshot_at"]
        .ge(DATASET_START)
        .all()

        and df["snapshot_at"]
        .lt(DATASET_END)
        .all()
    )

    checks["finite_numerical_features"] = (
        np.isfinite(
            df[NUMERICAL_FEATURES]
            .to_numpy(dtype=float)
        ).all()
    )

    checks["positive_remaining_time"] = (
        df["hours_until_deadline"]
        .gt(0)
        .all()
    )

    expected_hours = (

        df["deadline_at"]
        - df["snapshot_at"]

    ).dt.total_seconds() / 3600

    checks["remaining_time_consistent"] = (
        np.allclose(

            df["hours_until_deadline"],

            expected_hours,

            rtol=0,

            atol=0.000001,
        )
    )

    checks["valid_ratio_ranges"] = (
        df[RATIO_FEATURES]
        .ge(0)
        .all()
        .all()

        and df[RATIO_FEATURES]
        .le(1)
        .all()
        .all()
    )

    checks["nonnegative_counts"] = (
        df[COUNT_FEATURES]
        .ge(0)
        .all()
        .all()
    )

    checks["integer_counts"] = (
        df[COUNT_FEATURES]
        .mod(1)
        .eq(0)
        .all()
        .all()
    )

    checks["active_lines_present"] = (
        df["active_line_count"]
        .gt(0)
        .all()
    )

    checks["progress_order_consistent"] = (
        (
            df["acceptance_ratio"]
            <= df["dispatch_ratio"] + 0.000001
        ).all()

        and (
            df["dispatch_ratio"]
            <= df["picking_ratio"] + 0.000001
        ).all()

        and (
            df["picking_ratio"]
            <= df["allocation_ratio"] + 0.000001
        ).all()
    )

    checks["quality_hold_count_consistent"] = (
        (
            df["quality_hold_line_count"]
            <= df["active_line_count"]
        ).all()
    )

    checks = {

        name: bool(passed)

        for name, passed in checks.items()
    }

    failed = [

        name

        for name, passed in checks.items()

        if not passed
    ]

    if failed:

        raise ValueError(
            f"Dataset validation failed: {failed}"
        )

    return checks


# --------------------------------------------------
# Extract model-ready historical dataset
# --------------------------------------------------

def load_dataset() -> pd.DataFrame:

    started = perf_counter()

    parameters = {

        "dataset_start": DATASET_START,

        "dataset_end": DATASET_END,

        "feature_version": FEATURE_VERSION,
    }

    with readonly_connection() as conn:

        df = pd.read_sql_query(

            text(DATASET_QUERY),

            conn,

            params=parameters,
        )

    timestamp_columns = [
        "requested_at",
        "snapshot_at",
        "deadline_at",
    ]

    for column in timestamp_columns:

        df[column] = pd.to_datetime(
            df[column],
            utc=True,
            errors="raise",
        )

    for column in NUMERICAL_FEATURES:

        df[column] = pd.to_numeric(
            df[column],
            errors="raise",
        )

    checks = validate_dataset(df)

    df[TARGET_COLUMN] = (
        df[TARGET_COLUMN].astype("int8")
    )

    for column in COUNT_FEATURES:

        df[column] = df[column].astype("int64")

    elapsed_ms = round(
        (perf_counter() - started) * 1000,
        3,
    )

    logger.info(

        "ml_dataset_loaded",

        extra={

            "snapshots": len(df),

            "orders": int(
                df["call_off_id"].nunique()
            ),

            "validation_checks": len(checks),

            "elapsed_ms": elapsed_ms,
        },
    )

    return df


# --------------------------------------------------
# Explicit feature and target separation
# --------------------------------------------------

def get_features_and_target(
    df: pd.DataFrame,
):

    X = df[FEATURE_COLUMNS].copy()

    y = df[TARGET_COLUMN].copy()

    return X, y