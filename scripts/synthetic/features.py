from collections import defaultdict
from decimal import Decimal
from datetime import timedelta


ZERO = Decimal("0.000")
ONE = Decimal("1.000")
PRECISION = Decimal("0.000001")


class FeatureSnapshotEngine:

    def __init__(self, outbound):

        self.outbound = outbound
        self.simulation = outbound.simulation
        self.config = outbound.config

        self.ledger = self.simulation.ledger

        self.reservations = outbound.reservation_engine
        self.picking = outbound.picking_engine

        self.snapshots = {}

        self.quality_index = defaultdict(set)
        self.indexed_movements = 0

        self.tasks_by_warehouse = defaultdict(set)

    # ----------------------------------------------
    # Historical snapshot scheduling
    # ----------------------------------------------

    def schedule_order(self, order):

        requested = order["requested_at"]
        deadline = order["required_delivery_at"]

        timestamps = {
            requested + timedelta(hours=1),
            requested + timedelta(hours=12),
            deadline - timedelta(hours=2),
        }

        for timestamp in sorted(timestamps):

            if not (
                requested < timestamp < deadline
            ):
                continue

            if timestamp >= self.config.simulation_end:
                continue

            self.simulation.scheduler.schedule(
                "FEATURE_SNAPSHOT",
                timestamp,
                {
                    "call_off_number":
                        order["call_off_number"],
                },
            )

    # ----------------------------------------------
    # Warehouse picking workload tracking
    # ----------------------------------------------

    def register_task(self, warehouse, reference):

        self.tasks_by_warehouse[
            warehouse
        ].add(reference)

    def complete_task(self, warehouse, reference):

        self.tasks_by_warehouse[
            warehouse
        ].discard(reference)

    # ----------------------------------------------
    # Incremental quality-held inventory index
    # ----------------------------------------------

    def refresh_quality_index(self):

        movement_count = len(self.ledger.movements)

        if movement_count < self.indexed_movements:

            self.quality_index.clear()
            self.indexed_movements = 0

        for index in range(
            self.indexed_movements,
            movement_count,
        ):

            movement = self.ledger.movements[index]

            for key in (
                movement["source_inventory_key"],
                movement["destination_inventory_key"],
            ):

                if key is None:
                    continue

                if key.stock_status != "QUALITY_HOLD":
                    continue

                location = self.simulation.locations[
                    key.location_code
                ]

                group = (
                    location["warehouse_code"],
                    key.sku,
                )

                self.quality_index[group].add(key)

        self.indexed_movements = movement_count

    def quality_hold_quantity(self, warehouse, sku):

        group = (warehouse, sku)

        return sum(
            (
                self.ledger.get_balance(key)

                for key in self.quality_index.get(
                    group, ()
                )
            ),
            ZERO,
        )

    # ----------------------------------------------
    # Available unreserved inventory
    # ----------------------------------------------

    def available_stock(self, warehouse, sku):

        total = ZERO

        for key, _ in (
            self.reservations.get_candidate_positions(
                warehouse,
                sku,
            )
        ):

            if not self.reservations.is_eligible(
                key,
                warehouse,
                sku,
            ):
                continue

            total += (
                self.reservations.available_quantity(key)
            )

        return total

    # ----------------------------------------------
    # Unit-independent feature ratios
    # ----------------------------------------------

    @staticmethod
    def ratio(quantity, required):

        if required <= ZERO:
            raise ValueError("Required quantity must be positive")

        return min(
            ONE,
            max(ZERO, quantity / required),
        )

    @staticmethod
    def average(values):

        if not values:
            return ZERO.quantize(PRECISION)

        return (
            sum(values, ZERO) / Decimal(len(values))
        ).quantize(PRECISION)

    # ----------------------------------------------
    # Point-in-time feature capture
    # ----------------------------------------------

    def capture(self, number, snapshot_at):

        order = self.outbound.orders[number]

        deadline = order["required_delivery_at"]

        if not (
            order["requested_at"]
            <= snapshot_at
            < deadline
        ):
            raise ValueError("Invalid snapshot timestamp")

        if (
            self.ledger.last_event_at is not None

            and self.ledger.last_event_at > snapshot_at
        ):
            raise ValueError(
                "Snapshot cannot use future inventory"
            )

        if order["status"] in (
            "DELIVERED",
            "CLOSED",
            "CANCELLED",
        ):
            return None

        warehouse = order["warehouse_code"]

        lines = [

            line

            for line in self.outbound.lines_by_order[number]

            if line["requested_quantity"]
            > line["cancelled_quantity"]
        ]

        if not lines:
            return None

        self.refresh_quality_index()

        allocation_ratios = []
        picking_ratios = []
        dispatch_ratios = []
        acceptance_ratios = []
        stock_coverage_ratios = []

        quality_hold_count = 0

        pending_tasks = 0
        blocked_tasks = 0
        overdue_tasks = 0

        pending_statuses = {
            "PENDING",
            "ASSIGNED",
            "IN_PROGRESS",
            "BLOCKED",
        }

        for line in lines:

            key = (
                number,
                line["line_number"],
            )

            required = (
                line["requested_quantity"]
                - line["cancelled_quantity"]
            )

            references = self.reservations.by_line.get(
                key, []
            )

            allocated = (
                self.reservations.allocated_quantity(key)
            )

            picked = sum(
                (
                    self.reservations.reservations[ref][
                        "consumed_quantity"
                    ]

                    for ref in references
                ),
                ZERO,
            )

            dispatched = (
                self.outbound.dispatched_by_line[key]
            )

            accepted = (
                self.outbound.accepted_by_line[key]
            )

            allocation_ratios.append(
                self.ratio(allocated, required)
            )

            picking_ratios.append(
                self.ratio(picked, required)
            )

            dispatch_ratios.append(
                self.ratio(dispatched, required)
            )

            acceptance_ratios.append(
                self.ratio(accepted, required)
            )

            free_stock = self.available_stock(
                warehouse,
                line["sku"],
            )

            stock_coverage_ratios.append(
                self.ratio(
                    allocated + free_stock,
                    required,
                )
            )

            if (
                allocated < required

                and self.quality_hold_quantity(
                    warehouse,
                    line["sku"],
                ) > ZERO
            ):
                quality_hold_count += 1

            for reservation_reference in references:

                task_reference = (
                    self.picking.tasks_by_reservation.get(
                        reservation_reference
                    )
                )

                if task_reference is None:
                    continue

                task = self.picking.tasks[task_reference]

                if task["status"] not in pending_statuses:
                    continue

                pending_tasks += 1

                if task["status"] == "BLOCKED":
                    blocked_tasks += 1

                if task["due_at"] < snapshot_at:
                    overdue_tasks += 1

        warehouse_backlog = len(
            self.tasks_by_warehouse[warehouse]
        )

        hours_remaining = (
            Decimal(
                str(
                    (deadline - snapshot_at).total_seconds()
                )
            )
            / Decimal("3600")
        ).quantize(PRECISION)

        if hours_remaining <= ZERO:
            return None

        feature = {

            "call_off_number": number,

            "snapshot_at": snapshot_at,

            "feature_version": self.config.feature_version,

            "deadline_at": deadline,

            "priority": order["priority"],

            "hours_until_deadline": hours_remaining,

            "active_line_count": len(lines),

            "allocation_ratio":
                self.average(allocation_ratios),

            "picking_ratio":
                self.average(picking_ratios),

            "dispatch_ratio":
                self.average(dispatch_ratios),

            "acceptance_ratio":
                self.average(acceptance_ratios),

            "stock_coverage_ratio":
                self.average(stock_coverage_ratios),

            "quality_hold_line_count":
                quality_hold_count,

            "pending_picking_tasks":
                pending_tasks,

            "blocked_picking_tasks":
                blocked_tasks,

            "overdue_picking_tasks":
                overdue_tasks,

            "warehouse_task_backlog":
                warehouse_backlog,

            "created_at": snapshot_at,

            "updated_at": snapshot_at,
        }

        identity = (
            number,
            snapshot_at,
            self.config.feature_version,
        )

        if identity in self.snapshots:
            raise RuntimeError("Duplicate feature snapshot")

        if warehouse_backlog < pending_tasks:
            raise RuntimeError(
                "Warehouse picking backlog mismatch"
            )

        self.snapshots[identity] = feature

        return feature.copy()

    # ----------------------------------------------
    # Feature validation
    # ----------------------------------------------

    def validate(self):

        ratio_fields = (
            "allocation_ratio",
            "picking_ratio",
            "dispatch_ratio",
            "acceptance_ratio",
            "stock_coverage_ratio",
        )

        for feature in self.snapshots.values():

            if not (
                feature["snapshot_at"]
                < feature["deadline_at"]
            ):
                return False

            if feature["hours_until_deadline"] <= ZERO:
                return False

            if feature["active_line_count"] <= 0:
                return False

            for field in ratio_fields:

                if not ZERO <= feature[field] <= ONE:
                    return False

            if not (
                feature["acceptance_ratio"]
                <= feature["dispatch_ratio"]
                <= feature["picking_ratio"]
                <= feature["allocation_ratio"]
            ):
                return False

            if not (
                0 <= feature["quality_hold_line_count"]
                <= feature["active_line_count"]
            ):
                return False

            pending = feature["pending_picking_tasks"]

            if not (
                0 <= feature["blocked_picking_tasks"]
                <= pending
            ):
                return False

            if not (
                0 <= feature["overdue_picking_tasks"]
                <= pending
            ):
                return False

            if feature["warehouse_task_backlog"] < pending:
                return False

        return True