from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from scripts.synthetic.ledger import (
    StockLedger,
    InventoryPositionKey,
)

from scripts.synthetic.quality import (
    plan_quality_segregation,
)

from scripts.synthetic.repacking import (
    execute_quality_repacking,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

INSPECTED_AT = START + timedelta(hours=2)

SKU = "TEST-ITEM-001"

LPN = "TEST-HU-001"

BATCH = "TEST-BATCH-001"

WORKER = "TEST-WRK-001"

RECEIPT_KEY = ("TEST-GRN-001", 1)


# --------------------------------------------------
# Reusable operational test environment
# --------------------------------------------------

@pytest.fixture
def environment():

    ledger = StockLedger()

    position = InventoryPositionKey(
        sku=SKU,
        location_code="TEST-RCV-001",
        batch_number=BATCH,
        lpn=LPN,
        stock_status="QUALITY_HOLD",
    )

    ledger.move(
        movement_type="RECEIPT",
        sku=SKU,
        quantity=D("100"),
        performed_by_worker_code=WORKER,
        performed_at=START,
        destination=position,
        goods_receipt_line_key=RECEIPT_KEY,
    )

    handling_units = {

        LPN: {

            "lpn": LPN,

            "unit_type": "PALLET",

            "current_location_code": (
                "TEST-RCV-001"
            ),

            "external_reference": None,

            "status": "IN_USE",

            "tare_weight_kg": D("25"),

            "max_payload_kg": D("1000"),

            "notes": None,

            "created_at": START,

            "updated_at": START,
        }
    }

    items = {

        SKU: {

            "sku": SKU,

            "unit_weight_kg": D("2"),
        }
    }

    allocations = [

        {

            "lpn": LPN,

            "sku": SKU,

            "batch_number": BATCH,

            "quantity": D("100"),
        }
    ]

    return {
        "ledger": ledger,
        "handling_units": handling_units,
        "source_positions": {
            LPN: position,
        },
        "items": items,
        "allocations": allocations,
    }


def execute(
    environment,
    accepted="80",
    held="15",
    rejected="5",
):

    plan = plan_quality_segregation(
        environment["allocations"],
        D(accepted),
        D(held),
        D(rejected),
    )

    return execute_quality_repacking(

        ledger=environment["ledger"],

        plan=plan,

        handling_units=environment[
            "handling_units"
        ],

        source_positions=environment[
            "source_positions"
        ],

        items=environment["items"],

        receipt_line_key=RECEIPT_KEY,

        worker_code=WORKER,

        performed_at=INSPECTED_AT,
    )


# TEST 01 - Mixed quality repacking

def test_mixed_quality_repacking(environment):

    result = execute(environment)

    assert len(result.allocations) == 3

    assert len(result.new_handling_units) == 2

    assert len(result.movement_references) == 2

    assert result.total_quantity == 100


# TEST 02 - Source inventory balance

def test_source_balance(environment):

    execute(environment)

    ledger = environment["ledger"]

    source = environment["source_positions"][LPN]

    assert ledger.get_balance(source) == 80


# TEST 03 - Destination inventory balances

def test_destination_balances(environment):

    result = execute(environment)

    ledger = environment["ledger"]

    for allocation in result.allocations:

        assert ledger.get_balance(
            allocation.inventory_key
        ) == allocation.quantity


# TEST 04 - Quantity conservation

def test_quantity_conservation(environment):

    execute(environment)

    ledger = environment["ledger"]

    assert sum(
        row.on_hand_quantity

        for row in ledger.positions.values()
    ) == 100

    assert ledger.validate_balances()


# TEST 05 - New handling unit registration

def test_new_handling_units(environment):

    execute(environment)

    assert set(
        environment["handling_units"]
    ) == {
        LPN,
        f"{LPN}-R01",
        f"{LPN}-R02",
    }


# TEST 06 - Batch identity preservation

def test_batch_identity(environment):

    result = execute(environment)

    assert all(
        row.inventory_key.batch_number == BATCH

        and row.inventory_key.sku == SKU

        for row in result.allocations
    )


# TEST 07 - No premature stock release

def test_stock_remains_on_hold(environment):

    execute(environment)

    ledger = environment["ledger"]

    assert all(
        position.key.stock_status == "QUALITY_HOLD"

        for position in ledger.positions.values()
    )


# TEST 08 - Fully accepted stock needs no repack

def test_fully_accepted(environment):

    result = execute(
        environment,
        accepted="100",
        held="0",
        rejected="0",
    )

    assert result.new_handling_units == []

    assert result.movement_references == []

    assert len(result.allocations) == 1

    assert len(
        environment["ledger"].movements
    ) == 1


# TEST 09 - Fully rejected stock needs no repack

def test_fully_rejected(environment):

    result = execute(
        environment,
        accepted="0",
        held="0",
        rejected="100",
    )

    assert result.new_handling_units == []

    assert result.allocations[0].disposition == (
        "REJECTED"
    )


# TEST 10 - Gross weight recalculation

def test_weight_recalculation(environment):

    result = execute(environment)

    assert sum(
        row.payload_weight_kg
        for row in result.allocations
    ) == D("200")

    assert sum(
        row.gross_weight_kg
        for row in result.allocations
    ) == D("275")


# TEST 11 - Repacking event chronology

def test_repacking_chronology(environment):

    result = execute(environment)

    ledger = environment["ledger"]

    repacking_movements = [

        row

        for row in ledger.movements

        if row["movement_type"] == "REPACK"
    ]

    assert len(repacking_movements) == 2

    assert all(

        row["performed_at"] == INSPECTED_AT

        for row in repacking_movements
    )

    assert all(

        row["created_at"] == INSPECTED_AT

        for row in result.new_handling_units
    )


# TEST 12 - Goods receipt traceability

def test_receipt_traceability(environment):

    execute(environment)

    for movement in environment["ledger"].movements:

        assert movement[
            "goods_receipt_line_key"
        ] == RECEIPT_KEY


# TEST 13 - Existing target LPN rejected

def test_duplicate_target_rejected(environment):

    handling_units = environment["handling_units"]

    handling_units[f"{LPN}-R01"] = (
        handling_units[LPN].copy()
    )

    ledger = environment["ledger"]

    original_positions = deepcopy(
        ledger.positions
    )

    with pytest.raises(
        ValueError,
        match="already exists",
    ):

        execute(environment)

    assert ledger.positions == original_positions

    assert len(ledger.movements) == 1


# TEST 14 - Incorrect source balance rejected

def test_source_quantity_mismatch(environment):

    ledger = environment["ledger"]

    position = environment["source_positions"][LPN]

    ledger.move(
        movement_type="ADJUSTMENT_OUT",
        sku=SKU,
        quantity=D("10"),
        performed_by_worker_code=WORKER,
        performed_at=START + timedelta(minutes=5),
        source=position,
        reason_code="TEST_ADJUSTMENT",
    )

    before = deepcopy(ledger.positions)

    with pytest.raises(
        ValueError,
        match="Source inventory quantity mismatch",
    ):

        execute(environment)

    assert ledger.positions == before

    assert len(ledger.movements) == 2


# TEST 15 - Payload overflow rejected

def test_payload_overflow(environment):

    environment["handling_units"][LPN][
        "max_payload_kg"
    ] = D("100")

    ledger = environment["ledger"]

    with pytest.raises(
        ValueError,
        match="exceeds payload",
    ):

        execute(environment)

    assert len(ledger.movements) == 1

    assert len(
        environment["handling_units"]
    ) == 1


# TEST 16 - Repacking cannot execute twice

def test_duplicate_execution_rejected(environment):

    execute(environment)

    ledger = environment["ledger"]

    original_count = len(ledger.movements)

    with pytest.raises(ValueError):

        execute(environment)

    assert len(
        ledger.movements
    ) == original_count

    assert ledger.validate_balances()