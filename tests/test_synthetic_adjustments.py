from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from scripts.synthetic.ledger import (
    StockLedger,
    InventoryPositionKey,
)

from scripts.synthetic.storage import (
    StorageAllocator,
    AllocationResult,
    build_storage_demand,
)

from scripts.synthetic.investigations import (
    InvestigationResult,
)

from scripts.synthetic.adjustments import (
    execute_authorised_adjustment,
    validate_approving_worker,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

COUNTED_AT = START + timedelta(days=30)

RECOUNTED_AT = COUNTED_AT + timedelta(hours=4)

APPROVED_AT = RECOUNTED_AT + timedelta(hours=2)

WAREHOUSE = "TEST-WH"

LOCATION = "TEST-GEN"

LPN = "TEST-HU"

SKU = "TEST-SKU"

INVESTIGATOR = "TEST-INVESTIGATOR"

APPROVER = "TEST-MANAGER"


# --------------------------------------------------
# Reusable adjustment test environment
# --------------------------------------------------

@pytest.fixture
def environment():

    ledger = StockLedger()

    key = InventoryPositionKey(

        sku=SKU,

        location_code=LOCATION,

        batch_number="TEST-BATCH",

        lpn=LPN,

        stock_status="AVAILABLE",
    )

    ledger.move(

        movement_type="RECEIPT",

        sku=SKU,

        quantity=D("100"),

        performed_by_worker_code=INVESTIGATOR,

        performed_at=START,

        destination=key,

        goods_receipt_line_key=("TEST-GRN", 1),
    )

    ledger.positions[key].last_counted_at = (
        RECOUNTED_AT
    )

    ledger.positions[key].updated_at = (
        RECOUNTED_AT
    )

    item = {

        "sku": SKU,

        "category": "FASTENERS",

        "unit_of_measure": "EA",

        "unit_weight_kg": D("2"),

        "unit_volume_m3": D("0.01"),
    }

    handling_unit = {

        "lpn": LPN,

        "unit_type": "PALLET",

        "current_location_code": LOCATION,

        "status": "IN_USE",

        "tare_weight_kg": D("25"),

        "max_payload_kg": D("1000"),
    }

    locations = [

        {

            "location_code": LOCATION,

            "warehouse_code": WAREHOUSE,

            "zone_code": "GEN",

            "location_type": "RACK",

            "is_active": True,

            "is_blocked": False,

            "is_pickable": True,

            "max_weight_kg": D("500"),

            "max_volume_m3": D("10"),

            "max_pallets": 5,
        }
    ]

    allocator = StorageAllocator(locations)

    demand = build_storage_demand(

        allocation={

            "lpn": LPN,

            "warehouse_code": WAREHOUSE,

            "quantity": D("100"),

            "gross_weight_kg": D("225"),
        },

        handling_unit=handling_unit,

        item=item,
    )

    assert allocator.allocate(demand).success

    discrepancy = {

        "discrepancy_reference": "TEST-DISC-001",

        "cycle_count_line_key": ("TEST-CC", 1),

        "variance_quantity": D("-6"),

        "status": "AWAITING_APPROVAL",

        "severity": "HIGH",

        "detected_at": COUNTED_AT,

        "assigned_worker_code": INVESTIGATOR,

        "root_cause_code": None,

        "investigation_notes": "Recount confirmed.",

        "resolution_notes": None,

        "resolved_at": None,

        "resolved_by_worker_code": None,

        "adjustment_movement_reference": None,

        "created_at": COUNTED_AT,

        "updated_at": RECOUNTED_AT,
    }

    recount = {

        "count_reference": "TEST-RECOUNT",

        "inventory_key": key,

        "expected_quantity": D("100"),

        "counted_quantity": D("94"),

        "counted_at": RECOUNTED_AT,
    }

    investigation = InvestigationResult(

        discrepancy=discrepancy,

        recount_line=recount,

        adjustment_required=True,

        proposed_adjustment_quantity=D("6"),

        proposed_movement_type="ADJUSTMENT_OUT",

        inventory_key=key,
    )

    approver = {

        "worker_code": APPROVER,

        "warehouse_code": WAREHOUSE,

        "department": "MANAGEMENT",

        "job_role": "Operations Manager",

        "is_active": True,
    }

    return {

        "ledger": ledger,

        "allocator": allocator,

        "investigation": investigation,

        "handling_unit": handling_unit,

        "item": item,

        "approving_worker": approver,

        "warehouse_code": WAREHOUSE,

        "approved_at": APPROVED_AT,
    }


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def set_recount_quantity(
    environment,
    quantity,
):

    investigation = environment["investigation"]

    counted = D(quantity)

    variance = counted - D("100")

    investigation.recount_line[
        "counted_quantity"
    ] = counted

    investigation.discrepancy[
        "variance_quantity"
    ] = variance

    environment["investigation"] = replace(

        investigation,

        proposed_adjustment_quantity=abs(variance),

        proposed_movement_type=(

            "ADJUSTMENT_IN"

            if variance > 0

            else "ADJUSTMENT_OUT"
        ),
    )


def capture_state(environment):

    ledger = environment["ledger"]

    allocator = environment["allocator"]

    return deepcopy({

        "positions": ledger.positions,

        "movements": ledger.movements,

        "last_event_at": ledger.last_event_at,

        "occupancy": allocator.occupancy,

        "allocations": allocator.allocations,

        "handling_unit": environment["handling_unit"],

        "investigation": environment["investigation"],
    })


# TEST 01 - Successful shortage adjustment

def test_shortage_adjustment(environment):

    result = execute_authorised_adjustment(
        **environment
    )

    assert result.success

    assert result.previous_quantity == 100

    assert result.new_quantity == 94

    assert result.discrepancy["status"] == "RESOLVED"

    key = environment["investigation"].inventory_key

    assert environment["ledger"].get_balance(key) == 94


# TEST 02 - Successful excess adjustment

def test_excess_adjustment(environment):

    set_recount_quantity(environment, "106")

    result = execute_authorised_adjustment(
        **environment
    )

    assert result.success

    assert result.new_quantity == 106

    movement = environment["ledger"].movements[-1]

    assert movement["movement_type"] == "ADJUSTMENT_IN"

    assert movement["quantity"] == 6


# TEST 03 - Shortage movement direction

def test_shortage_movement_direction(environment):

    execute_authorised_adjustment(**environment)

    movement = environment["ledger"].movements[-1]

    assert movement["movement_type"] == "ADJUSTMENT_OUT"

    assert movement["source_inventory_key"] is not None

    assert movement["destination_inventory_key"] is None


# TEST 04 - Adjustment movement reference

def test_movement_reference(environment):

    result = execute_authorised_adjustment(
        **environment
    )

    movement = environment["ledger"].movements[-1]

    assert result.movement_reference == (
        movement["movement_reference"]
    )

    assert result.discrepancy[
        "adjustment_movement_reference"
    ] == result.movement_reference

    assert movement["reference_type"] == (
        "STOCK_DISCREPANCY"
    )

    assert movement["reference_number"] == (
        "TEST-DISC-001"
    )


# TEST 05 - Resolution audit

def test_resolution_audit(environment):

    result = execute_authorised_adjustment(
        **environment
    )

    row = result.discrepancy

    assert row["resolved_at"] == APPROVED_AT

    assert row["resolved_by_worker_code"] == APPROVER

    assert row["resolution_notes"]

    assert row["root_cause_code"] == "UNKNOWN"


# TEST 06 - Original discrepancy not mutated

def test_original_discrepancy_preserved(environment):

    original = deepcopy(
        environment["investigation"].discrepancy
    )

    execute_authorised_adjustment(**environment)

    assert environment["investigation"].discrepancy == (
        original
    )


# TEST 07 - Weight capacity reconciliation

def test_weight_reconciliation(environment):

    result = execute_authorised_adjustment(
        **environment
    )

    occupied = environment["allocator"].occupancy[LOCATION]

    assert occupied.used_weight_kg == D("213")

    assert result.released_weight_kg == D("12")


# TEST 08 - Volume capacity reconciliation

def test_volume_reconciliation(environment):

    result = execute_authorised_adjustment(
        **environment
    )

    assert result.released_volume_m3 == D("0.072")


# TEST 09 - Storage slot preservation

def test_slot_preservation(environment):

    result = execute_authorised_adjustment(
        **environment
    )

    assert result.released_slots == 0

    assert environment["allocator"].occupancy[
        LOCATION
    ].used_slots == 1


# TEST 10 - Independent ledger reconciliation

def test_ledger_reconciliation(environment):

    execute_authorised_adjustment(**environment)

    assert environment["ledger"].validate_balances()


# TEST 11 - Storage capacity reconciliation

def test_capacity_reconciliation(environment):

    execute_authorised_adjustment(**environment)

    assert environment["allocator"].validate_capacity()

    demand = environment["allocator"].allocations[LPN][1]

    assert demand.quantity == 94


# TEST 12 - Inactive approval worker

def test_inactive_approver(environment):

    environment["approving_worker"]["is_active"] = False

    with pytest.raises(
        ValueError,
        match="inactive",
    ):

        execute_authorised_adjustment(**environment)


# TEST 13 - Unauthorised department

def test_unauthorised_department(environment):

    environment["approving_worker"][
        "department"
    ] = "OUTBOUND"

    with pytest.raises(
        ValueError,
        match="not authorised",
    ):

        execute_authorised_adjustment(**environment)


# TEST 14 - Unauthorised job role

def test_unauthorised_role(environment):

    environment["approving_worker"][
        "job_role"
    ] = "Warehouse Administrator"

    with pytest.raises(
        ValueError,
        match="not authorised",
    ):

        execute_authorised_adjustment(**environment)


# TEST 15 - Cross-warehouse approval

def test_warehouse_mismatch(environment):

    environment["approving_worker"][
        "warehouse_code"
    ] = "OTHER"

    with pytest.raises(
        ValueError,
        match="warehouse mismatch",
    ):

        execute_authorised_adjustment(**environment)


# TEST 16 - Separation of duties

def test_self_approval_rejected(environment):

    environment["approving_worker"][
        "worker_code"
    ] = INVESTIGATOR

    with pytest.raises(
        ValueError,
        match="cannot approve their own",
    ):

        execute_authorised_adjustment(**environment)


# TEST 17 - Supervisor approval permitted

def test_supervisor_approval(environment):

    environment["approving_worker"][
        "job_role"
    ] = "Warehouse Supervisor"

    result = execute_authorised_adjustment(
        **environment
    )

    assert result.success


# TEST 18 - Critical discrepancy requires manager

def test_critical_requires_manager(environment):

    environment["approving_worker"][
        "job_role"
    ] = "Warehouse Supervisor"

    environment["investigation"].discrepancy[
        "severity"
    ] = "CRITICAL"

    with pytest.raises(
        ValueError,
        match="require an Operations Manager",
    ):

        execute_authorised_adjustment(**environment)


# TEST 19 - Invalid discrepancy status

def test_invalid_status(environment):

    environment["investigation"].discrepancy[
        "status"
    ] = "OPEN"

    with pytest.raises(
        ValueError,
        match="not awaiting approval",
    ):

        execute_authorised_adjustment(**environment)


# TEST 20 - Stale quantity rejection

def test_stale_quantity(environment):

    environment["investigation"].recount_line[
        "expected_quantity"
    ] = D("99")

    with pytest.raises(
        ValueError,
        match="changed since recount",
    ):

        execute_authorised_adjustment(**environment)


# TEST 21 - Duplicate adjustment prevention

def test_duplicate_adjustment(environment):

    result = execute_authorised_adjustment(
        **environment
    )

    environment["investigation"] = replace(

        environment["investigation"],

        discrepancy=result.discrepancy,
    )

    with pytest.raises(
        ValueError,
        match="not awaiting approval",
    ):

        execute_authorised_adjustment(**environment)


# TEST 22 - Complete shortage deferred

def test_complete_shortage_deferred(environment):

    set_recount_quantity(environment, "0")

    before = capture_state(environment)

    result = execute_authorised_adjustment(
        **environment
    )

    assert not result.success

    assert result.reason == (
        "EMPTY_HANDLING_UNIT_RECONCILIATION_REQUIRED"
    )

    assert result.discrepancy["status"] == (
        "AWAITING_APPROVAL"
    )

    assert capture_state(environment) == before


# TEST 23 - Payload overflow deferred

def test_payload_overflow(environment):

    set_recount_quantity(environment, "600")

    before = capture_state(environment)

    result = execute_authorised_adjustment(
        **environment
    )

    assert not result.success

    assert result.reason == (
        "HANDLING_UNIT_PAYLOAD_EXCEEDED"
    )

    assert capture_state(environment) == before


# TEST 24 - Storage capacity overflow deferred

def test_storage_overflow(environment):

    set_recount_quantity(environment, "300")

    before = capture_state(environment)

    result = execute_authorised_adjustment(
        **environment
    )

    assert not result.success

    assert result.reason == (
        "INSUFFICIENT_STORAGE_CAPACITY"
    )

    assert capture_state(environment) == before


# TEST 25 - Adjustment chronology

def test_adjustment_chronology(environment):

    environment["approved_at"] = (

        RECOUNTED_AT - timedelta(minutes=1)
    )

    with pytest.raises(
        ValueError,
        match="out of order",
    ):

        execute_authorised_adjustment(**environment)


# TEST 26 - Proposed quantity mismatch

def test_proposed_quantity_mismatch(environment):

    environment["investigation"] = replace(

        environment["investigation"],

        proposed_adjustment_quantity=D("99"),
    )

    with pytest.raises(
        ValueError,
        match="does not match recount",
    ):

        execute_authorised_adjustment(**environment)


# TEST 27 - Handling unit identity mismatch

def test_handling_unit_mismatch(environment):

    environment["handling_unit"]["lpn"] = "OTHER"

    with pytest.raises(
        ValueError,
        match="identity mismatch",
    ):

        execute_authorised_adjustment(**environment)


# TEST 28 - Failure injection after ledger update

def test_rollback_after_ledger_update(
    environment,
    monkeypatch,
):

    allocator = environment["allocator"]

    original_resize = allocator.resize_allocation

    before = capture_state(environment)

    def failing_resize(
        lpn,
        new_demand,
        dry_run=False,
    ):

        if dry_run:

            return original_resize(
                lpn,
                new_demand,
                dry_run=True,
            )

        raise RuntimeError(
            "Injected storage failure"
        )

    monkeypatch.setattr(

        allocator,

        "resize_allocation",

        failing_resize,
    )

    with pytest.raises(
        RuntimeError,
        match="Injected storage failure",
    ):

        execute_authorised_adjustment(**environment)

    assert capture_state(environment) == before

    assert environment["ledger"].validate_balances()

    assert allocator.validate_capacity()


# TEST 29 - Failure injection after storage mutation

def test_rollback_after_storage_mutation(
    environment,
    monkeypatch,
):

    allocator = environment["allocator"]

    original_resize = allocator.resize_allocation

    before = capture_state(environment)

    def failing_resize(
        lpn,
        new_demand,
        dry_run=False,
    ):

        result = original_resize(

            lpn,

            new_demand,

            dry_run=dry_run,
        )

        if not dry_run:

            raise RuntimeError(
                "Injected failure after storage mutation"
            )

        return result

    monkeypatch.setattr(

        allocator,

        "resize_allocation",

        failing_resize,
    )

    with pytest.raises(
        RuntimeError,
        match="after storage mutation",
    ):

        execute_authorised_adjustment(**environment)

    assert capture_state(environment) == before


# TEST 30 - Failure injection after movement insertion

def test_rollback_after_movement_insertion(
    environment,
    monkeypatch,
):

    ledger = environment["ledger"]

    original_move = ledger.move

    before = capture_state(environment)

    def failing_move(*args, **kwargs):

        original_move(*args, **kwargs)

        raise RuntimeError(
            "Injected movement insertion failure"
        )

    monkeypatch.setattr(

        ledger,

        "move",

        failing_move,
    )

    with pytest.raises(
        RuntimeError,
        match="movement insertion failure",
    ):

        execute_authorised_adjustment(**environment)

    assert capture_state(environment) == before

    assert ledger.validate_balances()


# TEST 31 - Unsuccessful storage result triggers rollback

def test_unsuccessful_resize_rollback(
    environment,
    monkeypatch,
):

    allocator = environment["allocator"]

    original_resize = allocator.resize_allocation

    before = capture_state(environment)

    def failing_resize(
        lpn,
        new_demand,
        dry_run=False,
    ):

        if dry_run:

            return original_resize(

                lpn,

                new_demand,

                dry_run=True,
            )

        return AllocationResult(

            success=False,

            lpn=lpn,

            location_code=LOCATION,

            reason="INJECTED_FAILURE",
        )

    monkeypatch.setattr(

        allocator,

        "resize_allocation",

        failing_resize,
    )

    with pytest.raises(
        RuntimeError,
        match="failed after successful preflight",
    ):

        execute_authorised_adjustment(**environment)

    assert capture_state(environment) == before


# TEST 32 - Movement references remain consistent
# after failed transaction and successful retry

def test_retry_after_rollback(
    environment,
    monkeypatch,
):

    allocator = environment["allocator"]

    original_resize = allocator.resize_allocation

    def failing_resize(
        lpn,
        new_demand,
        dry_run=False,
    ):

        if dry_run:

            return original_resize(

                lpn,

                new_demand,

                dry_run=True,
            )

        raise RuntimeError(
            "Injected retry failure"
        )

    with monkeypatch.context() as patch:

        patch.setattr(

            allocator,

            "resize_allocation",

            failing_resize,
        )

        with pytest.raises(RuntimeError):

            execute_authorised_adjustment(
                **environment
            )

    result = execute_authorised_adjustment(
        **environment
    )

    assert result.success

    assert result.movement_reference == (
        "SYN-MOV-000000002"
    )

    assert len(environment["ledger"].movements) == 2