from copy import deepcopy

import pytest

from sqlalchemy import func, select

from backend.app.db.session import engine

from scripts.synthetic.config import get_config
from scripts.synthetic.randomness import RandomContext

from scripts.synthetic.master_data import (
    generate_master_data,
)

from scripts.synthetic.inbound import (
    generate_inbound_operations,
)

from scripts.synthetic.persistence import (
    MASTER_TABLES,
    persist_master_data,
)

from scripts.synthetic.inbound_persistence import (
    INBOUND_TABLES,
    persist_inbound_data,
)


# --------------------------------------------------
# Combined table registry
# --------------------------------------------------

ALL_TABLES = {
    **MASTER_TABLES,
    **INBOUND_TABLES,
}


# --------------------------------------------------
# Dataset fixtures
# --------------------------------------------------

@pytest.fixture(scope="module")
def full_dataset():

    config = get_config("full")

    rng = RandomContext(config.seed)

    master = generate_master_data(
        config,
        rng,
    )

    inbound = generate_inbound_operations(
        config,
        master,
        rng,
    )

    return master, inbound


@pytest.fixture(scope="module")
def small_dataset():

    config = get_config("small")

    rng = RandomContext(config.seed)

    master = generate_master_data(
        config,
        rng,
    )

    inbound = generate_inbound_operations(
        config,
        master,
        rng,
    )

    return master, inbound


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
# TEST 01 - Full-profile database insertion
# --------------------------------------------------

def test_full_inbound_database_insertion(
    full_dataset,
):

    master, inbound = full_dataset

    original_master = deepcopy(master)
    original_inbound = deepcopy(inbound)

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs = persist_master_data(
                conn,
                master,
            )

            inbound_refs = persist_inbound_data(
                conn,
                inbound,
                master_refs,
            )

            expected_data = {
                **master,
                **inbound,
            }

            total_records = 0

            for name, table in ALL_TABLES.items():

                count = conn.execute(
                    select(func.count()).select_from(table)
                ).scalar_one()

                assert count == len(
                    expected_data[name]
                )

                total_records += count

            assert total_records == 35949

            assert len(
                inbound_refs.purchase_order_ids
            ) == 2500

            assert len(
                inbound_refs.purchase_order_line_ids
            ) == 7581

            assert len(
                inbound_refs.shipment_ids
            ) == 2951

            assert len(
                inbound_refs.shipment_line_ids
            ) == 8925

            assert len(
                inbound_refs.receipt_ids
            ) == 2922

            assert len(
                inbound_refs.receipt_line_ids
            ) == 8848

            # Verify generated data was not mutated.

            assert master == original_master

            assert inbound == original_inbound

        finally:

            transaction.rollback()

    assert_database_empty()


# --------------------------------------------------
# TEST 02 - Foreign key resolution
# --------------------------------------------------

