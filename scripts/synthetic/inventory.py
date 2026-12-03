from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from scripts.synthetic.config import SimulationConfig
from scripts.synthetic.randomness import RandomContext


# --------------------------------------------------
# Inventory configuration
# --------------------------------------------------

QUANTITY_PRECISION = Decimal("0.001")
ZERO_QUANTITY = Decimal("0.000")

HEAT_TRACKED_CATEGORIES = {
    "CABLE_MANAGEMENT",
    "STEEL_SUPPORTS",
    "STRUCTURAL_STEEL",
    "FASTENERS",
    "MECHANICAL",
}

METALLIC_MATERIAL_KEYWORDS = (
    "STEEL",
    "IRON",
    "ALUMINIUM",
    "ALUMINUM",
    "COPPER",
    "BRASS",
    "ALLOY",
)


# --------------------------------------------------
# Batch generation result
# --------------------------------------------------

@dataclass(slots=True)
class BatchGenerationResult:

    batches: list[dict]

    receipt_line_batches: dict[
        tuple[str, int], str | None
    ]


# --------------------------------------------------
# Heat number applicability
# --------------------------------------------------

def requires_heat_traceability(
    item: dict,
) -> bool:

    category = item["category"]

    material_type = str(
        item.get("material_type") or ""
    ).upper()

    if category not in HEAT_TRACKED_CATEGORIES:

        return False

    return any(
        keyword in material_type
        for keyword in METALLIC_MATERIAL_KEYWORDS
    )


# --------------------------------------------------
# Generate synthetic manufacturing information
# --------------------------------------------------

def generate_manufacturing_information(
    item: dict,
    receipt_at,
    rng: RandomContext,
) -> tuple:

    shelf_life_days = item.get(
        "shelf_life_days"
    )

    if shelf_life_days is not None:

        maximum_age = min(
            180,
            max(1, shelf_life_days * 2),
        )

    else:

        maximum_age = 180

    manufacture_age_days = rng.integer(
        1,
        maximum_age,
    )

    manufacture_date = (
        receipt_at
        - timedelta(days=manufacture_age_days)
    ).date()

    expiry_date = None

    if shelf_life_days is not None:

        expiry_date = (
            manufacture_date
            + timedelta(days=shelf_life_days)
        )

    return (
        manufacture_date,
        expiry_date,
    )


# --------------------------------------------------
# Generate material batches from goods receipts
# --------------------------------------------------

