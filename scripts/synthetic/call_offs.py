from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from scripts.synthetic.config import SimulationConfig
from scripts.synthetic.randomness import RandomContext
from scripts.synthetic.count_execution import (
    get_quantity_increment,
)


ZERO = Decimal("0.000")
PRECISION = Decimal("0.001")


# --------------------------------------------------
# Construction work package demand profiles
# --------------------------------------------------

DEMAND_PROFILES = {

    "ELEC": {
        "ELECTRICAL": 45,
        "CABLE_MANAGEMENT": 30,
        "STEEL_SUPPORTS": 5,
        "FASTENERS": 20,
    },

    "MECH": {
        "MECHANICAL": 50,
        "STEEL_SUPPORTS": 25,
        "STRUCTURAL_STEEL": 5,
        "FASTENERS": 20,
    },

    "STR": {
        "STRUCTURAL_STEEL": 50,
        "STEEL_SUPPORTS": 30,
        "FASTENERS": 20,
    },

    "CBL": {
        "CABLE_MANAGEMENT": 50,
        "ELECTRICAL": 20,
        "STEEL_SUPPORTS": 15,
        "FASTENERS": 15,
    },

    "EQP": {
        "MECHANICAL": 30,
        "ELECTRICAL": 25,
        "STEEL_SUPPORTS": 20,
        "FASTENERS": 15,
        "CABLE_MANAGEMENT": 5,
        "STRUCTURAL_STEEL": 5,
    },

    "TMP": {
        "STEEL_SUPPORTS": 35,
        "STRUCTURAL_STEEL": 30,
        "FASTENERS": 25,
        "MECHANICAL": 10,
    },
}


# --------------------------------------------------
# Service-level priority distributions
# --------------------------------------------------

PRIORITY_WEIGHTS = {

    "STANDARD": {
        "LOW": 10,
        "NORMAL": 75,
        "HIGH": 13,
        "CRITICAL": 2,
    },

    "PRIORITY": {
        "LOW": 2,
        "NORMAL": 30,
        "HIGH": 55,
        "CRITICAL": 13,
    },

    "CRITICAL": {
        "NORMAL": 10,
        "HIGH": 35,
        "CRITICAL": 55,
    },
}


# Lead time ranges in hours.

LEAD_TIME_HOURS = {

    "LOW": (120, 240),

    "NORMAL": (72, 168),

    "HIGH": (12, 72),

    "CRITICAL": (4, 24),
}


# Initial demand quantity ranges.
# Quantities are expressed in the item's UOM.

QUANTITY_RANGES = {

    "CABLE_MANAGEMENT": (2, 30),

    "STEEL_SUPPORTS": (2, 40),

    "STRUCTURAL_STEEL": (1, 10),

    "ELECTRICAL": (2, 25),

    "FASTENERS": (10, 200),

    "MECHANICAL": (1, 15),
}


# --------------------------------------------------
# Weighted random selection
# --------------------------------------------------

def weighted_choice(rng, weights):

    return rng.choices(

        list(weights.keys()),

        weights=list(weights.values()),

        k=1,

    )[0]


# --------------------------------------------------
# Resolve customer work package
# --------------------------------------------------

def get_work_package_type(customer):

    reference = customer[
        "work_package_reference"
    ]

    parts = reference.split("-")

    if len(parts) < 4:

        raise ValueError(
            f"Invalid work package reference: {reference}"
        )

    package_type = parts[2]

    if package_type not in DEMAND_PROFILES:

        raise ValueError(
            f"Unknown work package type: {package_type}"
        )

    return package_type


# --------------------------------------------------
# Create historical request timestamp
# --------------------------------------------------

def generate_request_timestamp(config, rng):

    start = config.simulation_start

    end = config.simulation_end

    if end <= start:

        raise ValueError(
            "Invalid simulation period"
        )

    duration_seconds = int(
        (end - start).total_seconds()
    )

    if duration_seconds <= 0:

        raise ValueError(
            "Simulation period is too short"
        )

    while True:

        timestamp = start + timedelta(

            seconds=rng.randrange(
                duration_seconds
            )
        )

        # Weekend requests are less frequent.

        if timestamp.weekday() >= 5:

            if rng.random() > 0.25:

                continue

        # Most demand occurs during operational
        # working hours.

        if not 6 <= timestamp.hour < 19:

            if rng.random() > 0.15:

                continue

        return timestamp


