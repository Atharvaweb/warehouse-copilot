from decimal import Decimal

from scripts.synthetic.config import SimulationConfig
from scripts.synthetic.randomness import RandomContext


# --------------------------------------------------
# Fictional warehouse facilities
# --------------------------------------------------

WAREHOUSE_TEMPLATES = (
    {
        "name": "Westbridge Logistics Centre",
        "city": "Bridgwater",
        "full_floor_area": 18000,
    },
    {
        "name": "Northfield Engineering Warehouse",
        "city": "Bristol",
        "full_floor_area": 24000,
    },
    {
        "name": "Severn Materials Distribution Centre",
        "city": "Avonmouth",
        "full_floor_area": 15000,
    },
)


# --------------------------------------------------
# Functional warehouse zones
# --------------------------------------------------

ZONE_TEMPLATES = (
    (
        "RCV",
        "Inbound Receiving",
        "RECEIVING",
        "Inbound delivery unloading and receiving.",
    ),
    (
        "QC",
        "Quality Inspection",
        "QUALITY_CONTROL",
        "Material inspection and certificate verification.",
    ),
    (
        "GEN",
        "General Storage",
        "PICKING",
        "Racking and bin storage for engineering materials.",
    ),
    (
        "HVY",
        "Heavy Steel Storage",
        "BULK_STORAGE",
        "Floor storage for heavy fabricated components.",
    ),
    (
        "CBL",
        "Cable Storage",
        "BULK_STORAGE",
        "Cable drums and long engineering materials.",
    ),
    (
        "QTN",
        "Quarantine",
        "QUARANTINE",
        "Segregated stock awaiting quality disposition.",
    ),
    (
        "STG",
        "Outbound Staging",
        "STAGING",
        "Picked materials awaiting dispatch.",
    ),
    (
        "DSP",
        "Dispatch",
        "DISPATCH",
        "Loading and outbound transport operations.",
    ),
)


# --------------------------------------------------
# Location counts per warehouse
# --------------------------------------------------

LOCATION_DISTRIBUTIONS = {
    "small": {
        "RCV": 6,
        "QC": 4,
        "GEN": 32,
        "HVY": 10,
        "CBL": 10,
        "QTN": 4,
        "STG": 10,
        "DSP": 4,
    },
    "medium": {
        "RCV": 10,
        "QC": 8,
        "GEN": 96,
        "HVY": 30,
        "CBL": 24,
        "QTN": 8,
        "STG": 16,
        "DSP": 8,
    },
    "full": {
        "RCV": 20,
        "QC": 16,
        "GEN": 200,
        "HVY": 60,
        "CBL": 48,
        "QTN": 16,
        "STG": 28,
        "DSP": 12,
    },
}


# --------------------------------------------------
# Warehouse generation
# --------------------------------------------------

def generate_warehouses(
    config: SimulationConfig,
) -> list[dict]:

    if config.warehouses > len(WAREHOUSE_TEMPLATES):
        raise ValueError(
            "Requested warehouse count exceeds available templates"
        )

    warehouses = []

    scale = (
        config.locations_per_warehouse / 400
    )

    for index in range(config.warehouses):

        template = WAREHOUSE_TEMPLATES[index]

        area = round(
            template["full_floor_area"] * scale,
            2,
        )

        warehouses.append({
            "warehouse_code": f"SYN-WH-{index + 1:03d}",
            "name": template["name"],
            "city": template["city"],
            "country_code": "GB",
            "timezone": "Europe/London",
            "floor_area_sqm": Decimal(str(area)),
            "is_active": True,
        })

    return warehouses


# --------------------------------------------------
# Warehouse zone generation
# --------------------------------------------------

def generate_zones(
    config: SimulationConfig,
    warehouses: list[dict],
) -> list[dict]:

    if config.zones_per_warehouse != len(ZONE_TEMPLATES):
        raise ValueError(
            "Current generator requires eight zones per warehouse"
        )

    zones = []

    for warehouse in warehouses:

        for code, name, zone_type, description in ZONE_TEMPLATES:

            zones.append({
                # Logical reference resolved during insertion
                "warehouse_code": warehouse["warehouse_code"],
                "zone_code": code,
                "name": name,
                "zone_type": zone_type,
                "description": description,
                "is_active": True,
            })

    return zones


