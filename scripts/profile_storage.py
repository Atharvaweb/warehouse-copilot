from collections import Counter, defaultdict
from decimal import Decimal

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

from scripts.synthetic.storage import (
    build_storage_demand,
    StorageAllocator,
)


def main():

    config = get_config("full")

    rng = RandomContext(config.seed)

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

    items = {
        row["sku"]: row
        for row in master["items"]
    }

    units = {
        row["lpn"]: row
        for row in handling.handling_units
    }

    demand_weight = defaultdict(Decimal)
    demand_volume = defaultdict(Decimal)
    demand_slots = Counter()

    capacity_weight = defaultdict(Decimal)
    capacity_volume = defaultdict(Decimal)
    capacity_slots = Counter()

    demands = []

    for rows in handling.receipt_line_allocations.values():

        for allocation in rows:

            demand = build_storage_demand(
                allocation,
                units[allocation["lpn"]],
                items[allocation["sku"]],
            )

            warehouse = demand.warehouse_code

            demand_weight[warehouse] += (
                demand.gross_weight_kg
            )

            demand_volume[warehouse] += (
                demand.volume_m3
            )

            demand_slots[warehouse] += (
                demand.storage_slots
            )

            demands.append(demand)

    for location in master["locations"]:

        if (
            location["is_active"]
            and location["is_pickable"]
            and not location["is_blocked"]
        ):

            warehouse = location["warehouse_code"]

            capacity_weight[warehouse] += (
                location["max_weight_kg"] or 0
            )

            capacity_volume[warehouse] += (
                location["max_volume_m3"] or 0
            )

            capacity_slots[warehouse] += (
                location["max_pallets"] or 0
            )

    print("\n========== STORAGE DEMAND ==========")

    print("Total handling units:", len(demands))

    for warehouse in master["warehouses"]:

        code = warehouse["warehouse_code"]

        print("\nWarehouse:", code)

        print(
            "Cumulative inbound gross weight kg:",
            round(demand_weight[code], 2),
        )

        print(
            "Usable location weight capacity kg:",
            round(capacity_weight[code], 2),
        )

        print(
            "Cumulative estimated inbound volume m3:",
            round(demand_volume[code], 2),
        )

        print(
            "Usable location volume capacity m3:",
            round(capacity_volume[code], 2),
        )

        print(
            "Cumulative inbound storage slots:",
            demand_slots[code],
        )

        print(
            "Usable location storage slots:",
            capacity_slots[code],
        )

    print("\n========== ALLOCATION STRESS TEST ==========")

    # Deliberately assume all handling units need
    # normal storage simultaneously.
    #
    # This is a capacity stress test, not actual
    # historical inventory or quality release.

    allocator = StorageAllocator(
        master["locations"]
    )

    outcomes = Counter()

    for demand in demands:

        result = allocator.allocate(demand)

        if result.success:

            outcomes["ALLOCATED"] += 1

        else:

            outcomes[result.reason] += 1

    print("Allocation outcomes:", dict(outcomes))

    print(
        "Capacity integrity:",
        allocator.validate_capacity(),
    )

    print(
        "All handling units accounted for:",
        sum(outcomes.values()) == len(demands),
    )

    report = allocator.utilisation_report()

    used_locations = [
        row
        for row in report
        if row["used_weight_kg"] > 0
    ]

    print(
        "Occupied storage locations:",
        len(used_locations),
    )

    print(
        "Maximum weight utilisation:",
        round(max(
            (
                row["weight_utilisation_pct"]
                for row in report
            ),
            default=Decimal("0"),
        ), 2),
    )

    print(
        "Maximum volume utilisation:",
        round(max(
            (
                row["volume_utilisation_pct"]
                for row in report
            ),
            default=Decimal("0"),
        ), 2),
    )

    print(
        "Maximum slot utilisation:",
        round(max(
            (
                row["slot_utilisation_pct"]
                for row in report
            ),
            default=Decimal("0"),
        ), 2),
    )


if __name__ == "__main__":

    main()