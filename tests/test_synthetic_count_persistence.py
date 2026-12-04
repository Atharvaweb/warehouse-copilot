from copy import deepcopy
from dataclasses import replace

import pytest

from sqlalchemy import func, select, text

from backend.app.db.session import engine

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

from scripts.synthetic.persistence import (
    MASTER_TABLES,
    persist_master_data,
)

from scripts.synthetic.inbound_persistence import (
    INBOUND_TABLES,
    persist_inbound_data,
)

from scripts.synthetic.inventory_persistence import (
    INVENTORY_TABLES,
    persist_inventory_data,
)

from scripts.synthetic.count_persistence import (
    COUNT_TABLES,
    persist_count_data,
)


ALL_TABLES = {
    **MASTER_TABLES,
    **INBOUND_TABLES,
    **INVENTORY_TABLES,
    **COUNT_TABLES,
}


# --------------------------------------------------
# Dataset generation
# --------------------------------------------------

def build_dataset(profile):

    config = get_config(profile)

    rng = RandomContext(config.seed)

    master = generate_master_data(
        config, rng
    )

    inbound = generate_inbound_operations(
        config, master, rng
    )

    batches = generate_material_batches(
        config, master, inbound, rng
    )

    handling = generate_handling_units(
        config, master, inbound, batches
    )

    simulation = WarehouseSimulation(

        config,

        master,

        inbound,

        batches,

        handling,

        enable_cycle_counts=True,
    )

    simulation.run()

    return master, inbound, simulation


@pytest.fixture(scope="module")
def small_dataset():

    return build_dataset("small")


@pytest.fixture(scope="module")
def full_dataset():

    return build_dataset("full")


# --------------------------------------------------
# Database safety and cleanup
# --------------------------------------------------

def assert_database_empty():

    with engine.connect() as conn:

        for name, table in ALL_TABLES.items():

            count = conn.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            assert count == 0, (
                f"Residual records in {name}: {count}"
            )


def persist_dependencies(conn, dataset):

    master, inbound, simulation = dataset

    master_refs = persist_master_data(
        conn,
        master,
    )

    inbound_refs = persist_inbound_data(
        conn,
        inbound,
        master_refs,
    )

    inventory_refs = persist_inventory_data(

        conn,

        simulation,

        master_refs,

        inbound_refs,
    )

    return master_refs, inventory_refs


# --------------------------------------------------
# Function-scoped transactional fixture
# --------------------------------------------------

@pytest.fixture(scope="function")
def persisted_small(small_dataset):

    assert_database_empty()

    _, _, simulation = small_dataset

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs, inventory_refs = (
                persist_dependencies(
                    conn,
                    small_dataset,
                )
            )

            count_refs = persist_count_data(

                conn,

                simulation,

                master_refs,

                inventory_refs,
            )

            persisted = {}

            for name, table in COUNT_TABLES.items():

                persisted[name] = {

                    row["id"]: dict(row)

                    for row in conn.execute(
                        select(table)
                    ).mappings()
                }

            yield {

                "conn": conn,

                "simulation": simulation,

                "master_refs": master_refs,

                "inventory_refs": inventory_refs,

                "count_refs": count_refs,

                "persisted": persisted,
            }

        finally:

            transaction.rollback()

    assert_database_empty()


# --------------------------------------------------
# Independent SQL validation helpers
# --------------------------------------------------

def scalar(conn, query):

    return conn.execute(
        text(query)
    ).scalar_one()