# --------------------------------------------------
# Location type selection
# --------------------------------------------------

def select_location_type(
    zone_code: str,
    index: int,
) -> str:

    if zone_code in ("RCV", "DSP"):
        return "DOCK"

    if zone_code == "QC":
        return "WORKSTATION"

    if zone_code == "GEN":
        return "BIN" if index % 5 == 0 else "RACK"

    if zone_code == "HVY":
        return "FLOOR"

    if zone_code == "CBL":
        return "RACK" if index % 4 == 0 else "FLOOR"

    if zone_code == "QTN":
        return "QUARANTINE"

    if zone_code == "STG":
        return "STAGING"

    raise ValueError(
        f"Unsupported zone: {zone_code}"
    )


# --------------------------------------------------
# Location capacity configuration
# --------------------------------------------------

def generate_location_capacity(
    location_type: str,
    zone_code: str,
    rng: RandomContext,
) -> dict:

    capacities = {
        "RACK": (
            [1000, 1500, 2000],
            [2.4, 3.6, 4.8],
            [1, 2, 3],
        ),
        "BIN": (
            [100, 200, 300],
            [0.2, 0.4, 0.6],
            [0, 0, 0],
        ),
        "FLOOR": (
            [3000, 5000, 8000],
            [12, 18, 24],
            [4, 6, 8],
        ),
        "DOCK": (
            [10000, 15000, 20000],
            [30, 45, 60],
            [10, 15, 20],
        ),
        "WORKSTATION": (
            [500, 1000, 1500],
            [2, 4, 6],
            [1, 2, 3],
        ),
        "QUARANTINE": (
            [1500, 2500, 4000],
            [4, 8, 12],
            [2, 4, 6],
        ),
        "STAGING": (
            [3000, 5000, 8000],
            [8, 12, 18],
            [4, 6, 8],
        ),
    }

    weights, volumes, pallets = capacities[location_type]

    # Select a coherent capacity tier.
    tier = rng.integer(0, 2)

    weight = weights[tier]
    volume = volumes[tier]
    pallet_count = pallets[tier]

    # Additional capacity for heavy steel floor storage.
    if zone_code == "HVY":
        weight *= 2
        volume *= 2

    return {
        "max_weight_kg": Decimal(str(weight)),
        "max_volume_m3": Decimal(str(volume)),
        "max_pallets": pallet_count,
    }


# --------------------------------------------------
# Location identifier generation
# --------------------------------------------------

def generate_location_identity(
    warehouse_code: str,
    zone_code: str,
    location_type: str,
    index: int,
) -> dict:

    warehouse_number = int(
        warehouse_code.split("-")[-1]
    )

    prefix = f"WH{warehouse_number:02d}-{zone_code}"

    if location_type in ("RACK", "BIN"):

        position = index - 1

        aisle = f"A{position // 60 + 1:02d}"
        rack = f"B{(position // 6) % 10 + 1:02d}"
        level = f"L{(position // 2) % 3 + 1:02d}"
        bin_code = f"P{position % 2 + 1:02d}"

        location_code = (
            f"{prefix}-{aisle}-{rack}-{level}-{bin_code}"
        )

        return {
            "location_code": location_code,
            "aisle": aisle,
            "rack": rack,
            "level": level,
            "bin": bin_code,
        }

    type_prefixes = {
        "DOCK": "D",
        "FLOOR": "F",
        "WORKSTATION": "WS",
        "QUARANTINE": "Q",
        "STAGING": "ST",
    }

    code = type_prefixes[location_type]

    return {
        "location_code": f"{prefix}-{code}{index:03d}",
        "aisle": None,
        "rack": None,
        "level": None,
        "bin": None,
    }


# --------------------------------------------------
# Location generation
# --------------------------------------------------