def generate_material_batches(
    config: SimulationConfig,
    master_data: dict,
    inbound_data: dict,
    random_context: RandomContext,
) -> BatchGenerationResult:

    rng = random_context.spawn(
        "material_batches"
    )

    items = {
        row["sku"]: row
        for row in master_data["items"]
    }

    suppliers = {
        row["supplier_code"]: row
        for row in master_data["suppliers"]
    }

    shipments = {
        row["asn_number"]: row
        for row in inbound_data[
            "inbound_shipments"
        ]
    }

    receipts = {
        row["grn_number"]: row
        for row in inbound_data[
            "goods_receipts"
        ]
    }

    po_lines = {
        (
            row["po_number"],
            row["line_number"],
        ): row

        for row in inbound_data[
            "purchase_order_lines"
        ]
    }

    asn_lines = {
        (
            row["asn_number"],
            row["line_number"],
        ): row

        for row in inbound_data[
            "inbound_shipment_lines"
        ]
    }

    batches = []

    receipt_line_batches = {}

    existing_batches = {}

    # Process receipt lines in chronological order.

    ordered_receipt_lines = sorted(
        inbound_data["goods_receipt_lines"],
        key=lambda row: (
            receipts[
                row["grn_number"]
            ]["received_at"],
            row["grn_number"],
            row["line_number"],
        ),
    )

    for receipt_line in ordered_receipt_lines:

        grn_number = receipt_line[
            "grn_number"
        ]

        receipt_line_key = (
            grn_number,
            receipt_line["line_number"],
        )

        receipt = receipts[grn_number]

        if receipt["status"] in (
            "DRAFT",
            "CANCELLED",
        ):

            continue

        received_quantity = receipt_line[
            "received_quantity"
        ]

        # No physical material means no batch
        # registration is required.

        if received_quantity <= ZERO_QUANTITY:

            receipt_line_batches[
                receipt_line_key
            ] = None

            continue

        received_at = receipt[
            "received_at"
        ]

        if received_at >= config.simulation_end:

            raise ValueError(
                "Future goods receipt encountered"
            )

        asn_number = receipt_line[
            "asn_number"
        ]

        if asn_number != receipt["asn_number"]:

            raise ValueError(
                "Receipt shipment reference mismatch"
            )

        shipment = shipments[asn_number]

        asn_key = (
            asn_number,
            receipt_line["asn_line_number"],
        )

        asn_line = asn_lines[
            asn_key
        ]

        po_key = (
            asn_line["po_number"],
            asn_line["po_line_number"],
        )

        po_line = po_lines[
            po_key
        ]

        sku = po_line["sku"]

        item = items[sku]

        # Non-batch-tracked materials can have
        # inventory records without a batch ID.

        if item["tracking_type"] != "BATCH":

            receipt_line_batches[
                receipt_line_key
            ] = None

            continue

        supplier_code = shipment[
            "supplier_code"
        ]

        supplier = suppliers[
            supplier_code
        ]

        supplier_batch_reference = receipt_line[
            "supplier_batch_reference"
        ]

        # The source receipt and ASN batch
        # references must agree in this simulation.

        if supplier_batch_reference != (
            asn_line["supplier_batch_reference"]
        ):

            raise ValueError(
                "Supplier batch reference mismatch"
            )

        # Deduplicate batches using item, supplier
        # and supplier batch reference.
        #
        # Missing references must not accidentally
        # merge unrelated physical material batches.

        if supplier_batch_reference:

            batch_key = (
                sku,
                supplier_code,
                supplier_batch_reference,
            )

        else:

            batch_key = (
                sku,
                supplier_code,
                grn_number,
                receipt_line["line_number"],
            )

        if batch_key in existing_batches:

            receipt_line_batches[
                receipt_line_key
            ] = existing_batches[batch_key]

            continue

        batch_index = len(batches) + 1

        batch_number = (
            f"SYN-LOT-{batch_index:07d}"
        )

        batch_rng = rng.spawn(
            batch_number
        )

        manufacture_date, expiry_date = (
            generate_manufacturing_information(
                item,
                received_at,
                batch_rng,
            )
        )

        heat_number = None

        if requires_heat_traceability(item):

            heat_number = (
                f"SYN-HEAT-{batch_index:07d}"
            )

        # A manufacturer may differ from
        # the material supplier.

        if supplier["supplier_type"] == "MANUFACTURER":

            manufacturer_name = supplier[
                "supplier_name"
            ]

        else:

            manufacturer_name = (
                f"Synthetic {item['category'].replace('_', ' ').title()} "
                f"Manufacturing {batch_rng.integer(1, 20):02d}"
            )

        notes = (
            "Synthetic material batch registered "
            "from goods receipt."
        )

        if not supplier_batch_reference:

            notes += (
                " Supplier batch reference missing."
            )

        batches.append({

            # Logical references
            "sku": sku,
            "supplier_code": supplier_code,

            "batch_number": batch_number,

            "supplier_batch_reference": (
                supplier_batch_reference
            ),

            "manufacturer_name": (
                manufacturer_name
            ),

            "heat_number": heat_number,

            "manufacture_date": (
                manufacture_date
            ),

            "expiry_date": expiry_date,

            "notes": notes,

            "created_at": received_at,
            "updated_at": received_at,
        })

        existing_batches[
            batch_key
        ] = batch_number

        receipt_line_batches[
            receipt_line_key
        ] = batch_number

    return BatchGenerationResult(
        batches=batches,
        receipt_line_batches=receipt_line_batches,
    )

# --------------------------------------------------
# Handling unit configuration
# --------------------------------------------------

HANDLING_UNIT_SPECIFICATIONS = {
    "PALLET": (
        Decimal("25.000"),
        Decimal("1000.000"),
    ),
    "BUNDLE": (
        Decimal("15.000"),
        Decimal("3000.000"),
    ),
    "CRATE": (
        Decimal("40.000"),
        Decimal("1500.000"),
    ),
    "DRUM": (
        Decimal("80.000"),
        Decimal("3000.000"),
    ),
    "CONTAINER": (
        Decimal("2200.000"),
        Decimal("20000.000"),
    ),
    "STILLAGE": (
        Decimal("100.000"),
        Decimal("5000.000"),
    ),
    "CARTON": (
        Decimal("2.000"),
        Decimal("25.000"),
    ),
}