def database_balance_mismatches(conn):

    return scalar(conn, """
        WITH movement_deltas AS (

            SELECT
                destination_inventory_id AS inventory_id,
                quantity AS delta
            FROM stock_movements
            WHERE destination_inventory_id IS NOT NULL

            UNION ALL

            SELECT
                source_inventory_id AS inventory_id,
                -quantity AS delta
            FROM stock_movements
            WHERE source_inventory_id IS NOT NULL

        ),

        reconstructed AS (

            SELECT
                inventory_id,
                SUM(delta) AS calculated_quantity
            FROM movement_deltas
            GROUP BY inventory_id

        )

        SELECT COUNT(*)

        FROM inventory AS i

        LEFT JOIN reconstructed AS r

            ON r.inventory_id = i.id

        WHERE i.on_hand_quantity
            <> COALESCE(r.calculated_quantity, 0)
    """)


def discrepancy_variance_mismatches(conn):

    return scalar(conn, """
        SELECT COUNT(*)

        FROM stock_discrepancies AS d

        JOIN cycle_count_lines AS l

            ON l.id = d.cycle_count_line_id

        WHERE d.variance_quantity
            IS DISTINCT FROM
                (l.counted_quantity - l.expected_quantity)

            OR d.variance_quantity = 0
    """)


def chronology_mismatches(conn):

    return scalar(conn, """
        SELECT COUNT(*)

        FROM cycle_count_lines AS l

        JOIN cycle_counts AS c

            ON c.id = l.cycle_count_id

        WHERE c.scheduled_at > c.started_at

            OR c.started_at > l.snapshot_at

            OR l.snapshot_at > l.counted_at

            OR l.counted_at > c.completed_at

            OR c.started_at IS NULL

            OR c.completed_at IS NULL

            OR l.counted_at IS NULL
    """)


def resolution_audit_mismatches(conn):

    return scalar(conn, """
        SELECT COUNT(*)

        FROM stock_discrepancies

        WHERE status = 'RESOLVED'

            AND (

                resolved_at IS NULL

                OR resolved_by_worker_id IS NULL

                OR root_cause_code IS NULL

                OR resolution_notes IS NULL

                OR TRIM(resolution_notes) = ''

                OR resolved_at < detected_at

                OR resolved_at > updated_at
            )
    """)


def adjustment_mismatches(conn):

    return scalar(conn, """
        SELECT COUNT(*)

        FROM stock_discrepancies AS d

        JOIN stock_movements AS m

            ON m.id = d.adjustment_movement_id

        JOIN cycle_count_lines AS l

            ON l.id = d.cycle_count_line_id

        JOIN inventory AS i

            ON i.id = l.inventory_id

        WHERE

            d.status <> 'RESOLVED'

            OR m.reference_type
                IS DISTINCT FROM 'STOCK_DISCREPANCY'

            OR m.reference_number
                IS DISTINCT FROM d.discrepancy_reference

            OR m.performed_by_worker_id
                IS DISTINCT FROM d.resolved_by_worker_id

            OR m.performed_at
                IS DISTINCT FROM d.resolved_at

            OR m.item_id IS DISTINCT FROM i.item_id

            OR m.quantity
                IS DISTINCT FROM ABS(d.variance_quantity)

            OR (

                d.variance_quantity > 0

                AND (

                    m.movement_type <> 'ADJUSTMENT_IN'

                    OR m.destination_inventory_id
                        IS DISTINCT FROM l.inventory_id

                    OR m.source_inventory_id IS NOT NULL
                )
            )

            OR (

                d.variance_quantity < 0

                AND (

                    m.movement_type <> 'ADJUSTMENT_OUT'

                    OR m.source_inventory_id
                        IS DISTINCT FROM l.inventory_id

                    OR m.destination_inventory_id IS NOT NULL
                )
            )
    """)


def orphan_adjustment_movements(conn):

    return scalar(conn, """
        SELECT COUNT(*)

        FROM stock_movements AS m

        LEFT JOIN stock_discrepancies AS d

            ON d.adjustment_movement_id = m.id

        WHERE m.reference_type = 'STOCK_DISCREPANCY'

            AND m.movement_type IN (
                'ADJUSTMENT_IN',
                'ADJUSTMENT_OUT'
            )

            AND d.id IS NULL
    """)


