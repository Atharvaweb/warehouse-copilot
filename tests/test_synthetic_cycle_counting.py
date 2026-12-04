from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from scripts.synthetic.ledger import (
    StockLedger,
    InventoryPositionKey,
)

from scripts.synthetic.events import (
    EventScheduler,
)

from scripts.synthetic.cycle_counting import (
    classify_inventory_abc,
    calculate_movement_frequency,
    get_countable_positions,
    select_cycle_count_candidates,
    schedule_cycle_count_events,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

AS_OF = START + timedelta(days=200)

WAREHOUSE = "TEST-WH-001"

WORKER = "TEST-WRK-001"


# --------------------------------------------------
# Reusable test environment
# --------------------------------------------------

def make_location(
    code,
    warehouse=WAREHOUSE,
    pickable=True,
    blocked=False,
):

    return {

        "location_code": code,

        "warehouse_code": warehouse,

        "zone_code": "GEN",

        "is_active": True,

        "is_blocked": blocked,

        "is_pickable": pickable,
    }


@pytest.fixture
def environment():

    ledger = StockLedger()

    locations = {

        "GEN-001": make_location(
            "GEN-001"
        ),

        "GEN-002": make_location(
            "GEN-002"
        ),

        "OTHER-WH": make_location(
            "OTHER-WH",
            warehouse="TEST-WH-002",
        ),
    }

    keys = {}

    for index in range(1, 11):

        sku = f"TEST-SKU-{index:03d}"

        key = InventoryPositionKey(

            sku=sku,

            location_code="GEN-001",

            batch_number=f"BATCH-{index:03d}",

            lpn=f"HU-{index:03d}",

            stock_status="AVAILABLE",
        )

        ledger.move(

            movement_type="RECEIPT",

            sku=sku,

            quantity=D("100"),

            performed_by_worker_code=WORKER,

            performed_at=START,

            destination=key,

            goods_receipt_line_key=(
                "TEST-GRN",
                index,
            ),
        )

        keys[sku] = key

    return ledger, locations, keys


def classify(environment):

    ledger, locations, _ = environment

    return classify_inventory_abc(
        ledger,
        locations,
        WAREHOUSE,
        AS_OF,
    )


# TEST 01 - ABC class distribution

def test_abc_distribution(environment):

    classifications = classify(
        environment
    )

    counts = Counter(

        row.abc_class

        for row in classifications.values()
    )

    assert counts == {
        "A": 2,
        "B": 3,
        "C": 5,
    }


# TEST 02 - Count frequency and priority

def test_count_intervals(environment):

    classifications = classify(
        environment
    )

    expected = {
        "A": (30, "HIGH"),
        "B": (90, "NORMAL"),
        "C": (180, "LOW"),
    }

    for row in classifications.values():

        assert (

            row.count_interval_days,

            row.priority,

        ) == expected[row.abc_class]


# TEST 03 - Deterministic ranking

def test_deterministic_ranking(environment):

    first = classify(environment)

    second = classify(environment)

    assert first == second

    assert first[
        "TEST-SKU-001"
    ].abc_class == "A"


# TEST 04 - Historical movement lookback

def test_movement_lookback(environment):

    ledger, locations, _ = environment

    frequencies = calculate_movement_frequency(
        ledger,
        locations,
        WAREHOUSE,
        AS_OF,
    )

    # Initial receipts occurred 200 days ago,
    # outside the 90-day lookback window.

    assert sum(
        frequencies.values()
    ) == 0


# TEST 05 - Frequent movements affect ranking

def test_movement_based_ranking(environment):

    ledger, locations, keys = environment

    sku = "TEST-SKU-010"

    key = keys[sku]

    ledger.move(

        movement_type="RETURN",

        sku=sku,

        quantity=D("10"),

        performed_by_worker_code=WORKER,

        performed_at=(
            AS_OF - timedelta(days=1)
        ),

        destination=key,
    )

    classifications = classify(
        environment
    )

    assert classifications[
        sku
    ].abc_class == "A"

    assert classifications[
        sku
    ].movement_count == 1


# TEST 06 - Internal movements counted once

def test_internal_movement_counted_once(
    environment,
):

    ledger, locations, keys = environment

    source = keys["TEST-SKU-001"]

    destination = InventoryPositionKey(

        sku=source.sku,

        location_code="GEN-002",

        batch_number=source.batch_number,

        lpn=source.lpn,

        stock_status="AVAILABLE",
    )

    ledger.move(

        movement_type="TRANSFER",

        sku=source.sku,

        quantity=D("100"),

        performed_by_worker_code=WORKER,

        performed_at=(
            AS_OF - timedelta(days=1)
        ),

        source=source,

        destination=destination,
    )

    frequencies = calculate_movement_frequency(
        ledger,
        locations,
        WAREHOUSE,
        AS_OF,
    )

    assert frequencies[source.sku] == 1


# TEST 07 - Future ledger movements rejected

def test_future_movements_rejected(
    environment,
):

    ledger, locations, _ = environment

    with pytest.raises(
        ValueError,
        match="after snapshot time",
    ):

        classify_inventory_abc(

            ledger,

            locations,

            WAREHOUSE,

            START - timedelta(days=1),
        )


# TEST 08 - Warehouse isolation

def test_warehouse_isolation(environment):

    ledger, locations, _ = environment

    classifications = classify_inventory_abc(

        ledger,

        locations,

        "TEST-WH-002",

        AS_OF,
    )

    assert classifications == {}


# TEST 09 - Blocked inventory excluded

def test_blocked_location_excluded(
    environment,
):

    ledger, locations, _ = environment

    locations["GEN-001"][
        "is_blocked"
    ] = True

    assert get_countable_positions(

        ledger,

        locations,

        WAREHOUSE,

        AS_OF,

    ) == []


# TEST 10 - Non-pickable inventory excluded

def test_non_pickable_excluded(
    environment,
):

    ledger, locations, _ = environment

    locations["GEN-001"][
        "is_pickable"
    ] = False

    assert classify(environment) == {}


# TEST 11 - Zero balance excluded

def test_zero_balance_excluded(environment):

    ledger, locations, keys = environment

    key = keys["TEST-SKU-001"]

    ledger.move(

        movement_type="DISPATCH",

        sku=key.sku,

        quantity=D("100"),

        performed_by_worker_code=WORKER,

        performed_at=(
            AS_OF - timedelta(days=1)
        ),

        source=key,
    )

    assert key.sku not in classify(
        environment
    )


# TEST 12 - Restricted stock excluded

def test_quality_hold_excluded(
    environment,
):

    ledger, locations, keys = environment

    source = keys["TEST-SKU-001"]

    held = InventoryPositionKey(

        sku=source.sku,

        location_code=source.location_code,

        batch_number=source.batch_number,

        lpn=source.lpn,

        stock_status="QUALITY_HOLD",
    )

    ledger.move(

        movement_type="QUALITY_HOLD",

        sku=source.sku,

        quantity=D("100"),

        performed_by_worker_code=WORKER,

        performed_at=(
            AS_OF - timedelta(days=1)
        ),

        source=source,

        destination=held,

        reason_code="TEST_HOLD",
    )

    assert source.sku not in classify(
        environment
    )


# TEST 13 - Due inventory selection

def test_due_candidates(environment):

    ledger, locations, _ = environment

    candidates = select_cycle_count_candidates(

        ledger,

        locations,

        WAREHOUSE,

        AS_OF,
    )

    assert len(candidates) == 10

    assert all(

        row.expected_quantity == D("100")

        for row in candidates
    )


# TEST 14 - Recently counted stock excluded

def test_recent_count_excluded(
    environment,
):

    ledger, locations, keys = environment

    key = keys["TEST-SKU-001"]

    ledger.positions[key].last_counted_at = (
        AS_OF - timedelta(days=1)
    )

    candidates = select_cycle_count_candidates(

        ledger,

        locations,

        WAREHOUSE,

        AS_OF,
    )

    assert all(

        row.inventory_key != key

        for row in candidates
    )


# TEST 15 - Daily workload limit

def test_daily_count_limit(environment):

    ledger, locations, _ = environment

    candidates = select_cycle_count_candidates(

        ledger,

        locations,

        WAREHOUSE,

        AS_OF,

        max_lines=2,
    )

    assert len(candidates) == 2

    assert all(

        row.abc_class == "A"

        for row in candidates
    )


# TEST 16 - Future count timestamps rejected

def test_future_count_rejected(
    environment,
):

    ledger, locations, keys = environment

    key = keys["TEST-SKU-001"]

    ledger.positions[key].last_counted_at = (
        AS_OF + timedelta(days=1)
    )

    with pytest.raises(
        ValueError,
        match="Future cycle count",
    ):

        select_cycle_count_candidates(

            ledger,

            locations,

            WAREHOUSE,

            AS_OF,
        )


# TEST 17 - Weekday event scheduling

def test_weekday_schedule():

    scheduler = EventScheduler(

        START,

        START + timedelta(days=14),
    )

    master = {
        "warehouses": [
            {
                "warehouse_code": WAREHOUSE
            },
            {
                "warehouse_code": "TEST-WH-002"
            },
        ],
    }

    count = schedule_cycle_count_events(
        scheduler,
        master,
    )

    assert count == 20

    assert scheduler.pending_count == 20

    assert all(

        event.event_type == "CYCLE_COUNT"

        and event.scheduled_at.weekday() < 5

        and event.scheduled_at.hour == 8

        for event in scheduler.queue
    )


# TEST 18 - Historical cutoff protection

def test_schedule_cutoff():

    scheduler = EventScheduler(

        START,

        START + timedelta(days=7),
    )

    master = {
        "warehouses": [
            {
                "warehouse_code": WAREHOUSE
            },
        ],
    }

    schedule_cycle_count_events(
        scheduler,
        master,
    )

    assert all(

        scheduler.simulation_start

        <= event.scheduled_at

        < scheduler.simulation_end

        for event in scheduler.queue
    )


# TEST 19 - Invalid workload limit

def test_invalid_count_limit(environment):

    ledger, locations, _ = environment

    with pytest.raises(
        ValueError,
        match="Maximum count lines",
    ):

        select_cycle_count_candidates(

            ledger,

            locations,

            WAREHOUSE,

            AS_OF,

            max_lines=0,
        )


# TEST 20 - Invalid historical lookback

def test_invalid_lookback(environment):

    ledger, locations, _ = environment

    with pytest.raises(
        ValueError,
        match="Lookback days",
    ):

        calculate_movement_frequency(

            ledger,

            locations,

            WAREHOUSE,

            AS_OF,

            lookback_days=0,
        )