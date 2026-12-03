from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from scripts.synthetic.config import SimulationConfig
from scripts.synthetic.randomness import RandomContext
from scripts.synthetic.master_data import PROJECT_REFERENCE


# --------------------------------------------------
# Procurement configuration
# --------------------------------------------------

PROCUREMENT_QUANTITY_RANGES = {
    "CABLE_MANAGEMENT": (10, 150),
    "STEEL_SUPPORTS": (20, 300),
    "STRUCTURAL_STEEL": (5, 60),
    "ELECTRICAL": (100, 1500),
    "FASTENERS": (100, 2000),
    "MECHANICAL": (20, 300),
}


PROCUREMENT_CATEGORY_WEIGHTS = {
    "CABLE_MANAGEMENT": 25,
    "STEEL_SUPPORTS": 20,
    "STRUCTURAL_STEEL": 15,
    "ELECTRICAL": 15,
    "FASTENERS": 15,
    "MECHANICAL": 10,
}


PRIORITIES = (
    "LOW",
    "NORMAL",
    "HIGH",
    "CRITICAL",
)

PRIORITY_WEIGHTS = (
    10,
    65,
    20,
    5,
)


# --------------------------------------------------
# Purchase quantity generation
# --------------------------------------------------

def generate_order_quantity(
    item: dict,
    rng: RandomContext,
) -> Decimal:

    category = item["category"]

    minimum, maximum = (
        PROCUREMENT_QUANTITY_RANGES[category]
    )

    # Lognormal distribution introduces a mixture
    # of common smaller orders and occasional
    # larger material requirements.

    multiplier = rng.lognormal(
        mean=0.0,
        sigma=0.65,
    )

    base_quantity = (
        minimum + maximum
    ) / 4

    quantity = round(
        base_quantity * multiplier
    )

    quantity = max(
        minimum,
        min(maximum, quantity),
    )

    # Fasteners are commonly ordered in larger
    # purchasing multiples.

    if category == "FASTENERS":

        quantity = max(
            minimum,
            round(quantity / 50) * 50,
        )

    elif item["unit_of_measure"] == "M":

        quantity = max(
            minimum,
            round(quantity / 5) * 5,
        )

    quantity = min(
        maximum,
        quantity,
    )

    return Decimal(quantity).quantize(
        Decimal("0.001")
    )


# --------------------------------------------------
# Build procurement indexes
# --------------------------------------------------

def build_procurement_indexes(
    master_data: dict,
) -> tuple[dict, dict]:

    items_by_category = defaultdict(list)

    for item in master_data["items"]:

        if item["is_active"]:

            items_by_category[
                item["category"]
            ].append(item)

    suppliers_by_category = defaultdict(list)

    for supplier in master_data["suppliers"]:

        # Conditional suppliers require an additional
        # approval workflow, which is not yet simulated.

        if (
            supplier["is_active"]
            and supplier["approval_status"] == "APPROVED"
        ):

            suppliers_by_category[
                supplier["material_specialisation"]
            ].append(supplier)

    for category in PROCUREMENT_CATEGORY_WEIGHTS:

        if not items_by_category[category]:

            raise ValueError(
                f"No active materials for {category}"
            )

        if not suppliers_by_category[category]:

            raise ValueError(
                f"No approved suppliers for {category}"
            )

    return (
        dict(items_by_category),
        dict(suppliers_by_category),
    )


# --------------------------------------------------
# Purchase order generation
# --------------------------------------------------