def unauthorised_adjustments(conn):

    return scalar(conn, """
        SELECT COUNT(*)

        FROM stock_discrepancies AS d

        JOIN workers AS w

            ON w.id = d.resolved_by_worker_id

        JOIN cycle_count_lines AS l

            ON l.id = d.cycle_count_line_id

        JOIN cycle_counts AS c

            ON c.id = l.cycle_count_id

        WHERE d.adjustment_movement_id IS NOT NULL

            AND (

                w.is_active IS NOT TRUE

                OR w.department <> 'MANAGEMENT'

                OR w.job_role NOT IN (
                    'Operations Manager',
                    'Warehouse Supervisor'
                )

                OR w.warehouse_id <> c.warehouse_id

                OR w.id = d.assigned_worker_id

                OR (

                    d.severity = 'CRITICAL'

                    AND w.job_role <> 'Operations Manager'
                )
            )
    """)


# TEST 01 - Record counts and generated reference maps

def test_small_record_counts(persisted_small):

    data = persisted_small

    coordinator = (
        data["simulation"].cycle_count_coordinator
    )

    refs = data["count_refs"]

    assert len(refs.cycle_count_ids) == len(
        coordinator.cycle_counts
    )

    assert len(refs.cycle_count_line_ids) == len(
        coordinator.cycle_count_lines
    )

    assert len(refs.discrepancy_ids) == len(
        coordinator.registry.records
    )

    assert len(refs.cycle_count_ids) == 20

    assert len(refs.cycle_count_line_ids) == 69

    assert len(refs.discrepancy_ids) == 4

    for name, table in COUNT_TABLES.items():

        actual = data["conn"].execute(
            select(func.count()).select_from(table)
        ).scalar_one()

        assert actual == len(
            data["persisted"][name]
        )


# TEST 02 - Cycle count foreign key mapping

def test_cycle_count_mapping(persisted_small):

    data = persisted_small

    coordinator = (
        data["simulation"].cycle_count_coordinator
    )

    for reference, original in (
        coordinator.cycle_counts.items()
    ):

        row_id = data["count_refs"].cycle_count_ids[
            reference
        ]

        row = data["persisted"]["cycle_counts"][
            row_id
        ]

        assert row["count_reference"] == reference

        assert row["warehouse_id"] == (
            data["master_refs"].warehouse_ids[
                original["warehouse_code"]
            ]
        )

        assert row["assigned_worker_id"] == (
            data["master_refs"].worker_ids[
                original["assigned_worker_code"]
            ]
        )

        assert row["count_type"] == original["count_type"]

        assert row["status"] == original["status"]

        assert row["completed_at"] == (
            original["completed_at"]
        )


# TEST 03 - Cycle count line foreign key mapping

def test_cycle_count_line_mapping(persisted_small):

    data = persisted_small

    coordinator = (
        data["simulation"].cycle_count_coordinator
    )

    for key, original in (
        coordinator.cycle_count_lines.items()
    ):

        row_id = (
            data["count_refs"].cycle_count_line_ids[key]
        )

        row = data["persisted"]["cycle_count_lines"][
            row_id
        ]

        assert row["cycle_count_id"] == (
            data["count_refs"].cycle_count_ids[key[0]]
        )

        assert row["inventory_id"] == (
            data["inventory_refs"].inventory_ids[
                original["inventory_key"]
            ]
        )

        assert row["counted_by_worker_id"] == (
            data["master_refs"].worker_ids[
                original["counted_by_worker_code"]
            ]
        )

        assert row["line_number"] == key[1]

        assert row["expected_quantity"] == (
            original["expected_quantity"]
        )

        assert row["counted_quantity"] == (
            original["counted_quantity"]
        )


# TEST 04 - Discrepancy and adjustment mapping

