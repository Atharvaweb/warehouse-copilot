from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal

import pytest

from scripts.synthetic.config import get_config

from scripts.synthetic.randomness import RandomContext

from scripts.synthetic.master_data import (
    generate_master_data,
)

from scripts.synthetic.call_offs import (
    generate_call_offs,
    get_work_package_type,
    DEMAND_PROFILES,
    LEAD_TIME_HOURS,
)

from scripts.synthetic.count_execution import (
    get_quantity_increment,
)


@pytest.fixture(scope="module")
def dataset():

    config = get_config("small")

    master = generate_master_data(

        config,

        RandomContext(config.seed),
    )

    demand = generate_call_offs(

        config,

        master,

        RandomContext(config.seed),
    )

    return config, master, demand


# TEST 01

def test_configured_call_off_count(dataset):

    config, _, demand = dataset

    assert len(demand["call_offs"]) == (
        config.call_offs
    )


# TEST 02

def test_unique_call_off_references(dataset):

    _, _, demand = dataset

    references = [

        row["call_off_number"]

        for row in demand["call_offs"]
    ]

    assert len(references) == len(set(references))


# TEST 03

def test_every_order_has_lines(dataset):

    _, _, demand = dataset

    counts = Counter(

        row["call_off_number"]

        for row in demand["call_off_lines"]
    )

    for header in demand["call_offs"]:

        assert 1 <= counts[
            header["call_off_number"]
        ] <= 8


# TEST 04

def test_line_references_valid(dataset):

    _, _, demand = dataset

    references = {

        row["call_off_number"]

        for row in demand["call_offs"]
    }

    assert all(

        line["call_off_number"] in references

        for line in demand["call_off_lines"]
    )


# TEST 05

def test_unique_line_numbers(dataset):

    _, _, demand = dataset

    identities = [

        (
            row["call_off_number"],
            row["line_number"],
        )

        for row in demand["call_off_lines"]
    ]

    assert len(identities) == len(set(identities))


# TEST 06

def test_sequential_line_numbers(dataset):

    _, _, demand = dataset

    grouped = defaultdict(list)

    for line in demand["call_off_lines"]:

        grouped[
            line["call_off_number"]
        ].append(line["line_number"])

    for numbers in grouped.values():

        assert numbers == list(
            range(1, len(numbers) + 1)
        )


# TEST 07

def test_no_duplicate_sku_per_order(dataset):

    _, _, demand = dataset

    identities = [

        (
            row["call_off_number"],
            row["sku"],
        )

        for row in demand["call_off_lines"]
    ]

    assert len(identities) == len(set(identities))


# TEST 08

def test_active_customers(dataset):

    _, master, demand = dataset

    active = {

        row["customer_code"]

        for row in master["customers"]

        if row["is_active"]
    }

    assert all(

        row["customer_code"] in active

        for row in demand["call_offs"]
    )


# TEST 09

def test_active_items(dataset):

    _, master, demand = dataset

    active = {

        row["sku"]

        for row in master["items"]

        if row["is_active"]
    }

    assert all(

        row["sku"] in active

        for row in demand["call_off_lines"]
    )


# TEST 10

def test_valid_warehouses(dataset):

    _, master, demand = dataset

    active = {

        row["warehouse_code"]

        for row in master["warehouses"]

        if row["is_active"]
    }

    assert all(

        row["warehouse_code"] in active

        for row in demand["call_offs"]
    )


# TEST 11

def test_stable_customer_warehouse(dataset):

    _, _, demand = dataset

    assignments = defaultdict(set)

    for row in demand["call_offs"]:

        assignments[
            row["customer_code"]
        ].add(row["warehouse_code"])

    assert all(

        len(warehouses) == 1

        for warehouses in assignments.values()
    )


# TEST 12

def test_customer_project_identity(dataset):

    _, master, demand = dataset

    customers = {

        row["customer_code"]: row

        for row in master["customers"]
    }

    for order in demand["call_offs"]:

        customer = customers[
            order["customer_code"]
        ]

        assert order["project_reference"] == (
            customer["project_reference"]
        )

        assert order["work_package_reference"] == (
            customer["work_package_reference"]
        )

        assert order["delivery_destination"] == (
            customer["delivery_site"]
        )


# TEST 13