def generate_purchase_orders(
    config: SimulationConfig,
    master_data: dict,
    random_context: RandomContext,
) -> dict:

    rng = random_context.spawn(
        "purchase_orders"
    )

    items_by_category, suppliers_by_category = (
        build_procurement_indexes(master_data)
    )

    warehouses = [
        warehouse
        for warehouse in master_data["warehouses"]
        if warehouse["is_active"]
    ]

    if not warehouses:

        raise ValueError(
            "No active warehouses available"
        )

    categories = list(
        PROCUREMENT_CATEGORY_WEIGHTS
    )

    category_weights = [
        PROCUREMENT_CATEGORY_WEIGHTS[category]
        for category in categories
    ]

    purchase_orders = []
    purchase_order_lines = []

    # Generate procurement event timestamps first.
    # Sorting creates chronological order references.

    timestamp_rng = rng.spawn("timestamps")

    order_timestamps = sorted(
        timestamp_rng.random_datetime(
            config.simulation_start,
            config.simulation_end
            - timedelta(microseconds=1),
        )
        for _ in range(config.purchase_orders)
    )

    for index, ordered_at in enumerate(
        order_timestamps,
        start=1,
    ):

        po_number = f"SYN-PO-{index:06d}"

        order_rng = rng.spawn(po_number)

        category = order_rng.weighted_choice(
            categories,
            category_weights,
        )

        supplier = order_rng.choice(
            suppliers_by_category[category]
        )

        warehouse = order_rng.choice(
            warehouses
        )

        priority = order_rng.weighted_choice(
            PRIORITIES,
            PRIORITY_WEIGHTS,
        )

        standard_lead_time = supplier[
            "standard_lead_time_days"
        ]

        planning_buffer = order_rng.integer(
            0,
            3,
        )

        expected_delivery_at = (
            ordered_at
            + timedelta(
                days=standard_lead_time
                + planning_buffer
            )
        )

        purchase_orders.append({
            "po_number": po_number,

            # Logical references resolved during
            # database insertion.
            "supplier_code": supplier[
                "supplier_code"
            ],
            "warehouse_code": warehouse[
                "warehouse_code"
            ],

            "project_reference": PROJECT_REFERENCE,
            "order_date": ordered_at.date(),
            "expected_delivery_at": (
                expected_delivery_at
            ),
            "priority": priority,
            "status": "OPEN",
            "buyer_reference": (
                f"SYN-BUY-{index % 8 + 1:03d}"
            ),
            "notes": (
                "Synthetic engineering material "
                "procurement order."
            ),

            "created_at": ordered_at,
            "updated_at": ordered_at,
        })

        available_items = (
            items_by_category[category]
        )

        requested_line_count = (
            order_rng.weighted_choice(
                [1, 2, 3, 4, 5, 6],
                [15, 25, 25, 20, 10, 5],
            )
        )

        line_count = min(
            requested_line_count,
            len(available_items),
        )

        # Sampling without replacement prevents
        # duplicate material lines within an order.

        selected_items = (
            order_rng.python.sample(
                available_items,
                line_count,
            )
        )

        for line_number, item in enumerate(
            selected_items,
            start=1,
        ):

            quantity = generate_order_quantity(
                item,
                order_rng,
            )

            purchase_order_lines.append({

                # Logical references
                "po_number": po_number,
                "sku": item["sku"],

                "line_number": line_number,
                "ordered_quantity": quantity,
                "cancelled_quantity": Decimal(
                    "0.000"
                ),
                "required_delivery_at": (
                    expected_delivery_at
                ),
                "status": "OPEN",
                "notes": None,

                "created_at": ordered_at,
                "updated_at": ordered_at,
            })

    if len(purchase_orders) != config.purchase_orders:

        raise RuntimeError(
            "Purchase order count mismatch"
        )

    return {
        "purchase_orders": purchase_orders,
        "purchase_order_lines": purchase_order_lines,
    }

# --------------------------------------------------
# Advance shipping notice configuration
# --------------------------------------------------

SPLIT_SHIPMENT_PROBABILITY = 0.20

SUPPLIER_DELAY_RANGE = (1, 10)

SPLIT_SHIPMENT_INTERVAL = (2, 7)

SYNTHETIC_CARRIERS = (
    "Synthetic Westbridge Transport",
    "Synthetic Northfield Freight",
    "Synthetic Severn Logistics",
    "Synthetic Meridian Haulage",
    "Synthetic Horizon Distribution",
)


# --------------------------------------------------
# Split purchase quantities across shipments
# --------------------------------------------------

def split_order_quantity(
    quantity: Decimal,
    shipment_count: int,
    rng: RandomContext,
) -> list[Decimal]:

    if quantity <= 0:

        raise ValueError(
            "Shipment quantity must be positive"
        )

    if shipment_count == 1:

        return [quantity]

    if shipment_count != 2:

        raise ValueError(
            "Only one or two shipments are supported"
        )

    if quantity != quantity.to_integral_value():

        raise ValueError(
            "Current shipment splitting requires "
            "whole-unit order quantities"
        )

    if quantity < 2:

        raise ValueError(
            "Insufficient quantity to split shipment"
        )

    split_ratio = rng.uniform(
        0.35,
        0.65,
    )

    first_quantity = Decimal(
        round(int(quantity) * split_ratio)
    )

    first_quantity = max(
        Decimal("1"),
        min(
            quantity - Decimal("1"),
            first_quantity,
        ),
    )

    second_quantity = (
        quantity - first_quantity
    )

    return [
        first_quantity.quantize(
            Decimal("0.001")
        ),
        second_quantity.quantize(
            Decimal("0.001")
        ),
    ]


# --------------------------------------------------
# Advance shipping notice generation
# --------------------------------------------------

