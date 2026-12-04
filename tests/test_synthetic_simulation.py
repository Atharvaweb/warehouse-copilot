from collections import Counter, defaultdict
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal

import pytest

from scripts.synthetic.config import get_config
from scripts.synthetic.randomness import RandomContext

from scripts.synthetic.master_data import (
    generate_master_data,
)

from scripts.synthetic.inbound import (
    generate_inbound_operations,
)

from scripts.synthetic.inventory import (
    generate_material_batches,
    generate_handling_units,
)

from scripts.synthetic.simulation import (
    WarehouseSimulation,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Reusable small-profile dataset
# --------------------------------------------------

@pytest.fixture(scope="module")
def dataset():

    config = get_config("small")

    rng = RandomContext(config.seed)

    master = generate_master_data(config, rng)

    inbound = generate_inbound_operations(
        config,
        master,
        rng,
    )

    batches = generate_material_batches(
        config,
        master,
        inbound,
        rng,
    )

    handling = generate_handling_units(
        config,
        master,
        inbound,
        batches,
    )

    return config, master, inbound, batches, handling


@pytest.fixture(scope="module")
def simulation(dataset):

    engine = WarehouseSimulation(*dataset)

    engine.run()

    return engine


@pytest.fixture
def fresh_simulation(dataset):

    return WarehouseSimulation(*dataset)


# TEST 01 - All receipts processed

def test_all_receipts_processed(
    simulation,
    dataset,
):

    _, _, inbound, _, _ = dataset

    expected = {
        row["grn_number"]

        for row in inbound["goods_receipts"]

        if row["status"] not in (
            "DRAFT",
            "CANCELLED",
        )
    }

    assert simulation.processed_receipts == expected


# TEST 02 - Physical receipt quantity reconciliation

def test_receipt_quantity_conservation(
    simulation,
    dataset,
):

    _, _, inbound, _, _ = dataset

    quantities = defaultdict(Decimal)

    for movement in simulation.ledger.movements:

        if movement["movement_type"] == "RECEIPT":

            quantities[
                movement["goods_receipt_line_key"]
            ] += movement["quantity"]

    for line in inbound["goods_receipt_lines"]:

        key = (
            line["grn_number"],
            line["line_number"],
        )

        assert quantities[key] == (
            line["received_quantity"]
        )


# TEST 03 - Complete ledger reconciliation

def test_ledger_balances(simulation):

    assert simulation.ledger.validate_balances()


# TEST 04 - Nonnegative inventory

def test_nonnegative_inventory(simulation):

    assert all(

        row.on_hand_quantity >= ZERO

        for row
        in simulation.ledger.positions.values()
    )


# TEST 05 - Repacking does not create stock

def test_repacking_quantity_conservation(
    simulation,
):

    for key, result in (
        simulation.repacking_results.items()
    ):

        assert sum(

            row.quantity

            for row in result.allocations

        ) == simulation.runtime_lines[
            key
        ].received_quantity


# TEST 06 - Pending inspections not repacked

def test_pending_inspections(simulation):

    for key, state in (
        simulation.runtime_lines.items()
    ):

        if not state.inspection_completed:

            assert key not in (
                simulation.repacking_results
            )

            assert state.accepted_quantity == ZERO

            assert state.hold_quantity == (
                state.received_quantity
            )


# TEST 07 - Storage capacity integrity

def test_storage_capacity(simulation):

    assert simulation.storage_allocator.validate_capacity()


# TEST 08 - Available stock exists

def test_available_stock_exists(simulation):

    assert any(

        position.key.stock_status == "AVAILABLE"

        and position.on_hand_quantity > ZERO

        for position
        in simulation.ledger.positions.values()
    )


# TEST 09 - Available stock only in usable locations

def test_available_stock_locations(simulation):

    for position in simulation.ledger.positions.values():

        if (
            position.key.stock_status != "AVAILABLE"

            or position.on_hand_quantity == ZERO
        ):

            continue

        location = simulation.locations[
            position.key.location_code
        ]

        assert location["is_active"]

        assert not location["is_blocked"]

        assert location["is_pickable"]

        assert location["zone_code"] in (
            "GEN",
            "HVY",
            "CBL",
        )


# TEST 10 - Release after quality and posting

def test_quality_release_chronology(simulation):

    for movement in simulation.ledger.movements:

        if movement["movement_type"] != "QUALITY_RELEASE":

            continue

        state = simulation.runtime_lines[
            movement["goods_receipt_line_key"]
        ]

        assert state.inspection_completed

        assert state.posted_at is not None

        assert (
            state.received_at
            <= state.inspected_at
            <= state.posted_at
            <= movement["performed_at"]
        )

        assert state.certificate_status in (
            "VERIFIED",
            "NOT_REQUIRED",
        )

        assert state.inspection_status in (
            "PASSED",
            "PARTIAL",
            "NOT_REQUIRED",
        )


# TEST 11 - Quarantined stock segregated

def test_quarantine_locations(simulation):

    for position in simulation.ledger.positions.values():

        if position.on_hand_quantity == ZERO:

            continue

        if position.key.stock_status in (
            "DAMAGED",
            "QUARANTINED",
            "EXPIRED",
        ):

            location = simulation.locations[
                position.key.location_code
            ]

            assert location["zone_code"] == "QTN"


# TEST 12 - One positive position per HU

def test_single_positive_position_per_hu(
    simulation,
):

    positions = Counter(

        row.key.lpn

        for row
        in simulation.ledger.positions.values()

        if row.on_hand_quantity > ZERO
    )

    assert set(positions) == set(
        simulation.handling_units
    )

    assert all(
        count == 1
        for count in positions.values()
    )


# TEST 13 - HU physical location integrity

def test_handling_unit_locations(simulation):

    for row in simulation.ledger.positions.values():

        if row.on_hand_quantity == ZERO:

            continue

        unit = simulation.handling_units[
            row.key.lpn
        ]

        assert unit["current_location_code"] == (
            row.key.location_code
        )


# TEST 14 - Backlog matches failed attempts

def test_backlog_matches_failures(simulation):

    failed = {

        lpn

        for lpn, result
        in simulation.putaway_results.items()

        if not result.success
    }

    assert failed == set(
        simulation.putaway_backlog
    )


# TEST 15 - Backlogged stock preserved

def test_backlogged_stock_preserved(simulation):

    for lpn, entry in (
        simulation.putaway_backlog.items()
    ):

        _, allocation = (
            simulation.putaway_allocations[lpn]
        )

        assert simulation.ledger.get_balance(
            allocation.inventory_key
        ) == entry["quantity"]

        assert allocation.inventory_key.stock_status == (
            "QUALITY_HOLD"
        )


# TEST 16 - Initial attempt history recorded

def test_initial_attempt_history(simulation):

    assert set(
        simulation.putaway_attempt_history
    ) == set(simulation.putaway_results)

    for lpn, attempts in (
        simulation.putaway_attempt_history.items()
    ):

        assert len(attempts) == 1

        assert attempts[-1] == (
            simulation.putaway_results[lpn]
        )


# TEST 17 - Storage and stock balances agree

def test_storage_inventory_consistency(
    simulation,
):

    positive = {

        position.key.lpn: position

        for position
        in simulation.ledger.positions.values()

        if position.on_hand_quantity > ZERO
    }

    for lpn, (
        location_code,
        demand,
    ) in simulation.storage_allocator.allocations.items():

        position = positive[lpn]

        assert position.key.location_code == (
            location_code
        )

        assert position.key.stock_status == (
            demand.stock_status
        )

        assert position.on_hand_quantity == (
            demand.quantity
        )


# TEST 18 - Historical cutoff respected

def test_historical_cutoff(simulation):

    assert all(

        simulation.config.simulation_start

        <= movement["performed_at"]

        < simulation.config.simulation_end

        for movement
        in simulation.ledger.movements
    )


# TEST 19 - Scheduler completion

def test_scheduler_completion(simulation):

    assert simulation.scheduler.pending_count == 0

    assert simulation.scheduler.failed_event is None


# TEST 20 - Deterministic operational simulation

def test_simulation_reproducibility(
    simulation,
    dataset,
):

    second = WarehouseSimulation(*dataset)

    second.run()

    assert second.ledger.movements == (
        simulation.ledger.movements
    )

    assert second.ledger.inventory_records() == (
        simulation.ledger.inventory_records()
    )

    assert second.handling_units == (
        simulation.handling_units
    )

    assert second.putaway_backlog == (
        simulation.putaway_backlog
    )


# TEST 21 - Prevent duplicate simulation execution

def test_duplicate_execution(fresh_simulation):

    fresh_simulation.run()

    with pytest.raises(
        RuntimeError,
        match="already started",
    ):

        fresh_simulation.run()


# --------------------------------------------------
# Backlog scheduling tests
# --------------------------------------------------

@pytest.fixture
def retry_environment(fresh_simulation):

    engine = fresh_simulation

    now = engine.config.simulation_start

    engine.putaway_backlog = {

        "HU-001": {
            "lpn": "HU-001",
            "warehouse_code": "WH-001",
            "reason": "INSUFFICIENT_STORAGE_CAPACITY",
            "first_attempt_at": now,
        },

        "HU-002": {
            "lpn": "HU-002",
            "warehouse_code": "WH-001",
            "reason": "INSUFFICIENT_STORAGE_CAPACITY",
            "first_attempt_at": now + timedelta(minutes=1),
        },

        "HU-003": {
            "lpn": "HU-003",
            "warehouse_code": "WH-002",
            "reason": "INSUFFICIENT_STORAGE_CAPACITY",
            "first_attempt_at": now,
        },

        "HU-004": {
            "lpn": "HU-004",
            "warehouse_code": "WH-001",
            "reason": "NO_COMPATIBLE_LOCATION",
            "first_attempt_at": now,
        },
    }

    return engine


# TEST 22 - Warehouse-specific retry scheduling

def test_warehouse_specific_retries(
    retry_environment,
):

    engine = retry_environment

    count = engine.schedule_backlog_retries(
        "WH-001",
        engine.config.simulation_start,
    )

    assert count == 2

    assert engine.pending_retry_lpns == {
        "HU-001",
        "HU-002",
    }


# TEST 23 - Retry FIFO priority

def test_retry_fifo(retry_environment):

    engine = retry_environment

    count = engine.schedule_backlog_retries(
        "WH-001",
        engine.config.simulation_start,
        max_retries=1,
    )

    assert count == 1

    assert engine.scheduler.queue[0].payload[
        "lpn"
    ] == "HU-001"


# TEST 24 - Duplicate retry prevention

def test_duplicate_retry_scheduling(
    retry_environment,
):

    engine = retry_environment

    first = engine.schedule_backlog_retries(
        "WH-001",
        engine.config.simulation_start,
    )

    second = engine.schedule_backlog_retries(
        "WH-001",
        engine.config.simulation_start,
    )

    assert first == 2

    assert second == 0

    assert engine.scheduler.pending_count == 2


# TEST 25 - Retry cutoff protection

def test_retry_cutoff(retry_environment):

    engine = retry_environment

    count = engine.schedule_backlog_retries(
        "WH-001",

        engine.config.simulation_end
        - timedelta(minutes=5),
    )

    assert count == 0

    assert engine.pending_retry_lpns == set()

    assert engine.scheduler.pending_count == 0


# TEST 26 - Retry scheduling preserves backlog

def test_retry_scheduling_preserves_backlog(
    retry_environment,
):

    engine = retry_environment

    before = deepcopy(
        engine.putaway_backlog
    )

    engine.schedule_backlog_retries(
        "WH-001",
        engine.config.simulation_start,
    )

    assert engine.putaway_backlog == before