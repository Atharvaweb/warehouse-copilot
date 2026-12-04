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

    config = get_config(args.profile)

    rng = RandomContext(config.seed)

    print("Simulation profile:", config.profile)

    print("Generating master data...")

    master = generate_master_data(config, rng)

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
        config,
        master,
        inbound,
        batches,
        handling,
    )

    print("Executing warehouse operations...")

    event_started = perf_counter()

    summary = simulation.run()

    event_runtime = (
        perf_counter() - event_started
    )

    records = simulation.ledger.inventory_records()

    movements = simulation.ledger.movements

    positive_records = [

        row

        for row in records

        if row["on_hand_quantity"] > ZERO
    ]

    print("\n========== SIMULATION SUMMARY ==========")

    for key, value in summary.items():

        print(f"{key}: {value}")

    print("\n========== INVENTORY STATISTICS ==========")

    print(
        "Total inventory positions:",
        len(records),
    )

    print(
        "Positive inventory positions:",
        len(positive_records),
    )

    print(
        "Zero balance positions:",
        len(records) - len(positive_records),
    )

    print(
        "Positive stock statuses:",
        dict(Counter(

            row["stock_status"]

            for row in positive_records
        )),
    )

    print(
        "Stock by zone:",
        dict(Counter(

            simulation.locations[
                row["location_code"]
            ]["zone_code"]

            for row in positive_records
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
        "Backlog reasons:",
        dict(Counter(

            row["reason"]

            for row
            in simulation.putaway_backlog.values()
        )),
    )

    print(
        "Backlog by disposition:",
        dict(Counter(

            row["disposition"]

            for row
            in simulation.putaway_backlog.values()
        )),
    )

    print(
        "Backlog by warehouse:",
        dict(Counter(

            row["warehouse_code"]

            for row
            in simulation.putaway_backlog.values()
        )),
    )

    # ----------------------------------------------
    # Independent receipt quantity reconciliation
    # ----------------------------------------------

    received = defaultdict(Decimal)

    current = defaultdict(Decimal)

    for movement in movements:

        if movement["movement_type"] == "RECEIPT":

            received[
                movement["sku"]
            ] += movement["quantity"]

    for row in records:

        current[
            row["sku"]
        ] += row["on_hand_quantity"]

    # ----------------------------------------------
    # Reconcile handling unit lineage
    # ----------------------------------------------

    original_allocations = {

        row["lpn"]: row

        for allocations
        in handling.receipt_line_allocations.values()

        for row in allocations
    }

    lineage = {

        lpn: lpn

        for lpn in original_allocations
    }

    for result in (
        simulation.repacking_results.values()
    ):

        for allocation in result.allocations:

            lineage[allocation.lpn] = (
                allocation.source_lpn
            )

    original_balances = defaultdict(Decimal)

    positive_by_lpn = defaultdict(list)

    for row in positive_records:

        original_balances[
            lineage[row["lpn"]]
        ] += row["on_hand_quantity"]

        positive_by_lpn[
            row["lpn"]
        ].append(row)

    # ----------------------------------------------
    # Quality release chronology verification
    # ----------------------------------------------

    releases = [

        movement

        for movement in movements

        if movement["movement_type"] == (
            "QUALITY_RELEASE"
        )
    ]

    quality_release_valid = True

    released_lpns = set()

    for movement in releases:

        receipt_key = movement[
            "goods_receipt_line_key"
        ]

        state = simulation.runtime_lines[
            receipt_key
        ]

        destination = movement[
            "destination_inventory_key"
        ]

        source = movement[
            "source_inventory_key"
        ]

        lpn = destination.lpn

        receipt_line_key, allocation = (
            simulation.putaway_allocations[lpn]
        )

        result = simulation.putaway_results[lpn]

        event_at = movement["performed_at"]

        batch = simulation.batches.get(
            destination.batch_number
        )

        expiry_valid = (

            batch is None

            or batch["expiry_date"] is None

            or event_at.date() <= batch["expiry_date"]
        )

        valid = (

            receipt_line_key == receipt_key

            and allocation.disposition == "ACCEPTED"

            and state.inspection_completed

            and state.inspected_at is not None

            and state.posted_at is not None

            and state.inspected_at
            <= state.posted_at
            <= event_at

            and state.certificate_status in (
                "VERIFIED",
                "NOT_REQUIRED",
            )

            and state.inspection_status in (
                "PASSED",
                "PARTIAL",
                "NOT_REQUIRED",
            )

            and source.stock_status == "QUALITY_HOLD"

            and destination.stock_status == "AVAILABLE"

            and source.location_code
            == destination.location_code

            and result.success

            and result.final_stock_status == "AVAILABLE"

            and expiry_valid
        )

        quality_release_valid &= valid

        if lpn in released_lpns:

            quality_release_valid = False

        released_lpns.add(lpn)

    # ----------------------------------------------
    # Verify actual physical storage occupancy
    # ----------------------------------------------

    reconstructed_occupancy = defaultdict(

        lambda: {
            "weight": ZERO,
            "volume": ZERO,
            "slots": 0,
        }
    )

    storage_links_valid = True

    for lpn, (
        location_code,
        demand,
    ) in simulation.storage_allocator.allocations.items():

        occupied = reconstructed_occupancy[
            location_code
        ]

        occupied["weight"] += (
            demand.gross_weight_kg
        )

        occupied["volume"] += (
            demand.volume_m3
        )

        occupied["slots"] += demand.storage_slots

        positions = positive_by_lpn[lpn]

        storage_links_valid &= (

            len(positions) == 1

            and all(

                row["location_code"] == location_code

                and row["stock_status"]
                == demand.stock_status

                and row["on_hand_quantity"]
                == demand.quantity

                for row in positions
            )

            and simulation.storage_allocator.is_compatible(

                simulation.locations[location_code],

                demand,
            )
        )

    occupancy_valid = all(

        occupancy.used_weight_kg

        == reconstructed_occupancy[code]["weight"]

        and occupancy.used_volume_m3

        == reconstructed_occupancy[code]["volume"]

        and occupancy.used_slots

        == reconstructed_occupancy[code]["slots"]

        for code, occupancy

        in simulation.storage_allocator.occupancy.items()
    )

    # ----------------------------------------------
    # Complete operational validation
    # ----------------------------------------------

    available_lpns = {

        row["lpn"]

        for row in positive_records

        if row["stock_status"] == "AVAILABLE"
    }

    successful_lpns = {

        lpn

        for lpn, result

        in simulation.putaway_results.items()

        if result.success
    }

    failed_lpns = {

        lpn

        for lpn, result

        in simulation.putaway_results.items()

        if not result.success
    }

    checks = {

        "SKU quantity conservation":

            dict(received) == dict(current),

        "Original HU quantity conservation":

            set(original_balances)
            == set(original_allocations)

            and all(

                original_balances[lpn]
                == allocation["quantity"]

                for lpn, allocation
                in original_allocations.items()
            ),

        "Ledger balances valid":

            simulation.ledger.validate_balances(),

        "All positive HUs registered":

            set(positive_by_lpn)
            == set(simulation.handling_units),

        "One positive position per HU":

            all(

                len(rows) == 1

                for rows in positive_by_lpn.values()
            ),

        "HU physical locations valid":

            all(

                row["location_code"]

                == simulation.handling_units[
                    row["lpn"]
                ]["current_location_code"]

                for row in positive_records
            ),

        "Quality release chronology valid":

            quality_release_valid,

        "Available inventory matches releases":

            available_lpns == released_lpns,

        "Available stock only in pickable storage":

            all(

                simulation.locations[
                    row["location_code"]
                ]["zone_code"] in (
                    "GEN",
                    "HVY",
                    "CBL",
                )

                and simulation.locations[
                    row["location_code"]
                ]["is_pickable"]

                and simulation.locations[
                    row["location_code"]
                ]["is_active"]

                and not simulation.locations[
                    row["location_code"]
                ]["is_blocked"]

                for row in positive_records

                if row["stock_status"] == "AVAILABLE"
            ),

        "Quarantine stock segregated":

            all(

                simulation.locations[
                    row["location_code"]
                ]["zone_code"] == "QTN"

                for row in positive_records

                if row["stock_status"] in (
                    "DAMAGED",
                    "QUARANTINED",
                    "EXPIRED",
                )
            ),

        "Successful putaways match allocations":

            successful_lpns

            == set(
                simulation.storage_allocator.allocations
            ),

        "Backlog contains all failed allocations":

            failed_lpns

            == set(simulation.putaway_backlog),

        "Backlog stock preserved":

            all(

                len(positive_by_lpn[lpn]) == 1

                and all(

                    row["stock_status"] == "QUALITY_HOLD"

                    and row["on_hand_quantity"]
                    == entry["quantity"]

                    and simulation.locations[
                        row["location_code"]
                    ]["zone_code"] == "RCV"

                    for row in positive_by_lpn[lpn]
                )

                for lpn, entry
                in simulation.putaway_backlog.items()
            ),

        "Storage allocation links valid":

            storage_links_valid,

        "Storage occupancy independently reconciled":

            occupancy_valid,

        "Storage capacity valid":

            simulation.storage_allocator.validate_capacity(),

        "Scheduled putaways accounted for":

            simulation.scheduled_putaway_lpns

            == set(simulation.putaway_results),

        "Deferred putaways not executed":

            not (

                simulation.deferred_putaway_lpns

                & set(simulation.putaway_results)
            ),

        "Historical cutoff respected":

            all(

                config.simulation_start

                <= movement["performed_at"]

                < config.simulation_end

                for movement in movements
            ),

        "Event queue empty":

            simulation.scheduler.pending_count == 0,

        "Scheduler completed successfully":

            simulation.scheduler.failed_event is None,
    }

    print("\n========== VALIDATION ==========")

    for name, passed in checks.items():

        print(f"{name}: {passed}")

    print(

        "Validation checks passed:",

        f"{sum(checks.values())}/{len(checks)}",
    )

    print("\n========== STORAGE UTILISATION ==========")

    report = (
        simulation.storage_allocator
        .utilisation_report()
    )

    for field in (

        "weight_utilisation_pct",

        "volume_utilisation_pct",

        "slot_utilisation_pct",
    ):

        print(

            f"Maximum {field}:",

            round(

                max(

                    (
                        row[field]
                        for row in report
                    ),

                    default=ZERO,
                ),

                2,
            ),
        )

    print("\n========== PERFORMANCE ==========")

    print(

        "Event processing runtime seconds:",

        round(event_runtime, 3),
    )

    print(

        "Total runtime seconds:",

        round(perf_counter() - started, 3),
    )

    if not all(checks.values()):

        raise RuntimeError(
            "Operational validation failed"
        )


if __name__ == "__main__":

    main()