# --------------------------------------------------
# Select requested quantity
# --------------------------------------------------

def generate_requested_quantity(item, rng):

    lower, upper = QUANTITY_RANGES[
        item["category"]
    ]

    quantity = Decimal(
        rng.randint(lower, upper)
    )

    # Introduce occasional larger installation
    # packages.

    if rng.random() < 0.10:

        quantity *= Decimal(
            rng.randint(2, 3)
        )

    increment = get_quantity_increment(item)

    if increment < Decimal("1"):

        quantity += (

            Decimal(rng.randint(0, 999))

            * increment
        )

    return quantity.quantize(PRECISION)


# --------------------------------------------------
# Generate stable customer warehouse assignments
# --------------------------------------------------

def assign_customer_warehouses(
    customers,
    warehouses,
    rng,
):

    warehouse_codes = sorted(

        row["warehouse_code"]

        for row in warehouses

        if row["is_active"]
    )

    if not warehouse_codes:

        raise ValueError(
            "No active warehouse available"
        )

    assignments = {}

    customers = sorted(

        customers,

        key=lambda row: row["customer_code"],
    )

    rng.shuffle(warehouse_codes)

    for index, customer in enumerate(customers):

        assignments[
            customer["customer_code"]
        ] = warehouse_codes[
            index % len(warehouse_codes)
        ]

    return assignments


# --------------------------------------------------
# Generate complete historical demand dataset
# --------------------------------------------------

