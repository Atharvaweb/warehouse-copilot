from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts.synthetic.features import FeatureSnapshotEngine


@pytest.fixture
def feature_engine():

    requested = datetime(
        2026, 1, 1, 8,
        tzinfo=timezone.utc,
    )

    deadline = requested + timedelta(days=3)

    order = {
        "call_off_number": "TEST-ORDER",
        "requested_at": requested,
        "required_delivery_at": deadline,
        "status": "OPEN",
        "warehouse_code": "TEST-WH",
        "priority": "NORMAL",
    }

    ledger = SimpleNamespace(
        last_event_at=requested,
        movements=[],
    )

    scheduler = Mock()

    simulation = SimpleNamespace(
        ledger=ledger,
        scheduler=scheduler,
        locations={},
    )

    reservations = Mock()

    reservations.by_line = {}

    reservations.allocated_quantity.return_value = (
        Decimal("0")
    )

    reservations.get_candidate_positions.return_value = []

    outbound = SimpleNamespace(

        simulation=simulation,

        config=SimpleNamespace(
            simulation_end=deadline + timedelta(days=1),
            feature_version="v1",
        ),

        reservation_engine=reservations,

        picking_engine=Mock(),

        orders={
            "TEST-ORDER": order,
        },

        lines_by_order={
            "TEST-ORDER": [
                {
                    "line_number": 1,
                    "sku": "TEST-SKU",
                    "requested_quantity": Decimal("10"),
                    "cancelled_quantity": Decimal("0"),
                }
            ]
        },

        dispatched_by_line={
            ("TEST-ORDER", 1): Decimal("0"),
        },

        accepted_by_line={
            ("TEST-ORDER", 1): Decimal("0"),
        },
    )

    return FeatureSnapshotEngine(outbound)


def test_future_inventory_rejected(feature_engine):

    order = feature_engine.outbound.orders["TEST-ORDER"]

    snapshot_at = (
        order["requested_at"] + timedelta(hours=1)
    )

    feature_engine.ledger.last_event_at = (
        snapshot_at + timedelta(seconds=1)
    )

    with pytest.raises(
        ValueError,
        match="future inventory",
    ):

        feature_engine.capture(
            "TEST-ORDER",
            snapshot_at,
        )


def test_deadline_snapshot_rejected(feature_engine):

    order = feature_engine.outbound.orders["TEST-ORDER"]

    with pytest.raises(ValueError):

        feature_engine.capture(
            "TEST-ORDER",
            order["required_delivery_at"],
        )


def test_snapshot_immutability(feature_engine):

    order = feature_engine.outbound.orders["TEST-ORDER"]

    first_time = (
        order["requested_at"] + timedelta(hours=1)
    )

    first = feature_engine.capture(
        "TEST-ORDER",
        first_time,
    )

    assert first["stock_coverage_ratio"] == Decimal("0")

    # Simulate stock allocation occurring later.

    feature_engine.reservations.allocated_quantity.return_value = (
        Decimal("10")
    )

    second_time = first_time + timedelta(hours=1)

    feature_engine.ledger.last_event_at = second_time

    second = feature_engine.capture(
        "TEST-ORDER",
        second_time,
    )

    assert second["stock_coverage_ratio"] == Decimal("1")

    identity = (
        "TEST-ORDER",
        first_time,
        "v1",
    )

    stored = feature_engine.snapshots[identity]

    assert stored["stock_coverage_ratio"] == Decimal("0")

    # Editing the returned dictionary must not alter
    # the stored historical snapshot.

    first["stock_coverage_ratio"] = Decimal("1")

    assert stored["stock_coverage_ratio"] == Decimal("0")


def test_completed_order_skipped(feature_engine):

    order = feature_engine.outbound.orders["TEST-ORDER"]

    order["status"] = "DELIVERED"

    result = feature_engine.capture(
        "TEST-ORDER",
        order["requested_at"] + timedelta(hours=1),
    )

    assert result is None


def test_scheduled_snapshots_before_deadline(feature_engine):

    order = feature_engine.outbound.orders["TEST-ORDER"]

    feature_engine.schedule_order(order)

    calls = (
        feature_engine.simulation.scheduler
        .schedule.call_args_list
    )

    assert len(calls) == 3

    for call in calls:

        event_type, timestamp, payload = call.args

        assert event_type == "FEATURE_SNAPSHOT"

        assert (
            order["requested_at"]
            < timestamp
            < order["required_delivery_at"]
        )

        assert timestamp < feature_engine.config.simulation_end