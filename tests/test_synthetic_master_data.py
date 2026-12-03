from collections import Counter
from copy import deepcopy

import pytest

from sqlalchemy import func, select

from backend.app.db.session import engine

from scripts.synthetic.config import get_config
from scripts.synthetic.randomness import RandomContext

from scripts.synthetic.master_data import (
    generate_master_data,
    DEPARTMENT_ROLES,
    SUPPLIER_TEMPLATES,
)

from scripts.synthetic.persistence import (
    MASTER_TABLES,
    persist_master_data,
)


@pytest.fixture(scope="module")
def full_data():

    config = get_config("full")

    return generate_master_data(
        config,
        RandomContext(config.seed),
    )


# TESTS 01-03 - Dataset sizes

@pytest.mark.parametrize(
    "profile, expected",
    [
        ("small", 199),
        ("medium", 818),
        ("full", 2222),
    ],
)
def test_master_data_profile_size(
    profile,
    expected,
):

    config = get_config(profile)

    data = generate_master_data(
        config,
        RandomContext(config.seed),
    )

    assert sum(
        len(rows)
        for rows in data.values()
    ) == expected


# TEST 04 - Unique identifiers

def test_unique_master_identifiers(full_data):

    fields = {
        "warehouses": "warehouse_code",
        "locations": "location_code",
        "items": "sku",
        "suppliers": "supplier_code",
        "customers": "customer_code",
        "workers": "worker_code",
    }

    for entity, field in fields.items():

        rows = full_data[entity]

        assert len({
            row[field]
            for row in rows
        }) == len(rows)

    zones = full_data["warehouse_zones"]

    assert len({
        (
            row["warehouse_code"],
            row["zone_code"],
        )
        for row in zones
    }) == len(zones)


# TEST 05 - Valid logical relationships

def test_logical_references(full_data):

    warehouse_codes = {
        row["warehouse_code"]
        for row in full_data["warehouses"]
    }

    zone_keys = {
        (
            row["warehouse_code"],
            row["zone_code"],
        )
        for row in full_data["warehouse_zones"]
    }

    for row in full_data["warehouse_zones"]:

        assert row["warehouse_code"] in warehouse_codes

    for row in full_data["locations"]:

        assert (
            row["warehouse_code"],
            row["zone_code"],
        ) in zone_keys

    for row in full_data["workers"]:

        assert row["warehouse_code"] in warehouse_codes


# TEST 06 - Location distribution

def test_location_distribution(full_data):

    counts = Counter(
        row["warehouse_code"]
        for row in full_data["locations"]
    )

    assert counts == {
        "SYN-WH-001": 400,
        "SYN-WH-002": 400,
        "SYN-WH-003": 400,
    }


# TEST 07 - Positive location capacities

def test_location_capacities(full_data):

    for row in full_data["locations"]:

        assert row["max_weight_kg"] > 0

        assert row["max_volume_m3"] > 0

        assert row["max_pallets"] >= 0


# TEST 08 - Blocked location audit information

def test_blocked_location_reason(full_data):

    for row in full_data["locations"]:

        if row["is_blocked"]:

            assert row["blocked_reason"]

        else:

            assert row["blocked_reason"] is None


# TEST 09 - Non-pickable operational zones

def test_nonpickable_operational_zones(full_data):

    for row in full_data["locations"]:

        if row["zone_code"] in (
            "RCV",
            "QC",
            "QTN",
            "STG",
            "DSP",
        ):

            assert row["is_pickable"] is False

            assert row["pick_sequence"] is None


# TEST 10 - Supplier procurement coverage

def test_approved_supplier_coverage(full_data):

    expected_categories = {
        template[0]
        for template in SUPPLIER_TEMPLATES
    }

    approved_categories = {
        row["material_specialisation"]
        for row in full_data["suppliers"]
        if row["approval_status"] == "APPROVED"
        and row["is_active"]
    }

    assert approved_categories == expected_categories


# TEST 11 - Supplier quality and lead times

def test_supplier_quality_and_lead_times(full_data):

    lead_times = {
        category: (minimum, maximum)
        for category, _, minimum, maximum
        in SUPPLIER_TEMPLATES
    }

    for row in full_data["suppliers"]:

        minimum, maximum = lead_times[
            row["material_specialisation"]
        ]

        assert (
            minimum
            <= row["standard_lead_time_days"]
            <= maximum
        )

        rating = row["quality_rating"]

        if rating is not None:

            assert 0 <= rating <= 100

        if row["approval_status"] == "SUSPENDED":

            assert row["is_active"] is False


