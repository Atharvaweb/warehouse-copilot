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

from scripts.synthetic.call_offs import (
    generate_call_offs,
)

from scripts.synthetic.simulation import (
    WarehouseSimulation,
)

from scripts.profile_supply_demand import (
    calculate_final_supply,
    calculate_annual_demand,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Ordered procurement quantities
# --------------------------------------------------

def calculate_ordered_supply(inbound):

    purchase_orders = {
        row["po_number"]: row

        for row in inbound["purchase_orders"]
    }

    ordered = defaultdict(Decimal)

    for line in inbound["purchase_order_lines"]:

        header = purchase_orders[
            line["po_number"]
        ]

        group = (
            header["warehouse_code"],
            line["sku"],
        )

        ordered[group] += (

            line["ordered_quantity"]

            - line["cancelled_quantity"]
        )

    return ordered


# --------------------------------------------------
# Actual received and accepted supply
# --------------------------------------------------

def calculate_receipt_supply(
    simulation,
    cutoff,
):

    received = defaultdict(Decimal)

    accepted = defaultdict(Decimal)

    held = defaultdict(Decimal)

    rejected = defaultdict(Decimal)

    # Actual receipts reconstructed from the
    # operational stock movement ledger.

    for movement in simulation.ledger.movements:

        if movement["movement_type"] != "RECEIPT":
            continue

        if movement["performed_at"] >= cutoff:
            continue

        key = movement["destination_inventory_key"]

        location = simulation.locations[
            key.location_code
        ]

        group = (
            location["warehouse_code"],
            key.sku,
        )

        received[group] += movement["quantity"]

    # Inspection outcomes processed by the
    # historical event simulation.

    for result in (
        simulation.repacking_results.values()
    ):

        for allocation in result.allocations:

            sku = allocation.inventory_key.sku

            handling_unit = simulation.handling_units[
                allocation.lpn
            ]

            location = simulation.locations[
                handling_unit["current_location_code"]
            ]

            group = (
                location["warehouse_code"],
                sku,
            )

            quantity = allocation.quantity

            if allocation.disposition == "ACCEPTED":

                accepted[group] += quantity

            elif allocation.disposition == "HELD":

                held[group] += quantity

            elif allocation.disposition == "REJECTED":

                rejected[group] += quantity

    return received, accepted, held, rejected


# --------------------------------------------------
# Final inventory by stock status
# --------------------------------------------------

def calculate_inventory_statuses(simulation):

    grouped = defaultdict(
        lambda: defaultdict(Decimal)
    )

    for key, position in (
        simulation.ledger.positions.items()
    ):

        if position.on_hand_quantity <= ZERO:
            continue

        location = simulation.locations[
            key.location_code
        ]

        group = (
            location["warehouse_code"],
            key.sku,
        )

        grouped[group][key.stock_status] += (
            position.on_hand_quantity
        )

    return grouped


# --------------------------------------------------
# Put-away backlog supply
# --------------------------------------------------

def calculate_backlog_supply(simulation):

    backlog = defaultdict(Decimal)

    for row in simulation.putaway_backlog.values():

        if row["disposition"] != "ACCEPTED":
            continue

        group = (
            row["warehouse_code"],
            row["sku"],
        )

        backlog[group] += row["quantity"]

    return backlog


# --------------------------------------------------
# Classify zero-availability causes
# --------------------------------------------------

def diagnose_zero_availability(
    group,
    ordered,
    received,
    accepted,
    backlog,
    discrepancy_restricted,
):

    if ordered.get(group, ZERO) == ZERO:

        return "NO_ORDERED_SUPPLY"

    if received.get(group, ZERO) == ZERO:

        return "NO_RECEIPT"

    if accepted.get(group, ZERO) == ZERO:

        return "NO_QUALITY_ACCEPTED_SUPPLY"

    if backlog.get(group, ZERO) > ZERO:

        return "ACCEPTED_PUTAWAY_BACKLOG"

    if discrepancy_restricted.get(group, ZERO) > ZERO:

        return "ACTIVE_DISCREPANCY_RESTRICTION"

    return "OTHER_AVAILABILITY_RESTRICTION"


# --------------------------------------------------
# Main analysis
# --------------------------------------------------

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

    master = generate_master_data(
        config,
        rng,
    )

    print("Generating inbound data...")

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

    print("Generating call-off demand...")

    demand = generate_call_offs(
        config,
        master,
        rng,
    )

    print("Running warehouse simulation...")

    simulation = WarehouseSimulation(
        config,
        master,
        inbound,
        batches,
        handling,
        enable_cycle_counts=True,
    )

    simulation.run()

    annual_demand = calculate_annual_demand(
        demand
    )

    available, restricted = calculate_final_supply(
        simulation
    )

    ordered = calculate_ordered_supply(
        inbound
    )

    received, accepted, held, rejected = (
        calculate_receipt_supply(
            simulation,
            config.simulation_end,
        )
    )

    inventory_statuses = (
        calculate_inventory_statuses(
            simulation
        )
    )

    backlog = calculate_backlog_supply(
        simulation
    )

    items = {
        row["sku"]: row

        for row in master["items"]
    }

    # ----------------------------------------------
    # Supply coverage funnel
    # ----------------------------------------------

    demanded_groups = set(annual_demand)

    print("\n========== SUPPLY COVERAGE FUNNEL ==========")

    print(
        "Demanded warehouse-SKU groups:",
        len(demanded_groups),
    )

    stages = {

        "Ordered supply": ordered,

        "Physically received supply": received,

        "Quality-accepted supply": accepted,

        "Eligible available inventory": available,
    }

    for name, quantities in stages.items():

        covered = sum(

            quantities.get(group, ZERO) > ZERO

            for group in demanded_groups
        )

        print(

            f"{name}: {covered:,}",

            f"({covered / max(1, len(demanded_groups)) * 100:.2f}%)",
        )

    # ----------------------------------------------
    # Diagnose zero-stock groups
    # ----------------------------------------------

    causes = Counter()

    category_causes = defaultdict(Counter)

    warehouse_causes = defaultdict(Counter)

    shortage_details = []

    for group in sorted(demanded_groups):

        warehouse, sku = group

        if available.get(group, ZERO) > ZERO:
            continue

        cause = diagnose_zero_availability(
            group,
            ordered,
            received,
            accepted,
            backlog,
            restricted,
        )

        causes[cause] += 1

        category = items[sku]["category"]

        category_causes[category][cause] += 1

        warehouse_causes[warehouse][cause] += 1

        shortage_details.append({

            "warehouse": warehouse,

            "sku": sku,

            "category": category,

            "cause": cause,

            "demand": annual_demand[group],

            "ordered": ordered.get(group, ZERO),

            "received": received.get(group, ZERO),

            "accepted": accepted.get(group, ZERO),

            "held": held.get(group, ZERO),

            "rejected": rejected.get(group, ZERO),

            "putaway_backlog": backlog.get(group, ZERO),

            "discrepancy_restricted":
                restricted.get(group, ZERO),

            "stock_statuses": dict(
                inventory_statuses.get(group, {})
            ),
        })

    print("\n========== ZERO AVAILABILITY CAUSES ==========")

    pprint(dict(causes))

    print("\nCauses by material category:")

    pprint({

        key: dict(value)

        for key, value in category_causes.items()
    })

    print("\nCauses by warehouse:")

    pprint({

        key: dict(value)

        for key, value in warehouse_causes.items()
    })

    # ----------------------------------------------
    # Quantity coverage at each supply stage
    # ----------------------------------------------

    print("\n========== FULL QUANTITY COVERAGE ==========")

    for name, quantities in stages.items():

        fully_covered = sum(

            quantities.get(group, ZERO)
            >= annual_demand[group]

            for group in demanded_groups
        )

        print(

            f"{name}: {fully_covered:,}",

            f"({fully_covered / max(1, len(demanded_groups)) * 100:.2f}%)",
        )

    # ----------------------------------------------
    # Examples from every shortage category
    # ----------------------------------------------

    print("\n========== REPRESENTATIVE SHORTAGES ==========")

    for cause in sorted(causes):

        print(f"\nCause: {cause}")

        examples = [

            row

            for row in shortage_details

            if row["cause"] == cause
        ]

        pprint(examples[:2])

    # ----------------------------------------------
    # Validation
    # ----------------------------------------------

    zero_groups = sum(

        available.get(group, ZERO) == ZERO

        for group in demanded_groups
    )

    checks = {

        "Shortage causes reconcile":

            sum(causes.values()) == zero_groups,

        "Category causes reconcile":

            sum(
                sum(counter.values())
                for counter in category_causes.values()
            ) == zero_groups,

        "Warehouse causes reconcile":

            sum(
                sum(counter.values())
                for counter in warehouse_causes.values()
            ) == zero_groups,

        "Ledger balances valid":

            simulation.ledger.validate_balances(),

        "Storage capacity valid":

            simulation.storage_allocator.validate_capacity(),

        "Discrepancy registry valid":

            simulation.cycle_count_coordinator
            .registry.validate_state(),

        "Inspected quantities do not exceed receipts":

            all(

                accepted.get(group, ZERO)
                + held.get(group, ZERO)
                + rejected.get(group, ZERO)
                <= received.get(group, ZERO)

                for group in (
                    set(accepted)
                    | set(held)
                    | set(rejected)
                )
            ),
    }

    print("\n========== VALIDATION ==========")

    for name, result in checks.items():

        print(f"{name}: {result}")

    print(

        f"\nChecks passed: "

        f"{sum(checks.values())}/{len(checks)}"
    )

    if not all(checks.values()):

        raise RuntimeError(
            "Supply shortage diagnostics failed"
        )

    print("\n========== PERFORMANCE ==========")

    print(

        "Total runtime seconds:",

        round(perf_counter() - started, 3),
    )


if __name__ == "__main__":

    main()