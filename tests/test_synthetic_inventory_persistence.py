from copy import deepcopy
from decimal import Decimal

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


ZERO = Decimal("0.000")


ALL_TABLES = {
    **MASTER_TABLES,
    **INBOUND_TABLES,
    **INVENTORY_TABLES,
}


# --------------------------------------------------
# Reusable dataset generation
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
# Database cleanup verification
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


# --------------------------------------------------
# Reusable transactional small database
# --------------------------------------------------

@pytest.fixture(scope="function")
def persisted_small(small_dataset):

    master, inbound, simulation = small_dataset

    assert_database_empty()

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs = persist_master_data(
                conn, master
            )

            inbound_refs = persist_inbound_data(
                conn, inbound, master_refs
            )

            inventory_refs = persist_inventory_data(
                conn,
                simulation,
                master_refs,
                inbound_refs,
            )

            persisted = {}

            for name, table in INVENTORY_TABLES.items():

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
                "inbound_refs": inbound_refs,
                "inventory_refs": inventory_refs,
                "persisted": persisted,
            }

        finally:

            transaction.rollback()

    assert_database_empty()


# --------------------------------------------------
# Independent SQL stock reconciliation
# --------------------------------------------------

def database_balance_mismatches(conn):

    query = text("""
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
            ON i.id = r.inventory_id

        WHERE i.on_hand_quantity
            <> COALESCE(r.calculated_quantity, 0)
    """)

    return conn.execute(query).scalar_one()


# TEST 01 - Full-profile database insertion

def test_full_inventory_database_insertion(
    full_dataset,
):

    master, inbound, simulation = full_dataset

    assert_database_empty()

    original_batches = deepcopy(
        simulation.batches
    )

    original_units = deepcopy(
        simulation.handling_units
    )

    original_movements = deepcopy(
        simulation.ledger.movements
    )

    original_inventory = (
        simulation.ledger.inventory_records()
    )

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs = persist_master_data(
                conn, master
            )

            inbound_refs = persist_inbound_data(
                conn, inbound, master_refs
            )

            refs = persist_inventory_data(
                conn,
                simulation,
                master_refs,
                inbound_refs,
            )

            expected = {
                **master,
                **inbound,
                "batches": simulation.batches,
                "handling_units": simulation.handling_units,
                "inventory": original_inventory,
                "stock_movements": original_movements,
            }

            total_records = 0

            for name, table in ALL_TABLES.items():

                count = conn.execute(
                    select(func.count()).select_from(table)
                ).scalar_one()

                assert count == len(expected[name])

                total_records += count

            assert total_records == 151845

            assert len(refs.batch_ids) == 8848

            assert len(refs.handling_unit_ids) == 20476

            assert len(refs.inventory_ids) == 43286

            assert len(refs.movement_ids) == 43286

            # Independently reconcile the full
            # database using SQL.

            assert database_balance_mismatches(conn) == 0

            # Verify persistence did not mutate
            # the generated simulation.

            assert simulation.batches == original_batches

            assert simulation.handling_units == original_units

            assert simulation.ledger.movements == (
                original_movements
            )

            assert simulation.ledger.inventory_records() == (
                original_inventory
            )

        finally:

            transaction.rollback()

    assert_database_empty()


# TEST 02 - Batch foreign key resolution

def test_batch_relationships(persisted_small):

    env = persisted_small

    simulation = env["simulation"]

    refs = env["inventory_refs"]

    master_refs = env["master_refs"]

    rows = env["persisted"]["batches"]

    for number, source in simulation.batches.items():

        row = rows[refs.batch_ids[number]]

        assert row["item_id"] == (
            master_refs.item_ids[source["sku"]]
        )

        supplier = source["supplier_code"]

        expected_supplier_id = (
            master_refs.supplier_ids[supplier]
            if supplier is not None
            else None
        )

        assert row["supplier_id"] == (
            expected_supplier_id
        )

        for field in (
            "batch_number",
            "supplier_batch_reference",
            "heat_number",
            "manufacture_date",
            "expiry_date",
        ):

            assert row[field] == source[field]


# TEST 03 - Handling unit relationships

def test_handling_unit_relationships(
    persisted_small,
):

    env = persisted_small

    simulation = env["simulation"]

    refs = env["inventory_refs"]

    master_refs = env["master_refs"]

    rows = env["persisted"]["handling_units"]

    for lpn, source in simulation.handling_units.items():

        row = rows[refs.handling_unit_ids[lpn]]

        location = source["current_location_code"]

        expected_location_id = (
            master_refs.location_ids[location]
            if location is not None
            else None
        )

        assert row["current_location_id"] == (
            expected_location_id
        )

        for field in (
            "lpn",
            "unit_type",
            "status",
            "tare_weight_kg",
            "max_payload_kg",
            "created_at",
            "updated_at",
        ):

            assert row[field] == source[field]


# TEST 04 - Inventory identity resolution

