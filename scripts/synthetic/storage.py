from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal


# --------------------------------------------------
# Storage configuration
# --------------------------------------------------

ZERO = Decimal("0.000")

STORAGE_ZONE_PREFERENCES = {
    "CABLE_MANAGEMENT": ("CBL", "GEN"),
    "STEEL_SUPPORTS": ("HVY", "GEN"),
    "STRUCTURAL_STEEL": ("HVY",),
    "ELECTRICAL": ("CBL", "GEN"),
    "FASTENERS": ("GEN",),
    "MECHANICAL": ("GEN", "HVY"),
}


PACKAGING_LOCATION_COMPATIBILITY = {
    "CARTON": ("BIN", "RACK", "FLOOR"),
    "PALLET": ("RACK", "FLOOR"),
    "BUNDLE": ("FLOOR",),
    "STILLAGE": ("FLOOR",),
    "DRUM": ("FLOOR",),
    "CRATE": ("RACK", "FLOOR"),
    "CONTAINER": ("FLOOR",),
}


# Estimated packaging volume allowances.
# These are simulation assumptions, not measured
# packaging dimensions.

PACKAGING_VOLUME_ALLOWANCE = {
    "CARTON": Decimal("0.010"),
    "PALLET": Decimal("0.150"),
    "BUNDLE": Decimal("0.050"),
    "STILLAGE": Decimal("0.300"),
    "DRUM": Decimal("0.250"),
    "CRATE": Decimal("0.200"),
    "CONTAINER": Decimal("5.000"),
}


# --------------------------------------------------
# Storage demand representation
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class StorageDemand:

    lpn: str
    warehouse_code: str
    category: str
    unit_type: str
    quantity: Decimal
    gross_weight_kg: Decimal
    volume_m3: Decimal
    stock_status: str
    storage_slots: int


# --------------------------------------------------
# Location occupancy representation
# --------------------------------------------------

@dataclass(slots=True)
class LocationOccupancy:

    used_weight_kg: Decimal = ZERO
    used_volume_m3: Decimal = ZERO
    used_slots: int = 0


# --------------------------------------------------
# Allocation result
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class AllocationResult:

    success: bool
    lpn: str
    location_code: str | None
    reason: str | None


# --------------------------------------------------
# Convert handling unit into storage demand
# --------------------------------------------------

def build_storage_demand(
    allocation: dict,
    handling_unit: dict,
    item: dict,
    stock_status: str = "AVAILABLE",
) -> StorageDemand:

    quantity = allocation["quantity"]

    if quantity <= ZERO:
        raise ValueError(
            "Storage quantity must be positive"
        )

    if item["unit_volume_m3"] is None:
        raise ValueError(
            f"Missing unit volume: {item['sku']}"
        )

    unit_volume = Decimal(
        str(item["unit_volume_m3"])
    )

    if unit_volume <= ZERO:
        raise ValueError(
            f"Invalid unit volume: {item['sku']}"
        )

    unit_type = handling_unit["unit_type"]

    # Approximate packing inefficiency plus
    # a fixed packaging volume allowance.

    estimated_volume = (
        quantity
        * unit_volume
        * Decimal("1.20")
        + PACKAGING_VOLUME_ALLOWANCE[unit_type]
    )

    # A loose carton does not consume a full
    # pallet-equivalent storage slot.
    #
    # Its weight and volume still count.

    storage_slots = (
        0 if unit_type == "CARTON" else 1
    )

    gross_weight = allocation["gross_weight_kg"]

    if gross_weight <= ZERO:
        raise ValueError(
            "Gross weight must be positive"
        )

    return StorageDemand(
        lpn=allocation["lpn"],
        warehouse_code=allocation["warehouse_code"],
        category=item["category"],
        unit_type=unit_type,
        quantity=quantity,
        gross_weight_kg=gross_weight,
        volume_m3=estimated_volume,
        stock_status=stock_status,
        storage_slots=storage_slots,
    )


# --------------------------------------------------
# Determine preferred storage zones
# --------------------------------------------------

def get_preferred_zones(
    demand: StorageDemand,
) -> tuple[str, ...]:

    if demand.stock_status == "AVAILABLE":

        return STORAGE_ZONE_PREFERENCES[
            demand.category
        ]

    if demand.stock_status == "QUALITY_HOLD":

        return ("QC", "QTN")

    if demand.stock_status in (
        "QUARANTINED",
        "DAMAGED",
        "EXPIRED",
        "BLOCKED",
    ):

        return ("QTN",)

    raise ValueError(
        f"Unsupported stock status: "
        f"{demand.stock_status}"
    )


# --------------------------------------------------
# Capacity-aware storage allocator
# --------------------------------------------------

