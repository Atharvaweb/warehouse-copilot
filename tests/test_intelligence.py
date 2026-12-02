from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from test_inventory import (
    db,
    stock,
    unique_code,
)

from test_outbound import outbound

from backend.app.models import (
    OrderFeatureSnapshot,
    OrderRiskPrediction,
)


def create_snapshot(outbound, **overrides):
    """Construct a synthetic point-in-time feature snapshot."""

    data = {
        "call_off_id": outbound.call_off.id,
        "snapshot_at": (
            outbound.now + timedelta(hours=2)
        ),
        "feature_version": "v1",
        "deadline_at": (
            outbound.call_off.required_delivery_at
        ),
        "priority": "HIGH",
        "hours_until_deadline": Decimal("10"),
        "active_line_count": 1,
        "allocation_ratio": Decimal("0.75"),
        "picking_ratio": Decimal("0.40"),
        "dispatch_ratio": Decimal("0"),
        "acceptance_ratio": Decimal("0"),
        "stock_coverage_ratio": Decimal("0.80"),
        "quality_hold_line_count": 0,
        "pending_picking_tasks": 3,
        "blocked_picking_tasks": 1,
        "overdue_picking_tasks": 1,
        "warehouse_task_backlog": 25,
    }

    data.update(overrides)

    return OrderFeatureSnapshot(**data)


@pytest.fixture
def snapshot(db, outbound):
    """Persist a valid synthetic feature snapshot."""

    record = create_snapshot(outbound)

    db.add(record)
    db.flush()

    return record


def create_prediction(snapshot, **overrides):
    """Construct a synthetic model prediction."""

    data = {
        "prediction_reference": unique_code("PRED"),
        "feature_snapshot_id": snapshot.id,
        "model_name": "random_forest",
        "model_version": "v1.0.0",
        "model_artifact_sha256": "a" * 64,
        "predicted_at": (
            snapshot.snapshot_at
            + timedelta(seconds=1)
        ),
        "delay_probability": Decimal("0.82"),
        "decision_threshold": Decimal("0.50"),
        "predicted_class": 1,
        "risk_level": "HIGH",
        "inference_latency_ms": Decimal("12.500"),
    }

    data.update(overrides)

    return OrderRiskPrediction(**data)


@pytest.fixture
def prediction(db, snapshot):
    """Persist a valid synthetic prediction."""

    record = create_prediction(snapshot)

    db.add(record)
    db.flush()

    return record


def assert_database_rejection(
    db,
    record,
    expected_sqlstate="23514",
    expected_constraint=None,
):
    """Verify PostgreSQL rejects an invalid record."""

    db.add(record)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    try:
        assert (
            error.value.orig.sqlstate
            == expected_sqlstate
        )

        if expected_constraint is not None:
            assert (
                error.value.orig.diag.constraint_name
                == expected_constraint
            )

    finally:
        db.rollback()


# TEST 01 - Valid feature snapshot

def test_valid_feature_snapshot(
    db, outbound, snapshot
):
    assert snapshot.id is not None

    assert (
        snapshot.call_off.id
        == outbound.call_off.id
    )

    assert snapshot.feature_version == "v1"

    assert (
        snapshot.hours_until_deadline
        == Decimal("10")
    )

    assert (
        snapshot.allocation_ratio
        == Decimal("0.75")
    )

    assert snapshot.pending_picking_tasks == 3


# TEST 02 - Duplicate feature snapshot

def test_duplicate_feature_snapshot_rejected(
    db, outbound, snapshot
):
    duplicate = create_snapshot(
        outbound,
        snapshot_at=snapshot.snapshot_at,
        feature_version=snapshot.feature_version,
    )

    assert_database_rejection(
        db,
        duplicate,
        expected_sqlstate="23505",
        expected_constraint=(
            "uq_order_feature_snapshots_"
            "call_off_id_snapshot_at_feat_4250"
        ),
    )


# TESTS 03-11 - Feature validation

