import argparse

from collections import Counter, defaultdict
from decimal import Decimal
from pprint import pprint
from time import perf_counter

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


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--profile",
        choices=("small", "medium", "full"),
        default="small",
    )

    args = parser.parse_args()

    started = perf_counter()

    # ----------------------------------------------
    # 1. Generate historical warehouse dataset
    # ----------------------------------------------

    config = get_config(args.profile)

    rng = RandomContext(config.seed)

    print("\n========== SIMULATION PROFILE ==========")

    print("Profile:", args.profile)

    print("Simulation start:", config.simulation_start)

    print("Simulation end:", config.simulation_end)

    print("Generating master data...")

    master = generate_master_data(
        config,
        rng,
    )

    print("Generating inbound operations...")

    inbound = generate_inbound_operations(
        config,
        master,
        rng,
    )

    print("Generating material batches...")

    batches = generate_material_batches(
        config,
        master,
        inbound,
        rng,
    )

    print("Generating handling units...")

    handling = generate_handling_units(
        config,
        master,
        inbound,
        batches,
    )

    generation_runtime = (
        perf_counter() - started
    )

    # ----------------------------------------------
    # 2. Enable integrated cycle counting
    # ----------------------------------------------

    print("\nRunning integrated warehouse simulation...")

    simulation = WarehouseSimulation(

        config,

        master,

        inbound,

        batches,

        handling,

        enable_cycle_counts=True,
    )

    simulation_started = perf_counter()

    summary = simulation.run()

    simulation_runtime = (
        perf_counter() - simulation_started
    )

    coordinator = simulation.cycle_count_coordinator

    registry = coordinator.registry

    ledger = simulation.ledger

    allocator = simulation.storage_allocator

    counts = coordinator.cycle_counts

    count_lines = coordinator.cycle_count_lines

    discrepancies = registry.records

    # ----------------------------------------------
    # 3. Operational summary
    # ----------------------------------------------

    print("\n========== SIMULATION SUMMARY ==========")

    pprint(summary, sort_dicts=False)

    print("\n========== COUNT TYPES ==========")

    pprint(dict(Counter(

        row["count_type"]

        for row in counts.values()

    )))

    print("\n========== COUNTS BY WAREHOUSE ==========")

    pprint(dict(Counter(

        row["warehouse_code"]

        for row in counts.values()

    )))

    print("\n========== DISCREPANCY STATUSES ==========")

    pprint(dict(Counter(

        row["status"]

        for row in discrepancies.values()

    )))

    print("\n========== DISCREPANCY SEVERITIES ==========")

    pprint(dict(Counter(

        row["severity"]

        for row in discrepancies.values()

    )))

    print("\n========== CONFIRMED ROOT CAUSES ==========")

    pprint(dict(Counter(

        row["root_cause_code"]

        for row in discrepancies.values()

        if row["status"] == "RESOLVED"

    )))

    print("\n========== DEFERRED CASES ==========")

    pprint(dict(Counter(

        coordinator.deferred_cases.values()

    )))

    # ----------------------------------------------
    # 4. Adjustment movement statistics
    # ----------------------------------------------

    adjustment_movements = [

        movement

        for movement in ledger.movements

        if movement["movement_type"] in (

            "ADJUSTMENT_IN",

            "ADJUSTMENT_OUT",
        )
    ]

    movement_lookup = {

        movement["movement_reference"]: movement

        for movement in ledger.movements
    }

    print("\n========== ADJUSTMENT STATISTICS ==========")

    print(

        "Adjustment movements:",

        len(adjustment_movements),
    )

    pprint(dict(Counter(

        movement["movement_type"]

        for movement in adjustment_movements

    )))

    print(

        "Successful adjustment results:",

        sum(

            result.success

            for result

            in coordinator.adjustment_results.values()
        ),
    )

    print(

        "Deferred adjustment results:",

        sum(

            not result.success

            for result

            in coordinator.adjustment_results.values()
        ),
    )

    # ----------------------------------------------
    # 5. Independent stock movement reconciliation
    # ----------------------------------------------

    reconstructed = defaultdict(Decimal)

    for movement in ledger.movements:

        source = movement["source_inventory_key"]

        destination = movement[
            "destination_inventory_key"
        ]

        quantity = movement["quantity"]

        if source is not None:

            reconstructed[source] -= quantity

        if destination is not None:

            reconstructed[destination] += quantity

    # ----------------------------------------------
    # 6. Independent storage occupancy calculation
    # ----------------------------------------------

    expected_weight = defaultdict(Decimal)

    expected_volume = defaultdict(Decimal)

    expected_slots = defaultdict(int)

    for code, demand in allocator.allocations.values():

        expected_weight[code] += demand.gross_weight_kg

        expected_volume[code] += demand.volume_m3

        expected_slots[code] += demand.storage_slots

    # ----------------------------------------------
    # 7. Inventory quantity per handling unit
    # ----------------------------------------------

    hu_quantities = defaultdict(Decimal)

    for position in ledger.positions.values():

        if position.key.lpn is not None:

            hu_quantities[
                position.key.lpn
            ] += position.on_hand_quantity

    # ----------------------------------------------
    # 8. Independent operational validation
    # ----------------------------------------------

    checks = {}

    checks["Ledger balances valid"] = (
        ledger.validate_balances()
    )

    checks["Independent movement reconciliation"] = (

        all(

            reconstructed[key]
            == position.on_hand_quantity

            for key, position

            in ledger.positions.items()
        )

        and set(reconstructed).issubset(
            ledger.positions
        )
    )

    checks["Storage capacity valid"] = (
        allocator.validate_capacity()
    )

    checks["Independent storage reconciliation"] = (

        all(

            occupied.used_weight_kg
            == expected_weight[code]

            and occupied.used_volume_m3
            == expected_volume[code]

            and occupied.used_slots
            == expected_slots[code]

            for code, occupied

            in allocator.occupancy.items()
        )
    )

    checks["Allocated HU quantities reconcile"] = (

        all(

            hu_quantities[lpn] == demand.quantity

            for lpn, (_, demand)

            in allocator.allocations.items()
        )
    )

    checks["Discrepancy registry valid"] = (
        registry.validate_state()
    )

    checks["All count lines reference valid headers"] = (

        all(

            row["count_reference"] in counts

            for row in count_lines.values()
        )
    )

    checks["All count lines reference valid inventory"] = (

        all(

            row["inventory_key"] in ledger.positions

            for row in count_lines.values()
        )
    )

    checks["Count line quantities nonnegative"] = (

        all(

            row["expected_quantity"] >= ZERO

            and row["counted_quantity"] >= ZERO

            for row in count_lines.values()
        )
    )

    checks["Count chronology valid"] = (

        all(

            counts[row["count_reference"]]["scheduled_at"]

            <= counts[row["count_reference"]]["started_at"]

            <= row["snapshot_at"]

            <= row["counted_at"]

            <= counts[row["count_reference"]]["completed_at"]

            for row in count_lines.values()
        )
    )

    checks["All discrepancies reference valid count lines"] = (

        all(

            row["cycle_count_line_key"] in count_lines

            for row in discrepancies.values()
        )
    )

    checks["Discrepancy variances reconcile"] = (

        all(

            row["variance_quantity"]

            == (

                count_lines[
                    row["cycle_count_line_key"]
                ]["counted_quantity"]

                - count_lines[
                    row["cycle_count_line_key"]
                ]["expected_quantity"]
            )

            and row["variance_quantity"] != ZERO

            for row in discrepancies.values()
        )
    )

    checks["Resolved discrepancies have complete audit"] = (

        all(

            row["resolved_at"] is not None

            and row["resolved_by_worker_code"] is not None

            and row["root_cause_code"] is not None

            and bool(row["resolution_notes"])

            for row in discrepancies.values()

            if row["status"] == "RESOLVED"
        )
    )

    checks["Counting errors have no adjustment"] = (

        all(

            row["adjustment_movement_reference"] is None

            for row in discrepancies.values()

            if row["root_cause_code"] == "COUNTING_ERROR"
        )
    )

    checks["Adjustment references valid"] = (

        all(

            row["adjustment_movement_reference"]

            in movement_lookup

            for row in discrepancies.values()

            if row["adjustment_movement_reference"]
            is not None
        )
    )

    checks["Adjustment movements traceable"] = (

        all(

            movement["reference_number"]

            in discrepancies

            and discrepancies[
                movement["reference_number"]
            ]["adjustment_movement_reference"]

            == movement["movement_reference"]

            for movement in adjustment_movements
        )
    )

    checks["No future count records"] = (

        all(

            config.simulation_start

            <= row["completed_at"]

            < config.simulation_end

            for row in counts.values()
        )
    )

    checks["No future discrepancy updates"] = (

        all(

            config.simulation_start

            <= row["detected_at"]

            <= row["updated_at"]

            < config.simulation_end

            for row in discrepancies.values()
        )
    )

    checks["Hidden physical truth not exposed"] = (

        all(

            "latent_root_cause" not in row

            and "actual_physical_quantity" not in row

            for row in discrepancies.values()
        )
    )

    checks["Active physical quantities retained"] = (

        all(

            key in registry.physical_quantities

            for key in registry.active_by_position
        )
    )

    # ----------------------------------------------
    # 9. Report validation results
    # ----------------------------------------------

    print("\n========== VALIDATION ==========")

    for name, passed in checks.items():

        print(f"{name}: {passed}")

    print(

        "\nValidation checks passed:",

        f"{sum(checks.values())}/{len(checks)}",
    )

    # ----------------------------------------------
    # 10. Runtime statistics
    # ----------------------------------------------

    print("\n========== PERFORMANCE ==========")

    print(

        "Dataset generation seconds:",

        round(generation_runtime, 3),
    )

    print(

        "Event simulation seconds:",

        round(simulation_runtime, 3),
    )

    print(

        "Total runtime seconds:",

        round(perf_counter() - started, 3),
    )

    if not all(checks.values()):

        raise RuntimeError(
            "Integrated cycle counting validation failed"
        )


if __name__ == "__main__":

    main()