def test_work_package_material_compatibility(dataset):

    _, master, demand = dataset

    items = {

        row["sku"]: row

        for row in master["items"]
    }

    customers = {

        row["customer_code"]: row

        for row in master["customers"]
    }

    orders = {

        row["call_off_number"]: row

        for row in demand["call_offs"]
    }

    for line in demand["call_off_lines"]:

        order = orders[line["call_off_number"]]

        customer = customers[
            order["customer_code"]
        ]

        package = get_work_package_type(
            customer
        )

        item = items[line["sku"]]

        assert item["category"] in (
            DEMAND_PROFILES[package]
        )


# TEST 14

def test_positive_requested_quantities(dataset):

    _, _, demand = dataset

    assert all(

        row["requested_quantity"] > 0

        for row in demand["call_off_lines"]
    )


# TEST 15

def test_quantity_precision(dataset):

    _, _, demand = dataset

    for row in demand["call_off_lines"]:

        quantity = row["requested_quantity"]

        assert quantity == quantity.quantize(
            Decimal("0.001")
        )


# TEST 16

def test_quantity_increment(dataset):

    _, master, demand = dataset

    items = {

        row["sku"]: row

        for row in master["items"]
    }

    for row in demand["call_off_lines"]:

        increment = get_quantity_increment(
            items[row["sku"]]
        )

        assert (

            row["requested_quantity"]

            % increment

        ) == 0


# TEST 17

def test_no_initial_cancellations(dataset):

    _, _, demand = dataset

    assert all(

        row["cancelled_quantity"] == 0

        for row in demand["call_off_lines"]
    )


# TEST 18

def test_initial_statuses(dataset):

    _, _, demand = dataset

    assert all(

        row["status"] == "OPEN"

        for row in demand["call_offs"]
    )

    assert all(

        row["status"] == "OPEN"

        for row in demand["call_off_lines"]
    )


# TEST 19

def test_valid_priorities(dataset):

    _, _, demand = dataset

    assert all(

        row["priority"] in LEAD_TIME_HOURS

        for row in demand["call_offs"]
    )


# TEST 20

def test_priority_lead_times(dataset):

    _, _, demand = dataset

    for row in demand["call_offs"]:

        hours = (

            row["required_delivery_at"]

            - row["requested_at"]

        ).total_seconds() / 3600

        lower, upper = LEAD_TIME_HOURS[
            row["priority"]
        ]

        assert lower <= hours <= upper


# TEST 21

def test_dispatch_chronology(dataset):

    _, _, demand = dataset

    for row in demand["call_offs"]:

        assert (

            row["requested_at"]

            <= row["planned_dispatch_at"]

            <= row["required_delivery_at"]
        )


# TEST 22

def test_historical_request_period(dataset):

    config, _, demand = dataset

    for row in demand["call_offs"]:

        assert (

            config.simulation_start

            <= row["requested_at"]

            < config.simulation_end
        )


# TEST 23

def test_chronological_generation(dataset):

    _, _, demand = dataset

    timestamps = [

        row["requested_at"]

        for row in demand["call_offs"]
    ]

    assert timestamps == sorted(timestamps)


# TEST 24

def test_line_deadline_matches_order(dataset):

    _, _, demand = dataset

    headers = {

        row["call_off_number"]: row

        for row in demand["call_offs"]
    }

    for line in demand["call_off_lines"]:

        header = headers[
            line["call_off_number"]
        ]

        assert line["required_delivery_at"] == (
            header["required_delivery_at"]
        )


# TEST 25

def test_coordinator_assignment(dataset):

    _, master, demand = dataset

    workers = {

        row["worker_code"]: row

        for row in master["workers"]
    }

    for row in demand["call_offs"]:

        code = row["coordinator_worker_code"]

        if code is None:

            continue

        worker = workers[code]

        assert worker["is_active"]

        assert worker["department"] == "OUTBOUND"

        assert worker["warehouse_code"] == (
            row["warehouse_code"]
        )

        assert worker["job_role"] in (

            "Material Coordinator",

            "Outbound Coordinator",
        )


# TEST 26

def test_no_future_fulfilment_information(dataset):

    _, _, demand = dataset

    forbidden = {

        "actual_dispatch_at",

        "delivered_at",

        "delay_probability",

        "is_delayed",

        "picked_quantity",

        "reserved_quantity",

        "accepted_quantity",
    }

    for rows in demand.values():

        for row in rows:

            assert not forbidden.intersection(row)


# TEST 27

def test_reproducibility(dataset):

    config, master, demand = dataset

    repeated = generate_call_offs(

        config,

        master,

        RandomContext(config.seed),
    )

    assert repeated == demand


# TEST 28

