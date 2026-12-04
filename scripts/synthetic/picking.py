from copy import deepcopy
from dataclasses import replace

from scripts.synthetic.ledger import InventoryPositionKey
from scripts.synthetic.count_execution import get_quantity_increment

from decimal import Decimal
from datetime import timedelta


ZERO = Decimal("0.000")


class PickingEngine:

    def __init__(self, simulation, reservation_engine):

        self.simulation = simulation

        self.ledger = simulation.ledger

        self.allocator = simulation.storage_allocator

        self.reservation_engine = reservation_engine

        self.tasks = {}

        self.tasks_by_reservation = {}

        self.staged_demands = {}

        self.completed_movements = {}

    def create_task(
        self,
        reservation_reference,
        order,
        worker,
        scheduled_at,
    ):

        if reservation_reference in self.tasks_by_reservation:

            reference = self.tasks_by_reservation[
                reservation_reference
            ]

            return self.tasks[reference].copy()

        reservation = (
            self.reservation_engine.reservations[
                reservation_reference
            ]
        )

        if scheduled_at.utcoffset() is None:

            raise ValueError(
                "Picking timestamp must be timezone aware"
            )

        if scheduled_at < reservation["reserved_at"]:

            raise ValueError(
                "Picking cannot precede reservation"
            )

        if reservation["status"] != "ACTIVE":

            raise ValueError(
                "Reservation is not active"
            )

        if (
            reservation["call_off_line_key"][0]
            != order["call_off_number"]
        ):

            raise ValueError(
                "Reservation belongs to another order"
            )

        if not worker["is_active"]:

            raise ValueError(
                "Picking worker is inactive"
            )

        if worker["department"] != "OUTBOUND":

            raise ValueError(
                "Picking requires an outbound worker"
            )

        if worker["warehouse_code"] != order["warehouse_code"]:

            raise ValueError(
                "Picking worker belongs to another warehouse"
            )

        quantity = (
            self.reservation_engine.remaining_quantity(
                reservation
            )
        )

        if quantity <= ZERO:

            raise ValueError(
                "No reserved quantity available"
            )

        staging_locations = sorted(

            location["location_code"]

            for location
            in self.simulation.locations.values()

            if (

                location["warehouse_code"]
                == order["warehouse_code"]

                and location["zone_code"] == "STG"

                and location["is_active"]

                and not location["is_blocked"]
            )
        )

        if not staging_locations:

            raise ValueError(
                "No eligible staging location"
            )

        reference = (
            f"SYN-PICK-{len(self.tasks) + 1:09d}"
        )

        destination = staging_locations[
            len(self.tasks) % len(staging_locations)
        ]

        due_at = max(

            scheduled_at,

            min(

                scheduled_at + timedelta(hours=4),

                order["required_delivery_at"],
            ),
        )

        task = {

            "task_reference": reference,

            "reservation_reference":
                reservation_reference,

            "destination_location_code":
                destination,

            "assigned_worker_code":
                worker["worker_code"],

            "required_quantity": quantity,

            "picked_quantity": ZERO,

            "priority": order["priority"],

            "status": "ASSIGNED",

            "scheduled_start_at": scheduled_at,

            "due_at": due_at,

            "started_at": None,

            "completed_at": None,

            "exception_reason": None,

            "notes": None,

            "created_at": scheduled_at,

            "updated_at": scheduled_at,
        }

        self.tasks[reference] = task

        self.tasks_by_reservation[
            reservation_reference
        ] = reference

        return task.copy()

    def start_task(
        self,
        reference,
        started_at,
    ):

        task = self.tasks[reference]

        if task["status"] != "ASSIGNED":

            raise ValueError(
                "Task must be assigned before starting"
            )

        if started_at.utcoffset() is None:

            raise ValueError(
                "Timestamp must be timezone aware"
            )

        if started_at < task["scheduled_start_at"]:

            raise ValueError(
                "Picking cannot start before scheduled time"
            )

        task["status"] = "IN_PROGRESS"

        task["started_at"] = started_at

        task["updated_at"] = started_at

        return task.copy()

    def block_task(
        self,
        reference,
        blocked_at,
        reason,
    ):

        task = self.tasks[reference]

        if task["status"] not in (
            "ASSIGNED",
            "IN_PROGRESS",
        ):

            raise ValueError(
                "Task cannot be blocked in its current state"
            )

        if blocked_at.utcoffset() is None:

            raise ValueError(
                "Timestamp must be timezone aware"
            )

        if blocked_at < task["updated_at"]:

            raise ValueError(
                "Task update cannot move backwards"
            )

        if not reason or not reason.strip():

            raise ValueError(
                "Blocking reason is required"
            )

        task["status"] = "BLOCKED"

        task["exception_reason"] = reason

        task["updated_at"] = blocked_at

        return task.copy()
    
    def complete_task(
        self,
        reference,
        completed_at,
    ):

        task = self.tasks[reference]

        if task["status"] != "IN_PROGRESS":
            raise ValueError("Task must be in progress")

        if completed_at.utcoffset() is None:
            raise ValueError("Timestamp must be timezone aware")

        if completed_at < task["updated_at"]:
            raise ValueError("Invalid completion timestamp")

        reservation_reference = task["reservation_reference"]

        reservation = (
            self.reservation_engine.reservations[
                reservation_reference
            ]
        )

        source = reservation["inventory_key"]

        quantity = task["required_quantity"]

        self.reservation_engine.validate_reservation_change(
            reservation,
            quantity,
            completed_at,
        )

        registry = (
            self.reservation_engine.discrepancy_registry
        )

        if (
            registry is not None
            and source in registry.active_by_position
        ):
            raise ValueError("Inventory has an active discrepancy")

        balance = self.ledger.get_balance(source)

        if quantity > balance:
            raise ValueError("Insufficient physical stock")

        if (
            self.reservation_engine.reserved_quantity(source)
            > balance
        ):
            raise ValueError("Inventory is over-reserved")

        item = self.simulation.items[source.sku]

        increment = get_quantity_increment(item)

        if quantity % increment != ZERO:
            raise ValueError("Invalid picking quantity increment")

        worker = self.simulation.workers[
            task["assigned_worker_code"]
        ]

        warehouse = self.simulation.locations[
            source.location_code
        ]["warehouse_code"]

        if (
            not worker["is_active"]
            or worker["department"] != "OUTBOUND"
            or worker["warehouse_code"] != warehouse
        ):
            raise ValueError("Invalid picking worker")

        if source.lpn not in self.allocator.allocations:
            raise ValueError("Source storage allocation missing")

        source_location, original_demand = (
            self.allocator.allocations[source.lpn]
        )

        if source_location != source.location_code:
            raise ValueError("Storage location mismatch")

        if original_demand.quantity != balance:
            raise ValueError("Storage quantity mismatch")

        if original_demand.stock_status != "AVAILABLE":
            raise ValueError("Stock is not available")

        handling_unit = self.simulation.handling_units[
            source.lpn
        ]

        if handling_unit["current_location_code"] != source_location:
            raise ValueError("Handling unit location mismatch")

        remaining = balance - quantity

        full_pick = remaining == ZERO

        target_lpn = (
            source.lpn
            if full_pick
            else f"{reference}-HU"
        )

        if (
            not full_pick
            and target_lpn in self.simulation.handling_units
        ):
            raise ValueError("Picking handling unit already exists")

        destination_location = task[
            "destination_location_code"
        ]

        location = self.simulation.locations[
            destination_location
        ]

        if (
            location["warehouse_code"] != warehouse
            or location["zone_code"] != "STG"
            or not location["is_active"]
            or location["is_blocked"]
        ):
            raise ValueError("Invalid staging location")

        destination = InventoryPositionKey(
            sku=source.sku,
            location_code=destination_location,
            batch_number=source.batch_number,
            lpn=target_lpn,
            stock_status="AVAILABLE",
        )

        unit_weight = item["unit_weight_kg"]
        unit_volume = item["unit_volume_m3"]

        packaging_weight = (
            original_demand.gross_weight_kg
            - balance * unit_weight
        )

        packaging_volume = (
            original_demand.volume_m3
            - balance * unit_volume * Decimal("1.20")
        )

        if packaging_weight < ZERO:
            raise ValueError("Invalid packaging weight")

        if packaging_volume < ZERO:
            raise ValueError("Invalid packaging volume")

        staged_demand = replace(
            original_demand,
            lpn=target_lpn,
            quantity=quantity,
            gross_weight_kg=(
                packaging_weight + quantity * unit_weight
            ),
            volume_m3=(
                packaging_volume
                + quantity * unit_volume * Decimal("1.20")
            ),
        )

        self.validate_staging_capacity(
            destination_location,
            staged_demand,
        )

        resized_demand = None

        if not full_pick:

            resized_demand = replace(
                original_demand,
                quantity=remaining,
                gross_weight_kg=(
                    packaging_weight
                    + remaining * unit_weight
                ),
                volume_m3=(
                    packaging_volume
                    + remaining * unit_volume * Decimal("1.20")
                ),
            )

            preview = self.allocator.resize_allocation(
                source.lpn,
                resized_demand,
                dry_run=True,
            )

            if not preview.success:
                raise ValueError(
                    f"Cannot resize source allocation: {preview.reason}"
                )

        # ------------------------------------------
        # Capture affected state for rollback
        # ------------------------------------------

        source_before = deepcopy(
            self.ledger.positions[source]
        )

        destination_before = deepcopy(
            self.ledger.positions.get(destination)
        )

        occupancy_before = deepcopy(
            self.allocator.occupancy[source_location]
        )

        allocation_before = (
            self.allocator.allocations[source.lpn]
        )

        handling_unit_before = deepcopy(handling_unit)

        reservation_before = reservation.copy()

        task_before = task.copy()

        movement_count = len(self.ledger.movements)

        last_event_before = self.ledger.last_event_at

        try:

            # Physical stock movement

            movement = self.ledger.move(
                movement_type="PICK",
                sku=source.sku,
                quantity=quantity,
                performed_by_worker_code=(
                    task["assigned_worker_code"]
                ),
                performed_at=completed_at,
                source=source,
                destination=destination,
                reference_type="PICKING_TASK",
                reference_number=reference,
            )

            # Consume reservation

            self.reservation_engine.consume_reservation(
                reservation_reference,
                quantity,
                completed_at,
            )

            # Release or resize source capacity

            if full_pick:

                self.allocator.release(source.lpn)

                handling_unit["current_location_code"] = (
                    destination_location
                )

                handling_unit["updated_at"] = completed_at

            else:

                result = self.allocator.resize_allocation(
                    source.lpn,
                    resized_demand,
                )

                if not result.success:
                    raise RuntimeError(
                        "Storage resize failed"
                    )

                new_unit = deepcopy(handling_unit)

                new_unit["lpn"] = target_lpn

                new_unit["current_location_code"] = (
                    destination_location
                )

                new_unit["created_at"] = completed_at

                new_unit["updated_at"] = completed_at

                self.simulation.handling_units[
                    target_lpn
                ] = new_unit

            # Register staged inventory

            self.staged_demands[target_lpn] = (
                destination_location,
                staged_demand,
            )

            # Complete picking task

            task["picked_quantity"] = quantity

            task["status"] = "COMPLETED"

            task["completed_at"] = completed_at

            task["updated_at"] = completed_at

            self.completed_movements[reference] = {
                "movement": movement,
                "source_inventory_key": source,
                "staging_inventory_key": destination,
                "quantity": quantity,
                "full_handling_unit": full_pick,
            }

            if (
                self.reservation_engine.reserved_quantity(source)
                > self.ledger.get_balance(source)
            ):
                raise RuntimeError(
                    "Picking caused over-reservation"
                )

            return self.completed_movements[
                reference
            ].copy()

        except BaseException:

            # Restore the affected ledger positions

            self.ledger.positions[source] = source_before

            if destination_before is None:

                self.ledger.positions.pop(
                    destination,
                    None,
                )

            else:

                self.ledger.positions[destination] = (
                    destination_before
                )

            del self.ledger.movements[movement_count:]

            self.ledger.last_event_at = last_event_before

            # Restore storage allocation

            self.allocator.occupancy[source_location] = (
                occupancy_before
            )

            self.allocator.allocations[source.lpn] = (
                allocation_before
            )

            # Restore handling units

            self.simulation.handling_units[source.lpn] = (
                handling_unit_before
            )

            if not full_pick:

                self.simulation.handling_units.pop(
                    target_lpn,
                    None,
                )

            # Restore reservation and task

            reservation.clear()
            reservation.update(reservation_before)

            task.clear()
            task.update(task_before)

            self.staged_demands.pop(target_lpn, None)

            self.completed_movements.pop(reference, None)

            raise

    def validate_staging_capacity(
        self,
        location_code,
        new_demand,
    ):

        location = self.simulation.locations[
            location_code
        ]

        existing = [

            demand

            for code, demand
            in self.staged_demands.values()

            if code == location_code
        ]

        weight = (
            sum(
                (d.gross_weight_kg for d in existing),
                ZERO,
            )
            + new_demand.gross_weight_kg
        )

        volume = (
            sum(
                (d.volume_m3 for d in existing),
                ZERO,
            )
            + new_demand.volume_m3
        )

        slots = (
            sum(d.storage_slots for d in existing)
            + new_demand.storage_slots
        )

        limits = (
            ("max_weight_kg", weight),
            ("max_volume_m3", volume),
            ("max_pallets", slots),
        )

        for field, used in limits:

            limit = location[field]

            if limit is not None and used > limit:

                raise ValueError(
                    f"Staging capacity exceeded: {field}"
                )