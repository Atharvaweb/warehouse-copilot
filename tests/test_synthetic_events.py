from datetime import datetime, timedelta, timezone

import pytest

from scripts.synthetic.events import (
    EventScheduler,
    schedule_inbound_events,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

END = START + timedelta(days=30)


@pytest.fixture
def scheduler():

    return EventScheduler(START, END)


# TEST 01 - Chronological event ordering

def test_chronological_order(scheduler):

    results = []

    scheduler.register_handler(
        "RECEIPT",
        lambda event, _: results.append(
            event.payload["id"]
        ),
    )

    for hour in (3, 1, 2):

        scheduler.schedule(
            "RECEIPT",
            START + timedelta(hours=hour),
            {"id": hour},
        )

    assert scheduler.run() == 3

    assert results == [1, 2, 3]


# TEST 02 - Same-time priority ordering

def test_priority_order(scheduler):

    results = []

    def handler(event, _):

        results.append(event.event_type)

    for event_type in (
        "PUTAWAY",
        "INSPECTION",
        "RECEIPT",
    ):

        scheduler.register_handler(
            event_type,
            handler,
        )

        scheduler.schedule(
            event_type,
            START,
            {},
        )

    scheduler.run()

    assert results == [
        "RECEIPT",
        "INSPECTION",
        "PUTAWAY",
    ]


# TEST 03 - Stable ordering for equal priorities

def test_stable_sequence(scheduler):

    results = []

    scheduler.register_handler(
        "RECEIPT",
        lambda event, _: results.append(
            event.payload["id"]
        ),
    )

    for value in (3, 1, 2):

        scheduler.schedule(
            "RECEIPT",
            START,
            {"id": value},
        )

    scheduler.run()

    assert results == [3, 1, 2]


# TEST 04 - Dynamic event scheduling

def test_dynamic_scheduling(scheduler):

    results = []

    def receipt_handler(event, engine):

        results.append("RECEIPT")

        engine.schedule(
            "INSPECTION",
            event.scheduled_at
            + timedelta(hours=1),
            {},
        )

    scheduler.register_handler(
        "RECEIPT",
        receipt_handler,
    )

    scheduler.register_handler(
        "INSPECTION",
        lambda event, _: results.append(
            "INSPECTION"
        ),
    )

    scheduler.schedule(
        "RECEIPT",
        START,
        {},
    )

    assert scheduler.run() == 2

    assert results == [
        "RECEIPT",
        "INSPECTION",
    ]


# TEST 05 - Past events rejected

def test_past_event_rejected(scheduler):

    with pytest.raises(
        ValueError,
        match="in the past",
    ):

        scheduler.schedule(
            "RECEIPT",
            START - timedelta(seconds=1),
            {},
        )


# TEST 06 - Historical cutoff enforced

def test_cutoff_enforced(scheduler):

    result = scheduler.schedule(
        "RECEIPT",
        END,
        {},
    )

    assert result is None

    assert scheduler.pending_count == 0

    assert scheduler.excluded_counts[
        "RECEIPT"
    ] == 1


# TEST 07 - Unknown event type rejected

def test_unknown_event_type(scheduler):

    with pytest.raises(
        ValueError,
        match="Unknown event type",
    ):

        scheduler.schedule(
            "INVALID_EVENT",
            START,
            {},
        )


# TEST 08 - Timezone requirement

def test_naive_timestamp_rejected(scheduler):

    with pytest.raises(
        ValueError,
        match="timezone-aware",
    ):

        scheduler.schedule(
            "RECEIPT",
            START.replace(tzinfo=None),
            {},
        )


# TEST 09 - Missing handler protection

def test_missing_handler(scheduler):

    scheduler.schedule(
        "RECEIPT",
        START,
        {},
    )

    with pytest.raises(
        RuntimeError,
        match="No handler registered",
    ):

        scheduler.run()

    assert scheduler.pending_count == 1


# TEST 10 - Handler failure protection

def test_handler_failure_stops_scheduler(
    scheduler,
):

    def failing_handler(event, engine):

        raise ValueError("Simulated failure")

    scheduler.register_handler(
        "RECEIPT",
        failing_handler,
    )

    scheduler.schedule(
        "RECEIPT",
        START,
        {},
    )

    scheduler.schedule(
        "RECEIPT",
        START + timedelta(hours=1),
        {},
    )

    with pytest.raises(
        ValueError,
        match="Simulated failure",
    ):

        scheduler.run()

    assert scheduler.failed_event is not None

    assert scheduler.pending_count == 1

    assert sum(
        scheduler.processed_counts.values()
    ) == 0

    with pytest.raises(
        RuntimeError,
        match="failed state",
    ):

        scheduler.run()


# TEST 11 - Prevent priority regression

def test_same_time_priority_regression(
    scheduler,
):

    def inspection_handler(event, engine):

        engine.schedule(
            "RECEIPT",
            event.scheduled_at,
            {},
        )

    scheduler.register_handler(
        "INSPECTION",
        inspection_handler,
    )

    scheduler.schedule(
        "INSPECTION",
        START,
        {},
    )

    with pytest.raises(
        ValueError,
        match="priority regression",
    ):

        scheduler.run()


# TEST 12 - Inbound event mapping

def test_inbound_event_mapping(scheduler):

    data = {
        "goods_receipts": [
            {
                "grn_number": "GRN-001",
                "status": "POSTED",
                "received_at": START,
                "posted_at": (
                    START + timedelta(hours=2)
                ),
            }
        ],

        "goods_receipt_lines": [
            {
                "grn_number": "GRN-001",
                "line_number": 1,
                "inspected_at": (
                    START + timedelta(hours=1)
                ),
            }
        ],
    }

    counts = schedule_inbound_events(
        scheduler,
        data,
    )

    assert counts == {
        "RECEIPT": 1,
        "RECEIPT_POSTING": 1,
        "INSPECTION": 1,
    }

    assert scheduler.pending_count == 3


# TEST 13 - Pending inspections not invented

def test_pending_inspection(scheduler):

    data = {
        "goods_receipts": [
            {
                "grn_number": "GRN-001",
                "status": "UNDER_INSPECTION",
                "received_at": START,
                "posted_at": None,
            }
        ],

        "goods_receipt_lines": [
            {
                "grn_number": "GRN-001",
                "line_number": 1,
                "inspected_at": None,
            }
        ],
    }

    counts = schedule_inbound_events(
        scheduler,
        data,
    )

    assert counts == {
        "RECEIPT": 1,
    }

    assert scheduler.pending_count == 1


# TEST 14 - Reject invalid inspection chronology

def test_inspection_before_receipt(scheduler):

    data = {
        "goods_receipts": [
            {
                "grn_number": "GRN-001",
                "status": "UNDER_INSPECTION",
                "received_at": (
                    START + timedelta(hours=2)
                ),
                "posted_at": None,
            }
        ],

        "goods_receipt_lines": [
            {
                "grn_number": "GRN-001",
                "line_number": 1,
                "inspected_at": START,
            }
        ],
    }

    with pytest.raises(
        ValueError,
        match="Inspection precedes",
    ):

        schedule_inbound_events(
            scheduler,
            data,
        )