def test_inbound_foreign_key_resolution(
    small_dataset,
):

    master, inbound = small_dataset

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs = persist_master_data(
                conn,
                master,
            )

            refs = persist_inbound_data(
                conn,
                inbound,
                master_refs,
            )

            # Fetch database rows in bulk.

            persisted = {}

            for name, table in INBOUND_TABLES.items():

                persisted[name] = {
                    row["id"]: dict(row)

                    for row in conn.execute(
                        select(table)
                    ).mappings()
                }

            # Verify purchase order relationships.

            for source in inbound["purchase_orders"]:

                row = persisted["purchase_orders"][
                    refs.purchase_order_ids[
                        source["po_number"]
                    ]
                ]

                assert row["supplier_id"] == (
                    master_refs.supplier_ids[
                        source["supplier_code"]
                    ]
                )

                assert row["warehouse_id"] == (
                    master_refs.warehouse_ids[
                        source["warehouse_code"]
                    ]
                )

                assert row["status"] == source["status"]

            # Verify purchase order lines.

            for source in inbound[
                "purchase_order_lines"
            ]:

                key = (
                    source["po_number"],
                    source["line_number"],
                )

                row = persisted[
                    "purchase_order_lines"
                ][refs.purchase_order_line_ids[key]]

                assert row["purchase_order_id"] == (
                    refs.purchase_order_ids[
                        source["po_number"]
                    ]
                )

                assert row["item_id"] == (
                    master_refs.item_ids[source["sku"]]
                )

                assert row["ordered_quantity"] == (
                    source["ordered_quantity"]
                )

                assert row["status"] == source["status"]

            # Verify inbound shipments.

            for source in inbound["inbound_shipments"]:

                row = persisted["inbound_shipments"][
                    refs.shipment_ids[
                        source["asn_number"]
                    ]
                ]

                assert row["supplier_id"] == (
                    master_refs.supplier_ids[
                        source["supplier_code"]
                    ]
                )

                assert row["warehouse_id"] == (
                    master_refs.warehouse_ids[
                        source["warehouse_code"]
                    ]
                )

                assert row["actual_arrival_at"] == (
                    source["actual_arrival_at"]
                )

            # Verify inbound shipment lines.

            for source in inbound[
                "inbound_shipment_lines"
            ]:

                key = (
                    source["asn_number"],
                    source["line_number"],
                )

                row = persisted[
                    "inbound_shipment_lines"
                ][refs.shipment_line_ids[key]]

                assert row["inbound_shipment_id"] == (
                    refs.shipment_ids[
                        source["asn_number"]
                    ]
                )

                po_key = (
                    source["po_number"],
                    source["po_line_number"],
                )

                assert row["purchase_order_line_id"] == (
                    refs.purchase_order_line_ids[po_key]
                )

                assert row["expected_quantity"] == (
                    source["expected_quantity"]
                )

            # Verify goods receipt headers.

            for source in inbound["goods_receipts"]:

                row = persisted["goods_receipts"][
                    refs.receipt_ids[
                        source["grn_number"]
                    ]
                ]

                assert row["inbound_shipment_id"] == (
                    refs.shipment_ids[
                        source["asn_number"]
                    ]
                )

                assert row["received_by_worker_id"] == (
                    master_refs.worker_ids[
                        source["received_by_worker_code"]
                    ]
                )

                assert row["receiving_location_id"] == (
                    master_refs.location_ids[
                        source["receiving_location_code"]
                    ]
                )

                assert row["received_at"] == (
                    source["received_at"]
                )

                assert row["posted_at"] == (
                    source["posted_at"]
                )

            # Verify goods receipt lines.

            for source in inbound["goods_receipt_lines"]:

                key = (
                    source["grn_number"],
                    source["line_number"],
                )

                row = persisted[
                    "goods_receipt_lines"
                ][refs.receipt_line_ids[key]]

                assert row["goods_receipt_id"] == (
                    refs.receipt_ids[
                        source["grn_number"]
                    ]
                )

                asn_key = (
                    source["asn_number"],
                    source["asn_line_number"],
                )

                assert row["inbound_shipment_line_id"] == (
                    refs.shipment_line_ids[asn_key]
                )

                inspector = source[
                    "inspected_by_worker_code"
                ]

                expected_inspector_id = (
                    master_refs.worker_ids[inspector]
                    if inspector is not None
                    else None
                )

                assert row["inspected_by_worker_id"] == (
                    expected_inspector_id
                )

                for field in (
                    "received_quantity",
                    "accepted_quantity",
                    "rejected_quantity",
                    "hold_quantity",
                    "certificate_status",
                    "inspection_status",
                    "inspected_at",
                ):

                    assert row[field] == source[field]

        finally:

            transaction.rollback()

    assert_database_empty()


# --------------------------------------------------
# TEST 03 - Duplicate inbound insertion prevention
# --------------------------------------------------

def test_duplicate_inbound_load_rejected(
    small_dataset,
):

    master, inbound = small_dataset

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs = persist_master_data(
                conn,
                master,
            )

            persist_inbound_data(
                conn,
                inbound,
                master_refs,
            )

            with pytest.raises(
                RuntimeError,
                match="requires empty tables",
            ):

                persist_inbound_data(
                    conn,
                    inbound,
                    master_refs,
                )

        finally:

            transaction.rollback()

    assert_database_empty()


# --------------------------------------------------
# TEST 04 - Invalid logical reference rejection
# --------------------------------------------------

def test_invalid_inbound_reference_rejected(
    small_dataset,
):

    master, original_inbound = small_dataset

    inbound = deepcopy(original_inbound)

    inbound["goods_receipt_lines"][0][
        "asn_line_number"
    ] = 999999

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            master_refs = persist_master_data(
                conn,
                master,
            )

            with pytest.raises(KeyError):

                persist_inbound_data(
                    conn,
                    inbound,
                    master_refs,
                )

        finally:

            transaction.rollback()

    # Earlier successful inserts must also
    # disappear after the failed reference.

    assert_database_empty()


# --------------------------------------------------
# TEST 05 - Transaction requirement
# --------------------------------------------------

def test_inbound_requires_transaction():

    with engine.connect() as conn:

        assert not conn.in_transaction()

        with pytest.raises(
            RuntimeError,
            match="explicit transaction",
        ):

            persist_inbound_data(
                conn,
                {},
                None,
            )

    assert_database_empty()