def test_discrepancy_mapping(persisted_small):

    data = persisted_small

    coordinator = (
        data["simulation"].cycle_count_coordinator
    )

    for reference, original in (
        coordinator.registry.records.items()
    ):

        row_id = data["count_refs"].discrepancy_ids[
            reference
        ]

        row = data["persisted"]["stock_discrepancies"][
            row_id
        ]

        assert row["discrepancy_reference"] == reference

        assert row["cycle_count_line_id"] == (
            data["count_refs"].cycle_count_line_ids[
                original["cycle_count_line_key"]
            ]
        )

        assert row["variance_quantity"] == (
            original["variance_quantity"]
        )

        assert row["status"] == original["status"]

        assert row["root_cause_code"] == (
            original["root_cause_code"]
        )

        for logical, physical in (

            (
                "assigned_worker_code",
                "assigned_worker_id",
            ),

            (
                "resolved_by_worker_code",
                "resolved_by_worker_id",
            ),
        ):

            worker_code = original[logical]

            expected_id = (

                data["master_refs"].worker_ids[worker_code]

                if worker_code is not None

                else None
            )

            assert row[physical] == expected_id

        movement = original[
            "adjustment_movement_reference"
        ]

        expected_movement_id = (

            data["inventory_refs"].movement_ids[movement]

            if movement is not None

            else None
        )

        assert row["adjustment_movement_id"] == (
            expected_movement_id
        )


# TEST 05 - Independent SQL reconciliation

def test_independent_sql_reconciliation(persisted_small):

    conn = persisted_small["conn"]

    assert database_balance_mismatches(conn) == 0

    assert discrepancy_variance_mismatches(conn) == 0

    assert chronology_mismatches(conn) == 0

    assert resolution_audit_mismatches(conn) == 0

    assert adjustment_mismatches(conn) == 0

    assert orphan_adjustment_movements(conn) == 0

    assert unauthorised_adjustments(conn) == 0


# TEST 06 - Hidden simulation truth is not persisted

def test_hidden_truth_excluded(persisted_small):

    for rows in persisted_small["persisted"].values():

        for row in rows.values():

            assert "latent_root_cause" not in row

            assert "actual_physical_quantity" not in row

            assert "physical_variance_quantity" not in row


# TEST 07 - Duplicate persistence protection

def test_duplicate_persistence_rejected(persisted_small):

    data = persisted_small

    with pytest.raises(
        RuntimeError,
        match="Target table is not empty",
    ):

        persist_count_data(

            data["conn"],

            data["simulation"],

            data["master_refs"],

            data["inventory_refs"],
        )


# TEST 08 - Active transaction required

def test_transaction_required(small_dataset):

    _, _, simulation = small_dataset

    with engine.connect() as conn:

        with pytest.raises(
            RuntimeError,
            match="active transaction",
        ):

            persist_count_data(

                conn,

                simulation,

                None,

                None,
            )


# TEST 09 - Invalid references trigger caller rollback

def test_invalid_reference_rollback(small_dataset):

    assert_database_empty()

    _, _, simulation = small_dataset

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs, inventory_refs = (
                persist_dependencies(
                    conn,
                    small_dataset,
                )
            )

            broken_refs = replace(

                inventory_refs,

                inventory_ids={},
            )

            with pytest.raises(KeyError):

                persist_count_data(

                    conn,

                    simulation,

                    master_refs,

                    broken_refs,
                )

            # Headers were inserted before the
            # invalid line reference was encountered.

            assert scalar(
                conn,
                "SELECT COUNT(*) FROM cycle_counts",
            ) > 0

        finally:

            transaction.rollback()

    assert_database_empty()


# TEST 10 - Persistence must not mutate simulation

