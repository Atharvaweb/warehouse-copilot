from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal


ZERO = Decimal("0.000")

QUANTITY_PRECISION = Decimal("0.001")


# --------------------------------------------------
# Individual quality allocation
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class QualityAllocation:

    source_lpn: str

    target_lpn: str

    sku: str

    batch_number: str | None

    quantity: Decimal

    disposition: str

    requires_repack: bool


# --------------------------------------------------
# Complete segregation plan
# --------------------------------------------------

@dataclass(slots=True)
class QualitySegregationPlan:

    allocations: list[QualityAllocation]

    original_handling_units: int

    resulting_handling_units: int

    new_handling_units: int

    received_quantity: Decimal

    accepted_quantity: Decimal

    held_quantity: Decimal

    rejected_quantity: Decimal


# --------------------------------------------------
# Validate quantity values
# --------------------------------------------------

def validate_quantity(
    quantity,
) -> Decimal:

    value = Decimal(str(quantity))

    if not value.is_finite():

        raise ValueError(
            "Quantity must be finite"
        )

    if value < ZERO:

        raise ValueError(
            "Quantity cannot be negative"
        )

    if value != value.quantize(
        QUANTITY_PRECISION
    ):

        raise ValueError(
            "Quantity exceeds supported precision"
        )

    return value.quantize(
        QUANTITY_PRECISION
    )


# --------------------------------------------------
# Generate quality segregation plan
# --------------------------------------------------

def plan_quality_segregation(
    handling_allocations: list[dict],
    accepted_quantity: Decimal,
    held_quantity: Decimal,
    rejected_quantity: Decimal,
) -> QualitySegregationPlan:

    accepted_quantity = validate_quantity(
        accepted_quantity
    )

    held_quantity = validate_quantity(
        held_quantity
    )

    rejected_quantity = validate_quantity(
        rejected_quantity
    )

    received_quantity = sum(
        (
            validate_quantity(row["quantity"])
            for row in handling_allocations
        ),
        ZERO,
    )

    # Quality outcomes must reconcile with
    # actual physical receipt quantities.

    if (
        accepted_quantity
        + held_quantity
        + rejected_quantity
        != received_quantity
    ):

        raise ValueError(
            "Quality disposition quantities "
            "do not reconcile with received quantity"
        )

    source_lpns = {
        row["lpn"]
        for row in handling_allocations
    }

    if len(source_lpns) != len(
        handling_allocations
    ):

        raise ValueError(
            "Duplicate source handling unit"
        )

    # All handling units associated with a single
    # receipt line must have the same material
    # and batch identity.

    identities = {
        (
            row["sku"],
            row["batch_number"],
        )
        for row in handling_allocations
    }

    if len(identities) > 1:

        raise ValueError(
            "Mixed material or batch identity"
        )

    remaining = {

        "ACCEPTED": accepted_quantity,

        "HELD": held_quantity,

        "REJECTED": rejected_quantity,
    }

    allocations = []

    target_lpns = set()

    new_handling_units = 0

    # Stable LPN ordering ensures reproducibility.

    ordered_units = sorted(
        handling_allocations,
        key=lambda row: row["lpn"],
    )

    # --------------------------------------------------
    # Allocate quality outcomes across original HUs
    # --------------------------------------------------

    for unit in ordered_units:

        source_lpn = unit["lpn"]

        available = validate_quantity(
            unit["quantity"]
        )

        if available <= ZERO:

            raise ValueError(
                "Handling unit quantity must be positive"
            )

        parts = []

        for disposition in (
            "ACCEPTED",
            "HELD",
            "REJECTED",
        ):

            if available == ZERO:

                break

            allocated = min(
                available,
                remaining[disposition],
            )

            if allocated == ZERO:

                continue

            parts.append(
                (disposition, allocated)
            )

            available -= allocated

            remaining[disposition] -= allocated

        if available != ZERO:

            raise RuntimeError(
                "Unallocated handling unit quantity"
            )

        # Retain the original LPN for the first
        # disposition. Additional portions require
        # new, deterministically generated LPNs.

        for index, (
            disposition,
            quantity,
        ) in enumerate(parts):

            requires_repack = index > 0

            if requires_repack:

                target_lpn = (
                    f"{source_lpn}-R{index:02d}"
                )

                new_handling_units += 1

            else:

                target_lpn = source_lpn

            if len(target_lpn) > 50:

                raise ValueError(
                    "Generated LPN exceeds database limit"
                )

            if target_lpn in target_lpns:

                raise ValueError(
                    "Duplicate target LPN"
                )

            if (
                requires_repack
                and target_lpn in source_lpns
            ):

                raise ValueError(
                    "Generated LPN conflicts with source LPN"
                )

            target_lpns.add(target_lpn)

            allocations.append(

                QualityAllocation(

                    source_lpn=source_lpn,

                    target_lpn=target_lpn,

                    sku=unit["sku"],

                    batch_number=unit[
                        "batch_number"
                    ],

                    quantity=quantity,

                    disposition=disposition,

                    requires_repack=requires_repack,
                )
            )

    # No quality quantities may disappear.

    if any(
        value != ZERO
        for value in remaining.values()
    ):

        raise RuntimeError(
            "Unallocated quality quantities"
        )

    # --------------------------------------------------
    # Independent reconciliation
    # --------------------------------------------------

    quantities_by_source = defaultdict(Decimal)

    quantities_by_disposition = defaultdict(Decimal)

    for allocation in allocations:

        quantities_by_source[
            allocation.source_lpn
        ] += allocation.quantity

        quantities_by_disposition[
            allocation.disposition
        ] += allocation.quantity

    for unit in handling_allocations:

        if quantities_by_source[
            unit["lpn"]
        ] != unit["quantity"]:

            raise RuntimeError(
                "Source handling unit reconciliation failed"
            )

    expected_dispositions = {

        "ACCEPTED": accepted_quantity,

        "HELD": held_quantity,

        "REJECTED": rejected_quantity,
    }

    for disposition, expected in (
        expected_dispositions.items()
    ):

        if quantities_by_disposition[
            disposition
        ] != expected:

            raise RuntimeError(
                "Quality disposition reconciliation failed"
            )

    return QualitySegregationPlan(

        allocations=allocations,

        original_handling_units=len(
            handling_allocations
        ),

        resulting_handling_units=len(
            target_lpns
        ),

        new_handling_units=new_handling_units,

        received_quantity=received_quantity,

        accepted_quantity=accepted_quantity,

        held_quantity=held_quantity,

        rejected_quantity=rejected_quantity,
    )