def test_inventory_relationships(
    persisted_small,
):

    env = persisted_small

    simulation = env["simulation"]

    refs = env["inventory_refs"]

    master_refs = env["master_refs"]

    rows = env["persisted"]["inventory"]

    for key, position in simulation.ledger.positions.items():

        row = rows[refs.inventory_ids[key]]

        assert row["item_id"] == (
            master_refs.item_ids[key.sku]
        )

        assert row["location_id"] == (
            master_refs.location_ids[key.location_code]
        )

        expected_batch_id = (
            refs.batch_ids[key.batch_number]

            if key.batch_number is not None

            else None
        )

        expected_hu_id = (
            refs.handling_unit_ids[key.lpn]

            if key.lpn is not None

            else None
        )

        assert row["batch_id"] == expected_batch_id

        assert row["handling_unit_id"] == expected_hu_id

        assert row["stock_status"] == key.stock_status

        assert row["on_hand_quantity"] == (
            position.on_hand_quantity
        )

        assert row["last_movement_at"] == (
            position.last_movement_at
        )


# TEST 05 - Stock movement relationships

def test_stock_movement_relationships(
    persisted_small,
):

    env = persisted_small

    simulation = env["simulation"]

    refs = env["inventory_refs"]

    master_refs = env["master_refs"]

    inbound_refs = env["inbound_refs"]

    rows = env["persisted"]["stock_movements"]

    for source in simulation.ledger.movements:

        movement_id = refs.movement_ids[
            source["movement_reference"]
        ]

        row = rows[movement_id]

        source_key = source["source_inventory_key"]

        destination_key = source[
            "destination_inventory_key"
        ]

        receipt_key = source["goods_receipt_line_key"]

        assert row["source_inventory_id"] == (
            refs.inventory_ids[source_key]

            if source_key is not None

            else None
        )

        assert row["destination_inventory_id"] == (
            refs.inventory_ids[destination_key]

            if destination_key is not None

            else None
        )

        assert row["goods_receipt_line_id"] == (
            inbound_refs.receipt_line_ids[receipt_key]

            if receipt_key is not None

            else None
        )

        assert row["item_id"] == (
            master_refs.item_ids[source["sku"]]
        )

        assert row["performed_by_worker_id"] == (
            master_refs.worker_ids[
                source["performed_by_worker_code"]
            ]
        )

        for field in (
            "movement_type",
            "quantity",
            "reference_type",
            "reference_number",
            "reason_code",
            "performed_at",
        ):

            assert row[field] == source[field]


# TEST 06 - Independent SQL balance reconstruction

def test_database_stock_reconciliation(
    persisted_small,
):

    conn = persisted_small["conn"]

    assert database_balance_mismatches(conn) == 0


# TEST 07 - Historical positions retained

def test_zero_balance_positions_preserved(
    persisted_small,
):

    env = persisted_small

    expected = sum(

        position.on_hand_quantity == ZERO

        for position

        in env["simulation"].ledger.positions.values()
    )

    actual = env["conn"].execute(
        text("""
            SELECT COUNT(*)
            FROM inventory
            WHERE on_hand_quantity = 0
        """)
    ).scalar_one()

    assert expected > 0

    assert actual == expected


# TEST 08 - Duplicate inventory insertion prevention

def test_duplicate_inventory_load_rejected(
    persisted_small,
):

    env = persisted_small

    with pytest.raises(
        RuntimeError,
        match="requires empty tables",
    ):

        persist_inventory_data(
            env["conn"],
            env["simulation"],
            env["master_refs"],
            env["inbound_refs"],
        )


# TEST 09 - Invalid logical reference rollback

def test_invalid_inventory_reference_rejected(
    small_dataset,
):

    master, inbound, original_simulation = (
        small_dataset
    )

    # Create an independent completed simulation.
    # Do not modify the shared test fixture.

    simulation = WarehouseSimulation(
        original_simulation.config,
        master,
        inbound,
        original_simulation.batch_result,
        original_simulation.handling_result,
    )

    simulation.run()

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs = persist_master_data(
                conn, master
            )

            inbound_refs = persist_inbound_data(
                conn, inbound, master_refs
            )

            # Remove a required logical worker mapping
            # to force persistence failure.

            movement = simulation.ledger.movements[0]

            worker_code = movement[
                "performed_by_worker_code"
            ]

            del master_refs.worker_ids[worker_code]

            with pytest.raises(KeyError):

                persist_inventory_data(
                    conn,
                    simulation,
                    master_refs,
                    inbound_refs,
                )

        finally:

            transaction.rollback()

    assert_database_empty()


# TEST 10 - Explicit transaction required

def test_inventory_requires_transaction():

    with engine.connect() as conn:

        assert not conn.in_transaction()

        with pytest.raises(
            RuntimeError,
            match="explicit transaction",
        ):

            persist_inventory_data(
                conn,
                None,
                None,
                None,
            )

    assert_database_empty()