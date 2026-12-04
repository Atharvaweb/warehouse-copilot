import argparse

from time import perf_counter

from sqlalchemy import select, func, text

from backend.app.db.session import engine
from backend.app.db.base import Base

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

from scripts.synthetic.persistence import (
    persist_master_data,
)

from scripts.synthetic.inbound_persistence import (
    persist_inbound_data,
)

from scripts.synthetic.inventory_persistence import (
    persist_inventory_data,
)

from scripts.synthetic.count_persistence import (
    persist_count_data,
)

from scripts.synthetic.outbound_persistence import (
    persist_outbound_data,
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--profile",
        choices=["small", "medium", "full"],
        default="small",
    )

    parser.add_argument(
        "--commit",
        action="store_true",
        help="Permanently persist validated data",
    )

    args = parser.parse_args()

    if args.commit and args.profile != "full":

        parser.error(
            "Permanent population requires the full profile"
        )

    if engine.url.database != "warehouse_copilot":

        raise RuntimeError(
            "Unexpected target database"
        )

    started = perf_counter()

    config = get_config(args.profile)

    rng = RandomContext(config.seed)

    print("\n========== CONFIGURATION ==========")

    print("Profile:", config.profile)

    print(
        "Mode:",
        "PERMANENT INSERT" if args.commit else "ROLLBACK TEST",
    )

    tables = [

        table

        for table in Base.metadata.sorted_tables

        if table.name != "alembic_version"
    ]

    # Verify the database is empty before
    # performing the expensive simulation.

    with engine.connect() as conn:

        for table in tables:

            count = conn.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            if count:

                raise RuntimeError(
                    f"Database is not empty: {table.name}"
                )

    print("\nDatabase empty-state verification passed.")

    # ----------------------------------------------
    # Generate operational environment
    # ----------------------------------------------

    print("\nGenerating master data...", flush=True)

    master = generate_master_data(
        config,
        rng,
    )

    print("Generating inbound data...", flush=True)

    inbound = generate_inbound_operations(
        config,
        master,
        rng,
    )

    print("Generating material batches...", flush=True)

    batches = generate_material_batches(
        config,
        master,
        inbound,
        rng,
    )

    print("Generating handling units...", flush=True)

    handling = generate_handling_units(
        config,
        master,
        inbound,
        batches,
    )

    print("Generating call-off demand...", flush=True)

    demand = generate_call_offs(
        config,
        master,
        rng,
    )

    print("Running warehouse simulation...", flush=True)

    simulation = WarehouseSimulation(

        config,

        master,

        inbound,

        batches,

        handling,

        enable_cycle_counts=True,

        outbound_demand=demand,
    )

    simulation.run()

    outbound = simulation.outbound_coordinator

    if not all((

        simulation.ledger.validate_balances(),

        simulation.storage_allocator.validate_capacity(),

        simulation.cycle_count_coordinator
        .registry.validate_state(),

        outbound.reservation_engine.validate_reservations(),

        outbound.feature_engine.validate(),

        len(outbound.orders) == config.call_offs,

    )):

        raise RuntimeError(
            "Pre-persistence simulation validation failed"
        )

    print(
        "Simulation completed:",
        round(perf_counter() - started, 3),
        "seconds",
        flush=True,
    )

    # ----------------------------------------------
    # Single database transaction
    # ----------------------------------------------

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            print(
                "\nPersisting master data...",
                flush=True,
            )

            master_refs = persist_master_data(
                conn,
                master,
                batch_size=config.batch_size,
            )

            print(
                "Persisting inbound operations...",
                flush=True,
            )

            inbound_refs = persist_inbound_data(
                conn,
                inbound,
                master_refs,
                batch_size=config.batch_size,
            )

            print(
                "Persisting inventory and movements...",
                flush=True,
            )

            inventory_refs = persist_inventory_data(
                conn,
                simulation,
                master_refs,
                inbound_refs,
                batch_size=config.batch_size,
            )

            print(
                "Persisting cycle counts...",
                flush=True,
            )

            persist_count_data(
                conn,
                simulation,
                master_refs,
                inventory_refs,
                batch_size=config.batch_size,
            )

            print(
                "Persisting outbound and ML features...",
                flush=True,
            )

            outbound_refs = persist_outbound_data(
                conn,
                simulation,
                master_refs,
                inventory_refs,
                batch_size=config.batch_size,
            )

            # --------------------------------------
            # Database record counts
            # --------------------------------------

            counts = {}

            print("\n========== DATABASE RECORDS ==========")

            for table in tables:

                count = conn.execute(
                    select(func.count()).select_from(table)
                ).scalar_one()

                counts[table.name] = count

                print(
                    f"{table.name:<35} {count:>10,}"
                )

            print(
                "\nTotal records:",
                f"{sum(counts.values()):,}",
            )

            print(
                "Populated tables:",
                sum(
                    count > 0
                    for count in counts.values()
                ),
                "/",
                len(counts),
            )

            # --------------------------------------
            # Expected outbound record counts
            # --------------------------------------

            expected = {

                "call_offs":
                    len(outbound.orders),

                "call_off_lines":
                    sum(
                        len(lines)
                        for lines
                        in outbound.lines_by_order.values()
                    ),

                "stock_reservations":
                    len(
                        outbound.reservation_engine
                        .reservations
                    ),

                "picking_tasks":
                    len(outbound.picking_engine.tasks),

                "outbound_shipments":
                    len(
                        outbound.dispatch_engine.shipments
                    ),

                "outbound_shipment_lines":
                    sum(
                        len(lines)
                        for lines
                        in outbound.dispatch_engine
                        .shipment_lines.values()
                    ),

                "delivery_confirmations":
                    len(
                        outbound.dispatch_engine
                        .delivery_confirmations
                    ),

                "order_feature_snapshots":
                    len(
                        outbound.feature_engine.snapshots
                    ),

                "order_risk_predictions": 0,
            }

            checks = {

                f"{table} count reconciles":

                    counts[table] == expected_count

                for table, expected_count
                in expected.items()
            }

            # --------------------------------------
            # Independent SQL validation
            # --------------------------------------

            sql_checks = {

                "No negative inventory":

                    """
                    SELECT COUNT(*)
                    FROM inventory
                    WHERE on_hand_quantity < 0
                    """,

                "No invalid reservation quantities":

                    """
                    SELECT COUNT(*)
                    FROM stock_reservations
                    WHERE consumed_quantity
                        + released_quantity
                        > reserved_quantity
                    """,

                "No over-reserved inventory":

                    """
                    SELECT COUNT(*)
                    FROM (
                        SELECT
                            inventory_id,
                            SUM(
                                reserved_quantity
                                - consumed_quantity
                                - released_quantity
                            ) AS outstanding
                        FROM stock_reservations
                        GROUP BY inventory_id
                    ) AS r
                    JOIN inventory i
                        ON i.id = r.inventory_id
                    WHERE r.outstanding
                        > i.on_hand_quantity
                    """,

                "Completed picking quantities valid":

                    """
                    SELECT COUNT(*)
                    FROM picking_tasks
                    WHERE status = 'COMPLETED'
                    AND picked_quantity
                        <> required_quantity
                    """,

                "Delivery quantities valid":

                    """
                    SELECT COUNT(*)
                    FROM delivery_confirmations
                    WHERE accepted_quantity
                        + rejected_quantity
                        <> delivered_quantity
                    """,

                "Historical snapshots before deadline":

                    """
                    SELECT COUNT(*)
                    FROM order_feature_snapshots
                    WHERE snapshot_at >= deadline_at
                    """,

                "Historical feature chronology valid":

                    """
                    SELECT COUNT(*)
                    FROM order_feature_snapshots f
                    JOIN call_offs c
                        ON c.id = f.call_off_id
                    WHERE f.snapshot_at < c.requested_at
                    OR f.deadline_at
                        <> c.required_delivery_at
                    """,

                "Dispatch movement quantities valid":

                    """
                    SELECT COUNT(*)
                    FROM outbound_shipment_lines l
                    LEFT JOIN stock_movements m
                        ON m.id = l.dispatch_movement_id
                    WHERE l.dispatched_quantity > 0
                    AND (
                        m.id IS NULL
                        OR m.movement_type <> 'DISPATCH'
                        OR m.quantity
                            <> l.dispatched_quantity
                        OR m.source_inventory_id
                            IS DISTINCT FROM
                            l.staging_inventory_id
                    )
                    """,

                "Dispatched handling units have no location":

                    """
                    SELECT COUNT(*)
                    FROM handling_units
                    WHERE status = 'DISPATCHED'
                    AND current_location_id IS NOT NULL
                    """,
            }

            for name, query in sql_checks.items():

                violations = conn.execute(
                    text(query)
                ).scalar_one()

                checks[name] = violations == 0

            print("\n========== VALIDATION ==========")

            for name, result in checks.items():

                print(f"{name}: {result}")

            print(
                f"\nChecks passed: "
                f"{sum(checks.values())}/{len(checks)}"
            )

            if not all(checks.values()):

                raise RuntimeError(
                    "Database validation failed"
                )

            # --------------------------------------
            # Commit only when explicitly requested
            # --------------------------------------

            if args.commit:

                transaction.commit()

                print(
                    "\nSUCCESS: Database populated permanently."
                )

            else:

                transaction.rollback()

                print(
                    "\nSUCCESS: Validation passed."
                )

                print(
                    "Transaction rolled back."
                )

                print(
                    "No generated records committed."
                )

        except BaseException:

            if transaction.is_active:

                transaction.rollback()

            print(
                "\nERROR: Database transaction rolled back."
            )

            raise

    # Confirm rollback or successful persistence
    # using a separate database connection.

    with engine.connect() as conn:

        for table in tables:

            actual = conn.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            expected_count = (

                counts[table.name]

                if args.commit

                else 0
            )

            if actual != expected_count:

                raise RuntimeError(
                    f"Post-transaction verification failed: "
                    f"{table.name}"
                )

    print("\nPost-transaction verification: PASSED")

    print(
        "Total runtime seconds:",
        round(perf_counter() - started, 3),
    )


if __name__ == "__main__":

    main()