@pytest.mark.parametrize(
    "field, invalid_value, constraint_name",
    [
        (
            "snapshot_at",
            "AFTER_DEADLINE",
            "ck_order_feature_snapshots_"
            "snapshot_before_deadline",
        ),
        (
            "hours_until_deadline",
            Decimal("-2"),
            "ck_order_feature_snapshots_"
            "positive_remaining_time",
        ),
        (
            "allocation_ratio",
            Decimal("1.20"),
            "ck_order_feature_snapshots_"
            "valid_allocation_ratio",
        ),
        (
            "picking_ratio",
            Decimal("-0.10"),
            "ck_order_feature_snapshots_"
            "valid_picking_ratio",
        ),
        (
            "stock_coverage_ratio",
            Decimal("1.50"),
            "ck_order_feature_snapshots_"
            "valid_stock_coverage_ratio",
        ),
        (
            "pending_picking_tasks",
            -1,
            None,
        ),
        (
            "blocked_picking_tasks",
            4,
            "ck_order_feature_snapshots_"
            "valid_blocked_tasks",
        ),
        (
            "overdue_picking_tasks",
            5,
            "ck_order_feature_snapshots_"
            "valid_overdue_tasks",
        ),
        (
            "warehouse_task_backlog",
            2,
            "ck_order_feature_snapshots_"
            "valid_warehouse_backlog",
        ),
    ],
    ids=[
        "snapshot_after_deadline",
        "negative_remaining_time",
        "invalid_allocation_ratio",
        "invalid_picking_ratio",
        "invalid_stock_coverage",
        "negative_pending_tasks",
        "excessive_blocked_tasks",
        "excessive_overdue_tasks",
        "invalid_warehouse_backlog",
    ],
)
def test_invalid_feature_rejected(
    db,
    outbound,
    field,
    invalid_value,
    constraint_name,
):
    if invalid_value == "AFTER_DEADLINE":
        invalid_value = (
            outbound.call_off.required_delivery_at
            + timedelta(hours=1)
        )

    record = create_snapshot(
        outbound,
        **{field: invalid_value},
    )

    assert_database_rejection(
        db,
        record,
        expected_constraint=constraint_name,
    )


# TEST 12 - Valid risk prediction

def test_valid_risk_prediction(
    db, snapshot, prediction
):
    assert prediction.id is not None

    assert (
        prediction.feature_snapshot.id
        == snapshot.id
    )

    assert (
        prediction.delay_probability
        == Decimal("0.82")
    )

    assert prediction.predicted_class == 1
    assert prediction.risk_level == "HIGH"
    assert prediction.is_predicted_delayed is True
    assert prediction.probability_percentage == 82.0

    assert (
        prediction.feature_snapshot.call_off.id
        == snapshot.call_off_id
    )


# TEST 13 - Duplicate prediction reference

def test_duplicate_prediction_reference_rejected(
    db, snapshot, prediction
):
    duplicate = create_prediction(
        snapshot,
        prediction_reference=(
            prediction.prediction_reference
        ),
    )

    assert_database_rejection(
        db,
        duplicate,
        expected_sqlstate="23505",
        expected_constraint=(
            "uq_order_risk_predictions_"
            "prediction_reference"
        ),
    )


# TESTS 14-19 - Prediction validation

@pytest.mark.parametrize(
    "overrides, constraint_name",
    [
        (
            {
                "delay_probability": Decimal("1.10"),
                "risk_level": "CRITICAL",
            },
            "ck_order_risk_predictions_"
            "valid_delay_probability",
        ),
        (
            {
                "decision_threshold": Decimal("0"),
            },
            "ck_order_risk_predictions_"
            "valid_decision_threshold",
        ),
        (
            {
                "predicted_class": 0,
            },
            "ck_order_risk_predictions_"
            "valid_classification_decision",
        ),
        (
            {
                "risk_level": "LOW",
            },
            "ck_order_risk_predictions_"
            "valid_risk_classification",
        ),
        (
            {
                "model_artifact_sha256": "invalid_hash",
            },
            "ck_order_risk_predictions_"
            "valid_model_artifact_hash",
        ),
        (
            {
                "inference_latency_ms": Decimal("-5"),
            },
            "ck_order_risk_predictions_"
            "nonnegative_inference_latency",
        ),
    ],
    ids=[
        "invalid_probability",
        "invalid_threshold",
        "inconsistent_classification",
        "inconsistent_risk_level",
        "invalid_artifact_hash",
        "negative_inference_latency",
    ],
)
def test_invalid_prediction_rejected(
    db,
    snapshot,
    overrides,
    constraint_name,
):
    record = create_prediction(
        snapshot,
        **overrides,
    )

    assert_database_rejection(
        db,
        record,
        expected_constraint=constraint_name,
    )


# TEST 20 - Multiple predictions per snapshot

def test_multiple_predictions_per_snapshot(
    db, snapshot, prediction
):
    alternative = create_prediction(
        snapshot,
        model_name="logistic_regression",
        model_version="v2.0.0",
        model_artifact_sha256="b" * 64,
        delay_probability=Decimal("0.25"),
        decision_threshold=Decimal("0.50"),
        predicted_class=0,
        risk_level="LOW",
        inference_latency_ms=Decimal("4.250"),
    )

    db.add(alternative)
    db.flush()

    assert alternative.id != prediction.id

    assert (
        alternative.feature_snapshot_id
        == prediction.feature_snapshot_id
    )

    assert (
        alternative.model_artifact_sha256
        != prediction.model_artifact_sha256
    )

    assert alternative.is_predicted_delayed is False
    assert alternative.probability_percentage == 25.0