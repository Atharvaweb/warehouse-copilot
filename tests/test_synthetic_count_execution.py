from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from random import Random

import pytest

from scripts.synthetic.ledger import (
    StockLedger,
    InventoryPositionKey,
)

from scripts.synthetic.cycle_counting import (
    select_cycle_count_candidates,
)

from scripts.synthetic.count_execution import (
    execute_cycle_count,
    get_quantity_increment,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

COUNTED_AT = START + timedelta(days=200)

WAREHOUSE = "TEST-WH"

WORKER = "TEST-WRK"

SKU = "TEST-SKU"


# --------------------------------------------------
# Reusable test environment
# --------------------------------------------------

@pytest.fixture
def environment():

    ledger = StockLedger()

    key = InventoryPositionKey(

        sku=SKU,

        location_code="TEST-GEN",

        batch_number="TEST-BATCH",

        lpn="TEST-HU",

        stock_status="AVAILABLE",
    )

    ledger.move(

        movement_type="RECEIPT",

        sku=SKU,

        quantity=D("100"),

        performed_by_worker_code=WORKER,

        performed_at=START,

        destination=key,

        goods_receipt_line_key=("TEST-GRN", 1),
    )

    locations = {

        "TEST-GEN": {

            "warehouse_code": WAREHOUSE,

            "zone_code": "GEN",

            "is_active": True,

            "is_blocked": False,

            "is_pickable": True,
        }
    }

    candidates = select_cycle_count_candidates(

        ledger,

        locations,

        WAREHOUSE,

        COUNTED_AT,
    )

    return {

        "ledger": ledger,

        "candidates": candidates,

        "count_reference": "SYN-CC-000001",

        "warehouse_code": WAREHOUSE,

        "worker": {

            "worker_code": WORKER,

            "warehouse_code": WAREHOUSE,

            "department": "STOCK_CONTROL",

            "is_active": True,
        },

        "items": {

            SKU: {

                "unit_of_measure": "EA",
            }
        },

        "locations": locations,

        "counted_at": COUNTED_AT,

        "rng": Random(42),

        "discrepancy_probability": 0,
    }


# TEST 01 - Accurate cycle count

def test_accurate_count(environment):

    result = execute_cycle_count(**environment)

    assert len(result.cycle_count_lines) == 1

    assert result.stock_discrepancies == []

    line = result.cycle_count_lines[0]

    assert line["expected_quantity"] == 100

    assert line["counted_quantity"] == 100


# TEST 02 - Count header structure

def test_count_header(environment):

    result = execute_cycle_count(**environment)

    header = result.cycle_count

    assert header["status"] == "COMPLETED"

    assert header["count_type"] == "ROUTINE"

    assert header["warehouse_code"] == WAREHOUSE

    assert header["priority"] == "HIGH"


# TEST 03 - Counting worker audit

def test_count_worker_audit(environment):

    result = execute_cycle_count(**environment)

    assert result.cycle_count[
        "assigned_worker_code"
    ] == WORKER

    assert result.cycle_count_lines[0][
        "counted_by_worker_code"
    ] == WORKER


# TEST 04 - Count timestamp chronology

def test_count_chronology(environment):

    result = execute_cycle_count(**environment)

    header = result.cycle_count

    line = result.cycle_count_lines[0]

    assert (

        header["scheduled_at"]

        <= header["started_at"]

        <= line["snapshot_at"]

        <= line["counted_at"]

        <= header["completed_at"]
    )


# TEST 05 - Forced discrepancy generation

def test_discrepancy_generated(environment):

    environment["discrepancy_probability"] = 1

    result = execute_cycle_count(**environment)

    assert len(result.stock_discrepancies) == 1

    discrepancy = result.stock_discrepancies[0]

    assert discrepancy["variance_quantity"] != 0

    assert discrepancy["severity"] is not None


# TEST 06 - New discrepancies remain open

def test_discrepancy_open(environment):

    environment["discrepancy_probability"] = 1

    result = execute_cycle_count(**environment)

    discrepancy = result.stock_discrepancies[0]

    assert discrepancy["status"] == "OPEN"

    assert discrepancy["resolved_at"] is None

    assert discrepancy["assigned_worker_code"] is None

    assert discrepancy[
        "adjustment_movement_reference"
    ] is None


# TEST 07 - Hidden truth is not exposed

def test_hidden_truth_separation(environment):

    environment["discrepancy_probability"] = 1

    result = execute_cycle_count(**environment)

    discrepancy = result.stock_discrepancies[0]

    assert discrepancy["root_cause_code"] is None

    assert "latent_root_cause" not in discrepancy

    assert "actual_physical_quantity" not in discrepancy

    assert len(result.physical_observations) == 1


# TEST 08 - Variance reconciles

def test_variance_reconciliation(environment):

    environment["discrepancy_probability"] = 1

    result = execute_cycle_count(**environment)

    line = result.cycle_count_lines[0]

    discrepancy = result.stock_discrepancies[0]

    assert discrepancy["variance_quantity"] == (

        line["counted_quantity"]

        - line["expected_quantity"]
    )


# TEST 09 - Count does not adjust system stock

def test_no_stock_adjustment(environment):

    environment["discrepancy_probability"] = 1

    ledger = environment["ledger"]

    before = deepcopy(ledger.movements)

    execute_cycle_count(**environment)

    key = environment["candidates"][0].inventory_key

    assert ledger.get_balance(key) == 100

    assert ledger.movements == before

    assert ledger.validate_balances()


# TEST 10 - Last counted timestamp updated

def test_last_counted_timestamp(environment):

    execute_cycle_count(**environment)

    key = environment["candidates"][0].inventory_key

    position = environment["ledger"].positions[key]

    assert position.last_counted_at == COUNTED_AT

    assert position.updated_at == COUNTED_AT


# TEST 11 - Existing physical quantity retained

def test_existing_physical_state(environment):

    key = environment["candidates"][0].inventory_key

    environment["physical_quantities"] = {
        key: D("94"),
    }

    result = execute_cycle_count(**environment)

    assert result.cycle_count_lines[0][
        "counted_quantity"
    ] == 94

    assert result.stock_discrepancies[0][
        "variance_quantity"
    ] == -6


# TEST 12 - Existing physical state not mutated

def test_physical_input_not_mutated(environment):

    key = environment["candidates"][0].inventory_key

    quantities = {
        key: D("94"),
    }

    original = quantities.copy()

    environment["physical_quantities"] = quantities

    execute_cycle_count(**environment)

    assert quantities == original


# TEST 13 - Empty counting session

def test_empty_session(environment):

    environment["candidates"] = []

    assert execute_cycle_count(**environment) is None


# TEST 14 - Inactive worker rejected

def test_inactive_worker(environment):

    environment["worker"]["is_active"] = False

    with pytest.raises(
        ValueError,
        match="inactive",
    ):

        execute_cycle_count(**environment)


# TEST 15 - Incorrect worker department

def test_worker_department(environment):

    environment["worker"]["department"] = "INBOUND"

    with pytest.raises(
        ValueError,
        match="stock control",
    ):

        execute_cycle_count(**environment)


# TEST 16 - Worker warehouse mismatch

def test_worker_warehouse(environment):

    environment["worker"]["warehouse_code"] = "OTHER"

    with pytest.raises(
        ValueError,
        match="worker warehouse mismatch",
    ):

        execute_cycle_count(**environment)


# TEST 17 - Duplicate candidate rejected

def test_duplicate_candidate(environment):

    environment["candidates"] *= 2

    with pytest.raises(
        ValueError,
        match="Duplicate inventory",
    ):

        execute_cycle_count(**environment)


# TEST 18 - Stale quantity snapshot rejected

def test_stale_snapshot(environment):

    candidate = environment["candidates"][0]

    environment["candidates"] = [

        replace(
            candidate,
            expected_quantity=D("99"),
        ),
    ]

    with pytest.raises(
        ValueError,
        match="changed after snapshot",
    ):

        execute_cycle_count(**environment)


# TEST 19 - Future snapshot rejected

def test_future_snapshot(environment):

    candidate = environment["candidates"][0]

    environment["candidates"] = [

        replace(

            candidate,

            snapshot_at=(
                COUNTED_AT + timedelta(hours=1)
            ),
        ),
    ]

    with pytest.raises(
        ValueError,
        match="snapshot timestamp mismatch",
    ):

        execute_cycle_count(**environment)


# TEST 20 - Duplicate execution rejected

def test_duplicate_execution(environment):

    execute_cycle_count(**environment)

    with pytest.raises(
        ValueError,
        match="Stale cycle count candidate",
    ):

        execute_cycle_count(**environment)


# TEST 21 - Validation failure preserves stock

def test_validation_preserves_inventory(environment):

    ledger = environment["ledger"]

    before = deepcopy(ledger.positions)

    environment["candidates"] *= 2

    with pytest.raises(ValueError):

        execute_cycle_count(**environment)

    assert ledger.positions == before


# TEST 22 - Discrete material increments

def test_discrete_increment():

    assert get_quantity_increment(
        {"unit_of_measure": "EA"}
    ) == D("1")


# TEST 23 - Continuous material increments

def test_continuous_increment():

    assert get_quantity_increment(
        {"unit_of_measure": "M"}
    ) == D("0.001")


# TEST 24 - Unknown unit rejected

def test_unknown_unit():

    with pytest.raises(
        ValueError,
        match="Unsupported unit",
    ):

        get_quantity_increment(
            {"unit_of_measure": "UNKNOWN"}
        )


# TEST 25 - Blocked location rejected

def test_blocked_location(environment):

    environment["locations"]["TEST-GEN"][
        "is_blocked"
    ] = True

    with pytest.raises(
        ValueError,
        match="not countable",
    ):

        execute_cycle_count(**environment)


# TEST 26 - Count not yet due

def test_count_not_due(environment):

    candidate = environment["candidates"][0]

    environment["candidates"] = [

        replace(

            candidate,

            due_at=COUNTED_AT + timedelta(days=1),
        ),
    ]

    with pytest.raises(
        ValueError,
        match="not yet due",
    ):

        execute_cycle_count(**environment)