import argparse

from collections import Counter, defaultdict
from decimal import Decimal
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


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--profile",
        choices=("small", "medium", "full"),
        default="small",
    )

    args = parser.parse_args()

    started = perf_counter()

    config = get_config(args.profile)

    rng = RandomContext(config.seed)

    print("Simulation profile:", config.profile)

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

    simulation = WarehouseSimulation(
        config=config,
        master_data=master,
        inbound_data=inbound,
        batch_result=batches,
        handling_result=handling,
    )

    print("Processing operational events...")

    event_started = perf_counter()

    summary = simulation.run()

    event_runtime = perf_counter() - event_started

    print("\n========== SIMULATION SUMMARY ==========")

    for key, value in summary.items():

        print(f"{key}: {value}")

    records = simulation.ledger.inventory_records()

    movements = simulation.ledger.movements

    print("\n========== INVENTORY VALIDATION ==========")

    print(
        "Inventory statuses:",
        dict(Counter(
            row["stock_status"]
            for row in records
        )),
    )

    print(
        "Movement types:",
        dict(Counter(
            row["movement_type"]
            for row in movements
        )),
    )

    print(
        "Runtime receipt lines:",
        len(simulation.runtime_lines),
    )

    print(
        "Completed inspections:",
        sum(
            state.inspection_completed
            for state in simulation.runtime_lines.values()
        ),
    )

    print(
        "Posted receipts:",
        len(simulation.posted_receipts),
    )

    # ----------------------------------------------
    # Independently verify physical receipts
    # ----------------------------------------------

    movement_quantities = defaultdict(Decimal)

    for movement in movements:

        if movement["movement_type"] == "RECEIPT":

            movement_quantities[
                movement["goods_receipt_line_key"]
            ] += movement["quantity"]

    expected_quantities = {

        (
            row["grn_number"],
            row["line_number"],
        ): row["received_quantity"]

        for row in inbound["goods_receipt_lines"]
    }

    print(
        "Receipt quantity conservation:",
        all(
            movement_quantities[key] == quantity
            for key, quantity
            in expected_quantities.items()
        ),
    )

        # ----------------------------------------------
    # Verify handling unit stock balances
    # including repacking lineage
    # ----------------------------------------------

    allocation_lookup = {

        row["lpn"]: row

        for allocations
        in handling.receipt_line_allocations.values()

        for row in allocations
    }

    balances_by_lpn = defaultdict(Decimal)

    for record in records:

        balances_by_lpn[
            record["lpn"]
        ] += record["on_hand_quantity"]

    # Map every handling unit back to the
    # original physical receipt handling unit.

    original_lpn_by_target = {

        lpn: lpn

        for lpn in allocation_lookup
    }

    for result in (
        simulation.repacking_results.values()
    ):

        for allocation in result.allocations:

            original_lpn_by_target[
                allocation.lpn
            ] = allocation.source_lpn

    balances_by_original_lpn = (
        defaultdict(Decimal)
    )

    for lpn, quantity in (
        balances_by_lpn.items()
    ):

        original_lpn = (
            original_lpn_by_target[lpn]
        )

        balances_by_original_lpn[
            original_lpn
        ] += quantity

    print(
        "Handling unit lineage balances valid:",

        set(balances_by_original_lpn)
        == set(allocation_lookup)

        and all(

            balances_by_original_lpn[lpn]
            == allocation["quantity"]

            for lpn, allocation
            in allocation_lookup.items()
        ),
    )

    print(
        "All inventory LPNs registered:",

        set(balances_by_lpn)
        == set(simulation.handling_units),
    )

    # ----------------------------------------------
    # Verify repacked inventory balances
    # ----------------------------------------------

    print(
        "Repacked inventory balances valid:",

        all(

            simulation.ledger.get_balance(
                allocation.inventory_key
            ) == allocation.quantity

            for result
            in simulation.repacking_results.values()

            for allocation
            in result.allocations
        ),
    )

    print(
        "Repacking quantity conservation:",

        all(

            sum(
                (
                    allocation.quantity

                    for allocation
                    in result.allocations
                ),
                Decimal("0.000"),
            )

            == simulation.runtime_lines[
                receipt_key
            ].received_quantity

            for receipt_key, result
            in simulation.repacking_results.items()
        ),
    )

    print(
        "Repacking quality dispositions valid:",

        all(

            all(

                sum(
                    (
                        allocation.quantity

                        for allocation
                        in result.allocations

                        if allocation.disposition
                        == disposition
                    ),
                    Decimal("0.000"),
                ) == expected

                for disposition, expected in (

                    (
                        "ACCEPTED",
                        simulation.runtime_lines[
                            receipt_key
                        ].accepted_quantity,
                    ),

                    (
                        "HELD",
                        simulation.runtime_lines[
                            receipt_key
                        ].hold_quantity,
                    ),

                    (
                        "REJECTED",
                        simulation.runtime_lines[
                            receipt_key
                        ].rejected_quantity,
                    ),
                )
            )

            for receipt_key, result
            in simulation.repacking_results.items()
        ),
    )

    # ----------------------------------------------
    # Verify repacking chronology and traceability
    # ----------------------------------------------

    print(
        "Repacking chronology valid:",

        all(

            movement["performed_at"]

            == simulation.runtime_lines[
                movement["goods_receipt_line_key"]
            ].inspected_at

            for movement in movements

            if movement["movement_type"]
            == "REPACK"
        ),
    )

    print(
        "Pending inspections not repacked:",

        all(

            state.inspection_completed

            or key not in (
                simulation.repacking_results
            )

            for key, state
            in simulation.runtime_lines.items()
        ),
    )

    print(
        "Completed inspections segregated:",

        set(simulation.repacking_results)

        == {

            key

            for key, state
            in simulation.runtime_lines.items()

            if state.inspection_completed
        },
    )

    print(
        "Repack movements match new HUs:",

        sum(

            movement["movement_type"]
            == "REPACK"

            for movement in movements
        )

        == len(simulation.handling_units)
        - len(handling.handling_units),
    )

    # ----------------------------------------------
    # Verify recalculated payload capacities
    # ----------------------------------------------

    print(
        "Repacked payload capacities valid:",

        all(

            allocation.payload_weight_kg

            <= simulation.handling_units[
                allocation.lpn
            ]["max_payload_kg"]

            for result
            in simulation.repacking_results.values()

            for allocation
            in result.allocations
        ),
    )

    disposition_counts = Counter(

        allocation.disposition

        for result
        in simulation.repacking_results.values()

        for allocation
        in result.allocations
    )

    print(
        "Handling unit quality dispositions:",
        dict(disposition_counts),
    )

    print(
        "Original handling units:",
        len(handling.handling_units),
    )

    print(
        "Final handling units:",
        len(simulation.handling_units),
    )

    print(
        "Additional repacked handling units:",

        len(simulation.handling_units)
        - len(handling.handling_units),
    )
    
    # ----------------------------------------------
    # Verify runtime inspection outcomes
    # ----------------------------------------------

    print(
        "Quality quantity conservation:",
        all(
            state.accepted_quantity
            + state.rejected_quantity
            + state.hold_quantity
            == state.received_quantity

            for state
            in simulation.runtime_lines.values()
        ),
    )

    print(
        "Inspection chronology valid:",
        all(
            state.inspected_at is None

            or state.received_at
            <= state.inspected_at
            < config.simulation_end

            for state
            in simulation.runtime_lines.values()
        ),
    )

    print(
        "Posting chronology valid:",
        all(
            state.posted_at is None

            or state.received_at
            <= state.posted_at
            < config.simulation_end

            for state
            in simulation.runtime_lines.values()
        ),
    )

    print(
        "Pending inspection stock unreleased:",
        all(
            state.inspection_completed

            or (
                state.accepted_quantity == 0
                and state.rejected_quantity == 0
                and state.hold_quantity
                == state.received_quantity
            )

            for state
            in simulation.runtime_lines.values()
        ),
    )

    print(
        "No premature available inventory:",
        all(
            row["stock_status"] != "AVAILABLE"
            or row["on_hand_quantity"] == 0

            for row in records
        ),
    )

    print(
        "Ledger balances valid:",
        simulation.ledger.validate_balances(),
    )

    print(
        "Remaining events:",
        simulation.scheduler.pending_count,
    )

    print(
        "Scheduler failed:",
        simulation.scheduler.failed_event is not None,
    )

    print(
        "Event processing runtime seconds:",
        round(event_runtime, 3),
    )

    print(
        "Total runtime seconds:",
        round(perf_counter() - started, 3),
    )


if __name__ == "__main__":

    main()