# --------------------------------------------------
# Handling unit generation result
# --------------------------------------------------

@dataclass(slots=True)
class HandlingUnitGenerationResult:

    handling_units: list[dict]

    receipt_line_allocations: dict[
        tuple[str, int], list[dict]
    ]


# --------------------------------------------------
# Select appropriate packaging type
# --------------------------------------------------

def select_handling_unit_type(
    item: dict,
    unit_weight: Decimal,
) -> str:

    category = item["category"]

    if category == "CABLE_MANAGEMENT":

        unit_type = "BUNDLE"

    elif category == "STRUCTURAL_STEEL":

        unit_type = "STILLAGE"

    elif category == "STEEL_SUPPORTS":

        unit_type = "BUNDLE"

    elif category == "ELECTRICAL":

        unit_type = (
            "DRUM"
            if item["unit_of_measure"] == "M"
            else "PALLET"
        )

    elif category == "FASTENERS":

        unit_type = "CARTON"

    elif category == "MECHANICAL":

        unit_type = (
            "BUNDLE"
            if item["unit_of_measure"] == "M"
            else "CRATE"
        )

    else:

        unit_type = "PALLET"

    # Escalate to larger packaging when an
    # individual material unit is too heavy.

    candidates = [
        unit_type,
        "PALLET",
        "STILLAGE",
        "CONTAINER",
    ]

    for candidate in candidates:

        _, payload = (
            HANDLING_UNIT_SPECIFICATIONS[candidate]
        )

        if unit_weight <= payload:

            return candidate

    raise ValueError(
        f"No supported handling unit for "
        f"{item['sku']} with unit weight "
        f"{unit_weight} kg"
    )


# --------------------------------------------------
# Split quantities according to payload capacity
# --------------------------------------------------

def split_handling_unit_quantities(
    quantity: Decimal,
    unit_weight: Decimal,
    maximum_payload: Decimal,
) -> list[Decimal]:

    from decimal import ROUND_FLOOR

    if quantity < 0:

        raise ValueError(
            "Received quantity cannot be negative"
        )

    if unit_weight <= 0:

        raise ValueError(
            "Material unit weight must be positive"
        )

    if maximum_payload <= 0:

        raise ValueError(
            "Payload capacity must be positive"
        )

    if quantity == 0:

        return []

    # Our current procurement generator creates
    # whole-unit quantities, including whole metres.

    if quantity != quantity.to_integral_value():

        raise ValueError(
            "Fractional receipt quantities are "
            "not supported by this packaging model"
        )

    maximum_quantity = (
        maximum_payload / unit_weight
    ).to_integral_value(
        rounding=ROUND_FLOOR
    )

    if maximum_quantity < 1:

        raise ValueError(
            "Individual material unit exceeds "
            "handling unit payload"
        )

    allocations = []

    remaining = quantity

    while remaining > ZERO_QUANTITY:

        allocated = min(
            remaining,
            maximum_quantity,
        )

        allocations.append(
            allocated.quantize(
                QUANTITY_PRECISION
            )
        )

        remaining -= allocated

    if sum(allocations) != quantity:

        raise RuntimeError(
            "Handling unit quantity reconciliation failed"
        )

    return allocations


# --------------------------------------------------
# Generate handling units from physical receipts
# --------------------------------------------------