def generate_locations(
    config: SimulationConfig,
    zones: list[dict],
    random_context: RandomContext,
) -> list[dict]:

    distribution = LOCATION_DISTRIBUTIONS[config.profile]

    if sum(distribution.values()) != config.locations_per_warehouse:
        raise ValueError(
            "Location distribution does not match configuration"
        )

    locations = []

    rng = random_context.spawn("locations")

    pickable_zones = {
        "GEN",
        "HVY",
        "CBL",
    }

    blocked_reasons = (
        "Temporary maintenance restriction",
        "Location inspection pending",
        "Storage area temporarily inaccessible",
        "Racking condition review",
    )

    for zone in zones:

        warehouse_code = zone["warehouse_code"]
        zone_code = zone["zone_code"]

        zone_rng = rng.spawn(
            f"{warehouse_code}:{zone_code}"
        )

        count = distribution[zone_code]

        for index in range(1, count + 1):

            location_type = select_location_type(
                zone_code,
                index,
            )

            identity = generate_location_identity(
                warehouse_code,
                zone_code,
                location_type,
                index,
            )

            capacity = generate_location_capacity(
                location_type,
                zone_code,
                zone_rng,
            )

            is_pickable = zone_code in pickable_zones

            # A small proportion of storage positions
            # begin with temporary restrictions.
            is_blocked = (
                is_pickable
                and zone_rng.chance(0.02)
            )

            blocked_reason = (
                zone_rng.choice(blocked_reasons)
                if is_blocked
                else None
            )

            locations.append({
                # Logical references resolved during insertion
                "warehouse_code": warehouse_code,
                "zone_code": zone_code,

                "location_type": location_type,

                **identity,
                **capacity,

                "pick_sequence": (
                    index * 10
                    if is_pickable
                    else None
                ),
                "is_pickable": is_pickable,
                "is_blocked": is_blocked,
                "blocked_reason": blocked_reason,
                "is_active": True,
            })

    if len(locations) != config.total_locations:
        raise RuntimeError(
            "Generated location count does not match configuration"
        )

    location_codes = {
        row["location_code"]
        for row in locations
    }

    if len(location_codes) != len(locations):
        raise RuntimeError(
            "Duplicate location codes generated"
        )

    return locations


# --------------------------------------------------
# Physical warehouse infrastructure
# --------------------------------------------------

def generate_warehouse_infrastructure(
    config: SimulationConfig,
    random_context: RandomContext,
) -> dict:

    warehouses = generate_warehouses(config)

    zones = generate_zones(
        config,
        warehouses,
    )

    locations = generate_locations(
        config,
        zones,
        random_context,
    )

    assert len(warehouses) == config.warehouses
    assert len(zones) == config.total_zones
    assert len(locations) == config.total_locations

    return {
        "warehouses": warehouses,
        "warehouse_zones": zones,
        "locations": locations,
    }

# --------------------------------------------------
# Supplier generation
# --------------------------------------------------

SUPPLIER_TEMPLATES = (
    ("CABLE_MANAGEMENT", "MANUFACTURER", 5, 15),
    ("STEEL_SUPPORTS", "FABRICATOR", 7, 21),
    ("STRUCTURAL_STEEL", "FABRICATOR", 10, 30),
    ("ELECTRICAL", "DISTRIBUTOR", 5, 20),
    ("FASTENERS", "WHOLESALER", 2, 7),
    ("MECHANICAL", "MANUFACTURER", 7, 25),
)

SUPPLIER_CITIES = (
    "Birmingham",
    "Sheffield",
    "Manchester",
    "Leeds",
    "Bristol",
    "Cardiff",
    "Coventry",
    "Nottingham",
    "Derby",
    "Newcastle",
)