def test_simulation_records_preserved(small_dataset):

    assert_database_empty()

    _, _, simulation = small_dataset

    coordinator = simulation.cycle_count_coordinator

    before = deepcopy({

        "counts": coordinator.cycle_counts,

        "lines": coordinator.cycle_count_lines,

        "discrepancies": coordinator.registry.records,
    })

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs, inventory_refs = (
                persist_dependencies(
                    conn,
                    small_dataset,
                )
            )

            persist_count_data(

                conn,

                simulation,

                master_refs,

                inventory_refs,
            )

            assert coordinator.cycle_counts == (
                before["counts"]
            )

            assert coordinator.cycle_count_lines == (
                before["lines"]
            )

            assert coordinator.registry.records == (
                before["discrepancies"]
            )

        finally:

            transaction.rollback()

    assert_database_empty()


# TEST 11 - Full-profile database integration

def test_full_profile_persistence(full_dataset):

    assert_database_empty()

    _, _, simulation = full_dataset

    coordinator = simulation.cycle_count_coordinator

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs, inventory_refs = (
                persist_dependencies(
                    conn,
                    full_dataset,
                )
            )

            count_refs = persist_count_data(

                conn,

                simulation,

                master_refs,

                inventory_refs,
            )

            counts = {}

            for name, table in ALL_TABLES.items():

                counts[name] = conn.execute(

                    select(func.count()).select_from(table)

                ).scalar_one()

            print("\n========== DATABASE COUNTS ==========")

            for name, count in counts.items():

                print(f"{name}: {count:,}")

            print(
                "\nTotal database records:",
                f"{sum(counts.values()):,}",
            )

            assert counts["cycle_counts"] == len(
                coordinator.cycle_counts
            )

            assert counts["cycle_count_lines"] == len(
                coordinator.cycle_count_lines
            )

            assert counts["stock_discrepancies"] == len(
                coordinator.registry.records
            )

            assert len(count_refs.cycle_count_ids) == 1545

            assert len(count_refs.cycle_count_line_ids) == 16898

            assert len(count_refs.discrepancy_ids) == 877

            assert sum(counts.values()) == 171635

            checks = {

                "Inventory balance mismatches":
                    database_balance_mismatches(conn),

                "Discrepancy variance mismatches":
                    discrepancy_variance_mismatches(conn),

                "Chronology mismatches":
                    chronology_mismatches(conn),

                "Resolution audit mismatches":
                    resolution_audit_mismatches(conn),

                "Adjustment movement mismatches":
                    adjustment_mismatches(conn),

                "Orphan adjustment movements":
                    orphan_adjustment_movements(conn),

                "Unauthorised adjustments":
                    unauthorised_adjustments(conn),
            }

            print("\n========== SQL VALIDATION ==========")

            for name, result in checks.items():

                print(f"{name}: {result}")

                assert result == 0, name

            resolved = scalar(conn, """
                SELECT COUNT(*)
                FROM stock_discrepancies
                WHERE status = 'RESOLVED'
            """)

            awaiting = scalar(conn, """
                SELECT COUNT(*)
                FROM stock_discrepancies
                WHERE status = 'AWAITING_APPROVAL'
            """)

            counting_errors = scalar(conn, """
                SELECT COUNT(*)
                FROM stock_discrepancies
                WHERE root_cause_code = 'COUNTING_ERROR'
                    AND status = 'RESOLVED'
                    AND adjustment_movement_id IS NULL
            """)

            adjusted = scalar(conn, """
                SELECT COUNT(*)
                FROM stock_discrepancies
                WHERE adjustment_movement_id IS NOT NULL
                    AND status = 'RESOLVED'
            """)

            print("\n========== DATABASE OUTCOMES ==========")

            print("Resolved discrepancies:", resolved)

            print("Awaiting approval:", awaiting)

            print("Counting errors:", counting_errors)

            print("Authorised adjustments:", adjusted)

            assert resolved == 676

            assert awaiting == 201

            assert counting_errors == 222

            assert adjusted == 454

        finally:

            transaction.rollback()

    assert_database_empty()

    print("\nTransaction rolled back successfully.")

    print("All 20 target tables are empty.")