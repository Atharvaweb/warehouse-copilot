import argparse

from collections import Counter, defaultdict
from decimal import Decimal
from time import perf_counter
from pprint import pprint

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


ZERO = Decimal("0.000")

# --------------------------------------------------
# Controlled storage capacity experiment
# --------------------------------------------------

def apply_storage_capacity_multiplier(
    master_data,
    multiplier,
):

    if multiplier < 1:

        raise ValueError(
            "Capacity multiplier must be at least 1"
        )

    target_zones = {
        "GEN",
        "HVY",
        "CBL",
    }

    modified_locations = 0

    if multiplier == 1:
        return modified_locations

    for location in master_data["locations"]:

        if location["zone_code"] not in target_zones:
            continue

        if not location["is_active"]:
            continue

        if location["is_blocked"]:
            continue

        for field in (
            "max_weight_kg",
            "max_volume_m3",
            "max_pallets",
        ):

            original = location[field]

            if original is not None:

                location[field] = (
                    original * multiplier
                )

        modified_locations += 1

    return modified_locations


# --------------------------------------------------
# Percentage calculation
# --------------------------------------------------

def percentage(numerator, denominator):

    if denominator == 0:
        return 0.0

    return round(
        numerator / denominator * 100,
        2,
    )


# --------------------------------------------------
# Inventory eligibility
# --------------------------------------------------

def eligible_storage_position(
    key,
    locations,
):

    if key is None:
        return False

    if key.stock_status != "AVAILABLE":
        return False

    location = locations[
        key.location_code
    ]

    return (

        location["is_active"]

        and not location["is_blocked"]

        and location["is_pickable"]

        and location["zone_code"] in (
            "GEN",
            "HVY",
            "CBL",
        )
    )


def warehouse_sku_key(
    inventory_key,
    locations,
):

    location = locations[
        inventory_key.location_code
    ]

    return (

        location["warehouse_code"],

        inventory_key.sku,
    )


# --------------------------------------------------
# Coverage classification
# --------------------------------------------------

def coverage_status(
    available,
    requested,
):

    if available >= requested:

        return "FULL"

    if available > ZERO:

        return "PARTIAL"

    return "NONE"


# --------------------------------------------------
# Final stock availability
# --------------------------------------------------

def calculate_final_supply(simulation):

    supply = defaultdict(Decimal)

    restricted = defaultdict(Decimal)

    registry = (
        simulation.cycle_count_coordinator.registry
    )

    for key, position in (
        simulation.ledger.positions.items()
    ):

        quantity = position.on_hand_quantity

        if quantity <= ZERO:
            continue

        if not eligible_storage_position(

            key,

            simulation.locations,
        ):

            continue

        group = warehouse_sku_key(

            key,

            simulation.locations,
        )

        # Exclude inventory with unresolved
        # stock discrepancies.

        if key in registry.active_by_position:

            restricted[group] += quantity

            continue

        supply[group] += quantity

    return supply, restricted


# --------------------------------------------------
# Annual demand aggregation
# --------------------------------------------------

def calculate_annual_demand(demand):

    headers = {

        row["call_off_number"]: row

        for row in demand["call_offs"]
    }

    quantities = defaultdict(Decimal)

    for line in demand["call_off_lines"]:

        header = headers[
            line["call_off_number"]
        ]

        group = (

            header["warehouse_code"],

            line["sku"],
        )

        quantities[group] += (

            line["requested_quantity"]

            - line["cancelled_quantity"]
        )

    return quantities


# --------------------------------------------------
# Annual warehouse-SKU coverage
# --------------------------------------------------