def generate_suppliers(
    config: SimulationConfig,
    random_context: RandomContext,
) -> list[dict]:

    rng = random_context.spawn("suppliers")

    suppliers = []

    if config.suppliers < len(SUPPLIER_TEMPLATES):
        raise ValueError(
            "At least one supplier per material category is required"
        )

    for index in range(1, config.suppliers + 1):

        template_index = (
            index - 1
        ) % len(SUPPLIER_TEMPLATES)

        category, supplier_type, min_days, max_days = (
            SUPPLIER_TEMPLATES[template_index]
        )

        # Guarantee approved procurement coverage
        # for every engineering material category.
        if index <= len(SUPPLIER_TEMPLATES):

            approval_status = "APPROVED"

        else:

            approval_status = rng.weighted_choice(
                [
                    "APPROVED",
                    "CONDITIONAL",
                    "PENDING",
                    "SUSPENDED",
                ],
                [80, 12, 5, 3],
            )

        if approval_status == "APPROVED":

            quality_rating = rng.uniform(85, 99.5)

        elif approval_status == "CONDITIONAL":

            quality_rating = rng.uniform(65, 84.9)

        elif approval_status == "SUSPENDED":

            quality_rating = rng.uniform(30, 64.9)

        else:

            quality_rating = None

        if quality_rating is not None:

            quality_rating = Decimal(
                str(round(quality_rating, 2))
            )

        supplier_name = (
            f"Synthetic {rng.faker.company()} "
            f"SUP-{index:03d}"
        )

        notes = {
            "APPROVED": (
                "Approved for simulated procurement."
            ),
            "CONDITIONAL": (
                "Additional quality review required."
            ),
            "PENDING": (
                "Supplier qualification incomplete."
            ),
            "SUSPENDED": (
                "New procurement orders prohibited."
            ),
        }

        suppliers.append({
            "supplier_code": f"SYN-SUP-{index:04d}",
            "supplier_name": supplier_name,
            "supplier_type": supplier_type,
            "material_specialisation": category,
            "country_code": "GB",
            "city": rng.choice(SUPPLIER_CITIES),
            "standard_lead_time_days": rng.integer(
                min_days,
                max_days,
            ),
            "approval_status": approval_status,
            "quality_rating": quality_rating,
            "notes": notes[approval_status],
            "is_active": approval_status != "SUSPENDED",
        })

    return suppliers

# --------------------------------------------------
# Customer and construction work package generation
# --------------------------------------------------

WORK_PACKAGE_TEMPLATES = (
    ("ELEC", "Electrical Installation"),
    ("MECH", "Mechanical Installation"),
    ("STR", "Structural Installation"),
    ("CBL", "Cable Routing"),
    ("EQP", "Equipment Installation"),
    ("TMP", "Temporary Works"),
)

PROJECT_REFERENCE = "SYN-INFRA-001"


def generate_customers(
    config: SimulationConfig,
    random_context: RandomContext,
) -> list[dict]:

    rng = random_context.spawn("customers")

    customers = []

    for index in range(1, config.customers + 1):

        package_code, package_name = (
            WORK_PACKAGE_TEMPLATES[
                (index - 1) % len(WORK_PACKAGE_TEMPLATES)
            ]
        )

        work_package_reference = (
            f"SYN-WP-{package_code}-{index:03d}"
        )

        customer_type = rng.weighted_choice(
            [
                "INSTALLATION_TEAM",
                "CONTRACTOR",
                "PROJECT_PACKAGE",
                "INTERNAL_DEPARTMENT",
            ],
            [55, 25, 15, 5],
        )

        service_level = rng.weighted_choice(
            [
                "STANDARD",
                "PRIORITY",
                "CRITICAL",
            ],
            [65, 25, 10],
        )

        construction_zone = rng.choice(
            ["A", "B", "C", "D", "E"]
        )

        delivery_site = (
            f"Synthetic Construction Zone "
            f"{construction_zone}"
        )

        customers.append({
            "customer_code": f"SYN-CUS-{index:04d}",
            "customer_name": (
                f"{package_name} Team {index:02d}"
            ),
            "customer_type": customer_type,
            "project_reference": PROJECT_REFERENCE,
            "work_package_reference": (
                work_package_reference
            ),
            "delivery_region": "South West England",
            "delivery_site": delivery_site,
            "country_code": "GB",
            "service_level": service_level,
            "delivery_instructions": (
                "Coordinate delivery with the authorised "
                "receiving team and confirm material "
                "identification and quantities."
            ),
            "is_active": True,
        })

    return customers

# --------------------------------------------------
# Warehouse worker generation
# --------------------------------------------------

DEPARTMENT_ROLES = {
    "INBOUND": (
        "Receiving Operative",
        "Inbound Coordinator",
        "Goods In Administrator",
    ),
    "OUTBOUND": (
        "Picking Operative",
        "Material Coordinator",
        "Outbound Coordinator",
    ),
    "STOCK_CONTROL": (
        "Stock Controller",
        "Inventory Analyst",
        "Cycle Count Operative",
    ),
    "QUALITY": (
        "Quality Inspector",
        "Quality Coordinator",
    ),
    "TRANSPORT": (
        "Transport Coordinator",
        "Dispatch Operative",
    ),
    "ADMINISTRATION": (
        "Warehouse Administrator",
        "Operations Administrator",
    ),
    "MANAGEMENT": (
        "Warehouse Supervisor",
        "Operations Manager",
    ),
}

