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

from scripts.synthetic.discrepancies import (
    simulate_physical_count,
)

from scripts.synthetic.investigations import (
    start_investigation,
    investigate_with_recount,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

COUNTED_AT = START + timedelta(days=30)

INVESTIGATED_AT = COUNTED_AT + timedelta(hours=2)

RECOUNTED_AT = COUNTED_AT + timedelta(hours=4)

WAREHOUSE = "TEST-WH"

WORKER = "TEST-STOCK-CONTROL"

SKU = "TEST-SKU"


# --------------------------------------------------
# Reusable investigation environment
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

    ledger.positions[key].last_counted_at = (
        COUNTED_AT
    )

    ledger.positions[key].updated_at = (
        COUNTED_AT
    )

    worker = {

        "worker_code": WORKER,

        "warehouse_code": WAREHOUSE,

        "department": "STOCK_CONTROL",

        "is_active": True,
    }

    discrepancy = {

        "discrepancy_reference": "TEST-DISC-001",

        "cycle_count_line_key": (
            "TEST-CC-001", 1
        ),

        "variance_quantity": D("-6"),

        "status": "OPEN",

        "severity": "HIGH",

        "detected_at": COUNTED_AT,

        "assigned_worker_code": None,

        "root_cause_code": None,

        "investigation_notes": None,

        "resolution_notes": None,

        "resolved_at": None,

        "resolved_by_worker_code": None,

        "adjustment_movement_reference": None,

        "created_at": COUNTED_AT,

        "updated_at": COUNTED_AT,
    }

    observation = simulate_physical_count(

        D("100"),

        Random(42),

        actual_physical_quantity=D("94"),
    )

    count_line = {

        "count_reference": "TEST-CC-001",

        "line_number": 1,

        "inventory_key": key,

        "expected_quantity": D("100"),

        "counted_quantity": D("94"),

        "counted_at": COUNTED_AT,
    }

    return {

        "ledger": ledger,

        "discrepancy": discrepancy,

        "original_count_line": count_line,

        "original_observation": observation,

        "worker": worker,

        "warehouse_code": WAREHOUSE,

        "locations": {

            "TEST-GEN": {

                "warehouse_code": WAREHOUSE,
            }
        },

        "recount_reference": "TEST-RECOUNT-001",

        "recounted_at": RECOUNTED_AT,
    }


def assign(environment):

    return start_investigation(

        discrepancy=environment["discrepancy"],

        worker=environment["worker"],

        warehouse_code=WAREHOUSE,

        started_at=INVESTIGATED_AT,
    )


def investigate(environment):

    environment["discrepancy"] = assign(
        environment
    )

    return investigate_with_recount(
        **environment
    )


# TEST 01 - Investigation assignment

def test_investigation_assignment(environment):

    result = assign(environment)

    assert result["status"] == (
        "UNDER_INVESTIGATION"
    )

    assert result["assigned_worker_code"] == WORKER

    assert result["updated_at"] == INVESTIGATED_AT


# TEST 02 - Original record is not mutated

def test_assignment_preserves_original(environment):

    before = deepcopy(
        environment["discrepancy"]
    )

    assign(environment)

    assert environment["discrepancy"] == before


# TEST 03 - Inactive investigator rejected

def test_inactive_investigator(environment):

    environment["worker"]["is_active"] = False

    with pytest.raises(
        ValueError,
        match="inactive",
    ):

        assign(environment)


# TEST 04 - Incorrect department rejected

def test_invalid_department(environment):

    environment["worker"]["department"] = "INBOUND"

    with pytest.raises(
        ValueError,
        match="stock control",
    ):

        assign(environment)


# TEST 05 - Warehouse mismatch rejected

def test_worker_warehouse(environment):

    environment["worker"]["warehouse_code"] = "OTHER"

    with pytest.raises(
        ValueError,
        match="warehouse mismatch",
    ):

        assign(environment)


# TEST 06 - Duplicate assignment rejected

def test_duplicate_assignment(environment):

    environment["discrepancy"] = assign(
        environment
    )

    with pytest.raises(
        ValueError,
        match="Only open",
    ):

        assign(environment)


# TEST 07 - Confirmed physical shortage

def test_confirmed_shortage(environment):

    result = investigate(environment)

    assert result.discrepancy["status"] == (
        "AWAITING_APPROVAL"
    )

    assert result.adjustment_required

    assert result.proposed_adjustment_quantity == 6

    assert result.proposed_movement_type == (
        "ADJUSTMENT_OUT"
    )


# TEST 08 - Confirmed physical excess

def test_confirmed_excess(environment):

    observation = simulate_physical_count(

        D("100"),

        Random(42),

        actual_physical_quantity=D("106"),
    )

    environment["original_observation"] = observation

    environment["original_count_line"][
        "counted_quantity"
    ] = D("106")

    environment["discrepancy"][
        "variance_quantity"
    ] = D("6")

    result = investigate(environment)

    assert result.adjustment_required

    assert result.proposed_adjustment_quantity == 6

    assert result.proposed_movement_type == (
        "ADJUSTMENT_IN"
    )


# TEST 09 - Counting error resolved through recount

def test_counting_error_resolved(environment):

    observation = replace(

        environment["original_observation"],

        actual_physical_quantity=D("100"),

        physical_variance_quantity=D("0"),

        simulated_scenario="COUNTING_ERROR",

        latent_root_cause="COUNTING_ERROR",
    )

    environment["original_observation"] = observation

    result = investigate(environment)

    assert result.discrepancy["status"] == "RESOLVED"

    assert result.discrepancy["root_cause_code"] == (
        "COUNTING_ERROR"
    )

    assert not result.adjustment_required

    assert result.proposed_adjustment_quantity == 0

    assert result.proposed_movement_type is None


# TEST 10 - Resolution audit fields

def test_resolution_audit(environment):

    environment["original_observation"] = replace(

        environment["original_observation"],

        actual_physical_quantity=D("100"),

        physical_variance_quantity=D("0"),

        simulated_scenario="COUNTING_ERROR",

        latent_root_cause="COUNTING_ERROR",
    )

    result = investigate(environment)

    row = result.discrepancy

    assert row["resolved_at"] == RECOUNTED_AT

    assert row["resolved_by_worker_code"] == WORKER

    assert row["resolution_notes"]

    assert row["adjustment_movement_reference"] is None


# TEST 11 - Root cause not invented

def test_hidden_root_cause_not_exposed(environment):

    environment["original_observation"] = replace(

        environment["original_observation"],

        latent_root_cause="LOSS",
    )

    result = investigate(environment)

    assert result.discrepancy["root_cause_code"] is None

    assert "LOSS" not in (
        result.discrepancy["investigation_notes"]
    )


# TEST 12 - No premature stock adjustment

def test_no_stock_adjustment(environment):

    ledger = environment["ledger"]

    before = deepcopy(ledger.movements)

    result = investigate(environment)

    assert ledger.get_balance(
        result.inventory_key
    ) == 100

    assert ledger.movements == before

    assert ledger.validate_balances()


# TEST 13 - Recount evidence generated

def test_recount_evidence(environment):

    result = investigate(environment)

    line = result.recount_line

    assert line["expected_quantity"] == 100

    assert line["counted_quantity"] == 94

    assert line["snapshot_at"] == RECOUNTED_AT

    assert line["counted_by_worker_code"] == WORKER


# TEST 14 - Original variance retained

def test_original_variance_preserved(environment):

    result = investigate(environment)

    assert result.discrepancy[
        "variance_quantity"
    ] == D("-6")


# TEST 15 - Count audit metadata updated

def test_count_audit_updated(environment):

    result = investigate(environment)

    position = environment[
        "ledger"
    ].positions[result.inventory_key]

    assert position.last_counted_at == RECOUNTED_AT

    assert position.updated_at == RECOUNTED_AT


# TEST 16 - Recount requires investigation

def test_unassigned_recount_rejected(environment):

    with pytest.raises(
        ValueError,
        match="under investigation",
    ):

        investigate_with_recount(
            **environment
        )


# TEST 17 - Incorrect count reference rejected

def test_count_line_mismatch(environment):

    environment["original_count_line"][
        "line_number"
    ] = 2

    with pytest.raises(
        ValueError,
        match="count line mismatch",
    ):

        investigate(environment)


# TEST 18 - Changed stock requires new snapshot

def test_changed_stock_rejected(environment):

    key = environment[
        "original_count_line"
    ]["inventory_key"]

    environment["ledger"].move(

        movement_type="ADJUSTMENT_OUT",

        sku=SKU,

        quantity=D("1"),

        performed_by_worker_code=WORKER,

        performed_at=COUNTED_AT + timedelta(hours=1),

        source=key,

        reason_code="TEST_ADJUSTMENT",
    )

    with pytest.raises(
        ValueError,
        match="inventory changed",
    ):

        investigate(environment)


# TEST 19 - Investigation chronology enforced

def test_investigation_chronology(environment):

    with pytest.raises(
        ValueError,
        match="out of order",
    ):

        start_investigation(

            environment["discrepancy"],

            environment["worker"],

            WAREHOUSE,

            COUNTED_AT - timedelta(hours=1),
        )


# TEST 20 - Recount chronology enforced

def test_recount_chronology(environment):

    environment["recounted_at"] = (
        COUNTED_AT + timedelta(minutes=30)
    )

    with pytest.raises(
        ValueError,
        match="out of order",
    ):

        investigate(environment)


# TEST 21 - Duplicate recount prevented

def test_duplicate_recount(environment):

    investigate(environment)

    with pytest.raises(
        ValueError,
        match="already been counted again",
    ):

        investigate_with_recount(
            **environment
        )


# TEST 22 - Recount reference must be unique
# relative to the original count

def test_recount_reference(environment):

    environment["recount_reference"] = (
        "TEST-CC-001"
    )

    with pytest.raises(
        ValueError,
        match="new count reference",
    ):

        investigate(environment)


# TEST 23 - Intervening movements rejected even
# when the final system quantity is unchanged

def test_intervening_movements(environment):

    ledger = environment["ledger"]

    key = environment[
        "original_count_line"
    ]["inventory_key"]

    ledger.move(

        movement_type="ADJUSTMENT_OUT",

        sku=SKU,

        quantity=D("1"),

        performed_by_worker_code=WORKER,

        performed_at=COUNTED_AT + timedelta(minutes=10),

        source=key,

        reason_code="TEST_ADJUSTMENT",
    )

    ledger.move(

        movement_type="ADJUSTMENT_IN",

        sku=SKU,

        quantity=D("1"),

        performed_by_worker_code=WORKER,

        performed_at=COUNTED_AT + timedelta(minutes=20),

        destination=key,

        reason_code="TEST_ADJUSTMENT",
    )

    assert ledger.get_balance(key) == 100

    with pytest.raises(
        ValueError,
        match="Intervening stock movement",
    ):

        investigate(environment)


# TEST 24 - Unresolved physical discrepancy
# must not contain resolution audit fields

def test_pending_resolution_fields(environment):

    result = investigate(environment)

    row = result.discrepancy

    assert row["resolved_at"] is None

    assert row["resolved_by_worker_code"] is None

    assert row["resolution_notes"] is None

    assert row["adjustment_movement_reference"] is None