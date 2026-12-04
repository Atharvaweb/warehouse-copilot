from dataclasses import dataclass, replace
from datetime import datetime

from scripts.synthetic.ledger import (
    InventoryPositionKey,
    StockLedger,
)

from scripts.synthetic.repacking import (
    RepackedHandlingUnit,
)

from scripts.synthetic.storage import (
    StorageAllocator,
    build_storage_demand,
)


# --------------------------------------------------
# Put-away execution result
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class PutawayResult:

    lpn: str

    success: bool

    source_location_code: str

    destination_location_code: str | None

    final_stock_status: str

    reason: str | None

    movement_references: tuple[str, ...]

    attempted_at: datetime


# --------------------------------------------------
# Determine final stock status
# --------------------------------------------------

def determine_stock_status(
    allocation: RepackedHandlingUnit,
    receipt_line: dict,
    batch: dict | None,
    performed_at: datetime,
) -> str:

    if allocation.disposition == "REJECTED":

        reasons = (
            receipt_line.get("discrepancy_reason")
            or ""
        ).split("; ")

        if (
            "DAMAGED_MATERIAL" in reasons
            and "INCORRECT_SPECIFICATION" not in reasons
        ):

            return "DAMAGED"

        return "QUARANTINED"

    if allocation.disposition == "HELD":

        return "QUALITY_HOLD"

    if allocation.disposition != "ACCEPTED":

        raise ValueError(
            "Unsupported quality disposition"
        )

    if batch is not None:

        expiry_date = batch.get("expiry_date")

        if (
            expiry_date is not None
            and performed_at.date() > expiry_date
        ):

            return "EXPIRED"

    return "AVAILABLE"


# --------------------------------------------------
# Execute physical put-away
# --------------------------------------------------