DEPARTMENT_WEIGHTS = {
    "INBOUND": 25,
    "OUTBOUND": 30,
    "STOCK_CONTROL": 15,
    "QUALITY": 10,
    "TRANSPORT": 10,
    "ADMINISTRATION": 7,
    "MANAGEMENT": 3,
}


def generate_workers(
    config: SimulationConfig,
    warehouses: list[dict],
    random_context: RandomContext,
) -> list[dict]:

    rng = random_context.spawn("workers")

    workers = []

    departments = list(DEPARTMENT_ROLES)

    weights = [
        DEPARTMENT_WEIGHTS[d]
        for d in departments
    ]

    workers_per_warehouse, remainder = divmod(
        config.workers,
        len(warehouses),
    )

    if workers_per_warehouse < len(departments):
        raise ValueError(
            "Insufficient workers for minimum "
            "departmental coverage"
        )

    worker_index = 0

    for warehouse_index, warehouse in enumerate(
        warehouses
    ):

        warehouse_code = warehouse["warehouse_code"]

        warehouse_rng = rng.spawn(warehouse_code)

        worker_count = workers_per_warehouse + (
            1 if warehouse_index < remainder else 0
        )

        for local_index in range(worker_count):

            worker_index += 1

            # Ensure each warehouse has at least
            # one worker in every operational department.
            if local_index < len(departments):

                department = departments[local_index]

            else:

                department = warehouse_rng.weighted_choice(
                    departments,
                    weights,
                )

            job_role = warehouse_rng.choice(
                DEPARTMENT_ROLES[department]
            )

            if department in (
                "MANAGEMENT",
                "ADMINISTRATION",
            ):

                shift_code = "DAY"
                employment_type = "PERMANENT"

            else:

                shift_code = warehouse_rng.weighted_choice(
                    ["DAY", "EARLY", "LATE", "NIGHT"],
                    [45, 25, 20, 10],
                )

                employment_type = (
                    warehouse_rng.weighted_choice(
                        [
                            "PERMANENT",
                            "AGENCY",
                            "CONTRACT",
                        ],
                        [75, 20, 5],
                    )
                )

            # Guarantee an active day-shift worker
            # in every department.
            if local_index < len(departments):

                shift_code = "DAY"
                employment_type = "PERMANENT"

            workers.append({
                "worker_code": (
                    f"SYN-WRK-{worker_index:05d}"
                ),
                # Logical reference resolved during insertion.
                "warehouse_code": warehouse_code,
                "department": department,
                "job_role": job_role,
                "shift_code": shift_code,
                "employment_type": employment_type,
                "is_active": True,
            })

    if len(workers) != config.workers:
        raise RuntimeError(
            "Worker count does not match configuration"
        )

    return workers

# --------------------------------------------------
# Complete master data generation
# --------------------------------------------------

def generate_master_data(
    config: SimulationConfig,
    random_context: RandomContext,
) -> dict:

    from scripts.synthetic.catalogue import (
        generate_catalogue,
    )

    infrastructure = generate_warehouse_infrastructure(
        config,
        random_context,
    )

    suppliers = generate_suppliers(
        config,
        random_context,
    )

    customers = generate_customers(
        config,
        random_context,
    )

    workers = generate_workers(
        config,
        infrastructure["warehouses"],
        random_context,
    )

    items = generate_catalogue(
        config,
        random_context,
    )

    data = {
        **infrastructure,
        "items": items,
        "suppliers": suppliers,
        "customers": customers,
        "workers": workers,
    }

    expected_counts = {
        "warehouses": config.warehouses,
        "warehouse_zones": config.total_zones,
        "locations": config.total_locations,
        "items": config.items,
        "suppliers": config.suppliers,
        "customers": config.customers,
        "workers": config.workers,
    }

    for entity, expected in expected_counts.items():

        actual = len(data[entity])

        if actual != expected:

            raise RuntimeError(
                f"{entity}: expected {expected}, "
                f"generated {actual}"
            )

    return data