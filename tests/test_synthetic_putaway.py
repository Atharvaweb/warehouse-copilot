from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from scripts.synthetic.ledger import (
    StockLedger,
    InventoryPositionKey,
)

from scripts.synthetic.repacking import (
    RepackedHandlingUnit,
)

from scripts.synthetic.storage import (
    StorageAllocator,
)

from scripts.synthetic.putaway import (
    execute_putaway,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

INSPECTED_AT = START + timedelta(hours=1)

POSTED_AT = START + timedelta(hours=2)

PUTAWAY_AT = START + timedelta(hours=3)


def make_location(
    code,
    zone,
    location_type,
    pickable=False,
):

    return {
        "location_code": code,
        "warehouse_code": "TEST-WH",
        "zone_code": zone,
        "location_type": location_type,
        "is_active": True,
        "is_blocked": False,
        "is_pickable": pickable,
        "max_weight_kg": D("1000"),
        "max_volume_m3": D("10"),
        "max_pallets": 10,
    }


@pytest.fixture
def environment():

    ledger = StockLedger()

    source = InventoryPositionKey(
        sku="TEST-SKU",
        location_code="TEST-RCV",
        batch_number="TEST-BATCH",
        lpn="TEST-HU",
        stock_status="QUALITY_HOLD",
    )

    ledger.move(
        movement_type="RECEIPT",
        sku="TEST-SKU",
        quantity=D("100"),
        performed_by_worker_code="TEST-WORKER",
        performed_at=START,
        destination=source,
        goods_receipt_line_key=("TEST-GRN", 1),
    )

    locations = [

        make_location(
            "TEST-RCV",
            "RCV",
            "DOCK",
        ),

        make_location(
            "TEST-GEN",
            "GEN",
            "RACK",
            True,
        ),

        make_location(
            "TEST-QC",
            "QC",
            "WORKSTATION",
        ),

        make_location(
            "TEST-QTN",
            "QTN",
            "QUARANTINE",
        ),
    ]

    return {

        "ledger": ledger,

        "allocator": StorageAllocator(
            locations
        ),

        "allocation": RepackedHandlingUnit(

            source_lpn="TEST-HU",

            lpn="TEST-HU",

            inventory_key=source,

            quantity=D("100"),

            disposition="ACCEPTED",

            payload_weight_kg=D("200"),

            gross_weight_kg=D("225"),
        ),

        "handling_unit": {
            "lpn": "TEST-HU",
            "unit_type": "PALLET",
            "current_location_code": "TEST-RCV",
            "tare_weight_kg": D("25"),
            "max_payload_kg": D("1000"),
            "updated_at": START,
        },

        "item": {
            "sku": "TEST-SKU",
            "category": "FASTENERS",
            "unit_weight_kg": D("2"),
            "unit_volume_m3": D("0.001"),
        },

        "warehouse_code": "TEST-WH",

        "receipt_line_key": ("TEST-GRN", 1),

        "receipt_line": {
            "certificate_status": "VERIFIED",
            "inspection_status": "PASSED",
            "inspected_at": INSPECTED_AT,
            "discrepancy_reason": None,
        },

        "batch": {
            "batch_number": "TEST-BATCH",
            "expiry_date": None,
        },

        "posted_at": POSTED_AT,

        "worker_code": "TEST-WORKER",

        "performed_at": PUTAWAY_AT,
    }


# TEST 01

def test_accepted_putaway(environment):

    result = execute_putaway(**environment)

    assert result.success

    assert result.destination_location_code == (
        "TEST-GEN"
    )

    assert result.final_stock_status == (
        "AVAILABLE"
    )


# TEST 02

def test_putaway_movement_sequence(environment):

    execute_putaway(**environment)

    assert [

        movement["movement_type"]

        for movement
        in environment["ledger"].movements

    ] == [
        "RECEIPT",
        "PUTAWAY",
        "QUALITY_RELEASE",
    ]


# TEST 03

def test_quantity_conservation(environment):

    execute_putaway(**environment)

    ledger = environment["ledger"]

    assert sum(

        position.on_hand_quantity

        for position in ledger.positions.values()

    ) == D("100")

    assert ledger.validate_balances()


# TEST 04

def test_handling_unit_location_updated(
    environment,
):

    execute_putaway(**environment)

    assert environment["handling_unit"][
        "current_location_code"
    ] == "TEST-GEN"


# TEST 05

def test_storage_capacity_consumed(environment):

    execute_putaway(**environment)

    allocator = environment["allocator"]

    occupied = allocator.occupancy[
        "TEST-GEN"
    ]

    assert occupied.used_weight_kg == D("225")

    assert occupied.used_slots == 1

    assert allocator.validate_capacity()


# TEST 06

def test_unposted_stock_not_released(environment):

    environment["posted_at"] = None

    result = execute_putaway(**environment)

    assert not result.success

    assert result.reason == (
        "RECEIPT_NOT_POSTED"
    )

    assert len(
        environment["ledger"].movements
    ) == 1

    assert not environment[
        "allocator"
    ].allocations


# TEST 07

def test_insufficient_capacity_preserves_stock(
    environment,
):

    environment["allocator"].locations[
        "TEST-GEN"
    ]["max_weight_kg"] = D("100")

    before = deepcopy(
        environment["ledger"].positions
    )

    result = execute_putaway(**environment)

    assert not result.success

    assert result.reason == (
        "INSUFFICIENT_STORAGE_CAPACITY"
    )

    assert environment[
        "ledger"
    ].positions == before


# TEST 08

def test_held_stock_segregation(environment):

    environment["allocation"] = replace(
        environment["allocation"],
        disposition="HELD",
    )

    environment["posted_at"] = None

    environment["receipt_line"][
        "certificate_status"
    ] = "MISSING"

    result = execute_putaway(**environment)

    assert result.success

    assert result.destination_location_code == (
        "TEST-QC"
    )

    assert result.final_stock_status == (
        "QUALITY_HOLD"
    )


# TEST 09

def test_rejected_stock_quarantine(environment):

    environment["allocation"] = replace(
        environment["allocation"],
        disposition="REJECTED",
    )

    environment["receipt_line"][
        "inspection_status"
    ] = "FAILED"

    environment["receipt_line"][
        "discrepancy_reason"
    ] = "INCORRECT_SPECIFICATION"

    result = execute_putaway(**environment)

    assert result.success

    assert result.destination_location_code == (
        "TEST-QTN"
    )

    assert result.final_stock_status == (
        "QUARANTINED"
    )


# TEST 10

def test_damaged_stock_segregation(environment):

    environment["allocation"] = replace(
        environment["allocation"],
        disposition="REJECTED",
    )

    environment["receipt_line"][
        "discrepancy_reason"
    ] = "DAMAGED_MATERIAL"

    result = execute_putaway(**environment)

    assert result.success

    assert result.final_stock_status == "DAMAGED"


# TEST 11

def test_expired_batch_not_released(environment):

    environment["batch"]["expiry_date"] = (
        START.date() - timedelta(days=1)
    )

    result = execute_putaway(**environment)

    assert result.success

    assert result.destination_location_code == (
        "TEST-QTN"
    )

    assert result.final_stock_status == "EXPIRED"


# TEST 12

def test_invalid_certificate_rejected(environment):

    environment["receipt_line"][
        "certificate_status"
    ] = "MISSING"

    with pytest.raises(
        ValueError,
        match="certificate clearance",
    ):

        execute_putaway(**environment)

    assert len(
        environment["ledger"].movements
    ) == 1


# TEST 13

def test_inspection_required(environment):

    environment["receipt_line"][
        "inspected_at"
    ] = None

    with pytest.raises(
        ValueError,
        match="completed inspection",
    ):

        execute_putaway(**environment)


# TEST 14

def test_future_posting_not_used(environment):

    environment["posted_at"] = (
        PUTAWAY_AT + timedelta(hours=1)
    )

    result = execute_putaway(**environment)

    assert not result.success

    assert result.reason == (
        "RECEIPT_NOT_POSTED"
    )


# TEST 15

def test_duplicate_putaway_rejected(environment):

    execute_putaway(**environment)

    count = len(
        environment["ledger"].movements
    )

    with pytest.raises(ValueError):

        execute_putaway(**environment)

    assert len(
        environment["ledger"].movements
    ) == count


# TEST 16

def test_receipt_and_batch_traceability(
    environment,
):

    execute_putaway(**environment)

    for movement in environment[
        "ledger"
    ].movements:

        assert movement[
            "goods_receipt_line_key"
        ] == ("TEST-GRN", 1)

        for field in (
            "source_inventory_key",
            "destination_inventory_key",
        ):

            key = movement[field]

            if key is not None:

                assert key.batch_number == (
                    "TEST-BATCH"
                )

                assert key.sku == "TEST-SKU"


# TEST 17

def test_no_available_stock_at_receiving(
    environment,
):

    execute_putaway(**environment)

    assert all(

        position.key.location_code != "TEST-RCV"

        for position in environment[
            "ledger"
        ].positions.values()

        if (
            position.key.stock_status == "AVAILABLE"
            and position.on_hand_quantity > 0
        )
    )


# TEST 18

def test_blocked_storage_rejected(environment):

    environment["allocator"].locations[
        "TEST-GEN"
    ]["is_blocked"] = True

    result = execute_putaway(**environment)

    assert not result.success

    assert result.reason == (
        "NO_COMPATIBLE_LOCATION"
    )