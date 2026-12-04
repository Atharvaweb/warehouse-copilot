from copy import deepcopy
from dataclasses import dataclass, fields
from datetime import datetime
from decimal import Decimal

from scripts.synthetic.ledger import StockLedger

from scripts.synthetic.storage import (
    StorageAllocator,
    build_storage_demand,
)

from scripts.synthetic.investigations import (
    InvestigationResult,
    validate_investigation_timestamp,
)

from scripts.synthetic.count_execution import (
    get_quantity_increment,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Synthetic approval authority configuration
# --------------------------------------------------

APPROVAL_ROLES = {
    "Operations Manager",
    "Warehouse Supervisor",
}

CRITICAL_APPROVAL_ROLES = {
    "Operations Manager",
}


# --------------------------------------------------
# Adjustment execution result
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class AdjustmentResult:

    success: bool

    discrepancy: dict

    movement_reference: str | None

    previous_quantity: Decimal

    new_quantity: Decimal

    released_weight_kg: Decimal

    released_volume_m3: Decimal

    released_slots: int

    reason: str | None


# --------------------------------------------------
# Validate adjustment approval authority
# --------------------------------------------------

def validate_approving_worker(
    worker: dict,
    discrepancy: dict,
    warehouse_code: str,
) -> None:

    worker_code = worker["worker_code"]

    if not worker_code.strip():

        raise ValueError(
            "Approval worker code cannot be empty"
        )

    if not worker["is_active"]:

        raise ValueError(
            "Approval worker is inactive"
        )

    if worker["warehouse_code"] != warehouse_code:

        raise ValueError(
            "Approval worker warehouse mismatch"
        )

    if worker["department"] != "MANAGEMENT":

        raise ValueError(
            "Worker is not authorised to approve adjustments"
        )

    if worker["job_role"] not in APPROVAL_ROLES:

        raise ValueError(
            "Worker role is not authorised"
        )

    if (
        discrepancy["severity"] == "CRITICAL"

        and worker["job_role"]
        not in CRITICAL_APPROVAL_ROLES
    ):

        raise ValueError(
            "Critical discrepancies require an Operations Manager"
        )

    if worker_code == discrepancy["assigned_worker_code"]:

        raise ValueError(
            "Investigator cannot approve their own adjustment"
        )


# --------------------------------------------------
# Generate a deferred adjustment result
# --------------------------------------------------

def defer_adjustment(
    discrepancy: dict,
    current_quantity: Decimal,
    reason: str,
    attempted_at: datetime,
) -> AdjustmentResult:

    updated = discrepancy.copy()

    existing_notes = (
        updated.get("investigation_notes") or ""
    )

    updated["investigation_notes"] = (

        existing_notes

        + f"\nAdjustment deferred at "
        f"{attempted_at.isoformat()}: {reason}."
    ).strip()

    updated["updated_at"] = attempted_at

    return AdjustmentResult(

        success=False,

        discrepancy=updated,

        movement_reference=None,

        previous_quantity=current_quantity,

        new_quantity=current_quantity,

        released_weight_kg=ZERO,

        released_volume_m3=ZERO,

        released_slots=0,

        reason=reason,
    )


# --------------------------------------------------
# Restore a dataclass without changing its identity
# --------------------------------------------------

def restore_dataclass(
    target,
    snapshot,
) -> None:

    for field in fields(snapshot):

        setattr(

            target,

            field.name,

            getattr(snapshot, field.name),
        )


# --------------------------------------------------
# Execute an authorised inventory adjustment
# --------------------------------------------------

def execute_authorised_adjustment(
    ledger: StockLedger,
    allocator: StorageAllocator,
    investigation: InvestigationResult,
    handling_unit: dict,
    item: dict,
    approving_worker: dict,
    warehouse_code: str,
    approved_at: datetime,
) -> AdjustmentResult:

    """
    Apply a confirmed inventory correction.

    Designed for the single-threaded synthetic
    warehouse simulation.

    No database transaction is created here.
    """

    discrepancy = investigation.discrepancy

    recount = investigation.recount_line

    key = investigation.inventory_key

    # ----------------------------------------------
    # 1. Validate investigation status
    # ----------------------------------------------

    if discrepancy["status"] != "AWAITING_APPROVAL":

        raise ValueError(
            "Discrepancy is not awaiting approval"
        )

    if not investigation.adjustment_required:

        raise ValueError(
            "Investigation does not require adjustment"
        )

    if discrepancy["adjustment_movement_reference"] is not None:

        raise ValueError(
            "Discrepancy already has an adjustment"
        )

    if (
        discrepancy["resolved_at"] is not None

        or discrepancy["resolved_by_worker_code"]
        is not None
    ):

        raise ValueError(
            "Discrepancy already contains resolution audit"
        )

    validate_approving_worker(

        approving_worker,

        discrepancy,

        warehouse_code,
    )

    validate_investigation_timestamp(

        approved_at,

        max(

            discrepancy["detected_at"],

            discrepancy["updated_at"],

            recount["counted_at"],
        ),
    )

    if (
        ledger.last_event_at is not None

        and ledger.last_event_at > approved_at
    ):

        raise ValueError(
            "Ledger contains future movements"
        )

    # ----------------------------------------------
    # 2. Validate inventory and recount identity
    # ----------------------------------------------

    if recount["inventory_key"] != key:

        raise ValueError(
            "Recount inventory identity mismatch"
        )

    if key.stock_status != "AVAILABLE":

        raise ValueError(
            "Adjustment requires available inventory"
        )

    if item["sku"] != key.sku:

        raise ValueError(
            "Adjustment material identity mismatch"
        )

    if key.lpn is None:

        raise ValueError(
            "Adjustment requires a handling unit"
        )

    if handling_unit["lpn"] != key.lpn:

        raise ValueError(
            "Handling unit identity mismatch"
        )

    if handling_unit["status"] != "IN_USE":

        raise ValueError(
            "Handling unit is not in use"
        )

    if (
        handling_unit["current_location_code"]
        != key.location_code
    ):

        raise ValueError(
            "Handling unit location mismatch"
        )

    location = allocator.locations[key.location_code]

    if location["warehouse_code"] != warehouse_code:

        raise ValueError(
            "Inventory warehouse mismatch"
        )

    position = ledger.positions[key]

    if position.updated_at > approved_at:

        raise ValueError(
            "Future inventory update encountered"
        )

    current_quantity = ledger.get_balance(key)

    if current_quantity != recount["expected_quantity"]:

        raise ValueError(
            "System inventory changed since recount"
        )

    if position.last_counted_at != recount["counted_at"]:

        raise ValueError(
            "Recount is no longer the latest inventory count"
        )

    if (
        position.last_movement_at is not None

        and position.last_movement_at
        > recount["counted_at"]
    ):

        raise ValueError(
            "Stock moved after recount"
        )

    # ----------------------------------------------
    # 3. Verify adjustment quantity and direction
    # ----------------------------------------------

    counted_quantity = recount["counted_quantity"]

    variance = counted_quantity - current_quantity

    if not variance.is_finite() or variance == ZERO:

        raise ValueError(
            "Adjustment variance must be finite and nonzero"
        )

    if counted_quantity < ZERO:

        raise ValueError(
            "Counted quantity cannot be negative"
        )

    movement_type = (

        "ADJUSTMENT_IN"

        if variance > ZERO

        else "ADJUSTMENT_OUT"
    )

    quantity = abs(variance)

    if (

        investigation.proposed_adjustment_quantity
        != quantity

        or investigation.proposed_movement_type
        != movement_type
    ):

        raise ValueError(
            "Proposed adjustment does not match recount"
        )

    increment = get_quantity_increment(item)

    if (
        current_quantity % increment != ZERO

        or counted_quantity % increment != ZERO
    ):

        raise ValueError(
            "Invalid adjustment quantity increment"
        )

    new_quantity = current_quantity + variance

    # ----------------------------------------------
    # 4. Validate handling unit allocation
    # ----------------------------------------------

    code, old_demand = allocator.allocations[key.lpn]

    if code != key.location_code:

        raise ValueError(
            "Storage allocation location mismatch"
        )

    if (

        old_demand.quantity != current_quantity

        or old_demand.stock_status != key.stock_status

        or old_demand.warehouse_code != warehouse_code
    ):

        raise ValueError(
            "Storage allocation does not match inventory"
        )

    # The current adjustment workflow assumes
    # a single positive inventory position per HU.

    positive_positions = [

        row

        for row in ledger.positions.values()

        if row.key.lpn == key.lpn

        and row.on_hand_quantity > ZERO
    ]

    if len(positive_positions) != 1:

        raise ValueError(
            "Adjustment requires single-position handling unit"
        )

    # ----------------------------------------------
    # 5. Defer complete shortages until packaging
    # reconciliation is available
    # ----------------------------------------------

    if new_quantity == ZERO:

        return defer_adjustment(

            discrepancy,

            current_quantity,

            "EMPTY_HANDLING_UNIT_RECONCILIATION_REQUIRED",

            approved_at,
        )

    # ----------------------------------------------
    # 6. Recalculate payload and gross weight
    # ----------------------------------------------

    unit_weight = Decimal(
        str(item["unit_weight_kg"])
    )

    tare_weight = Decimal(
        str(handling_unit["tare_weight_kg"])
    )

    maximum_payload = Decimal(
        str(handling_unit["max_payload_kg"])
    )

    if (

        not all(

            value.is_finite()

            for value in (

                unit_weight,

                tare_weight,

                maximum_payload,
            )
        )

        or unit_weight <= ZERO

        or tare_weight < ZERO

        or maximum_payload <= ZERO
    ):

        raise ValueError(
            "Invalid handling unit weight information"
        )

    payload_weight = (
        new_quantity * unit_weight
    )

    if payload_weight > maximum_payload:

        return defer_adjustment(

            discrepancy,

            current_quantity,

            "HANDLING_UNIT_PAYLOAD_EXCEEDED",

            approved_at,
        )

    gross_weight = (

        payload_weight

        + tare_weight
    )

    new_demand = build_storage_demand(

        allocation={

            "lpn": key.lpn,

            "warehouse_code": warehouse_code,

            "quantity": new_quantity,

            "gross_weight_kg": gross_weight,
        },

        handling_unit=handling_unit,

        item=item,

        stock_status=key.stock_status,
    )

    # ----------------------------------------------
    # 7. Preflight storage capacity validation
    # ----------------------------------------------

    preflight = allocator.resize_allocation(

        key.lpn,

        new_demand,

        dry_run=True,
    )

    if not preflight.success:

        return defer_adjustment(

            discrepancy,

            current_quantity,

            preflight.reason or "CAPACITY_VALIDATION_FAILED",

            approved_at,
        )

    # ----------------------------------------------
    # 8. Capture targeted rollback state
    # ----------------------------------------------

    position_snapshot = deepcopy(position)

    occupied = allocator.occupancy[code]

    occupancy_snapshot = deepcopy(occupied)

    allocation_snapshot = allocator.allocations[key.lpn]

    movement_count = len(ledger.movements)

    previous_event_at = ledger.last_event_at

    # ----------------------------------------------
    # 9. Execute adjustment transaction
    # ----------------------------------------------

    try:

        movement = ledger.move(

            movement_type=movement_type,

            sku=key.sku,

            quantity=quantity,

            performed_by_worker_code=(
                approving_worker["worker_code"]
            ),

            performed_at=approved_at,

            source=(

                key

                if movement_type == "ADJUSTMENT_OUT"

                else None
            ),

            destination=(

                key

                if movement_type == "ADJUSTMENT_IN"

                else None
            ),

            reference_type="STOCK_DISCREPANCY",

            reference_number=(
                discrepancy["discrepancy_reference"]
            ),

            reason_code="CONFIRMED_COUNT_VARIANCE",

            notes=(
                "Authorised correction following "
                "physical recount."
            ),
        )

        resized = allocator.resize_allocation(

            key.lpn,

            new_demand,
        )

        if not resized.success:

            raise RuntimeError(

                "Storage resize failed after "
                "successful preflight: "

                f"{resized.reason}"
            )

        if ledger.get_balance(key) != new_quantity:

            raise RuntimeError(
                "Adjusted inventory quantity mismatch"
            )

        if allocator.allocations[key.lpn][1] != new_demand:

            raise RuntimeError(
                "Adjusted storage demand mismatch"
            )

        if not allocator.validate_capacity():

            raise RuntimeError(
                "Storage capacity invariant violated"
            )

        # ------------------------------------------
        # 10. Resolve discrepancy and record audit
        # ------------------------------------------

        updated = discrepancy.copy()

        updated.update({

            "status": "RESOLVED",

            "root_cause_code": (

                discrepancy["root_cause_code"]

                or "UNKNOWN"
            ),

            "resolution_notes": (

                f"Authorised {movement_type} "
                f"of {quantity} units. "

                f"System quantity corrected from "
                f"{current_quantity} to {new_quantity} "

                "following confirmed physical recount. "

                "Storage allocation reconciled."
            ),

            "resolved_at": approved_at,

            "resolved_by_worker_code": (
                approving_worker["worker_code"]
            ),

            "adjustment_movement_reference": (
                movement["movement_reference"]
            ),

            "updated_at": approved_at,
        })

        result = AdjustmentResult(

            success=True,

            discrepancy=updated,

            movement_reference=(
                movement["movement_reference"]
            ),

            previous_quantity=current_quantity,

            new_quantity=new_quantity,

            released_weight_kg=(

                old_demand.gross_weight_kg

                - new_demand.gross_weight_kg
            ),

            released_volume_m3=(

                old_demand.volume_m3

                - new_demand.volume_m3
            ),

            released_slots=(

                old_demand.storage_slots

                - new_demand.storage_slots
            ),

            reason=None,
        )

    # ----------------------------------------------
    # 11. Restore state if execution fails
    # ----------------------------------------------

    except BaseException:

        restore_dataclass(
            position,
            position_snapshot,
        )

        ledger.positions[key] = position

        del ledger.movements[movement_count:]

        ledger.last_event_at = previous_event_at

        restore_dataclass(
            occupied,
            occupancy_snapshot,
        )

        allocator.occupancy[code] = occupied

        allocator.allocations[key.lpn] = (
            allocation_snapshot
        )

        raise

    return result