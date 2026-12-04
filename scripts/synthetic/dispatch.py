from copy import deepcopy
from decimal import Decimal
from datetime import timedelta


ZERO = Decimal("0.000")


class DispatchEngine:

    def __init__(self, simulation, picking_engine):

        self.simulation = simulation
        self.ledger = simulation.ledger
        self.picking_engine = picking_engine

        self.shipments = {}
        self.shipment_lines = {}
        self.delivery_confirmations = {}

        self.shipped_tasks = set()

    def create_shipment(
        self,
        order,
        task_references,
        planned_dispatch_at,
        carrier_name="Synthetic Infrastructure Transport",
    ):

        if planned_dispatch_at.utcoffset() is None:
            raise ValueError("Timestamp must be timezone aware")

        if planned_dispatch_at < order["requested_at"]:
            raise ValueError("Dispatch precedes order request")

        if not task_references:
            raise ValueError("Shipment requires picking tasks")

        if len(set(task_references)) != len(task_references):
            raise ValueError("Duplicate picking tasks")

        validated_tasks = []

        for reference in task_references:

            if reference in self.shipped_tasks:
                raise ValueError("Picking task already assigned")

            task = self.picking_engine.tasks[reference]

            if task["status"] != "COMPLETED":
                raise ValueError("Picking task is incomplete")

            reservation = (
                self.picking_engine.reservation_engine
                .reservations[task["reservation_reference"]]
            )

            if (
                reservation["call_off_line_key"][0]
                != order["call_off_number"]
            ):
                raise ValueError("Task belongs to another order")

            if planned_dispatch_at < task["completed_at"]:
                raise ValueError("Dispatch precedes picking")

            result = (
                self.picking_engine.completed_movements[
                    reference
                ]
            )

            key = result["staging_inventory_key"]

            if key.lpn not in self.picking_engine.staged_demands:
                raise ValueError("Staged inventory missing")

            validated_tasks.append((task, key))

        shipment_number = (
            f"SYN-OUT-{len(self.shipments) + 1:09d}"
        )

        shipment = {

            "shipment_number": shipment_number,

            "warehouse_code": order["warehouse_code"],

            "delivery_destination":
                order["delivery_destination"],

            "carrier_name": carrier_name,

            "vehicle_registration": None,

            "tracking_reference":
                f"TRK-{shipment_number}",

            "planned_dispatch_at": planned_dispatch_at,

            "actual_dispatch_at": None,

            "expected_delivery_at":
                planned_dispatch_at + timedelta(hours=2),

            "dispatched_by_worker_code": None,

            "status": "READY",

            "notes": None,

            "created_at": planned_dispatch_at,

            "updated_at": planned_dispatch_at,
        }

        lines = []

        for number, (task, key) in enumerate(
            validated_tasks,
            start=1,
        ):

            lines.append({

                "shipment_number": shipment_number,

                "picking_task_reference":
                    task["task_reference"],

                "line_number": number,

                "staging_inventory_key": key,

                "planned_quantity":
                    task["picked_quantity"],

                "dispatched_quantity": ZERO,

                "dispatch_movement_reference": None,

                "notes": None,

                "created_at": planned_dispatch_at,

                "updated_at": planned_dispatch_at,
            })

        self.shipments[shipment_number] = shipment

        self.shipment_lines[shipment_number] = lines

        self.shipped_tasks.update(task_references)

        return shipment.copy()

    def dispatch_shipment(
        self,
        shipment_number,
        worker,
        dispatched_at,
    ):

        shipment = self.shipments[shipment_number]

        lines = self.shipment_lines[shipment_number]

        if shipment["status"] != "READY":
            raise ValueError("Shipment is not ready")

        if dispatched_at.utcoffset() is None:
            raise ValueError("Timestamp must be timezone aware")

        if dispatched_at < shipment["planned_dispatch_at"]:
            raise ValueError("Dispatch precedes planned time")

        if not worker["is_active"]:
            raise ValueError("Inactive dispatch worker")

        if worker["warehouse_code"] != shipment["warehouse_code"]:
            raise ValueError("Worker belongs to another warehouse")

        if worker["department"] not in (
            "OUTBOUND",
            "TRANSPORT",
        ):
            raise ValueError("Unauthorised dispatch worker")

        required_by_position = {}

        for line in lines:

            key = line["staging_inventory_key"]

            quantity = line["planned_quantity"]

            required_by_position[key] = (
                required_by_position.get(key, ZERO)
                + quantity
            )

        # Validate all shipment lines before modification.

        for key, quantity in required_by_position.items():

            if self.ledger.get_balance(key) != quantity:
                raise ValueError("Staging quantity mismatch")

            if key.lpn not in self.picking_engine.staged_demands:
                raise ValueError("Staging allocation missing")

        # Save affected state for rollback.

        positions_before = {

            key: deepcopy(self.ledger.positions[key])

            for key in required_by_position
        }

        units_before = {

            key.lpn: deepcopy(
                self.simulation.handling_units[key.lpn]
            )

            for key in required_by_position
        }

        staging_before = {

            key.lpn:
                self.picking_engine.staged_demands[key.lpn]

            for key in required_by_position
        }

        shipment_before = shipment.copy()

        lines_before = deepcopy(lines)

        movement_count = len(self.ledger.movements)

        last_event_before = self.ledger.last_event_at

        try:

            for line in lines:

                key = line["staging_inventory_key"]

                quantity = line["planned_quantity"]

                movement = self.ledger.move(

                    movement_type="DISPATCH",

                    sku=key.sku,

                    quantity=quantity,

                    performed_by_worker_code=(
                        worker["worker_code"]
                    ),

                    performed_at=dispatched_at,

                    source=key,

                    reference_type="OUTBOUND_SHIPMENT",

                    reference_number=shipment_number,
                )

                line["dispatched_quantity"] = quantity

                line["dispatch_movement_reference"] = (
                    movement["movement_reference"]
                )

                line["updated_at"] = dispatched_at

            for key in required_by_position:

                self.picking_engine.staged_demands.pop(
                    key.lpn
                )

                unit = self.simulation.handling_units[key.lpn]

                unit["status"] = "DISPATCHED"

                unit["current_location_code"] = None

                unit["updated_at"] = dispatched_at

            shipment["status"] = "DISPATCHED"

            shipment["actual_dispatch_at"] = dispatched_at

            shipment["dispatched_by_worker_code"] = (
                worker["worker_code"]
            )

            shipment["updated_at"] = dispatched_at

            return shipment.copy()

        except BaseException:

            self.ledger.positions.update(positions_before)

            self.simulation.handling_units.update(
                units_before
            )

            self.picking_engine.staged_demands.update(
                staging_before
            )

            del self.ledger.movements[movement_count:]

            self.ledger.last_event_at = last_event_before

            shipment.clear()
            shipment.update(shipment_before)

            self.shipment_lines[shipment_number] = (
                lines_before
            )

            raise

    def plan_delivery_time(
        self,
        shipment_number,
        rng,
        delay_probability,
    ):

        shipment = self.shipments[shipment_number]

        if shipment["status"] != "DISPATCHED":
            raise ValueError("Shipment is not dispatched")

        duration = timedelta(
            minutes=rng.randint(60, 180)
        )

        if rng.random() < delay_probability:

            duration += timedelta(
                hours=rng.randint(4, 48)
            )

        return (
            shipment["actual_dispatch_at"]
            + duration
        )

    def confirm_delivery(
        self,
        shipment_number,
        worker,
        delivered_at,
        rng,
        rejection_probability,
    ):

        shipment = self.shipments[shipment_number]

        if shipment["status"] not in (
            "DISPATCHED",
            "IN_TRANSIT",
        ):
            raise ValueError("Shipment cannot be delivered")

        if delivered_at.utcoffset() is None:
            raise ValueError("Timestamp must be timezone aware")

        if delivered_at < shipment["actual_dispatch_at"]:
            raise ValueError("Delivery precedes dispatch")

        if not worker["is_active"]:
            raise ValueError("Inactive delivery worker")

        if worker["warehouse_code"] != shipment["warehouse_code"]:
            raise ValueError("Invalid delivery worker warehouse")

        if worker["department"] not in (
            "TRANSPORT",
            "OUTBOUND",
            "ADMINISTRATION",
        ):
            raise ValueError("Unauthorised delivery worker")

        confirmations = []

        for line in self.shipment_lines[shipment_number]:

            quantity = line["dispatched_quantity"]

            if quantity <= ZERO:
                raise ValueError("Invalid dispatched quantity")

            rejected = (
                quantity
                if rng.random() < rejection_probability
                else ZERO
            )

            accepted = quantity - rejected

            status = (
                "ACCEPTED"
                if rejected == ZERO
                else "REJECTED"
            )

            sequence = (
                len(self.delivery_confirmations)
                + len(confirmations)
                + 1
            )

            reference = f"SYN-DC-{sequence:09d}"

            confirmation = {

                "confirmation_reference": reference,

                "shipment_line_key": (
                    shipment_number,
                    line["line_number"],
                ),

                "delivered_quantity": quantity,

                "accepted_quantity": accepted,

                "rejected_quantity": rejected,

                "delivery_status": status,

                "delivered_at": delivered_at,

                "recipient_reference":
                    f"REC-{reference}",

                "proof_of_delivery_reference": (
                    f"POD-{reference}"
                    if accepted > ZERO
                    else None
                ),

                "recorded_by_worker_code":
                    worker["worker_code"],

                "exception_reason": (
                    "DELIVERY_MATERIAL_REJECTION"
                    if rejected > ZERO
                    else None
                ),

                "notes": None,

                "created_at": delivered_at,

                "updated_at": delivered_at,
            }

            confirmations.append(confirmation)

        for confirmation in confirmations:

            reference = confirmation[
                "confirmation_reference"
            ]

            self.delivery_confirmations[reference] = (
                confirmation
            )

        shipment["status"] = "DELIVERED"

        shipment["updated_at"] = delivered_at

        return [
            row.copy()
            for row in confirmations
        ]