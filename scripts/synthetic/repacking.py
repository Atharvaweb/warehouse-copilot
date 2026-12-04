from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from scripts.synthetic.ledger import (
    InventoryPositionKey,
    StockLedger,
)

from scripts.synthetic.quality import (
    QualitySegregationPlan,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Individual repacked handling unit
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class RepackedHandlingUnit:

    source_lpn: str

    lpn: str

    inventory_key: InventoryPositionKey

    quantity: Decimal

    disposition: str

    payload_weight_kg: Decimal

    gross_weight_kg: Decimal


# --------------------------------------------------
# Repacking execution result
# --------------------------------------------------

@dataclass(slots=True)
class RepackingResult:

    allocations: list[RepackedHandlingUnit]

    new_handling_units: list[dict]

    movement_references: list[str]

    total_quantity: Decimal


# --------------------------------------------------
# Execute quality segregation plan
# --------------------------------------------------

def execute_quality_repacking(
    ledger: StockLedger,
    plan: QualitySegregationPlan,
    handling_units: dict[str, dict],
    source_positions: dict[
        str, InventoryPositionKey
    ],
    items: dict[str, dict],
    receipt_line_key: tuple[str, int],
    worker_code: str,
    performed_at: datetime,
) -> RepackingResult:

    """
    Execute physical repacking without releasing
    material into available inventory.

    Validate the complete plan before applying
    stock movements.
    """

    allocations_by_source = defaultdict(list)

    target_lpns = set()

    # ----------------------------------------------
    # 1. Validate execution attributes
    # ----------------------------------------------

    if not worker_code or not worker_code.strip():

        raise ValueError(
            "Repacking worker is required"
        )

    if (
        performed_at.tzinfo is None
        or performed_at.utcoffset() is None
    ):

        raise ValueError(
            "Repacking timestamp must be timezone-aware"
        )

    if (
        ledger.last_event_at is not None
        and performed_at < ledger.last_event_at
    ):

        raise ValueError(
            "Repacking event is not chronological"
        )

    if (
        len(receipt_line_key) != 2
        or not receipt_line_key[0]
        or receipt_line_key[1] <= 0
    ):

        raise ValueError(
            "Invalid goods receipt line reference"
        )

    # ----------------------------------------------
    # 2. Validate segregation plan
    # ----------------------------------------------

    for allocation in plan.allocations:

        if allocation.quantity <= ZERO:

            raise ValueError(
                "Repacking quantity must be positive"
            )

        if allocation.disposition not in (
            "ACCEPTED",
            "HELD",
            "REJECTED",
        ):

            raise ValueError(
                "Invalid quality disposition"
            )

        if allocation.target_lpn in target_lpns:

            raise ValueError(
                "Duplicate target handling unit"
            )

        target_lpns.add(
            allocation.target_lpn
        )

        if allocation.requires_repack != (
            allocation.source_lpn
            != allocation.target_lpn
        ):

            raise ValueError(
                "Inconsistent repacking requirement"
            )

        if allocation.requires_repack:

            if allocation.target_lpn in handling_units:

                raise ValueError(
                    "Target handling unit already exists"
                )

        allocations_by_source[
            allocation.source_lpn
        ].append(allocation)

    if sum(
        (
            row.quantity
            for row in plan.allocations
        ),
        ZERO,
    ) != plan.received_quantity:

        raise ValueError(
            "Repacking plan quantity mismatch"
        )

    # ----------------------------------------------
    # 3. Prepare all movements and new HUs
    # ----------------------------------------------

    prepared_allocations = []

    new_handling_units = []

    pending_movements = []

    for source_lpn, parts in (
        allocations_by_source.items()
    ):

        source_key = source_positions[
            source_lpn
        ]

        original_hu = handling_units[
            source_lpn
        ]

        ledger.validate_position_key(
            source_key
        )

        if source_key.lpn != source_lpn:

            raise ValueError(
                "Source handling unit mismatch"
            )

        if source_key.stock_status != "QUALITY_HOLD":

            raise ValueError(
                "Repacking requires quality-held stock"
            )

        if original_hu["current_location_code"] != (
            source_key.location_code
        ):

            raise ValueError(
                "Handling unit location mismatch"
            )

        expected_quantity = sum(
            (
                part.quantity
                for part in parts
            ),
            ZERO,
        )

        if ledger.get_balance(source_key) != (
            expected_quantity
        ):

            raise ValueError(
                "Source inventory quantity mismatch"
            )

        retained_parts = [
            part
            for part in parts
            if not part.requires_repack
        ]

        if len(retained_parts) != 1:

            raise ValueError(
                "Exactly one portion must retain original LPN"
            )

        item = items[source_key.sku]

        unit_weight = Decimal(
            str(item["unit_weight_kg"])
        )

        tare_weight = Decimal(
            str(original_hu["tare_weight_kg"])
        )

        maximum_payload = Decimal(
            str(original_hu["max_payload_kg"])
        )

        if (
            not unit_weight.is_finite()
            or not tare_weight.is_finite()
            or not maximum_payload.is_finite()
            or unit_weight <= ZERO
            or tare_weight < ZERO
            or maximum_payload <= ZERO
        ):

            raise ValueError(
                "Invalid handling unit weight specification"
            )

        for part in parts:

            if (
                part.sku != source_key.sku
                or part.batch_number
                != source_key.batch_number
            ):

                raise ValueError(
                    "Repacking material identity mismatch"
                )

            payload_weight = (
                part.quantity * unit_weight
            )

            if payload_weight > maximum_payload:

                raise ValueError(
                    "Repacked handling unit exceeds payload"
                )

            destination_key = replace(
                source_key,
                lpn=part.target_lpn,
            )

            if part.requires_repack:

                if destination_key in ledger.positions:

                    raise ValueError(
                        "Target inventory position already exists"
                    )

                new_hu = original_hu.copy()

                new_hu.update({

                    "lpn": part.target_lpn,

                    "external_reference": None,

                    "status": "IN_USE",

                    "notes": (
                        f"Repacked from {source_lpn}"
                    ),

                    "created_at": performed_at,

                    "updated_at": performed_at,
                })

                new_handling_units.append(
                    new_hu
                )

                pending_movements.append(
                    (
                        source_key,
                        destination_key,
                        part.quantity,
                    )
                )

            prepared_allocations.append(

                RepackedHandlingUnit(

                    source_lpn=source_lpn,

                    lpn=part.target_lpn,

                    inventory_key=destination_key,

                    quantity=part.quantity,

                    disposition=part.disposition,

                    payload_weight_kg=payload_weight,

                    gross_weight_kg=(
                        payload_weight + tare_weight
                    ),
                )
            )

    # ----------------------------------------------
    # 4. Execute stock repacking movements
    # ----------------------------------------------

    movement_references = []

    for (
        source_key,
        destination_key,
        quantity,
    ) in pending_movements:

        movement = ledger.move(

            movement_type="REPACK",

            sku=source_key.sku,

            quantity=quantity,

            performed_by_worker_code=worker_code,

            performed_at=performed_at,

            source=source_key,

            destination=destination_key,

            goods_receipt_line_key=receipt_line_key,

            reference_type="GRN",

            reference_number=receipt_line_key[0],

            reason_code="QUALITY_SEGREGATION",

            notes=(
                "Physical handling unit repacking "
                "following quality assessment."
            ),
        )

        movement_references.append(
            movement["movement_reference"]
        )

    # ----------------------------------------------
    # 5. Register newly created handling units
    # ----------------------------------------------

    for new_hu in new_handling_units:

        handling_units[
            new_hu["lpn"]
        ] = new_hu

    for source_lpn, parts in (
        allocations_by_source.items()
    ):

        if any(
            part.requires_repack
            for part in parts
        ):

            handling_units[source_lpn][
                "updated_at"
            ] = performed_at

    # ----------------------------------------------
    # 6. Verify resulting stock balances
    # ----------------------------------------------

    for allocation in prepared_allocations:

        if ledger.get_balance(
            allocation.inventory_key
        ) != allocation.quantity:

            raise RuntimeError(
                "Repacked inventory reconciliation failed"
            )

    return RepackingResult(

        allocations=prepared_allocations,

        new_handling_units=new_handling_units,

        movement_references=movement_references,

        total_quantity=plan.received_quantity,
    )