from time import perf_counter

from sqlalchemy import text

from backend.app.core.dataset import DATASET_END

from backend.app.db.readonly import readonly_connection

from backend.app.ml.config import (
    FEATURE_COLUMNS,
    FEATURE_VERSION,
)

from backend.app.ml.predict import (
    get_prediction_engine,
)

from backend.app.schemas.risk import OrderRiskInput

from backend.app.services.inventory import (
    serialise_record,
)


ORDER_QUERY = """
SELECT
    c.id AS call_off_id,
    c.call_off_number,
    c.requested_at,
    c.required_delivery_at,
    w.warehouse_code,
    w.name AS warehouse_name

FROM call_offs c

JOIN warehouses w
    ON w.id = c.warehouse_id

WHERE LOWER(c.call_off_number)
    = LOWER(:call_off_number)
"""


SNAPSHOT_QUERY = """
SELECT

    f.id AS feature_snapshot_id,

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
    f.warehouse_task_backlog

FROM order_feature_snapshots f

WHERE f.call_off_id = :call_off_id

AND f.feature_version = :feature_version

AND f.snapshot_at <= :as_of

AND f.snapshot_at < :dataset_end

AND f.snapshot_at < f.deadline_at

ORDER BY
    f.snapshot_at DESC,
    f.id DESC

LIMIT 1
"""


def get_operational_indicators(features):

    indicators = []

    if features["allocation_ratio"] < 1:

        indicators.append({
            "indicator": "INCOMPLETE_ALLOCATION",
            "feature": "allocation_ratio",
            "value": float(
                features["allocation_ratio"]
            ),
        })

    if features["stock_coverage_ratio"] < 1:

        indicators.append({
            "indicator": "INSUFFICIENT_STOCK_COVERAGE",
            "feature": "stock_coverage_ratio",
            "value": float(
                features["stock_coverage_ratio"]
            ),
        })

    if features["quality_hold_line_count"] > 0:

        indicators.append({
            "indicator": "QUALITY_HELD_MATERIAL",
            "feature": "quality_hold_line_count",
            "value": int(
                features["quality_hold_line_count"]
            ),
        })

    if features["overdue_picking_tasks"] > 0:

        indicators.append({
            "indicator": "OVERDUE_PICKING",
            "feature": "overdue_picking_tasks",
            "value": int(
                features["overdue_picking_tasks"]
            ),
        })

    if features["blocked_picking_tasks"] > 0:

        indicators.append({
            "indicator": "BLOCKED_PICKING",
            "feature": "blocked_picking_tasks",
            "value": int(
                features["blocked_picking_tasks"]
            ),
        })

    if features["hours_until_deadline"] <= 6:

        indicators.append({
            "indicator": "IMMINENT_DEADLINE",
            "feature": "hours_until_deadline",
            "value": float(
                features["hours_until_deadline"]
            ),
        })

    return indicators


def predict_order_risk(request: OrderRiskInput):

    started = perf_counter()

    as_of = request.as_of or DATASET_END

    if as_of > DATASET_END:

        return {
            "tool": "order_delay_risk_prediction",
            "status": "outside_dataset_period",
            "dataset_end": DATASET_END.isoformat(),
        }

    with readonly_connection() as conn:

        order = conn.execute(
            text(ORDER_QUERY),
            {
                "call_off_number":
                    request.call_off_number,
            },
        ).mappings().one_or_none()

        if order is None or order["requested_at"] > as_of:

            return {
                "tool": "order_delay_risk_prediction",
                "status": "no_results",
                "call_off_number":
                    request.call_off_number,
            }

        snapshot = conn.execute(
            text(SNAPSHOT_QUERY),
            {
                "call_off_id": order["call_off_id"],
                "feature_version": FEATURE_VERSION,
                "as_of": as_of,
                "dataset_end": DATASET_END,
            },
        ).mappings().one_or_none()

    if snapshot is None:

        return {
            "tool": "order_delay_risk_prediction",
            "status": "no_snapshot_available",
            "call_off_number":
                request.call_off_number,
            "as_of": as_of.isoformat(),
        }

    features = {
        column: snapshot[column]
        for column in FEATURE_COLUMNS
    }

    engine = get_prediction_engine()

    prediction = engine.predict(features)

    result = {

        "tool": "order_delay_risk_prediction",

        "status": "success",

        "assessment_type":
            "RETROSPECTIVE_HISTORICAL_ESTIMATE",

        "order": serialise_record(order),

        "requested_as_of": as_of.isoformat(),

        "snapshot": serialise_record(snapshot),

        "prediction": prediction,

        "operational_indicators":
            get_operational_indicators(features),

        "evidence": {
            "tables": [
                "call_offs",
                "warehouses",
                "order_feature_snapshots",
            ],
            "call_off_id":
                order["call_off_id"],
            "feature_snapshot_id":
                snapshot["feature_snapshot_id"],
        },

        "interpretation_notes": [

            "Prediction describes the historical "
            "snapshot timestamp, not current stock.",

            "The model was trained on synthetic data.",

            "Retrospective estimates for training-period "
            "orders are not out-of-sample predictions.",

            "Operational indicators are observed "
            "feature conditions, not causal model "
            "explanations.",

            "Probability estimates are uncalibrated "
            "and are not guarantees.",

            "Performance within six hours of the "
            "deadline has known limitations.",
        ],

        "execution_ms": round(
            (perf_counter() - started) * 1000,
            3,
        ),
    }

    return result