# TEST 12 - Construction work package references

def test_customer_work_packages(full_data):

    references = set()

    for row in full_data["customers"]:

        assert row["project_reference"] == "SYN-INFRA-001"

        assert row["work_package_reference"]

        assert row["service_level"] in (
            "STANDARD",
            "PRIORITY",
            "CRITICAL",
        )

        references.add(
            row["work_package_reference"]
        )

    assert len(references) == 30


# TEST 13 - Workforce departmental coverage

def test_workforce_department_coverage(full_data):

    for warehouse in full_data["warehouses"]:

        code = warehouse["warehouse_code"]

        workers = [
            row
            for row in full_data["workers"]
            if row["warehouse_code"] == code
        ]

        assert len(workers) == 40

        departments = {
            row["department"]
            for row in workers
            if row["shift_code"] == "DAY"
            and row["is_active"]
        }

        assert departments == set(
            DEPARTMENT_ROLES
        )


# TEST 14 - Workforce role compatibility

def test_worker_roles(full_data):

    for row in full_data["workers"]:

        assert row["job_role"] in (
            DEPARTMENT_ROLES[row["department"]]
        )


# TEST 15 - Complete reproducibility

def test_master_data_reproducibility(full_data):

    repeated = generate_master_data(
        get_config("full"),
        RandomContext(42),
    )

    assert repeated == full_data


# TEST 16 - PostgreSQL insertion and relationships

def test_master_data_database_insertion(full_data):

    original = deepcopy(full_data)

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            references = persist_master_data(
                conn,
                full_data,
                batch_size=1000,
            )

            for name, table in MASTER_TABLES.items():

                count = conn.execute(
                    select(func.count()).select_from(table)
                ).scalar_one()

                assert count == len(full_data[name])

            assert len(references.warehouse_ids) == 3

            assert len(references.zone_ids) == 24

            assert len(references.location_ids) == 1200

            assert len(references.item_ids) == 800

            assert len(references.supplier_ids) == 45

            assert len(references.customer_ids) == 30

            assert len(references.worker_ids) == 120

            # Verify every zone's warehouse reference.

            zones = MASTER_TABLES["warehouse_zones"]

            for row in full_data["warehouse_zones"]:

                warehouse_code = row["warehouse_code"]

                key = (
                    warehouse_code,
                    row["zone_code"],
                )

                actual = conn.execute(
                    select(zones.c.warehouse_id)
                    .where(
                        zones.c.id
                        == references.zone_ids[key]
                    )
                ).scalar_one()

                assert actual == (
                    references.warehouse_ids[warehouse_code]
                )

            # Verify every location's zone reference.

            locations = MASTER_TABLES["locations"]

            actual_locations = dict(
                conn.execute(
                    select(
                        locations.c.location_code,
                        locations.c.zone_id,
                    )
                ).all()
            )

            for row in full_data["locations"]:

                key = (
                    row["warehouse_code"],
                    row["zone_code"],
                )

                assert actual_locations[
                    row["location_code"]
                ] == references.zone_ids[key]

            # Verify worker warehouse references.

            workers = MASTER_TABLES["workers"]

            actual_workers = dict(
                conn.execute(
                    select(
                        workers.c.worker_code,
                        workers.c.warehouse_id,
                    )
                ).all()
            )

            for row in full_data["workers"]:

                assert actual_workers[
                    row["worker_code"]
                ] == references.warehouse_ids[
                    row["warehouse_code"]
                ]

            # Persistence must not mutate source data.

            assert full_data == original

        finally:

            transaction.rollback()

    # Verify that all test records were removed.

    with engine.connect() as conn:

        for table in MASTER_TABLES.values():

            count = conn.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            assert count == 0


# TEST 17 - Prevent duplicate dataset insertion

def test_duplicate_master_load_rejected():

    data = generate_master_data(
        get_config("small"),
        RandomContext(42),
    )

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            persist_master_data(conn, data)

            with pytest.raises(
                RuntimeError,
                match="requires empty tables",
            ):

                persist_master_data(conn, data)

        finally:

            transaction.rollback()


# TEST 18 - Missing logical reference rejected

def test_missing_warehouse_reference_rejected():

    data = generate_master_data(
        get_config("small"),
        RandomContext(42),
    )

    data["warehouse_zones"][0][
        "warehouse_code"
    ] = "INVALID-WAREHOUSE"

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            with pytest.raises(KeyError):

                persist_master_data(conn, data)

        finally:

            transaction.rollback()

    with engine.connect() as conn:

        for table in MASTER_TABLES.values():

            count = conn.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            assert count == 0