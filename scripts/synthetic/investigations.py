from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from scripts.synthetic.discrepancies import (
    PhysicalCountResult,
    simulate_recount,
)

from scripts.synthetic.ledger import (
    InventoryPositionKey,
    StockLedger,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Investigation result
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class InvestigationResult:

    discrepancy: dict

    recount_line: dict

    adjustment_required: bool

    proposed_adjustment_quantity: Decimal

    proposed_movement_type: str | None

    inventory_key: InventoryPositionKey


# --------------------------------------------------
# Validate investigation timestamps
# --------------------------------------------------

def validate_investigation_timestamp(
    timestamp: datetime,
    earliest_at: datetime,
) -> None:

    if (
        timestamp.tzinfo is None
        or timestamp.utcoffset() is None
    ):

        raise ValueError(
            "Investigation timestamp must be timezone-aware"
        )

    if timestamp < earliest_at:

        raise ValueError(
            "Investigation timestamp is out of order"
        )


# --------------------------------------------------
# Validate assigned investigator
# --------------------------------------------------

def validate_investigator(
    worker: dict,
    warehouse_code: str,
) -> None:

    if not worker["worker_code"].strip():

        raise ValueError(
            "Investigator code cannot be empty"
        )

    if not worker["is_active"]:

        raise ValueError(
            "Investigator is inactive"
        )

    if worker["department"] != "STOCK_CONTROL":

        raise ValueError(
            "Investigator must belong to stock control"
        )

    if worker["warehouse_code"] != warehouse_code:

        raise ValueError(
            "Investigator warehouse mismatch"
        )


# --------------------------------------------------
# Open an investigation
# --------------------------------------------------

def start_investigation(
    discrepancy: dict,
    worker: dict,
    warehouse_code: str,
    started_at: datetime,
) -> dict:

    if discrepancy["status"] != "OPEN":

        raise ValueError(
            "Only open discrepancies can be investigated"
        )

    validate_investigator(
        worker,
        warehouse_code,
    )

    validate_investigation_timestamp(
        started_at,
        max(
            discrepancy["detected_at"],
            discrepancy["updated_at"],
        ),
    )

    updated = discrepancy.copy()

    updated.update({

        "status": "UNDER_INVESTIGATION",

        "assigned_worker_code": (
            worker["worker_code"]
        ),

        "investigation_notes": (
            "Investigator assigned. "
            "Physical recount required."
        ),

        "updated_at": started_at,
    })

    return updated


# --------------------------------------------------
# Investigate discrepancy through physical recount
# --------------------------------------------------

def investigate_with_recount(
    ledger: StockLedger,
    discrepancy: dict,
    original_count_line: dict,
    original_observation: PhysicalCountResult,
    worker: dict,
    warehouse_code: str,
    locations: dict,
    recount_reference: str,
    recounted_at: datetime,
) -> InvestigationResult:

    """
    Perform an accurate recount against the
    original inventory snapshot.

    Never modify inventory quantities directly.

    Confirmed physical discrepancies require
    a separate approval and adjustment workflow.
    """

    # ----------------------------------------------
    # 1. Validate investigation status
    # ----------------------------------------------

    if discrepancy["status"] != (
        "UNDER_INVESTIGATION"
    ):

        raise ValueError(
            "Discrepancy must be under investigation"
        )

    validate_investigator(
        worker,
        warehouse_code,
    )

    if discrepancy["assigned_worker_code"] != (
        worker["worker_code"]
    ):

        raise ValueError(
            "Worker is not the assigned investigator"
        )

    validate_investigation_timestamp(
        recounted_at,
        max(
            discrepancy["detected_at"],
            discrepancy["updated_at"],
        ),
    )

    if (
        ledger.last_event_at is not None
        and ledger.last_event_at > recounted_at
    ):

        raise ValueError(
            "Ledger contains future movements"
        )

    if (
        not recount_reference.strip()
        or len(recount_reference) > 50
    ):

        raise ValueError(
            "Invalid recount reference"
        )

    if recount_reference == (
        original_count_line["count_reference"]
    ):

        raise ValueError(
            "Recount requires a new count reference"
        )

    # ----------------------------------------------
    # 2. Validate original count evidence
    # ----------------------------------------------

    original_line_key = (

        original_count_line["count_reference"],

        original_count_line["line_number"],
    )

    if discrepancy["cycle_count_line_key"] != (
        original_line_key
    ):

        raise ValueError(
            "Discrepancy count line mismatch"
        )

    expected = original_count_line[
        "expected_quantity"
    ]

    counted = original_count_line[
        "counted_quantity"
    ]

    if counted is None:

        raise ValueError(
            "Original count is incomplete"
        )

    if (
        original_observation.expected_quantity
        != expected

        or original_observation.counted_quantity
        != counted
    ):

        raise ValueError(
            "Original observation mismatch"
        )

    if (
        not original_observation.discrepancy_detected

        or discrepancy["variance_quantity"]
        != counted - expected

        or discrepancy["variance_quantity"] == ZERO
    ):

        raise ValueError(
            "Original discrepancy evidence is invalid"
        )

    if recounted_at < original_count_line["counted_at"]:

        raise ValueError(
            "Recount precedes original count"
        )

    # ----------------------------------------------
    # 3. Verify inventory snapshot remains valid
    # ----------------------------------------------

    key = original_count_line[
        "inventory_key"
    ]

    location = locations[
        key.location_code
    ]

    if location["warehouse_code"] != warehouse_code:

        raise ValueError(
            "Inventory warehouse mismatch"
        )

    position = ledger.positions[key]

    if position.updated_at > recounted_at:

        raise ValueError(
            "Future inventory update encountered"
        )

    if ledger.get_balance(key) != expected:

        raise ValueError(
            "System inventory changed since original count"
        )

    if (
        position.last_movement_at is not None

        and position.last_movement_at
        > original_count_line["counted_at"]
    ):

        raise ValueError(
            "Intervening stock movement requires new snapshot"
        )

    if (
        position.last_counted_at is not None

        and position.last_counted_at
        > original_count_line["counted_at"]
    ):

        raise ValueError(
            "Inventory has already been counted again"
        )

    # ----------------------------------------------
    # 4. Generate accurate recount evidence
    # ----------------------------------------------

    recount = simulate_recount(
        original_observation
    )

    recount_line = {

        "count_reference": recount_reference,

        "inventory_key": key,

        "line_number": 1,

        "expected_quantity": (
            ledger.get_balance(key)
        ),

        "counted_quantity": (
            recount.counted_quantity
        ),

        "snapshot_at": recounted_at,

        "counted_at": recounted_at,

        "counted_by_worker_code": (
            worker["worker_code"]
        ),

        "notes": (
            f"Recount for discrepancy "
            f"{discrepancy['discrepancy_reference']}."
        ),

        "created_at": recounted_at,

        "updated_at": recounted_at,
    }

    updated = discrepancy.copy()

    updated["updated_at"] = recounted_at

    # ----------------------------------------------
    # 5. Recount clears original discrepancy
    # ----------------------------------------------

    if not recount.discrepancy_detected:

        updated.update({

            "status": "RESOLVED",

            "root_cause_code": "COUNTING_ERROR",

            "investigation_notes": (
                "Accurate recount matches system stock. "
                "No intervening stock movements identified."
            ),

            "resolution_notes": (
                "Original count corrected through recount. "
                "Inventory adjustment not required."
            ),

            "resolved_at": recounted_at,

            "resolved_by_worker_code": (
                worker["worker_code"]
            ),

            "adjustment_movement_reference": None,
        })

        adjustment_required = False

        proposed_quantity = ZERO

        proposed_movement = None

    # ----------------------------------------------
    # 6. Recount confirms physical discrepancy
    # ----------------------------------------------

    else:

        updated.update({

            "status": "AWAITING_APPROVAL",

            "root_cause_code": None,

            "investigation_notes": (

                f"Recount confirmed physical quantity "
                f"{recount.counted_quantity} against "
                f"system quantity {expected}. "

                f"Confirmed variance: "
                f"{recount.variance_quantity}. "

                "Underlying root cause not established. "
                "Inventory correction requires approval."
            ),

            "resolution_notes": None,

            "resolved_at": None,

            "resolved_by_worker_code": None,

            "adjustment_movement_reference": None,
        })

        adjustment_required = True

        proposed_quantity = abs(
            recount.variance_quantity
        )

        proposed_movement = (

            "ADJUSTMENT_IN"

            if recount.variance_quantity > ZERO

            else "ADJUSTMENT_OUT"
        )

    # ----------------------------------------------
    # 7. Record counting audit timestamps
    # ----------------------------------------------

    position.last_counted_at = recounted_at

    position.updated_at = recounted_at

    return InvestigationResult(

        discrepancy=updated,

        recount_line=recount_line,

        adjustment_required=adjustment_required,

        proposed_adjustment_quantity=(
            proposed_quantity
        ),

        proposed_movement_type=(
            proposed_movement
        ),

        inventory_key=key,
    )