def execute_putaway(
    ledger: StockLedger,
    allocator: StorageAllocator,
    allocation: RepackedHandlingUnit,
    handling_unit: dict,
    item: dict,
    warehouse_code: str,
    receipt_line_key: tuple[str, int],
    receipt_line: dict,
    batch: dict | None,
    posted_at: datetime | None,
    worker_code: str,
    performed_at: datetime,
) -> PutawayResult:

    source = allocation.inventory_key

    quantity = allocation.quantity

    # ----------------------------------------------
    # 1. Validate the existing physical stock
    # ----------------------------------------------

    if (
        performed_at.tzinfo is None
        or performed_at.utcoffset() is None
    ):

        raise ValueError(
            "Put-away timestamp must be timezone-aware"
        )

    if (
        ledger.last_event_at is not None
        and performed_at < ledger.last_event_at
    ):

        raise ValueError(
            "Put-away event is not chronological"
        )

    if not worker_code or not worker_code.strip():

        raise ValueError(
            "Put-away worker is required"
        )

    if source.stock_status != "QUALITY_HOLD":

        raise ValueError(
            "Put-away source must be quality-held stock"
        )

    if handling_unit["lpn"] != allocation.lpn:

        raise ValueError(
            "Handling unit identity mismatch"
        )

    if handling_unit["current_location_code"] != (
        source.location_code
    ):

        raise ValueError(
            "Handling unit location mismatch"
        )

    if ledger.get_balance(source) != quantity:

        raise ValueError(
            "Put-away source quantity mismatch"
        )

    if item["sku"] != source.sku:

        raise ValueError(
            "Put-away material identity mismatch"
        )

    if (
        allocator.locations[source.location_code]
        ["warehouse_code"] != warehouse_code
    ):

        raise ValueError(
            "Put-away warehouse mismatch"
        )

    # ----------------------------------------------
    # 2. Determine permitted stock status
    # ----------------------------------------------

    inspected_at = receipt_line["inspected_at"]

    if (
        inspected_at is None
        or inspected_at > performed_at
    ):

        raise ValueError(
            "Put-away requires completed inspection"
        )

    if allocation.disposition == "ACCEPTED":

        if (
            posted_at is None
            or posted_at > performed_at
        ):

            return PutawayResult(
                lpn=allocation.lpn,
                success=False,
                source_location_code=source.location_code,
                destination_location_code=None,
                final_stock_status="QUALITY_HOLD",
                reason="RECEIPT_NOT_POSTED",
                movement_references=(),
                attempted_at=performed_at,
            )

        if receipt_line["certificate_status"] not in (
            "VERIFIED",
            "NOT_REQUIRED",
        ):

            raise ValueError(
                "Material lacks certificate clearance"
            )

        if receipt_line["inspection_status"] not in (
            "PASSED",
            "PARTIAL",
            "NOT_REQUIRED",
        ):

            raise ValueError(
                "Material lacks inspection clearance"
            )

    final_status = determine_stock_status(
        allocation,
        receipt_line,
        batch,
        performed_at,
    )

    # ----------------------------------------------
    # 3. Construct physical storage demand
    # ----------------------------------------------

    storage_demand = build_storage_demand(

        allocation={

            "lpn": allocation.lpn,

            "warehouse_code": warehouse_code,

            "quantity": quantity,

            "gross_weight_kg": (
                allocation.gross_weight_kg
            ),
        },

        handling_unit=handling_unit,

        item=item,

        stock_status=final_status,
    )

    # ----------------------------------------------
    # 4. Reserve suitable storage capacity
    # ----------------------------------------------

    location_result = allocator.allocate(
        storage_demand
    )

    if not location_result.success:

        return PutawayResult(

            lpn=allocation.lpn,

            success=False,

            source_location_code=(
                source.location_code
            ),

            destination_location_code=None,

            final_stock_status="QUALITY_HOLD",

            reason=location_result.reason,

            movement_references=(),

            attempted_at=performed_at,
        )

    destination_code = (
        location_result.location_code
    )

    destination = replace(

        source,

        location_code=destination_code,

        stock_status=final_status,
    )

    movement_references = []

    # ----------------------------------------------
    # 5. Execute operational stock movements
    # ----------------------------------------------

    if final_status == "AVAILABLE":

        # First move physical stock into storage
        # while retaining its restricted status.

        storage_hold = replace(

            source,

            location_code=destination_code,

            stock_status="QUALITY_HOLD",
        )

        movement = ledger.move(

            movement_type="PUTAWAY",

            sku=source.sku,

            quantity=quantity,

            performed_by_worker_code=worker_code,

            performed_at=performed_at,

            source=source,

            destination=storage_hold,

            goods_receipt_line_key=receipt_line_key,

            reference_type="GRN",

            reference_number=receipt_line_key[0],

            notes=(
                "Accepted material moved into "
                "capacity-validated storage."
            ),
        )

        movement_references.append(
            movement["movement_reference"]
        )

        # Release stock only after successful
        # physical storage allocation.

        movement = ledger.move(

            movement_type="QUALITY_RELEASE",

            sku=source.sku,

            quantity=quantity,

            performed_by_worker_code=worker_code,

            performed_at=performed_at,

            source=storage_hold,

            destination=destination,

            goods_receipt_line_key=receipt_line_key,

            reference_type="GRN",

            reference_number=receipt_line_key[0],

            reason_code="QUALITY_AND_POSTING_CLEARED",

            notes=(
                "Material available for "
                "operational allocation."
            ),
        )

        movement_references.append(
            movement["movement_reference"]
        )

    elif final_status == "QUALITY_HOLD":

        movement = ledger.move(

            movement_type="PUTAWAY",

            sku=source.sku,

            quantity=quantity,

            performed_by_worker_code=worker_code,

            performed_at=performed_at,

            source=source,

            destination=destination,

            goods_receipt_line_key=receipt_line_key,

            reference_type="GRN",

            reference_number=receipt_line_key[0],

            notes=(
                "Restricted stock moved to "
                "quality-controlled storage."
            ),
        )

        movement_references.append(
            movement["movement_reference"]
        )

    else:

        movement = ledger.move(

            movement_type="QUARANTINE",

            sku=source.sku,

            quantity=quantity,

            performed_by_worker_code=worker_code,

            performed_at=performed_at,

            source=source,

            destination=destination,

            goods_receipt_line_key=receipt_line_key,

            reference_type="GRN",

            reference_number=receipt_line_key[0],

            reason_code=final_status,

            notes=(
                "Nonconforming material "
                "moved to segregated storage."
            ),
        )

        movement_references.append(
            movement["movement_reference"]
        )

    # ----------------------------------------------
    # 6. Update physical handling unit location
    # ----------------------------------------------

    handling_unit["current_location_code"] = (
        destination_code
    )

    handling_unit["updated_at"] = performed_at

    if ledger.get_balance(source) != 0:

        raise RuntimeError(
            "Source balance was not fully transferred"
        )

    if ledger.get_balance(destination) != quantity:

        raise RuntimeError(
            "Destination quantity mismatch"
        )

    return PutawayResult(

        lpn=allocation.lpn,

        success=True,

        source_location_code=source.location_code,

        destination_location_code=destination_code,

        final_stock_status=final_status,

        reason=None,

        movement_references=tuple(
            movement_references
        ),

        attempted_at=performed_at,
    )