def analyse_annual_coverage(
    supply,
    demand_quantities,
    items,
):

    outcomes = Counter()

    category_outcomes = defaultdict(Counter)

    warehouse_outcomes = defaultdict(Counter)

    shortages = []

    for group, requested in (
        demand_quantities.items()
    ):

        warehouse, sku = group

        available = supply.get(
            group,
            ZERO,
        )

        status = coverage_status(
            available,
            requested,
        )

        outcomes[status] += 1

        category = items[sku]["category"]

        category_outcomes[
            category
        ][status] += 1

        warehouse_outcomes[
            warehouse
        ][status] += 1

        if available < requested:

            shortages.append({

                "warehouse": warehouse,

                "sku": sku,

                "category": category,

                "uom": items[sku][
                    "unit_of_measure"
                ],

                "requested": requested,

                "available": available,

                "shortfall": (
                    requested - available
                ),

                "coverage_pct": percentage(

                    available,

                    requested,
                ),
            })

    return {

        "outcomes": outcomes,

        "category_outcomes": category_outcomes,

        "warehouse_outcomes": warehouse_outcomes,

        "shortages": shortages,
    }


# --------------------------------------------------
# Historical stock movement stream
# --------------------------------------------------

def build_supply_events(simulation):

    events = []

    locations = simulation.locations

    for movement in simulation.ledger.movements:

        timestamp = movement["performed_at"]

        quantity = movement["quantity"]

        source = movement[
            "source_inventory_key"
        ]

        destination = movement[
            "destination_inventory_key"
        ]

        if eligible_storage_position(
            source,
            locations,
        ):

            events.append((

                timestamp,

                warehouse_sku_key(
                    source,
                    locations,
                ),

                -quantity,
            ))

        if eligible_storage_position(
            destination,
            locations,
        ):

            events.append((

                timestamp,

                warehouse_sku_key(
                    destination,
                    locations,
                ),

                quantity,
            ))

    events.sort(
        key=lambda event: event[0]
    )

    return events


# --------------------------------------------------
# Historical request-time availability
# --------------------------------------------------

def analyse_historical_coverage(
    simulation,
    demand,
):

    supply_events = build_supply_events(
        simulation
    )

    lines_by_order = defaultdict(list)

    for line in demand["call_off_lines"]:

        lines_by_order[
            line["call_off_number"]
        ].append(line)

    historical_supply = defaultdict(Decimal)

    cumulative_demand = defaultdict(Decimal)

    request_time_lines = Counter()

    cumulative_pressure_lines = Counter()

    request_time_orders = Counter()

    cumulative_pressure_orders = Counter()

    priority_outcomes = defaultdict(Counter)

    pointer = 0

    orders = sorted(

        demand["call_offs"],

        key=lambda row: (

            row["requested_at"],

            row["call_off_number"],
        )
    )

    for order in orders:

        requested_at = order["requested_at"]

        # Apply only stock movements occurring
        # strictly before the request timestamp.

        while (

            pointer < len(supply_events)

            and supply_events[pointer][0]
                < requested_at
        ):

            _, group, delta = (
                supply_events[pointer]
            )

            historical_supply[group] += delta

            pointer += 1

        order_statuses = []

        pressure_statuses = []

        for line in lines_by_order[
            order["call_off_number"]
        ]:

            group = (

                order["warehouse_code"],

                line["sku"],
            )

            requested = line[
                "requested_quantity"
            ] - line["cancelled_quantity"]

            available = historical_supply[
                group
            ]

            if available < ZERO:

                raise RuntimeError(
                    f"Negative reconstructed stock: {group}"
                )

            # Independent request-time coverage.
            # Does not deduct earlier demand.

            status = coverage_status(

                available,

                requested,
            )

            request_time_lines[status] += 1

            order_statuses.append(status)

            # Cumulative pressure assumes all
            # previous demand remains committed.

            residual = max(

                ZERO,

                available
                - cumulative_demand[group],
            )

            pressure_status = coverage_status(

                residual,

                requested,
            )

            cumulative_pressure_lines[
                pressure_status
            ] += 1

            pressure_statuses.append(
                pressure_status
            )

            cumulative_demand[group] += requested

        order_full = all(

            status == "FULL"

            for status in order_statuses
        )

        pressure_full = all(

            status == "FULL"

            for status in pressure_statuses
        )

        result = (

            "FULL"

            if order_full

            else "NOT_FULL"
        )

        pressure_result = (

            "FULL"

            if pressure_full

            else "NOT_FULL"
        )

        request_time_orders[result] += 1

        cumulative_pressure_orders[
            pressure_result
        ] += 1

        priority_outcomes[
            order["priority"]
        ][result] += 1

    return {

        "supply_events": len(supply_events),

        "request_time_lines":
            request_time_lines,

        "request_time_orders":
            request_time_orders,

        "cumulative_pressure_lines":
            cumulative_pressure_lines,

        "cumulative_pressure_orders":
            cumulative_pressure_orders,

        "priority_outcomes":
            priority_outcomes,
    }