def generate_call_offs(
    config: SimulationConfig,
    master_data: dict,
    random_context: RandomContext,
) -> dict:

    if config.call_offs < 0:

        raise ValueError(
            "Call-off volume cannot be negative"
        )

    # Independent deterministic random stream.

    rng = random_context.spawn(
        "call-off-demand"
    ).python

    customers = sorted(

        (
            row

            for row in master_data["customers"]

            if row["is_active"]
        ),

        key=lambda row: row["customer_code"],
    )

    if config.call_offs == 0:

        return {
            "call_offs": [],
            "call_off_lines": [],
        }

    if not customers:

        raise ValueError(
            "No active customers available"
        )

    items_by_category = defaultdict(list)

    for item in master_data["items"]:

        if item["is_active"]:

            items_by_category[
                item["category"]
            ].append(item)

    for items in items_by_category.values():

        items.sort(
            key=lambda row: row["sku"]
        )

    customer_warehouses = (
        assign_customer_warehouses(

            customers,

            master_data["warehouses"],

            rng,
        )
    )

    # Identify appropriate outbound coordinators.

    coordinators = defaultdict(list)

    for worker in master_data["workers"]:

        if (

            worker["is_active"]

            and worker["department"] == "OUTBOUND"

            and worker["job_role"] in (

                "Material Coordinator",

                "Outbound Coordinator",
            )
        ):

            coordinators[
                worker["warehouse_code"]
            ].append(worker)

    for workers in coordinators.values():

        workers.sort(
            key=lambda row: row["worker_code"]
        )

    # ----------------------------------------------
    # Customer-specific recurring material demand
    # ----------------------------------------------

    preferred_items = {}

    for customer in customers:

        package = get_work_package_type(
            customer
        )

        categories = DEMAND_PROFILES[package]

        candidates = [

            item

            for category in categories

            for item in items_by_category[category]
        ]

        if not candidates:

            raise ValueError(
                f"No eligible materials for {package}"
            )

        preferred_count = min(
            len(candidates),
            rng.randint(8, 20),
        )

        preferred_items[
            customer["customer_code"]
        ] = {

            item["sku"]

            for item in rng.sample(

                candidates,

                preferred_count,
            )
        }

    # Different work packages produce different
    # demand volumes.

    customer_weights = [

        rng.uniform(0.7, 1.5)

        for _ in customers
    ]

    # ----------------------------------------------
    # Generate chronological request timestamps
    # ----------------------------------------------

    request_times = sorted(

        generate_request_timestamp(
            config,
            rng,
        )

        for _ in range(config.call_offs)
    )

    call_offs = []

    call_off_lines = []

    # ----------------------------------------------
    # Generate call-off headers and line records
    # ----------------------------------------------

    for sequence, requested_at in enumerate(

        request_times,

        start=1,
    ):

        customer = rng.choices(

            customers,

            weights=customer_weights,

            k=1,
        )[0]

        customer_code = customer[
            "customer_code"
        ]

        warehouse = customer_warehouses[
            customer_code
        ]

        package = get_work_package_type(
            customer
        )

        service_level = customer[
            "service_level"
        ]

        priority = weighted_choice(

            rng,

            PRIORITY_WEIGHTS[service_level],
        )

        min_hours, max_hours = (
            LEAD_TIME_HOURS[priority]
        )

        lead_hours = rng.randint(
            min_hours,
            max_hours,
        )

        required_delivery_at = (

            requested_at

            + timedelta(hours=lead_hours)
        )

        # Reserve two hours of planned transport
        # time between dispatch and delivery.

        planned_dispatch_at = (

            required_delivery_at

            - timedelta(hours=2)
        )

        coordinator = (

            rng.choice(coordinators[warehouse])

            if coordinators[warehouse]

            else None
        )

        reference = (
            f"SYN-CO-{sequence:08d}"
        )

        header = {

            "call_off_number": reference,

            "customer_code": customer_code,

            "warehouse_code": warehouse,

            "project_reference": customer[
                "project_reference"
            ],

            "work_package_reference": customer[
                "work_package_reference"
            ],

            "delivery_destination": customer[
                "delivery_site"
            ],

            "requested_at": requested_at,

            "required_delivery_at": (
                required_delivery_at
            ),

            "planned_dispatch_at": (
                planned_dispatch_at
            ),

            "priority": priority,

            "status": "OPEN",

            "coordinator_worker_code": (

                coordinator["worker_code"]

                if coordinator is not None

                else None
            ),

            "external_reference": (
                f"SYN-MR-{sequence:08d}"
            ),

            "notes": (
                "Synthetic engineering material request."
            ),

            "created_at": requested_at,

            "updated_at": requested_at,
        }

        # Most requests contain between two and
        # four distinct materials.

        requested_line_count = rng.choices(

            population=[1, 2, 3, 4, 5, 6, 7, 8],

            weights=[12, 24, 26, 18, 10, 5, 3, 2],

            k=1,
        )[0]

        selected_skus = set()

        selected_items = []

        profile = DEMAND_PROFILES[package]

        for _ in range(requested_line_count):

            available_categories = {

                category: weight

                for category, weight in profile.items()

                if any(

                    item["sku"] not in selected_skus

                    for item
                    in items_by_category[category]
                )
            }

            if not available_categories:

                break

            category = weighted_choice(

                rng,

                available_categories,
            )

            candidates = [

                item

                for item in items_by_category[category]

                if item["sku"] not in selected_skus
            ]

            # Repeated demand for preferred SKUs.

            weights = [

                4

                if item["sku"] in preferred_items[
                    customer_code
                ]

                else 1

                for item in candidates
            ]

            item = rng.choices(

                candidates,

                weights=weights,

                k=1,
            )[0]

            selected_items.append(item)

            selected_skus.add(item["sku"])

        if not selected_items:

            raise RuntimeError(
                "Call-off contains no requested materials"
            )

        for line_number, item in enumerate(

            selected_items,

            start=1,
        ):

            quantity = generate_requested_quantity(

                item,

                rng,
            )

            call_off_lines.append({

                "call_off_number": reference,

                "line_number": line_number,

                "sku": item["sku"],

                "requested_quantity": quantity,

                "cancelled_quantity": ZERO,

                "required_delivery_at": (
                    required_delivery_at
                ),

                "installation_reference": (

                    customer["work_package_reference"]

                    + f"-INST-{sequence:08d}"
                ),

                "status": "OPEN",

                "notes": None,

                "created_at": requested_at,

                "updated_at": requested_at,
            })

        call_offs.append(header)

    return {

        "call_offs": call_offs,

        "call_off_lines": call_off_lines,
    }