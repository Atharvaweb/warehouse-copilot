from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from math import ceil

from scripts.synthetic.ledger import (
    InventoryPositionKey,
    StockLedger,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Cycle counting configuration
# --------------------------------------------------

ABC_COUNT_INTERVALS = {
    "A": 30,
    "B": 90,
    "C": 180,
}

ABC_PRIORITIES = {
    "A": "HIGH",
    "B": "NORMAL",
    "C": "LOW",
}

ABC_LOOKBACK_DAYS = 90

ELIGIBLE_COUNT_STATUSES = {
    "AVAILABLE",
}

PHYSICAL_MOVEMENT_TYPES = {
    "RECEIPT",
    "PUTAWAY",
    "TRANSFER",
    "PICK",
    "DISPATCH",
    "RETURN",
    "REPACK",
    "QUARANTINE",
}


# --------------------------------------------------
# ABC classification result
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class ABCClassification:

    warehouse_code: str

    sku: str

    abc_class: str

    movement_count: int

    count_interval_days: int

    priority: str

    classified_at: datetime


# --------------------------------------------------
# Planned cycle count line
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class CycleCountCandidate:

    inventory_key: InventoryPositionKey

    warehouse_code: str

    abc_class: str

    priority: str

    expected_quantity: Decimal

    last_counted_at: datetime | None

    due_at: datetime

    overdue_days: int

    snapshot_at: datetime


# --------------------------------------------------
# Validate historical simulation timestamp
# --------------------------------------------------

def validate_snapshot_time(
    ledger: StockLedger,
    as_of: datetime,
) -> None:

    if (
        as_of.tzinfo is None
        or as_of.utcoffset() is None
    ):

        raise ValueError(
            "Snapshot timestamp must be timezone-aware"
        )

    if (
        ledger.last_event_at is not None
        and ledger.last_event_at > as_of
    ):

        raise ValueError(
            "Ledger contains movements after snapshot time"
        )


# --------------------------------------------------
# Identify countable inventory
# --------------------------------------------------

def get_countable_positions(
    ledger: StockLedger,
    locations: dict,
    warehouse_code: str,
    as_of: datetime,
) -> list:

    validate_snapshot_time(
        ledger,
        as_of,
    )

    positions = []

    for position in ledger.positions.values():

        key = position.key

        if position.on_hand_quantity <= ZERO:

            continue

        if key.stock_status not in (
            ELIGIBLE_COUNT_STATUSES
        ):

            continue

        if position.created_at > as_of:

            raise ValueError(
                "Future inventory position encountered"
            )

        location = locations[
            key.location_code
        ]

        if location["warehouse_code"] != (
            warehouse_code
        ):

            continue

        if not location["is_active"]:

            continue

        if location["is_blocked"]:

            continue

        if not location["is_pickable"]:

            continue

        if location["zone_code"] not in (
            "GEN",
            "HVY",
            "CBL",
        ):

            continue

        positions.append(position)

    return positions


# --------------------------------------------------
# Calculate historical movement frequency
# --------------------------------------------------

def calculate_movement_frequency(
    ledger: StockLedger,
    locations: dict,
    warehouse_code: str,
    as_of: datetime,
    lookback_days: int = ABC_LOOKBACK_DAYS,
) -> Counter:

    validate_snapshot_time(
        ledger,
        as_of,
    )

    if lookback_days <= 0:

        raise ValueError(
            "Lookback days must be positive"
        )

    window_start = (
        as_of - timedelta(days=lookback_days)
    )

    frequencies = Counter()

    # The ledger is stored chronologically.
    # Search backwards until reaching the start
    # of the historical lookback window.

    for movement in reversed(
        ledger.movements
    ):

        performed_at = movement[
            "performed_at"
        ]

        if performed_at < window_start:

            break

        if performed_at > as_of:

            continue

        if movement["movement_type"] not in (
            PHYSICAL_MOVEMENT_TYPES
        ):

            continue

        involved_warehouses = set()

        for field in (
            "source_inventory_key",
            "destination_inventory_key",
        ):

            key = movement[field]

            if key is None:

                continue

            location = locations[
                key.location_code
            ]

            involved_warehouses.add(
                location["warehouse_code"]
            )

        # Internal movements within the same
        # warehouse count only once.

        if warehouse_code in involved_warehouses:

            frequencies[
                movement["sku"]
            ] += 1

    return frequencies


# --------------------------------------------------
# Classify materials using movement frequency
# --------------------------------------------------

def classify_inventory_abc(
    ledger: StockLedger,
    locations: dict,
    warehouse_code: str,
    as_of: datetime,
    lookback_days: int = ABC_LOOKBACK_DAYS,
) -> dict[str, ABCClassification]:

    positions = get_countable_positions(
        ledger,
        locations,
        warehouse_code,
        as_of,
    )

    eligible_skus = {
        position.key.sku
        for position in positions
    }

    if not eligible_skus:

        return {}

    frequencies = calculate_movement_frequency(
        ledger=ledger,
        locations=locations,
        warehouse_code=warehouse_code,
        as_of=as_of,
        lookback_days=lookback_days,
    )

    ranked_skus = sorted(

        eligible_skus,

        key=lambda sku: (
            -frequencies[sku],
            sku,
        ),
    )

    total_skus = len(ranked_skus)

    # Cumulative class boundaries.
    # Ceiling handles small catalogue sizes.

    class_a_end = ceil(
        total_skus * 0.20
    )

    class_b_end = ceil(
        total_skus * 0.50
    )

    classifications = {}

    for index, sku in enumerate(
        ranked_skus
    ):

        if index < class_a_end:

            abc_class = "A"

        elif index < class_b_end:

            abc_class = "B"

        else:

            abc_class = "C"

        classifications[sku] = (
            ABCClassification(

                warehouse_code=warehouse_code,

                sku=sku,

                abc_class=abc_class,

                movement_count=frequencies[sku],

                count_interval_days=(
                    ABC_COUNT_INTERVALS[abc_class]
                ),

                priority=ABC_PRIORITIES[
                    abc_class
                ],

                classified_at=as_of,
            )
        )

    return classifications


# --------------------------------------------------
# Select inventory positions due for counting
# --------------------------------------------------

def select_cycle_count_candidates(
    ledger: StockLedger,
    locations: dict,
    warehouse_code: str,
    as_of: datetime,
    max_lines: int = 25,
) -> list[CycleCountCandidate]:

    if max_lines <= 0:

        raise ValueError(
            "Maximum count lines must be positive"
        )

    classifications = classify_inventory_abc(
        ledger,
        locations,
        warehouse_code,
        as_of,
    )

    positions = get_countable_positions(
        ledger,
        locations,
        warehouse_code,
        as_of,
    )

    candidates = []

    for position in positions:

        key = position.key

        classification = classifications[
            key.sku
        ]

        last_counted_at = (
            position.last_counted_at
        )

        if (
            last_counted_at is not None
            and last_counted_at > as_of
        ):

            raise ValueError(
                "Future cycle count encountered"
            )

        # For a newly created inventory position,
        # its age begins at creation.
        #
        # After the first count, use the most
        # recent actual counting timestamp.

        counting_reference = (
            last_counted_at
            if last_counted_at is not None
            else position.created_at
        )

        due_at = (

            counting_reference

            + timedelta(
                days=(
                    classification
                    .count_interval_days
                )
            )
        )

        if due_at > as_of:

            continue

        overdue_days = (
            as_of - due_at
        ).days

        candidates.append(

            CycleCountCandidate(

                inventory_key=key,

                warehouse_code=warehouse_code,

                abc_class=classification.abc_class,

                priority=classification.priority,

                expected_quantity=(
                    position.on_hand_quantity
                ),

                last_counted_at=last_counted_at,

                due_at=due_at,

                overdue_days=overdue_days,

                snapshot_at=as_of,
            )
        )

    priority_order = {
        "A": 0,
        "B": 1,
        "C": 2,
    }

    # Highest-priority materials first.
    # Within the same class, oldest due date first.

    candidates.sort(

        key=lambda candidate: (

            priority_order[
                candidate.abc_class
            ],

            candidate.due_at,

            candidate.inventory_key.location_code,

            candidate.inventory_key.sku,

            candidate.inventory_key.batch_number or "",

            candidate.inventory_key.lpn or "",
        ),
    )

    return candidates[:max_lines]


# --------------------------------------------------
# Generate daily cycle count event timestamps
# --------------------------------------------------

def schedule_cycle_count_events(
    scheduler,
    master_data: dict,
) -> int:

    scheduled_count = 0

    first_day = (
        scheduler.simulation_start.replace(

            hour=8,

            minute=0,

            second=0,

            microsecond=0,
        )
    )

    if first_day < scheduler.simulation_start:

        first_day += timedelta(days=1)

    scheduled_at = first_day

    warehouses = sorted(

        master_data["warehouses"],

        key=lambda row: row["warehouse_code"],
    )

    while scheduled_at < scheduler.simulation_end:

        # Routine counts take place Monday-Friday.

        if scheduled_at.weekday() < 5:

            for warehouse in warehouses:

                event = scheduler.schedule(

                    event_type="CYCLE_COUNT",

                    scheduled_at=scheduled_at,

                    payload={

                        "warehouse_code": (
                            warehouse["warehouse_code"]
                        ),
                    },
                )

                if event is not None:

                    scheduled_count += 1

        scheduled_at += timedelta(days=1)

    return scheduled_count