def generate_inbound_shipments(
    config: SimulationConfig,
    master_data: dict,
    procurement_data: dict,
    random_context: RandomContext,
) -> dict:

    rng = random_context.spawn(
        "inbound_shipments"
    )

    items = {
        item["sku"]: item
        for item in master_data["items"]
    }

    lines_by_order = defaultdict(list)

    for line in procurement_data[
        "purchase_order_lines"
    ]:

        lines_by_order[
            line["po_number"]
        ].append(line)

    shipments = []
    shipment_lines = []

    asn_index = 0

    for order in procurement_data[
        "purchase_orders"
    ]:

        po_number = order["po_number"]

        order_lines = lines_by_order[
            po_number
        ]

        if not order_lines:

            raise ValueError(
                f"Purchase order has no lines: {po_number}"
            )

        can_split = all(
            (
                line["ordered_quantity"]
                - line["cancelled_quantity"]
            ) >= 2
            for line in order_lines
        )

        shipment_count = (
            2
            if can_split and rng.chance(
                SPLIT_SHIPMENT_PROBABILITY
            )
            else 1
        )

        quantities_by_line = {}

        for line in order_lines:

            outstanding = (
                line["ordered_quantity"]
                - line["cancelled_quantity"]
            )

            if outstanding <= 0:

                continue

            quantities_by_line[
                line["line_number"]
            ] = split_order_quantity(
                outstanding,
                shipment_count,
                rng,
            )

        if not quantities_by_line:

            continue

        expected_arrival_at = order[
            "expected_delivery_at"
        ]

        for shipment_index in range(
            shipment_count
        ):

            if shipment_index > 0:

                expected_arrival_at += timedelta(
                    days=rng.integer(
                        *SPLIT_SHIPMENT_INTERVAL
                    )
                )

            # ASN normally issued before delivery.
            notice_days = rng.integer(1, 3)

            asn_created_at = max(
                order["created_at"],
                expected_arrival_at
                - timedelta(days=notice_days),
            )

            # Future ASN events must not appear
            # in our historical database.
            if asn_created_at >= config.simulation_end:

                continue

            asn_index += 1

            asn_number = (
                f"SYN-ASN-{asn_index:07d}"
            )

            is_delayed = rng.chance(
                config.supplier_delay_probability
            )

            if is_delayed:

                delay_days = rng.integer(
                    *SUPPLIER_DELAY_RANGE
                )

                simulated_arrival_at = (
                    expected_arrival_at
                    + timedelta(days=delay_days)
                )

            else:

                simulated_arrival_at = (
                    expected_arrival_at
                    + timedelta(
                        hours=rng.integer(-4, 0)
                    )
                )

            simulated_arrival_at = max(
                simulated_arrival_at,
                asn_created_at,
            )

            # Record actual arrival only if it
            # happened before the simulation cutoff.
            if (
                simulated_arrival_at
                < config.simulation_end
            ):

                actual_arrival_at = (
                    simulated_arrival_at
                )

                status = "ARRIVED"

                updated_at = actual_arrival_at

            else:

                actual_arrival_at = None

                status = "EXPECTED"

                updated_at = asn_created_at

            shipments.append({

                "asn_number": asn_number,

                # Logical references
                "supplier_code": order[
                    "supplier_code"
                ],
                "warehouse_code": order[
                    "warehouse_code"
                ],

                "delivery_note_reference": (
                    f"SYN-DN-{asn_index:07d}"
                ),

                "carrier_name": rng.choice(
                    SYNTHETIC_CARRIERS
                ),

                "vehicle_registration": (
                    f"SYN-{asn_index:07d}"
                ),

                "tracking_reference": (
                    f"SYN-TRK-{asn_index:07d}"
                ),

                "expected_arrival_at": (
                    expected_arrival_at
                ),

                "actual_arrival_at": (
                    actual_arrival_at
                ),

                # These events will be generated
                # during warehouse receiving.
                "unloading_started_at": None,
                "unloading_completed_at": None,

                "status": status,
                "priority": order["priority"],

                "notes": (
                    "Synthetic engineering material shipment."
                ),

                "created_at": asn_created_at,
                "updated_at": updated_at,
            })

            asn_line_number = 0

            for po_line in order_lines:

                po_line_number = po_line[
                    "line_number"
                ]

                if po_line_number not in quantities_by_line:

                    continue

                quantity = quantities_by_line[
                    po_line_number
                ][shipment_index]

                item = items[
                    po_line["sku"]
                ]

                asn_line_number += 1

                batch_reference = None

                if item["tracking_type"] == "BATCH":

                    batch_reference = (
                        f"SYN-BAT-{asn_index:07d}"
                        f"-{asn_line_number:03d}"
                    )

                certificate_reference = None

                if (
                    item["requires_certificate"]
                    and not rng.chance(
                        config.missing_certificate_probability
                    )
                ):

                    certificate_reference = (
                        f"SYN-CERT-{asn_index:07d}"
                        f"-{asn_line_number:03d}"
                    )

                shipment_lines.append({

                    # Logical references
                    "asn_number": asn_number,
                    "po_number": po_number,
                    "po_line_number": po_line_number,

                    "line_number": asn_line_number,

                    "expected_quantity": quantity,

                    "supplier_batch_reference": (
                        batch_reference
                    ),

                    # Packaging capacity is not
                    # yet explicitly modelled.
                    "expected_package_count": None,

                    "certificate_reference": (
                        certificate_reference
                    ),

                    "notes": None,

                    "created_at": asn_created_at,
                    "updated_at": asn_created_at,
                })

    if len({
        row["asn_number"]
        for row in shipments
    }) != len(shipments):

        raise RuntimeError(
            "Duplicate ASN identifiers generated"
        )

    return {
        "inbound_shipments": shipments,
        "inbound_shipment_lines": shipment_lines,
    }