class StorageAllocator:

    def __init__(
        self,
        locations: list[dict],
    ):

        self.locations = {}

        self.locations_by_zone = defaultdict(list)

        self.occupancy = {}

        self.allocations = {}

        for location in locations:

            code = location["location_code"]

            if code in self.locations:
                raise ValueError(
                    f"Duplicate location: {code}"
                )

            self.locations[code] = location

            self.occupancy[code] = (
                LocationOccupancy()
            )

            if (
                location["is_active"]
                and not location["is_blocked"]
            ):

                key = (
                    location["warehouse_code"],
                    location["zone_code"],
                )

                self.locations_by_zone[key].append(
                    location
                )

        # Stable ordering supports reproducibility.

        for rows in self.locations_by_zone.values():

            rows.sort(
                key=lambda row: row["location_code"]
            )

    # ----------------------------------------------
    # Material and packaging compatibility
    # ----------------------------------------------

    def is_compatible(
        self,
        location: dict,
        demand: StorageDemand,
    ) -> bool:

        if not location["is_active"]:
            return False

        if location["is_blocked"]:
            return False

        if (
            location["warehouse_code"]
            != demand.warehouse_code
        ):
            return False

        if (
            location["zone_code"]
            not in get_preferred_zones(demand)
        ):
            return False

        if demand.stock_status == "AVAILABLE":

            if not location["is_pickable"]:
                return False

            return (
                location["location_type"]
                in PACKAGING_LOCATION_COMPATIBILITY[
                    demand.unit_type
                ]
            )

        # Quality and quarantine locations use
        # dedicated location types in our schema.

        return location["location_type"] in (
            "WORKSTATION",
            "QUARANTINE",
        )

    # ----------------------------------------------
    # Check remaining location capacity
    # ----------------------------------------------

    def has_capacity(
        self,
        location_code: str,
        demand: StorageDemand,
    ) -> bool:

        location = self.locations[location_code]

        occupied = self.occupancy[location_code]

        maximum_weight = location["max_weight_kg"]

        maximum_volume = location["max_volume_m3"]

        maximum_slots = location["max_pallets"]

        # Missing capacity data must not be treated
        # as unlimited capacity.

        if (
            maximum_weight is None
            or maximum_volume is None
            or maximum_slots is None
        ):
            return False

        return (
            occupied.used_weight_kg
            + demand.gross_weight_kg
            <= maximum_weight

            and

            occupied.used_volume_m3
            + demand.volume_m3
            <= maximum_volume

            and

            occupied.used_slots
            + demand.storage_slots
            <= maximum_slots
        )

    # ----------------------------------------------
    # Find compatible locations
    # ----------------------------------------------

    def find_candidates(
        self,
        demand: StorageDemand,
    ) -> list[dict]:

        candidates = []

        for zone_code in get_preferred_zones(demand):

            key = (
                demand.warehouse_code,
                zone_code,
            )

            for location in self.locations_by_zone[key]:

                if self.is_compatible(
                    location,
                    demand,
                ):

                    candidates.append(location)

        return candidates

    # ----------------------------------------------
    # Allocate a handling unit
    # ----------------------------------------------

    def allocate(
        self,
        demand: StorageDemand,
    ) -> AllocationResult:

        if demand.lpn in self.allocations:

            raise ValueError(
                f"Handling unit already allocated: "
                f"{demand.lpn}"
            )

        if (
            demand.quantity <= ZERO
            or demand.gross_weight_kg <= ZERO
            or demand.volume_m3 <= ZERO
            or demand.storage_slots < 0
        ):

            raise ValueError(
                "Invalid storage demand"
            )

        candidates = self.find_candidates(demand)

        if not candidates:

            return AllocationResult(
                success=False,
                lpn=demand.lpn,
                location_code=None,
                reason="NO_COMPATIBLE_LOCATION",
            )

        for location in candidates:

            code = location["location_code"]

            if not self.has_capacity(
                code,
                demand,
            ):
                continue

            occupied = self.occupancy[code]

            occupied.used_weight_kg += (
                demand.gross_weight_kg
            )

            occupied.used_volume_m3 += (
                demand.volume_m3
            )

            occupied.used_slots += (
                demand.storage_slots
            )

            self.allocations[demand.lpn] = (
                code,
                demand,
            )

            return AllocationResult(
                success=True,
                lpn=demand.lpn,
                location_code=code,
                reason=None,
            )

        return AllocationResult(
            success=False,
            lpn=demand.lpn,
            location_code=None,
            reason="INSUFFICIENT_STORAGE_CAPACITY",
        )

    # ----------------------------------------------
    # Release storage capacity
    # ----------------------------------------------

    def release(
        self,
        lpn: str,
    ) -> str:

        if lpn not in self.allocations:

            raise KeyError(
                f"Handling unit not allocated: {lpn}"
            )

        code, demand = self.allocations.pop(lpn)

        occupied = self.occupancy[code]

        occupied.used_weight_kg -= (
            demand.gross_weight_kg
        )

        occupied.used_volume_m3 -= (
            demand.volume_m3
        )

        occupied.used_slots -= (
            demand.storage_slots
        )

        return code
        # ----------------------------------------------
    # Resize an existing storage allocation
    # ----------------------------------------------

    def resize_allocation(
        self,
        lpn: str,
        new_demand: StorageDemand,
        dry_run: bool = False,
    ) -> AllocationResult:

        if lpn not in self.allocations:

            raise KeyError(
                f"Handling unit not allocated: {lpn}"
            )

        code, old_demand = self.allocations[lpn]

        location = self.locations[code]

        occupied = self.occupancy[code]

        # Preserve physical and operational identity.

        for field in (
            "lpn",
            "warehouse_code",
            "category",
            "unit_type",
            "stock_status",
            "storage_slots",
        ):

            if getattr(old_demand, field) != getattr(
                new_demand, field
            ):

                raise ValueError(
                    f"Allocation identity mismatch: {field}"
                )

        # Validate the replacement demand.

        for value in (
            new_demand.quantity,
            new_demand.gross_weight_kg,
            new_demand.volume_m3,
        ):

            if not value.is_finite() or value <= ZERO:

                raise ValueError(
                    "Invalid resized storage demand"
                )

        # Calculate net occupancy rather than
        # adding the new demand to existing usage.

        new_weight = (
            occupied.used_weight_kg
            - old_demand.gross_weight_kg
            + new_demand.gross_weight_kg
        )

        new_volume = (
            occupied.used_volume_m3
            - old_demand.volume_m3
            + new_demand.volume_m3
        )

        new_slots = (
            occupied.used_slots
            - old_demand.storage_slots
            + new_demand.storage_slots
        )

        if min(
            new_weight,
            new_volume,
            new_slots,
        ) < 0:

            raise RuntimeError(
                "Invalid existing storage occupancy"
            )

        maximum_weight = location["max_weight_kg"]

        maximum_volume = location["max_volume_m3"]

        maximum_slots = location["max_pallets"]

        if (
            maximum_weight is None
            or maximum_volume is None
            or maximum_slots is None
        ):

            return AllocationResult(
                success=False,
                lpn=lpn,
                location_code=code,
                reason="MISSING_CAPACITY_DATA",
            )

        # Prevent increases in incompatible
        # or blocked storage locations.

        increasing_capacity = (
            new_weight > occupied.used_weight_kg
            or new_volume > occupied.used_volume_m3
            or new_slots > occupied.used_slots
        )

        if increasing_capacity and not self.is_compatible(
            location,
            new_demand,
        ):

            return AllocationResult(
                success=False,
                lpn=lpn,
                location_code=code,
                reason="NO_COMPATIBLE_LOCATION",
            )

        if (
            new_weight > maximum_weight
            or new_volume > maximum_volume
            or new_slots > maximum_slots
        ):

            return AllocationResult(
                success=False,
                lpn=lpn,
                location_code=code,
                reason="INSUFFICIENT_STORAGE_CAPACITY",
            )

        # Dry-run mode validates feasibility
        # without modifying operational state.

        if not dry_run:

            occupied.used_weight_kg = new_weight

            occupied.used_volume_m3 = new_volume

            occupied.used_slots = new_slots

            self.allocations[lpn] = (
                code,
                new_demand,
            )

        return AllocationResult(
            success=True,
            lpn=lpn,
            location_code=code,
            reason=None,
        )
    # ----------------------------------------------
    # Validate all location occupancy
    # ----------------------------------------------

    def validate_capacity(self) -> bool:

        for code, occupied in self.occupancy.items():

            location = self.locations[code]

            if min(
                occupied.used_weight_kg,
                occupied.used_volume_m3,
                occupied.used_slots,
            ) < 0:

                return False

            if (
                occupied.used_weight_kg
                > (location["max_weight_kg"] or ZERO)

                or occupied.used_volume_m3
                > (location["max_volume_m3"] or ZERO)

                or occupied.used_slots
                > (location["max_pallets"] or 0)
            ):

                return False

        return True

    # ----------------------------------------------
    # Return current storage utilisation
    # ----------------------------------------------

    def utilisation_report(self) -> list[dict]:

        report = []

        for code, occupied in self.occupancy.items():

            location = self.locations[code]

            maximum_weight = (
                location["max_weight_kg"] or ZERO
            )

            maximum_volume = (
                location["max_volume_m3"] or ZERO
            )

            maximum_slots = (
                location["max_pallets"] or 0
            )

            report.append({
                "location_code": code,

                "warehouse_code": (
                    location["warehouse_code"]
                ),

                "zone_code": location["zone_code"],

                "used_weight_kg": (
                    occupied.used_weight_kg
                ),

                "used_volume_m3": (
                    occupied.used_volume_m3
                ),

                "used_slots": occupied.used_slots,

                "weight_utilisation_pct": (
                    occupied.used_weight_kg
                    / maximum_weight * 100
                    if maximum_weight > 0
                    else ZERO
                ),

                "volume_utilisation_pct": (
                    occupied.used_volume_m3
                    / maximum_volume * 100
                    if maximum_volume > 0
                    else ZERO
                ),

                "slot_utilisation_pct": (
                    Decimal(occupied.used_slots)
                    / Decimal(maximum_slots) * 100
                    if maximum_slots > 0
                    else ZERO
                ),
            })

        return report