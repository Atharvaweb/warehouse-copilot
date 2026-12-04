from collections import Counter, defaultdict
from dataclasses import replace
from decimal import Decimal
from random import Random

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

from scripts.synthetic.discrepancies import (
    simulate_physical_count,
    classify_discrepancy_severity,
)

from scripts.synthetic.count_execution import (
    get_quantity_increment,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Reusable historical dataset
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
def integrated(dataset):

    simulation = WarehouseSimulation(
        *dataset,
        enable_cycle_counts=True,
    )

    summary = simulation.run()

    return simulation, summary


# TEST 01 - Enabled simulation completes

def test_enabled_simulation(integrated):

    simulation, summary = integrated

    assert simulation.cycle_count_coordinator is not None

    assert summary["cycle_counting"] is not None

    assert not summary["scheduler"]["failed"]

    assert summary["scheduler"]["pending_events"] == 0


# TEST 02 - Scheduled counting events execute

def test_count_event_execution(integrated):

    _, summary = integrated

    scheduled = summary[
        "scheduled_cycle_count_events"
    ]

    processed = summary["scheduler"][
        "processed_by_type"
    ]["CYCLE_COUNT"]

    assert scheduled == processed

    assert scheduled == 64


# TEST 03 - Routine counting sessions reconcile

def test_routine_session_reconciliation(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    metrics = coordinator.metrics

    assert metrics["count_sessions_attempted"] == (

        metrics["routine_counts_completed"]

        + metrics["empty_count_sessions"]

        + metrics["sessions_without_stock_worker"]
    )

    assert metrics["routine_counts_completed"] > 0


# TEST 04 - Daily workload limit

def test_daily_count_limit(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    line_counts = Counter(

        row["count_reference"]

        for row in coordinator.cycle_count_lines.values()
    )

    for reference, header in (
        coordinator.cycle_counts.items()
    ):

        if header["count_type"] == "ROUTINE":

            assert (
                1 <= line_counts[reference]
                <= coordinator.daily_count_limit
            )


# TEST 05 - Unique inventory per counting session

def test_unique_count_positions(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    identities = [

        (
            row["count_reference"],
            row["inventory_key"],
        )

        for row in coordinator.cycle_count_lines.values()
    ]

    assert len(identities) == len(set(identities))


# TEST 06 - Count references valid

def test_count_references(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    for line_key, row in (
        coordinator.cycle_count_lines.items()
    ):

        assert row["count_reference"] in (
            coordinator.cycle_counts
        )

        assert row["inventory_key"] in (
            simulation.ledger.positions
        )

        assert line_key == (

            row["count_reference"],

            row["line_number"],
        )


# TEST 07 - Count chronology and historical cutoff

def test_count_chronology(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    for row in coordinator.cycle_count_lines.values():

        header = coordinator.cycle_counts[
            row["count_reference"]
        ]

        assert (

            simulation.config.simulation_start

            <= header["scheduled_at"]

            <= header["started_at"]

            <= row["snapshot_at"]

            <= row["counted_at"]

            <= header["completed_at"]

            < simulation.config.simulation_end
        )


# TEST 08 - Stock control worker assignment

def test_count_worker_authority(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    for header in coordinator.cycle_counts.values():

        worker = simulation.workers[
            header["assigned_worker_code"]
        ]

        assert worker["is_active"]

        assert worker["department"] == "STOCK_CONTROL"

        assert worker["warehouse_code"] == (
            header["warehouse_code"]
        )


# TEST 09 - Discrepancy variance reconciliation

def test_discrepancy_variances(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    assert coordinator.registry.records

    for row in coordinator.registry.records.values():

        line = coordinator.cycle_count_lines[
            row["cycle_count_line_key"]
        ]

        assert row["variance_quantity"] == (

            line["counted_quantity"]

            - line["expected_quantity"]
        )

        assert row["variance_quantity"] != ZERO


# TEST 10 - Recount evidence retained

def test_recount_records(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    assert coordinator.investigation_results

    for reference, result in (
        coordinator.investigation_results.items()
    ):

        line = result.recount_line

        header = coordinator.cycle_counts[
            line["count_reference"]
        ]

        discrepancy = coordinator.registry.records[
            reference
        ]

        assert header["count_type"] == "RECOUNT"

        assert discrepancy["detected_at"] <= (
            line["counted_at"]
        )

        assert (
            line["count_reference"],
            line["line_number"],
        ) in coordinator.cycle_count_lines


# TEST 11 - Adjustment movements traceable

def test_adjustment_traceability(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    movements = {

        row["movement_reference"]: row

        for row in simulation.ledger.movements

        if row["movement_type"] in (
            "ADJUSTMENT_IN",
            "ADJUSTMENT_OUT",
        )
    }

    assert movements

    for reference, result in (
        coordinator.adjustment_results.items()
    ):

        if not result.success:
            continue

        row = coordinator.registry.records[reference]

        movement = movements[
            row["adjustment_movement_reference"]
        ]

        assert row["status"] == "RESOLVED"

        assert movement["reference_number"] == reference

        assert movement["reference_type"] == (
            "STOCK_DISCREPANCY"
        )

        assert movement["performed_at"] == row["resolved_at"]


# TEST 12 - Adjustment approval authority

def test_adjustment_authority(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    for row in coordinator.registry.records.values():

        if row["adjustment_movement_reference"] is None:
            continue

        worker = simulation.workers[
            row["resolved_by_worker_code"]
        ]

        assert worker["is_active"]

        assert worker["department"] == "MANAGEMENT"

        assert worker["job_role"] in (
            "Operations Manager",
            "Warehouse Supervisor",
        )

        assert worker["worker_code"] != (
            row["assigned_worker_code"]
        )

        key = coordinator.registry.positions_by_reference[
            row["discrepancy_reference"]
        ]

        assert worker["warehouse_code"] == (
            simulation.locations[key.location_code][
                "warehouse_code"
            ]
        )

        if row["severity"] == "CRITICAL":

            assert worker["job_role"] == "Operations Manager"


# TEST 13 - Deferred adjustments retain physical state

def test_deferred_adjustments(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    deferred = [

        (reference, result)

        for reference, result

        in coordinator.adjustment_results.items()

        if not result.success
    ]

    assert deferred

    for reference, result in deferred:

        key = coordinator.registry.positions_by_reference[
            reference
        ]

        row = coordinator.registry.records[reference]

        assert row["status"] == "AWAITING_APPROVAL"

        assert row["adjustment_movement_reference"] is None

        assert coordinator.registry.has_active_discrepancy(
            key
        )

        assert key in coordinator.registry.physical_quantities

        assert result.previous_quantity == result.new_quantity


# TEST 14 - Independent inventory reconciliation

def test_independent_ledger_reconciliation(integrated):

    simulation, _ = integrated

    reconstructed = defaultdict(Decimal)

    for movement in simulation.ledger.movements:

        source = movement["source_inventory_key"]

        destination = movement["destination_inventory_key"]

        quantity = movement["quantity"]

        if source is not None:
            reconstructed[source] -= quantity

        if destination is not None:
            reconstructed[destination] += quantity

    assert set(reconstructed).issubset(
        simulation.ledger.positions
    )

    for key, position in simulation.ledger.positions.items():

        assert reconstructed[key] == position.on_hand_quantity

        assert position.on_hand_quantity >= ZERO


# TEST 15 - Independent storage reconciliation

def test_independent_storage_reconciliation(integrated):

    simulation, _ = integrated

    allocator = simulation.storage_allocator

    weights = defaultdict(Decimal)

    volumes = defaultdict(Decimal)

    slots = defaultdict(int)

    for code, demand in allocator.allocations.values():

        weights[code] += demand.gross_weight_kg

        volumes[code] += demand.volume_m3

        slots[code] += demand.storage_slots

    for code, occupied in allocator.occupancy.items():

        assert occupied.used_weight_kg == weights[code]

        assert occupied.used_volume_m3 == volumes[code]

        assert occupied.used_slots == slots[code]

    assert allocator.validate_capacity()


# TEST 16 - HU quantities reconcile with storage

def test_handling_unit_quantity_reconciliation(integrated):

    simulation, _ = integrated

    quantities = defaultdict(Decimal)

    for position in simulation.ledger.positions.values():

        quantities[position.key.lpn] += (
            position.on_hand_quantity
        )

    for lpn, (_, demand) in (
        simulation.storage_allocator.allocations.items()
    ):

        assert quantities[lpn] == demand.quantity


# TEST 17 - Discrepancy registry consistency

def test_registry_consistency(integrated):

    simulation, _ = integrated

    registry = simulation.cycle_count_coordinator.registry

    assert registry.validate_state()

    assert len(registry.active_by_position) == len(
        registry.physical_quantities
    )


# TEST 18 - Hidden simulation truth remains separate

def test_hidden_truth_separation(integrated):

    simulation, _ = integrated

    coordinator = simulation.cycle_count_coordinator

    for row in coordinator.registry.records.values():

        assert "latent_root_cause" not in row

        assert "actual_physical_quantity" not in row

    for row in coordinator.cycle_count_lines.values():

        assert "latent_root_cause" not in row

        assert "actual_physical_quantity" not in row


# TEST 19 - Adjustment-triggered backlog retries

def test_capacity_triggered_retries(integrated):

    simulation, summary = integrated

    metrics = simulation.metrics

    assert metrics["putaway_retries_scheduled"] > 0

    assert metrics["putaway_retries"] == (
        metrics["putaway_retries_scheduled"]
    )

    assert summary["scheduler"]["processed_by_type"][
        "RETRY_PUTAWAY"
    ] == metrics["putaway_retries"]

    assert summary["putaway_attempts"] > (
        summary["unique_putaway_handling_units"]
    )

    assert not simulation.pending_retry_lpns


# TEST 20 - Disabled feature preserves old workflow

def test_disabled_cycle_counting(dataset):

    simulation = WarehouseSimulation(
        *dataset,
        enable_cycle_counts=False,
    )

    summary = simulation.run()

    assert simulation.cycle_count_coordinator is None

    assert summary["cycle_counting"] is None

    assert summary["scheduled_cycle_count_events"] == 0

    assert "CYCLE_COUNT" not in summary["scheduler"][
        "processed_by_type"
    ]


# TEST 21 - Deterministic integrated simulation

def test_integrated_reproducibility(dataset, integrated):

    original, original_summary = integrated

    repeated = WarehouseSimulation(
        *dataset,
        enable_cycle_counts=True,
    )

    repeated_summary = repeated.run()

    assert repeated_summary == original_summary

    assert repeated.ledger.movements == (
        original.ledger.movements
    )

    assert repeated.cycle_count_coordinator.registry.records == (
        original.cycle_count_coordinator.registry.records
    )


# TEST 22 - Controlled counting-error scenario

def test_counting_error_end_to_end(
    dataset,
    monkeypatch,
):

    # Force an observation error while keeping
    # actual physical inventory unchanged.

    def forced_counting_error(
        expected_quantity,
        rng,
        discrepancy_probability=0.06,
        quantity_increment=Decimal("1"),
        actual_physical_quantity=None,
    ):

        accurate = simulate_physical_count(

            expected_quantity=expected_quantity,

            rng=Random(42),

            discrepancy_probability=0,

            quantity_increment=quantity_increment,
        )

        counted = (
            accurate.expected_quantity
            + quantity_increment
        )

        variance = quantity_increment

        percentage = (

            variance

            / accurate.expected_quantity

            * Decimal("100")

        ).quantize(Decimal("0.01"))

        return replace(

            accurate,

            counted_quantity=counted,

            variance_quantity=variance,

            absolute_variance_pct=percentage,

            discrepancy_detected=True,

            discrepancy_type="EXCESS",

            severity=classify_discrepancy_severity(
                accurate.expected_quantity,
                counted,
            ),

            simulated_scenario="COUNTING_ERROR",

            latent_root_cause="COUNTING_ERROR",
        )

    monkeypatch.setattr(

        "scripts.synthetic.count_execution.simulate_physical_count",

        forced_counting_error,
    )

    simulation = WarehouseSimulation(

        *dataset,

        enable_cycle_counts=True,
    )

    simulation.run()

    coordinator = simulation.cycle_count_coordinator

    assert coordinator.metrics[
        "counting_errors_resolved"
    ] > 0

    assert coordinator.metrics[
        "adjustments_completed"
    ] == 0

    assert not any(

        row["movement_type"] in (
            "ADJUSTMENT_IN",
            "ADJUSTMENT_OUT",
        )

        for row in simulation.ledger.movements
    )

    for row in coordinator.registry.records.values():

        if row["status"] == "RESOLVED":

            assert row["root_cause_code"] == "COUNTING_ERROR"

            assert row["adjustment_movement_reference"] is None

    assert coordinator.registry.validate_state()

    assert simulation.ledger.validate_balances()

    assert simulation.storage_allocator.validate_capacity()