# --------------------------------------------------
# Combined procurement and shipment generation
# --------------------------------------------------

def generate_inbound_plan(
    config: SimulationConfig,
    master_data: dict,
    random_context: RandomContext,
) -> dict:

    procurement = generate_purchase_orders(
        config,
        master_data,
        random_context,
    )

    shipments = generate_inbound_shipments(
        config,
        master_data,
        procurement,
        random_context,
    )

    return {
        **procurement,
        **shipments,
    }

# --------------------------------------------------
# Goods receipt simulation configuration
# --------------------------------------------------

SHORT_DELIVERY_PROBABILITY = 0.08
OVER_DELIVERY_PROBABILITY = 0.03
DAMAGED_MATERIAL_PROBABILITY = 0.04
INCORRECT_SPECIFICATION_PROBABILITY = 0.01
PENDING_INSPECTION_PROBABILITY = 0.05
CERTIFICATE_REJECTION_PROBABILITY = 0.01

QUANTITY_PRECISION = Decimal("0.001")
ZERO_QUANTITY = Decimal("0.000")


# --------------------------------------------------
# Actual received quantity generation
# --------------------------------------------------

def generate_received_quantity(
    expected_quantity: Decimal,
    rng: RandomContext,
) -> tuple[Decimal, str | None]:

    outcome = rng.weighted_choice(
        ["EXACT", "SHORT", "OVER"],
        [
            1
            - SHORT_DELIVERY_PROBABILITY
            - OVER_DELIVERY_PROBABILITY,
            SHORT_DELIVERY_PROBABILITY,
            OVER_DELIVERY_PROBABILITY,
        ],
    )

    if outcome == "SHORT":

        shortage = max(
            1,
            round(
                float(expected_quantity)
                * rng.uniform(0.05, 0.30)
            ),
        )

        received = max(
            ZERO_QUANTITY,
            expected_quantity - Decimal(shortage),
        )

        reason = "SHORT_DELIVERY"

    elif outcome == "OVER":

        excess = max(
            1,
            round(
                float(expected_quantity)
                * rng.uniform(0.02, 0.10)
            ),
        )

        received = (
            expected_quantity + Decimal(excess)
        )

        reason = "OVER_DELIVERY"

    else:

        received = expected_quantity
        reason = None

    return (
        received.quantize(QUANTITY_PRECISION),
        reason,
    )

# --------------------------------------------------
# Material quality assessment
# --------------------------------------------------

