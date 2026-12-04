import argparse

from pprint import pprint
from time import perf_counter
from decimal import Decimal
from collections import defaultdict

from scripts.synthetic.config import get_config
from scripts.synthetic.randomness import RandomContext
from scripts.synthetic.master_data import generate_master_data
from scripts.synthetic.inbound import generate_inbound_operations


from scripts.synthetic.inventory import (
    generate_material_batches,
    generate_handling_units,
)

from scripts.synthetic.call_offs import generate_call_offs
from scripts.synthetic.simulation import WarehouseSimulation


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--profile",
        choices=["small", "medium", "full"],
        default="small",
    )

    args = parser.parse_args()

    started = perf_counter()

    config = get_config(args.profile)

    rng = RandomContext(config.seed)

    print("Generating master data...")

    master = generate_master_data(config, rng)

    print("Generating inbound operations...")

    inbound = generate_inbound_operations(
        config, master, rng
    )

    print("Generating material batches...")

    batches = generate_material_batches(
        config, master, inbound, rng
    )

    print("Generating handling units...")

    handling = generate_handling_units(
        config, master, inbound, batches
    )

    print("Generating call-off demand...")

    demand = generate_call_offs(
        config, master, rng
    )

    print("Running combined warehouse simulation...")

    simulation = WarehouseSimulation(
        config,
        master,
        inbound,
        batches,
        handling,
        enable_cycle_counts=True,
        outbound_demand=demand,
    )

    summary = simulation.run()

    outbound = simulation.outbound_coordinator

    reservations = outbound.reservation_engine
    picking = outbound.picking_engine
    dispatch = outbound.dispatch_engine

    print("\n========== OUTBOUND SUMMARY ==========")

    pprint(outbound.summary())

    print("\n========== WAREHOUSE SUMMARY ==========")

    for field in (
        "processed_events",
        "putaway_attempts",
        "successful_putaways",
        "putaway_backlog",
        "occupied_storage_locations",
        "storage_capacity_valid",
    ):

        print(f"{field}: {summary.get(field)}")

    print(
        "Inventory positions:",
        len(simulation.ledger.positions),
    )

    print(
        "Stock movements:",
        len(simulation.ledger.movements),
    )

    print(
        "Handling units:",
        len(simulation.handling_units),
    )
    
    print("\n========== HISTORICAL ML FEATURES ==========")

    features = outbound.feature_engine

    print(
        "Feature snapshots:",
        len(features.snapshots),
    )

    print(
        "Orders with snapshots:",
        len({
            row["call_off_number"]

            for row in features.snapshots.values()
        }),
    )

    print(
        "Feature validation:",
        features.validate(),
    )

    print("\nExample historical feature snapshot:")

    if features.snapshots:

        pprint(
            next(iter(features.snapshots.values()))
        )
    print("\n========== DELIVERY OUTCOMES ==========")

    matured = 0
    on_time = 0
    late_or_incomplete = 0
    censored = 0

    confirmations_by_order = defaultdict(list)

    for confirmation in dispatch.delivery_confirmations.values():

        shipment_number, _ = confirmation["shipment_line_key"]

        number = outbound.shipment_orders[shipment_number]

        confirmations_by_order[number].append(
            confirmation
        )

    for number, order in outbound.orders.items():

        deadline = order["required_delivery_at"]

        if deadline >= config.simulation_end:

            censored += 1

            continue

        matured += 1

        accepted_by_deadline = {}

        for confirmation in (
            confirmations_by_order[number]
        ):

            if confirmation["delivered_at"] > deadline:
                continue

            shipment_number, line_number = (
                confirmation["shipment_line_key"]
            )

            if outbound.shipment_orders[
                shipment_number
            ] != number:
                continue

            shipment_line = dispatch.shipment_lines[
                shipment_number
            ][line_number - 1]

            key = outbound.get_shipment_line_key(
                shipment_line
            )

            accepted_by_deadline[key] = (

                accepted_by_deadline.get(
                    key, Decimal("0")
                )

                + confirmation["accepted_quantity"]
            )

        fulfilled = all(

            accepted_by_deadline.get(
                (number, line["line_number"]),
                Decimal("0"),
            )

            >= (
                line["requested_quantity"]
                - line["cancelled_quantity"]
            )

            for line in outbound.lines_by_order[number]
        )

        if fulfilled:
            on_time += 1
        else:
            late_or_incomplete += 1

    print("Matured orders:", matured)
    print("On-time orders:", on_time)
    print("Late or incomplete orders:", late_or_incomplete)
    print("Right-censored orders:", censored)

    if matured:

        print(
            "Delay rate:",
            round(
                late_or_incomplete / matured * 100,
                2,
            ),
            "%",
        )

    print("\n========== VALIDATION ==========")

    checks = {

        "Historical features generated":

            len(features.snapshots) > 0,

        "Historical feature constraints valid":

            features.validate(),
        
        "All call-offs created":

            len(outbound.orders) == config.call_offs,

        "All call-off lines created":

            sum(
                len(lines)
                for lines in outbound.lines_by_order.values()
            ) == len(demand["call_off_lines"]),

        "Ledger balances valid":

            simulation.ledger.validate_balances(),

        "Storage capacity valid":

            simulation.storage_allocator.validate_capacity(),

        "Reservations valid":

            reservations.validate_reservations(),

        "Discrepancy registry valid":

            simulation.cycle_count_coordinator
            .registry.validate_state(),

        "Completed picks reconcile":

            all(
                task["picked_quantity"]
                == task["required_quantity"]

                for task in picking.tasks.values()

                if task["status"] == "COMPLETED"
            ),

        "Delivery quantities reconcile":

            all(
                row["accepted_quantity"]
                + row["rejected_quantity"]
                == row["delivered_quantity"]

                for row
                in dispatch.delivery_confirmations.values()
            ),

        "Delivery outcomes reconcile":

            on_time + late_or_incomplete + censored
            == len(outbound.orders),

        "Staged inventory balances reconcile":

            all(
                simulation.ledger.get_balance(
                    result["staging_inventory_key"]
                ) == result["quantity"]

                for result
                in picking.completed_movements.values()

                if result["staging_inventory_key"].lpn
                in picking.staged_demands
            ),
    }

    for name, result in checks.items():

        print(f"{name}: {result}")

    print(
        f"\nChecks passed: "
        f"{sum(checks.values())}/{len(checks)}"
    )

    if not all(checks.values()):

        raise RuntimeError(
            "Outbound integration validation failed"
        )

    print(
        "\nTotal runtime seconds:",
        round(perf_counter() - started, 3),
    )


if __name__ == "__main__":
    main()