def generate_handling_units(
    config: SimulationConfig,
    master_data: dict,
    inbound_data: dict,
    batch_result: BatchGenerationResult,
) -> HandlingUnitGenerationResult:

    items = {
        row["sku"]: row
        for row in master_data["items"]
    }

    receipts = {
        row["grn_number"]: row
        for row in inbound_data["goods_receipts"]
    }

    locations = {
        row["location_code"]: row
        for row in master_data["locations"]
    }

    shipments = {
        row["asn_number"]: row
        for row in inbound_data["inbound_shipments"]
    }

    po_lines = {
        (
            row["po_number"],
            row["line_number"],
        ): row
        for row in inbound_data[
            "purchase_order_lines"
        ]
    }

    asn_lines = {
        (
            row["asn_number"],
            row["line_number"],
        ): row
        for row in inbound_data[
            "inbound_shipment_lines"
        ]
    }

    handling_units = []

    receipt_line_allocations = {}

    ordered_lines = sorted(
        inbound_data["goods_receipt_lines"],
        key=lambda row: (
            receipts[
                row["grn_number"]
            ]["received_at"],
            row["grn_number"],
            row["line_number"],
        ),
    )

    for receipt_line in ordered_lines:

        grn_number = receipt_line["grn_number"]

        receipt_key = (
            grn_number,
            receipt_line["line_number"],
        )

        receipt = receipts[grn_number]

        if receipt["status"] in (
            "DRAFT",
            "CANCELLED",
        ):

            continue

        receipt_line_allocations[
            receipt_key
        ] = []

        received_quantity = receipt_line[
            "received_quantity"
        ]

        if received_quantity == ZERO_QUANTITY:

            continue

        received_at = receipt["received_at"]

        if received_at >= config.simulation_end:

            raise ValueError(
                "Future receipt encountered"
            )

        asn_number = receipt_line["asn_number"]

        if asn_number != receipt["asn_number"]:

            raise ValueError(
                "Receipt shipment mismatch"
            )

        shipment = shipments[asn_number]

        asn_line = asn_lines[
            (
                asn_number,
                receipt_line["asn_line_number"],
            )
        ]

        po_line = po_lines[
            (
                asn_line["po_number"],
                asn_line["po_line_number"],
            )
        ]

        sku = po_line["sku"]

        item = items[sku]

        batch_number = (
            batch_result.receipt_line_batches[
                receipt_key
            ]
        )

        if (
            item["tracking_type"] == "BATCH"
            and batch_number is None
        ):

            raise ValueError(
                f"Missing batch for {receipt_key}"
            )

        location_code = receipt[
            "receiving_location_code"
        ]

        location = locations[location_code]

        if (
            location["warehouse_code"]
            != shipment["warehouse_code"]
            or location["zone_code"] != "RCV"
            or location["is_blocked"]
            or not location["is_active"]
        ):

            raise ValueError(
                "Invalid receiving location"
            )

        if item["unit_weight_kg"] is None:

            raise ValueError(
                f"Missing material weight: {sku}"
            )

        unit_weight = Decimal(
            str(item["unit_weight_kg"])
        )

        if unit_weight <= 0:

            raise ValueError(
                f"Invalid material weight: {sku}"
            )

        unit_type = select_handling_unit_type(
            item,
            unit_weight,
        )

        tare_weight, maximum_payload = (
            HANDLING_UNIT_SPECIFICATIONS[
                unit_type
            ]
        )

        allocations = (
            split_handling_unit_quantities(
                received_quantity,
                unit_weight,
                maximum_payload,
            )
        )

        for allocated_quantity in allocations:

            hu_index = (
                len(handling_units) + 1
            )

            lpn = (
                f"SYN-HU-{hu_index:08d}"
            )

            payload_weight = (
                allocated_quantity * unit_weight
            )

            if payload_weight > maximum_payload:

                raise RuntimeError(
                    "Handling unit payload exceeded"
                )

            handling_units.append({

                "lpn": lpn,

                "unit_type": unit_type,

                # Logical location reference
                "current_location_code": (
                    location_code
                ),

                "external_reference": None,

                "status": "IN_USE",

                "tare_weight_kg": tare_weight,

                "max_payload_kg": maximum_payload,

                "notes": (
                    "Synthetic handling unit "
                    "created at goods receipt."
                ),

                "created_at": received_at,
                "updated_at": received_at,
            })

            # Operational allocation metadata.
            # This is not a handling_units table row.

            receipt_line_allocations[
                receipt_key
            ].append({

                "lpn": lpn,
                "sku": sku,
                "batch_number": batch_number,

                "warehouse_code": shipment[
                    "warehouse_code"
                ],

                "receiving_location_code": (
                    location_code
                ),

                "quantity": allocated_quantity,

                "payload_weight_kg": (
                    payload_weight
                ),

                "gross_weight_kg": (
                    payload_weight + tare_weight
                ),

                "received_at": received_at,
            })

    return HandlingUnitGenerationResult(
        handling_units=handling_units,
        receipt_line_allocations=(
            receipt_line_allocations
        ),
    )