def assess_received_material(
    item: dict,
    received_quantity: Decimal,
    certificate_reference: str | None,
    quantity_discrepancy: str | None,
    inspection_completed: bool,
    rng: RandomContext,
) -> dict:

    reasons = []

    if quantity_discrepancy:

        reasons.append(
            quantity_discrepancy
        )

    accepted = ZERO_QUANTITY
    rejected = ZERO_QUANTITY
    held = ZERO_QUANTITY

    # ----------------------------------------------
    # Certificate assessment
    # ----------------------------------------------

    if not item["requires_certificate"]:

        certificate_status = "NOT_REQUIRED"

    elif not certificate_reference:

        certificate_status = "MISSING"

        reasons.append(
            "MISSING_CERTIFICATE"
        )

    elif not inspection_completed:

        certificate_status = "PENDING"

    elif rng.chance(
        CERTIFICATE_REJECTION_PROBABILITY
    ):

        certificate_status = "REJECTED"

        reasons.append(
            "CERTIFICATE_REJECTED"
        )

    else:

        certificate_status = "VERIFIED"

    # ----------------------------------------------
    # Physical material inspection
    # ----------------------------------------------

    if received_quantity == 0:

        inspection_status = (
            "NOT_REQUIRED"
            if not item["requires_inspection"]
            else "PENDING"
        )

    elif not item["requires_inspection"]:

        inspection_status = "NOT_REQUIRED"

    elif not inspection_completed:

        inspection_status = "PENDING"

        reasons.append(
            "INSPECTION_PENDING"
        )

    elif rng.chance(
        INCORRECT_SPECIFICATION_PROBABILITY
    ):

        inspection_status = "FAILED"

        rejected = received_quantity

        reasons.append(
            "INCORRECT_SPECIFICATION"
        )

    elif rng.chance(
        DAMAGED_MATERIAL_PROBABILITY
    ):

        damaged_quantity = max(
            Decimal("1"),
            Decimal(
                round(
                    float(received_quantity)
                    * rng.uniform(0.05, 0.25)
                )
            ),
        )

        rejected = min(
            received_quantity,
            damaged_quantity,
        )

        inspection_status = (
            "FAILED"
            if rejected == received_quantity
            else "PARTIAL"
        )

        reasons.append(
            "DAMAGED_MATERIAL"
        )

    else:

        inspection_status = "PASSED"

    # ----------------------------------------------
    # Material disposition
    # ----------------------------------------------

    remaining = (
        received_quantity - rejected
    )

    certificate_cleared = (
        certificate_status in (
            "VERIFIED",
            "NOT_REQUIRED",
        )
    )

    inspection_cleared = (
        inspection_status in (
            "PASSED",
            "PARTIAL",
            "NOT_REQUIRED",
        )
    )

    if certificate_cleared and inspection_cleared:

        accepted = remaining

    else:

        held = remaining

    if received_quantity != (
        accepted + rejected + held
    ):

        raise RuntimeError(
            "Goods receipt quantity reconciliation failed"
        )

    return {
        "received_quantity": (
            received_quantity.quantize(
                QUANTITY_PRECISION
            )
        ),
        "accepted_quantity": (
            accepted.quantize(
                QUANTITY_PRECISION
            )
        ),
        "rejected_quantity": (
            rejected.quantize(
                QUANTITY_PRECISION
            )
        ),
        "hold_quantity": (
            held.quantize(
                QUANTITY_PRECISION
            )
        ),
        "certificate_status": certificate_status,
        "inspection_status": inspection_status,
        "discrepancy_reason": (
            "; ".join(reasons)
            if reasons
            else None
        ),
    }

# --------------------------------------------------
# Material quality assessment
# --------------------------------------------------

def assess_received_material(
    item: dict,
    received_quantity: Decimal,
    certificate_reference: str | None,
    quantity_discrepancy: str | None,
    inspection_completed: bool,
    rng: RandomContext,
) -> dict:

    reasons = []

    if quantity_discrepancy:

        reasons.append(
            quantity_discrepancy
        )

    accepted = ZERO_QUANTITY
    rejected = ZERO_QUANTITY
    held = ZERO_QUANTITY

    # ----------------------------------------------
    # Certificate assessment
    # ----------------------------------------------

    if not item["requires_certificate"]:

        certificate_status = "NOT_REQUIRED"

    elif not certificate_reference:

        certificate_status = "MISSING"

        reasons.append(
            "MISSING_CERTIFICATE"
        )

    elif not inspection_completed:

        certificate_status = "PENDING"

    elif rng.chance(
        CERTIFICATE_REJECTION_PROBABILITY
    ):

        certificate_status = "REJECTED"

        reasons.append(
            "CERTIFICATE_REJECTED"
        )

    else:

        certificate_status = "VERIFIED"

    # ----------------------------------------------
    # Physical material inspection
    # ----------------------------------------------

    if received_quantity == 0:

        inspection_status = (
            "NOT_REQUIRED"
            if not item["requires_inspection"]
            else "PENDING"
        )

    elif not item["requires_inspection"]:

        inspection_status = "NOT_REQUIRED"

    elif not inspection_completed:

        inspection_status = "PENDING"

        reasons.append(
            "INSPECTION_PENDING"
        )

    elif rng.chance(
        INCORRECT_SPECIFICATION_PROBABILITY
    ):

        inspection_status = "FAILED"

        rejected = received_quantity

        reasons.append(
            "INCORRECT_SPECIFICATION"
        )

    elif rng.chance(
        DAMAGED_MATERIAL_PROBABILITY
    ):

        damaged_quantity = max(
            Decimal("1"),
            Decimal(
                round(
                    float(received_quantity)
                    * rng.uniform(0.05, 0.25)
                )
            ),
        )

        rejected = min(
            received_quantity,
            damaged_quantity,
        )

        inspection_status = (
            "FAILED"
            if rejected == received_quantity
            else "PARTIAL"
        )

        reasons.append(
            "DAMAGED_MATERIAL"
        )

    else:

        inspection_status = "PASSED"

    # ----------------------------------------------
    # Material disposition
    # ----------------------------------------------

    remaining = (
        received_quantity - rejected
    )

    certificate_cleared = (
        certificate_status in (
            "VERIFIED",
            "NOT_REQUIRED",
        )
    )

    inspection_cleared = (
        inspection_status in (
            "PASSED",
            "PARTIAL",
            "NOT_REQUIRED",
        )
    )

    if certificate_cleared and inspection_cleared:

        accepted = remaining

    else:

        held = remaining

    if received_quantity != (
        accepted + rejected + held
    ):

        raise RuntimeError(
            "Goods receipt quantity reconciliation failed"
        )

    return {
        "received_quantity": (
            received_quantity.quantize(
                QUANTITY_PRECISION
            )
        ),
        "accepted_quantity": (
            accepted.quantize(
                QUANTITY_PRECISION
            )
        ),
        "rejected_quantity": (
            rejected.quantize(
                QUANTITY_PRECISION
            )
        ),
        "hold_quantity": (
            held.quantize(
                QUANTITY_PRECISION
            )
        ),
        "certificate_status": certificate_status,
        "inspection_status": inspection_status,
        "discrepancy_reason": (
            "; ".join(reasons)
            if reasons
            else None
        ),
    }