# --------------------------------------------------
# Print coverage results
# --------------------------------------------------

def print_coverage(
    title,
    outcomes,
):

    total = sum(outcomes.values())

    print(f"\n{title}")

    for status, count in sorted(
        outcomes.items()
    ):

        pct = percentage(
            count,
            total,
        )

        print(
            f"{status}: {count:,} ({pct:.2f}%)"
        )

    print(f"Total: {total:,}")


# --------------------------------------------------
# Execute profiler
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--profile",

        choices=[
            "small",
            "medium",
            "full",
        ],

        default="small",
    )
    parser.add_argument(

        "--capacity-multiplier",

        type=int,

        choices=[1, 2, 3],

        default=1,

        help=(
            "Experimental multiplier for eligible "
            "storage location capacity"
        ),
    )
    args = parser.parse_args()

    started = perf_counter()

    config = get_config(args.profile)

    rng = RandomContext(config.seed)

    print("\n========== CONFIGURATION ==========")

    print("Profile:", config.profile)

    print("Start:", config.simulation_start)

    print("End:", config.simulation_end)

    print("\nGenerating master data...")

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

    print("Generating call-off demand...")

    demand = generate_call_offs(

        config,

        master,

        rng,
    )
    # ----------------------------------------------
    # Apply controlled capacity experiment
    # ----------------------------------------------

    modified_locations = (
        apply_storage_capacity_multiplier(

            master,

            args.capacity_multiplier,
        )
    )

    print("\n========== STORAGE EXPERIMENT ==========")

    print(
        "Capacity multiplier:",
        args.capacity_multiplier,
    )

    print(
        "Storage locations modified:",
        modified_locations,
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

    summary = simulation.run()

    simulation_finished = perf_counter()

    items = {

        row["sku"]: row

        for row in master["items"]
    }

    print("\n========== DATASET SCALE ==========")

    print(
        "Put-away attempts:",
        summary["putaway_attempts"],
    )

    print(
        "Successful put-aways:",
        summary["successful_putaways"],
    )

    print(
        "Final put-away backlog:",
        summary["putaway_backlog"],
    )

    print(
        "Occupied storage locations:",
        summary["occupied_storage_locations"],
    )

    print(
        "Storage capacity valid:",
        summary["storage_capacity_valid"],
    )

    print(
        "Put-away retries:",
        simulation.metrics["putaway_retries"],
    )

    print(
        "Resolved discrepancies:",
        summary["cycle_counting"]
        ["discrepancy_statuses"]
        .get("RESOLVED", 0),
    )

    print(
        "Call-offs:",
        len(demand["call_offs"]),
    )

    print(
        "Call-off lines:",
        len(demand["call_off_lines"]),
    )

    print(
        "Inventory positions:",
        len(simulation.ledger.positions),
    )

    print(
        "Stock movements:",
        len(simulation.ledger.movements),
    )

    print(
        "Operational events:",
        summary["processed_events"],
    )

    # Annual coverage

    supply, restricted = (
        calculate_final_supply(simulation)
    )

    annual_demand = (
        calculate_annual_demand(demand)
    )

    annual = analyse_annual_coverage(

        supply,

        annual_demand,

        items,
    )

    print("\n========== ANNUAL COVERAGE ==========")

    print(
        "Demanded warehouse-SKU combinations:",
        len(annual_demand),
    )

    print(
        "Warehouse-SKU combinations with eligible stock:",
        len(supply),
    )

    print(
        "Combinations affected by active discrepancies:",
        len(restricted),
    )

    print_coverage(

        "Annual theoretical coverage:",

        annual["outcomes"],
    )

    print("\nCoverage by warehouse:")

    pprint({

        key: dict(value)

        for key, value

        in annual["warehouse_outcomes"].items()
    })

    print("\nCoverage by category:")

    pprint({

        key: dict(value)

        for key, value

        in annual["category_outcomes"].items()
    })

    print("\n========== SAMPLE MATERIAL SHORTAGES ==========")

    shortages = sorted(

        annual["shortages"],

        key=lambda row: (

            row["coverage_pct"],

            row["warehouse"],

            row["sku"],
        )
    )

    pprint(shortages[:10])

    # Historical coverage

    print("\nAnalysing chronological supply and demand...")

    historical = analyse_historical_coverage(

        simulation,

        demand,
    )

    print("\n========== HISTORICAL COVERAGE ==========")

    print(

        "Historical supply events:",

        historical["supply_events"],
    )

    print_coverage(

        "Request-time line coverage:",

        historical["request_time_lines"],
    )

    print_coverage(

        "Request-time order coverage:",

        historical["request_time_orders"],
    )

    print_coverage(

        "Cumulative demand pressure - lines:",

        historical["cumulative_pressure_lines"],
    )

    print_coverage(

        "Cumulative demand pressure - orders:",

        historical["cumulative_pressure_orders"],
    )

    print("\nRequest-time order coverage by priority:")

    pprint({

        key: dict(value)

        for key, value

        in historical["priority_outcomes"].items()
    })

    # Independent validation

    total_lines = len(
        demand["call_off_lines"]
    )

    total_orders = len(
        demand["call_offs"]
    )

    checks = {

        "Configured order count":

            total_orders == config.call_offs,

        "Annual coverage reconciles":

            sum(annual["outcomes"].values())
            == len(annual_demand),

        "Historical line coverage reconciles":

            sum(
                historical[
                    "request_time_lines"
                ].values()
            ) == total_lines,

        "Historical order coverage reconciles":

            sum(
                historical[
                    "request_time_orders"
                ].values()
            ) == total_orders,

        "Cumulative line coverage reconciles":

            sum(
                historical[
                    "cumulative_pressure_lines"
                ].values()
            ) == total_lines,

        "Cumulative order coverage reconciles":

            sum(
                historical[
                    "cumulative_pressure_orders"
                ].values()
            ) == total_orders,

        "Ledger balances valid":

            simulation.ledger.validate_balances(),

        "Storage capacity valid":

            simulation.storage_allocator.validate_capacity(),

        "Discrepancy registry valid":

            simulation.cycle_count_coordinator
            .registry.validate_state(),
    }

    print("\n========== VALIDATION ==========")

    for name, result in checks.items():

        print(f"{name}: {result}")

    passed = sum(checks.values())

    print(
        f"\nChecks passed: {passed}/{len(checks)}"
    )

    if not all(checks.values()):

        raise RuntimeError(
            "Supply-demand validation failed"
        )

    finished = perf_counter()

    print("\n========== PERFORMANCE ==========")

    print(

        "Generation and simulation seconds:",

        round(
            simulation_finished - started,
            3,
        ),
    )

    print(

        "Analysis seconds:",

        round(
            finished - simulation_finished,
            3,
        ),
    )

    print(

        "Total runtime seconds:",

        round(
            finished - started,
            3,
        ),
    )


if __name__ == "__main__":

    main()