def test_master_data_not_mutated(dataset):

    config, master, _ = dataset

    before = deepcopy(master)

    generate_call_offs(

        config,

        master,

        RandomContext(config.seed),
    )

    assert master == before


# TEST 29

def test_zero_call_off_volume(dataset):

    config, master, _ = dataset

    empty_config = replace(
        config,
        call_offs=0,
    )

    result = generate_call_offs(

        empty_config,

        master,

        RandomContext(config.seed),
    )

    assert result == {

        "call_offs": [],

        "call_off_lines": [],
    }


# TEST 30

def test_missing_active_customers(dataset):

    config, master, _ = dataset

    modified = deepcopy(master)

    for customer in modified["customers"]:

        customer["is_active"] = False

    with pytest.raises(

        ValueError,

        match="No active customers",

    ):

        generate_call_offs(

            config,

            modified,

            RandomContext(config.seed),
        )


# TEST 31

def test_audit_timestamps(dataset):

    _, _, demand = dataset

    headers = {

        row["call_off_number"]: row

        for row in demand["call_offs"]
    }

    for header in headers.values():

        assert header["created_at"] == (
            header["requested_at"]
        )

        assert header["updated_at"] == (
            header["requested_at"]
        )

    for line in demand["call_off_lines"]:

        header = headers[
            line["call_off_number"]
        ]

        assert line["created_at"] == (
            header["requested_at"]
        )

        assert line["updated_at"] == (
            header["requested_at"]
        )


# TEST 32

def test_unknown_work_package():

    customer = {

        "work_package_reference": (
            "SYN-WP-UNKNOWN-001"
        )
    }

    with pytest.raises(

        ValueError,

        match="Unknown work package",

    ):

        get_work_package_type(customer)

# TEST 33 - Negative demand volume rejected

def test_negative_call_off_volume():

    config = get_config("small")

    with pytest.raises(
        ValueError,
        match="call_offs cannot be negative",
    ):

        replace(
            config,
            call_offs=-1,
        )

# TESTS 34-36 - Work package coverage across profiles

@pytest.mark.parametrize(
    "profile",
    ["small", "medium", "full"],
)
def test_cross_profile_work_package_coverage(profile):

    config = get_config(profile)

    master = generate_master_data(
        config,
        RandomContext(config.seed),
    )

    active_categories = {

        item["category"]

        for item in master["items"]

        if item["is_active"]
    }

    for customer in master["customers"]:

        if not customer["is_active"]:
            continue

        package = get_work_package_type(
            customer
        )

        assert package in DEMAND_PROFILES

        profile_categories = set(
            DEMAND_PROFILES[package]
        )

        assert profile_categories.issubset(
            active_categories
        )


# TESTS 37-39 - Demand generation across profiles

@pytest.mark.parametrize(
    "profile",
    ["small", "medium", "full"],
)
def test_cross_profile_demand_generation(profile):

    config = get_config(profile)

    rng = RandomContext(config.seed)

    master = generate_master_data(
        config,
        rng,
    )

    # Limit orders to keep regression tests fast.
    # All master data remains at the original scale.

    test_config = replace(
        config,
        call_offs=100,
    )

    demand = generate_call_offs(
        test_config,
        master,
        rng,
    )

    assert len(demand["call_offs"]) == 100

    assert len(demand["call_off_lines"]) >= 100

    orders = {

        row["call_off_number"]: row

        for row in demand["call_offs"]
    }

    items = {

        row["sku"]: row

        for row in master["items"]
    }

    for line in demand["call_off_lines"]:

        order = orders[
            line["call_off_number"]
        ]

        package = (
            order["work_package_reference"]
            .split("-")[2]
        )

        category = items[
            line["sku"]
        ]["category"]

        assert category in DEMAND_PROFILES[
            package
        ]


# TEST 40 - Demand profile weights valid

def test_demand_profile_weights():

    for package, weights in DEMAND_PROFILES.items():

        assert weights, package

        assert sum(weights.values()) == 100

        assert all(
            weight > 0
            for weight in weights.values()
        )


# TEST 41 - Temporary works profile supported

def test_temporary_works_profile():

    customer = {
        "work_package_reference":
            "SYN-WP-TMP-006"
    }

    assert get_work_package_type(customer) == "TMP"

    assert "STRUCTURAL_STEEL" in DEMAND_PROFILES["TMP"]

    assert "STEEL_SUPPORTS" in DEMAND_PROFILES["TMP"]

    assert "FASTENERS" in DEMAND_PROFILES["TMP"]