# --------------------------------------------------
# Complete inbound simulation
# --------------------------------------------------

def generate_inbound_operations(
    config: SimulationConfig,
    master_data: dict,
    random_context: RandomContext,
) -> dict:

    inbound_plan = generate_inbound_plan(
        config,
        master_data,
        random_context,
    )

    receipts = generate_goods_receipts(
        config,
        master_data,
        inbound_plan,
        random_context,
    )

    inbound_data = {
        **inbound_plan,
        **receipts,
    }

    return reconcile_purchase_order_statuses(
        inbound_data
    )

# --------------------------------------------------
# Goods receipt generation
# --------------------------------------------------

def generate_goods_receipts(
    config: SimulationConfig,
    master_data: dict,
    inbound_plan: dict,
    random_context: RandomContext,
) -> dict:

    rng = random_context.spawn(
        "goods_receipts"
    )

    items = {
        row["sku"]: row
        for row in master_data["items"]
    }

    po_lines = {
        (
            row["po_number"],
            row["line_number"],
        ): row
        for row in inbound_plan[
            "purchase_order_lines"
        ]
    }

    shipment_lines = defaultdict(list)

    for row in inbound_plan[
        "inbound_shipment_lines"
    ]:

        shipment_lines[
            row["asn_number"]
        ].append(row)

    receiving_locations = defaultdict(list)

    for row in master_data["locations"]:

        if (
            row["zone_code"] == "RCV"
            and row["is_active"]
            and not row["is_blocked"]
        ):

            receiving_locations[
                row["warehouse_code"]
            ].append(row)

    inbound_workers = defaultdict(list)
    quality_workers = defaultdict(list)

    for worker in master_data["workers"]:

        if not worker["is_active"]:

            continue

        warehouse_code = worker[
            "warehouse_code"
        ]

        if worker["department"] == "INBOUND":

            inbound_workers[
                warehouse_code
            ].append(worker)

        elif worker["department"] == "QUALITY":

            quality_workers[
                warehouse_code
            ].append(worker)

    updated_shipments = []
    goods_receipts = []
    goods_receipt_lines = []

    # Process shipments in actual arrival order.

    ordered_shipments = sorted(
        inbound_plan["inbound_shipments"],
        key=lambda row: (
            row["actual_arrival_at"]
            or config.simulation_end,
            row["asn_number"],
        ),
    )

    for original in ordered_shipments:

        shipment = original.copy()

        updated_shipments.append(
            shipment
        )

        arrival_at = shipment[
            "actual_arrival_at"
        ]

        if arrival_at is None:

            continue

        asn_number = shipment[
            "asn_number"
        ]

        shipment_rng = rng.spawn(
            asn_number
        )

        warehouse_code = shipment[
            "warehouse_code"
        ]

        # ------------------------------------------
        # Unloading lifecycle
        # ------------------------------------------

        unloading_started_at = (
            arrival_at
            + timedelta(
                minutes=shipment_rng.integer(
                    10,
                    120,
                )
            )
        )

        if (
            unloading_started_at
            >= config.simulation_end
        ):

            continue

        shipment[
            "unloading_started_at"
        ] = unloading_started_at

        shipment["status"] = "UNLOADING"

        shipment["updated_at"] = (
            unloading_started_at
        )

        unloading_completed_at = (
            unloading_started_at
            + timedelta(
                minutes=shipment_rng.integer(
                    30,
                    180,
                )
            )
        )

        if (
            unloading_completed_at
            >= config.simulation_end
        ):

            continue

        shipment[
            "unloading_completed_at"
        ] = unloading_completed_at

        shipment["updated_at"] = (
            unloading_completed_at
        )

        received_at = (
            unloading_completed_at
            + timedelta(
                minutes=shipment_rng.integer(
                    5,
                    45,
                )
            )
        )

        if received_at >= config.simulation_end:

            continue

        # ------------------------------------------
        # Goods receipt header
        # ------------------------------------------

        grn_number = (
            f"SYN-GRN-{len(goods_receipts) + 1:07d}"
        )

        receiving_worker = shipment_rng.choice(
            inbound_workers[warehouse_code]
        )

        receiving_location = shipment_rng.choice(
            receiving_locations[warehouse_code]
        )

        receipt = {
            "grn_number": grn_number,

            # Logical references
            "asn_number": asn_number,

            "received_by_worker_code": (
                receiving_worker["worker_code"]
            ),

            "receiving_location_code": (
                receiving_location["location_code"]
            ),

            "received_at": received_at,
            "posted_at": None,
            "status": "RECEIVED",

            "delivery_note_reference": shipment[
                "delivery_note_reference"
            ],

            "notes": (
                "Synthetic engineering material receipt."
            ),

            "created_at": received_at,
            "updated_at": received_at,
        }

        receipt_lines = []

        # ------------------------------------------
        # Goods receipt material lines
        # ------------------------------------------

        for line_number, asn_line in enumerate(
            shipment_lines[asn_number],
            start=1,
        ):

            line_rng = shipment_rng.spawn(
                f"line:{line_number}"
            )

            po_key = (
                asn_line["po_number"],
                asn_line["po_line_number"],
            )

            po_line = po_lines[po_key]

            item = items[
                po_line["sku"]
            ]

            received_quantity, discrepancy = (
                generate_received_quantity(
                    asn_line["expected_quantity"],
                    line_rng,
                )
            )

            planned_inspection_at = (
                received_at
                + timedelta(
                    minutes=line_rng.integer(
                        15,
                        480,
                    )
                )
            )

            inspection_completed = (
                planned_inspection_at
                < config.simulation_end
                and not line_rng.chance(
                    PENDING_INSPECTION_PROBABILITY
                )
            )

            assessment = assess_received_material(
                item=item,
                received_quantity=received_quantity,
                certificate_reference=asn_line[
                    "certificate_reference"
                ],
                quantity_discrepancy=discrepancy,
                inspection_completed=inspection_completed,
                rng=line_rng,
            )

            completed_physical_inspection = (
                assessment["inspection_status"] in (
                    "PASSED",
                    "PARTIAL",
                    "FAILED",
                )
            )

            inspected_by_worker_code = None
            inspection_reference = None
            inspected_at = None

            if completed_physical_inspection:

                inspector = line_rng.choice(
                    quality_workers[warehouse_code]
                )

                inspected_by_worker_code = (
                    inspector["worker_code"]
                )

                inspection_reference = (
                    f"SYN-INSP-{grn_number}"
                    f"-{line_number:03d}"
                )

                inspected_at = (
                    planned_inspection_at
                )

            assessment_at = (
                planned_inspection_at
                if inspection_completed
                else received_at
            )

            receipt_lines.append({

                # Logical references

                "grn_number": grn_number,
                "asn_number": asn_number,

                "asn_line_number": (
                    asn_line["line_number"]
                ),

                "line_number": line_number,

                **assessment,

                "supplier_batch_reference": (
                    asn_line[
                        "supplier_batch_reference"
                    ]
                ),

                "certificate_reference": (
                    asn_line[
                        "certificate_reference"
                    ]
                ),

                "inspection_reference": (
                    inspection_reference
                ),

                "inspected_by_worker_code": (
                    inspected_by_worker_code
                ),

                "inspected_at": inspected_at,

                "notes": None,

                "created_at": received_at,
                "updated_at": assessment_at,
            })

        # ------------------------------------------
        # Receipt posting lifecycle
        # ------------------------------------------

        unresolved_inspection = any(
            (
                line["inspection_status"] == "PENDING"
                or line["certificate_status"] == "PENDING"
            )
            and line["received_quantity"] > 0
            for line in receipt_lines
        )

        latest_assessment_at = max(
            (
                line["updated_at"]
                for line in receipt_lines
            ),
            default=received_at,
        )

        proposed_posted_at = (
            latest_assessment_at
            + timedelta(
                minutes=shipment_rng.integer(
                    5,
                    30,
                )
            )
        )

        if unresolved_inspection:

            receipt["status"] = (
                "UNDER_INSPECTION"
            )

            receipt["updated_at"] = (
                latest_assessment_at
            )

        elif proposed_posted_at < config.simulation_end:

            receipt["status"] = "POSTED"

            receipt["posted_at"] = (
                proposed_posted_at
            )

            receipt["updated_at"] = (
                proposed_posted_at
            )

        else:

            receipt["status"] = "RECEIVED"

            receipt["updated_at"] = (
                latest_assessment_at
            )

        goods_receipts.append(
            receipt
        )

        goods_receipt_lines.extend(
            receipt_lines
        )

        # A short shipment remains partially received
        # until the shortage has been resolved.

        has_shortage = any(
            line["received_quantity"]
            < asn_line["expected_quantity"]

            for line, asn_line in zip(
                receipt_lines,
                shipment_lines[asn_number],
            )
        )

        shipment["status"] = (
            "PARTIALLY_RECEIVED"
            if has_shortage
            else "RECEIVED"
        )

        shipment["updated_at"] = (
            received_at
        )

    return {
        "inbound_shipments": updated_shipments,
        "goods_receipts": goods_receipts,
        "goods_receipt_lines": goods_receipt_lines,
    }

