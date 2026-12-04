from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from random import Random

from scripts.synthetic.cycle_counting import (
    CycleCountCandidate,
    validate_snapshot_time,
)

from scripts.synthetic.discrepancies import (
    PhysicalCountResult,
    simulate_physical_count,
)

from scripts.synthetic.ledger import (
    InventoryPositionKey,
    StockLedger,
)


ZERO = Decimal("0.000")

PRIORITY_ORDER = {
    "LOW": 0,
    "NORMAL": 1,
    "HIGH": 2,
    "CRITICAL": 3,
}

DISCRETE_UNITS = {
    "EA",
    "BOX",
    "PACK",
    "SET",
    "ROLL",
    "PALLET",
}


# --------------------------------------------------
# Cycle count execution result
# --------------------------------------------------

@dataclass(slots=True)
class CycleCountExecutionResult:

    cycle_count: dict

    cycle_count_lines: list[dict]

    stock_discrepancies: list[dict]

    physical_observations: dict[
        tuple[str, int],
        PhysicalCountResult,
    ]


# --------------------------------------------------
# Determine valid material quantity increment
# --------------------------------------------------

def get_quantity_increment(item: dict) -> Decimal:

    unit = item["unit_of_measure"]

    if unit in DISCRETE_UNITS:

        return Decimal("1")

    if unit in ("KG", "M", "M2", "M3", "L"):

        return Decimal("0.001")

    raise ValueError(
        f"Unsupported unit of measure: {unit}"
    )


# --------------------------------------------------
# Execute a routine cycle count
# --------------------------------------------------