# --------------------------------------------------
# Purchase order status reconciliation
# --------------------------------------------------

def reconcile_purchase_order_statuses(
    inbound_data: dict,
) -> dict:

    """
    Derive purchase order and line statuses from
    cumulative physical goods receipt quantities.

    Preserve the original input records.
    """

    # Map ASN lines back to purchase order lines.

    asn_line_lookup = {
        (
            row["asn_number"],
            row["line_number"],
        ): row
        for row in inbound_data[
            "inbound_shipment_lines"
        ]
    }

    receipt_lookup = {
        row["grn_number"]: row
        for row in inbound_data[
            "goods_receipts"
        ]
    }

    received_quantities = defaultdict(Decimal)

    latest_receipt_at = {}

    # ----------------------------------------------
    # Aggregate physical receipts by PO line
    # ----------------------------------------------

    for receipt_line in inbound_data[
        "goods_receipt_lines"
    ]:

        receipt = receipt_lookup[
            receipt_line["grn_number"]
        ]

        if receipt["status"] in (
            "CANCELLED",
            "DRAFT",
        ):

            continue

        if (
            receipt["asn_number"]
            != receipt_line["asn_number"]
        ):

            raise ValueError(
                "Goods receipt ASN reference mismatch"
            )

        asn_key = (
            receipt_line["asn_number"],
            receipt_line["asn_line_number"],
        )

        asn_line = asn_line_lookup[
            asn_key
        ]

        po_key = (
            asn_line["po_number"],
            asn_line["po_line_number"],
        )

        received = receipt_line[
            "received_quantity"
        ]

        received_quantities[
            po_key
        ] += received

        if received > 0:

            received_at = receipt[
                "received_at"
            ]

            previous = latest_receipt_at.get(
                po_key
            )

            if (
                previous is None
                or received_at > previous
            ):

                latest_receipt_at[
                    po_key
                ] = received_at

    # ----------------------------------------------
    # Reconcile individual purchase order lines
    # ----------------------------------------------

    updated_lines = []

    lines_by_order = defaultdict(list)

    for original in inbound_data[
        "purchase_order_lines"
    ]:

        line = original.copy()

        po_key = (
            line["po_number"],
            line["line_number"],
        )

        required_quantity = (
            line["ordered_quantity"]
            - line["cancelled_quantity"]
        )

        received_quantity = (
            received_quantities[po_key]
        )

        if required_quantity == 0:

            line["status"] = "CANCELLED"

        elif received_quantity == 0:

            line["status"] = "OPEN"

        elif (
            received_quantity
            < required_quantity
        ):

            line["status"] = (
                "PARTIALLY_RECEIVED"
            )

        else:

            line["status"] = "RECEIVED"

        if po_key in latest_receipt_at:

            line["updated_at"] = max(
                line["updated_at"],
                latest_receipt_at[po_key],
            )

        updated_lines.append(line)

        lines_by_order[
            line["po_number"]
        ].append(line)

    # ----------------------------------------------
    # Reconcile purchase order headers
    # ----------------------------------------------

    updated_orders = []

    for original in inbound_data[
        "purchase_orders"
    ]:

        order = original.copy()

        order_lines = lines_by_order[
            order["po_number"]
        ]

        if not order_lines:

            raise ValueError(
                f"No purchase order lines for "
                f"{order['po_number']}"
            )

        statuses = {
            line["status"]
            for line in order_lines
        }

        if statuses == {"CANCELLED"}:

            order["status"] = "CANCELLED"

        elif statuses.issubset(
            {"RECEIVED", "CANCELLED"}
        ):

            order["status"] = "RECEIVED"

        elif statuses.intersection(
            {"PARTIALLY_RECEIVED", "RECEIVED"}
        ):

            order["status"] = (
                "PARTIALLY_RECEIVED"
            )

        else:

            order["status"] = "OPEN"

        order["updated_at"] = max(
            order["updated_at"],
            max(
                line["updated_at"]
                for line in order_lines
            ),
        )

        updated_orders.append(order)

    return {
        **inbound_data,
        "purchase_orders": updated_orders,
        "purchase_order_lines": updated_lines,
    }