def execute_cycle_count(
    ledger: StockLedger,
    candidates: list[CycleCountCandidate],
    count_reference: str,
    warehouse_code: str,
    worker: dict,
    items: dict,
    locations: dict,
    counted_at: datetime,
    rng: Random,
    discrepancy_probability: float = 0.06,
    physical_quantities: dict[
        InventoryPositionKey, Decimal
    ] | None = None,
) -> CycleCountExecutionResult | None:

    """
    Generate historical cycle count records.

    Counting observes inventory but does not
    automatically adjust system stock.
    """

    validate_snapshot_time(
        ledger,
        counted_at,
    )

    if not candidates:

        return None

    if (
        not count_reference.strip()
        or len(count_reference) > 50
    ):

        raise ValueError(
            "Invalid cycle count reference"
        )

    if not 0 <= discrepancy_probability <= 1:

        raise ValueError(
            "Invalid discrepancy probability"
        )

    worker_code = worker["worker_code"]

    if not worker_code.strip():

        raise ValueError(
            "Invalid counting worker"
        )

    if not worker["is_active"]:

        raise ValueError(
            "Counting worker is inactive"
        )

    if worker["department"] != "STOCK_CONTROL":

        raise ValueError(
            "Counting worker must belong to stock control"
        )

    if worker["warehouse_code"] != warehouse_code:

        raise ValueError(
            "Counting worker warehouse mismatch"
        )

    if physical_quantities is None:

        physical_quantities = {}

    seen_positions = set()

    prepared_candidates = []

    # ----------------------------------------------
    # 1. Validate all inventory count candidates
    # ----------------------------------------------

    for candidate in candidates:

        key = candidate.inventory_key

        if key in seen_positions:

            raise ValueError(
                "Duplicate inventory count candidate"
            )

        seen_positions.add(key)

        if candidate.warehouse_code != warehouse_code:

            raise ValueError(
                "Count candidate warehouse mismatch"
            )

        if candidate.snapshot_at != counted_at:

            raise ValueError(
                "Count snapshot timestamp mismatch"
            )

        if candidate.priority not in PRIORITY_ORDER:

            raise ValueError(
                "Invalid count priority"
            )

        if candidate.due_at > counted_at:

            raise ValueError(
                "Inventory is not yet due for counting"
            )

        position = ledger.positions[key]

        if position.created_at > counted_at:

            raise ValueError(
                "Future inventory position encountered"
            )

        if position.updated_at > counted_at:

            raise ValueError(
                "Future inventory update encountered"
            )

        if position.last_counted_at != (
            candidate.last_counted_at
        ):

            raise ValueError(
                "Stale cycle count candidate"
            )

        if (
            position.last_counted_at is not None
            and position.last_counted_at >= counted_at
        ):

            raise ValueError(
                "Inventory already counted at this timestamp"
            )

        if key.stock_status != "AVAILABLE":

            raise ValueError(
                "Routine count requires available inventory"
            )

        location = locations[key.location_code]

        if location["warehouse_code"] != warehouse_code:

            raise ValueError(
                "Inventory location warehouse mismatch"
            )

        if (
            not location["is_active"]
            or location["is_blocked"]
            or not location["is_pickable"]
            or location["zone_code"] not in (
                "GEN", "HVY", "CBL"
            )
        ):

            raise ValueError(
                "Inventory location is not countable"
            )

        if position.on_hand_quantity <= ZERO:

            raise ValueError(
                "Count candidate must have positive stock"
            )

        if position.on_hand_quantity != (
            candidate.expected_quantity
        ):

            raise ValueError(
                "System quantity changed after snapshot"
            )

        increment = get_quantity_increment(
            items[key.sku]
        )

        if candidate.expected_quantity % increment != ZERO:

            raise ValueError(
                "Invalid quantity increment for material"
            )

        prepared_candidates.append(
            (candidate, increment)
        )

    # ----------------------------------------------
    # 2. Prepare cycle count header
    # ----------------------------------------------

    priority = max(

        (
            candidate.priority
            for candidate in candidates
        ),

        key=lambda value: PRIORITY_ORDER[value],
    )

    cycle_count = {

        "count_reference": count_reference,

        "warehouse_code": warehouse_code,

        "count_type": "ROUTINE",

        "status": "COMPLETED",

        "priority": priority,

        "assigned_worker_code": worker_code,

        "scheduled_at": counted_at,

        "started_at": counted_at,

        "completed_at": counted_at,

        "notes": "Synthetic operational ABC cycle count.",

        "created_at": counted_at,

        "updated_at": counted_at,
    }

    count_lines = []

    discrepancies = []

    observations = {}

    # ----------------------------------------------
    # 3. Generate physical count observations
    # ----------------------------------------------

    for line_number, (
        candidate,
        increment,
    ) in enumerate(
        prepared_candidates,
        start=1,
    ):

        key = candidate.inventory_key

        observation = simulate_physical_count(

            expected_quantity=(
                candidate.expected_quantity
            ),

            rng=rng,

            discrepancy_probability=(
                discrepancy_probability
            ),

            quantity_increment=increment,

            actual_physical_quantity=(
                physical_quantities.get(key)
            ),
        )

        line_key = (
            count_reference,
            line_number,
        )

        observations[line_key] = observation

        count_line = {

            "count_reference": count_reference,

            "inventory_key": key,

            "line_number": line_number,

            "expected_quantity": (
                observation.expected_quantity
            ),

            "counted_quantity": (
                observation.counted_quantity
            ),

            "snapshot_at": candidate.snapshot_at,

            "counted_at": counted_at,

            "counted_by_worker_code": worker_code,

            "notes": None,

            "created_at": counted_at,

            "updated_at": counted_at,
        }

        count_lines.append(count_line)

        # ------------------------------------------
        # 4. Generate OPEN discrepancy records
        # ------------------------------------------

        if observation.discrepancy_detected:

            discrepancy_reference = (
                f"SYN-DISC-{count_reference}-{line_number:03d}"
            )

            if len(discrepancy_reference) > 50:

                raise ValueError(
                    "Discrepancy reference exceeds database limit"
                )

            discrepancy = {

                "discrepancy_reference": (
                    discrepancy_reference
                ),

                "cycle_count_line_key": line_key,

                "variance_quantity": (
                    observation.variance_quantity
                ),

                "status": "OPEN",

                "severity": observation.severity,

                "detected_at": counted_at,

                "assigned_worker_code": None,

                "root_cause_code": None,

                "investigation_notes": None,

                "resolution_notes": None,

                "resolved_at": None,

                "resolved_by_worker_code": None,

                "adjustment_movement_reference": None,

                "created_at": counted_at,

                "updated_at": counted_at,
            }

            discrepancies.append(discrepancy)

    # ----------------------------------------------
    # 5. Update inventory counting audit metadata
    # ----------------------------------------------

    # All count records have been prepared before
    # modifying the ledger's counting timestamps.

    for candidate in candidates:

        position = ledger.positions[
            candidate.inventory_key
        ]

        position.last_counted_at = counted_at

        position.updated_at = counted_at

    # No stock quantity adjustments are made.

    return CycleCountExecutionResult(

        cycle_count=cycle_count,

        cycle_count_lines=count_lines,

        stock_discrepancies=discrepancies,

        physical_observations=observations,
    )