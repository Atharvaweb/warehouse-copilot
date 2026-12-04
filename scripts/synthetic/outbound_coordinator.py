from collections import defaultdict, Counter
from datetime import timedelta
from decimal import Decimal
from random import Random

from scripts.synthetic.reservations import ReservationEngine
from scripts.synthetic.picking import PickingEngine
from scripts.synthetic.dispatch import DispatchEngine
from scripts.synthetic.features import FeatureSnapshotEngine


ZERO = Decimal("0.000")


class OutboundCoordinator:

    def __init__(self, simulation, demand):

        self.simulation = simulation
        self.scheduler = simulation.scheduler
        self.config = simulation.config

        self.rng = Random(
            f"{self.config.seed}:outbound"
        )

        count_coordinator = (
            simulation.cycle_count_coordinator
        )

        registry = (
            count_coordinator.registry
            if count_coordinator is not None
            else None
        )

        self.reservation_engine = ReservationEngine(
            simulation.ledger,
            simulation.locations,
            registry,
        )

        self.picking_engine = PickingEngine(
            simulation,
            self.reservation_engine,
        )

        self.dispatch_engine = DispatchEngine(
            simulation,
            self.picking_engine,
        )

        self.orders = {}

        self.lines_by_order = defaultdict(list)

        self.pending_orders = {
            row["call_off_number"]: row.copy()
            for row in demand["call_offs"]
        }

        self.pending_lines = defaultdict(list)

        for line in demand["call_off_lines"]:

            self.pending_lines[
                line["call_off_number"]
            ].append(line.copy())

        self.shipment_orders = {}

        self.dispatched_by_line = defaultdict(Decimal)

        self.accepted_by_line = defaultdict(Decimal)

        self.metrics = Counter()

        self.feature_engine = FeatureSnapshotEngine(self)

        self.scheduled = False

        self.workers_by_warehouse = defaultdict(list)

        for worker in simulation.workers.values():

            if worker["is_active"]:

                self.workers_by_warehouse[
                    worker["warehouse_code"]
                ].append(worker)

        for workers in self.workers_by_warehouse.values():

            workers.sort(
                key=lambda row: row["worker_code"]
            )

        handlers = {
            "CALL_OFF": self.handle_call_off,
            "RESERVATION": self.handle_reservation,
            "PICK": self.handle_pick,
            "DISPATCH": self.handle_dispatch,
            "DELIVERY": self.handle_delivery,
            "FEATURE_SNAPSHOT": self.handle_feature_snapshot,
        }

        for event_type, handler in handlers.items():

            self.scheduler.register_handler(
                event_type,
                handler,
            )

    # ----------------------------------------------
    # Worker selection
    # ----------------------------------------------

    def choose_worker(
        self,
        warehouse,
        departments,
    ):

        candidates = [

            worker

            for worker
            in self.workers_by_warehouse[warehouse]

            if worker["department"] in departments
        ]

        if not candidates:

            raise RuntimeError(
                f"No eligible workers in {warehouse}"
            )

        return self.rng.choice(candidates)

    # ----------------------------------------------
    # Event scheduling
    # ----------------------------------------------

    def schedule_events(self):

        if self.scheduled:
            raise RuntimeError(
                "Outbound events already scheduled"
            )

        self.scheduled = True

        count = 0

        for number, order in self.pending_orders.items():

            event = self.scheduler.schedule(
                "CALL_OFF",
                order["requested_at"],
                {"call_off_number": number},
            )

            if event is not None:
                count += 1

        return count

    # ----------------------------------------------
    # Event 1: Call-off request
    # ----------------------------------------------

    def handle_call_off(self, event, scheduler):

        number = event.payload["call_off_number"]

        if number in self.orders:
            raise RuntimeError("Duplicate call-off event")

        self.orders[number] = (
            self.pending_orders.pop(number)
        )

        self.lines_by_order[number] = (
            self.pending_lines.pop(number)
        )

        self.metrics["call_offs_created"] += 1

        self.feature_engine.schedule_order(
        self.orders[number]
        )

        scheduler.schedule(
            "RESERVATION",
            event.scheduled_at + timedelta(minutes=15),
            {"call_off_number": number},
        )

    # ----------------------------------------------
    # Event 2: Reservation
    # ----------------------------------------------

    def handle_reservation(self, event, scheduler):

        number = event.payload["call_off_number"]

        order = self.orders[number]

        now = event.scheduled_at

        if order["status"] in (
            "DELIVERED",
            "CLOSED",
            "CANCELLED",
        ):
            return

        worker = self.choose_worker(
            order["warehouse_code"],
            ("OUTBOUND", "STOCK_CONTROL"),
        )

        # Reservation engine handles allocation only.
        # Overall lifecycle is reconciled separately.

        allocation_order = order.copy()
        allocation_order["status"] = "OPEN"

        incomplete = False

        for line in self.lines_by_order[number]:

            line_key = (
                number,
                line["line_number"],
            )

            required = (
                line["requested_quantity"]
                - line["cancelled_quantity"]
            )

            if required <= ZERO:
                continue

            allocated = (
                self.reservation_engine
                .allocated_quantity(line_key)
            )

            if allocated >= required:
                continue

            allocation_line = line.copy()

            created = (
                self.reservation_engine.reserve_line(
                    allocation_order,
                    allocation_line,
                    worker,
                    now,
                )
            )

            for reservation in created:

                picker = self.choose_worker(
                    order["warehouse_code"],
                    ("OUTBOUND",),
                )

                pick_at = now + timedelta(
                    minutes=self.rng.randint(30, 180)
                )

                # Create tasks only inside the
                # observable simulation period.

                if pick_at >= self.config.simulation_end:
                    continue

                task = self.picking_engine.create_task(
                    reservation["reservation_reference"],
                    order,
                    picker,
                    pick_at,
                )

                # Task assignment happens now, even
                # though physical picking starts later.

                stored_task = self.picking_engine.tasks[
                    task["task_reference"]
                ]

                stored_task["created_at"] = now
                stored_task["updated_at"] = now

                self.feature_engine.register_task(
                    order["warehouse_code"],
                    task["task_reference"],
                )

                self.metrics["reservations_created"] += 1

                scheduler.schedule(
                    "PICK",
                    pick_at,
                    {
                        "call_off_number": number,
                        "task_reference":
                            task["task_reference"],
                    },
                )

            allocated = (
                self.reservation_engine
                .allocated_quantity(line_key)
            )

            if allocated < required:
                incomplete = True

        self.refresh_order(number, now)

        # Continue allocation attempts for up to
        # seven days after the required delivery date.

        retry_at = now + timedelta(hours=12)

        if (
            incomplete

            and retry_at
            <= order["required_delivery_at"]
            + timedelta(days=7)
        ):

            scheduler.schedule(
                "RESERVATION",
                retry_at,
                {"call_off_number": number},
            )

    # ----------------------------------------------
    # Event 3: Physical picking
    # ----------------------------------------------

    def handle_pick(self, event, scheduler):

        number = event.payload["call_off_number"]

        reference = event.payload["task_reference"]

        now = event.scheduled_at

        order = self.orders[number]

        task = self.picking_engine.tasks[reference]

        if task["status"] == "ASSIGNED":

            self.picking_engine.start_task(
                reference,
                now,
            )

        if task["status"] != "IN_PROGRESS":
            return

        # Simulated operational interruption.

        if self.rng.random() < self.config.picking_block_probability:

            self.metrics["picking_interruptions"] += 1

            self.retry_pick(
                number,
                reference,
                now,
                "OPERATIONAL_INTERRUPTION",
            )

            return

        try:

            self.picking_engine.complete_task(
                reference,
                now,
            )

        except ValueError as exc:

            reason = str(exc)

            expected = (
                "Staging capacity exceeded",
                "Inventory has an active discrepancy",
            )

            if not reason.startswith(expected):
                raise

            self.retry_pick(
                number,
                reference,
                now,
                reason,
            )

            return

        self.metrics["completed_picks"] += 1
        
        self.feature_engine.complete_task(
            order["warehouse_code"],
            reference,
        )

        # Picking frees storage capacity.

        self.simulation.schedule_backlog_retries(
            warehouse_code=order["warehouse_code"],
            released_at=now,
            max_retries=5,
        )

        self.refresh_order(number, now)

        # Dispatch each completed picking task
        # as an independent synthetic shipment.

        dispatch_at = now + timedelta(
            minutes=self.rng.randint(15, 90)
        )

        if dispatch_at >= self.config.simulation_end:
            return

        shipment = self.dispatch_engine.create_shipment(
            order,
            [reference],
            now,
        )

        shipment_number = shipment["shipment_number"]

        self.shipment_orders[shipment_number] = number

        scheduler.schedule(
            "DISPATCH",
            dispatch_at,
            {"shipment_number": shipment_number},
        )

    def retry_pick(
        self,
        number,
        reference,
        now,
        reason,
    ):

        order = self.orders[number]

        retry_at = now + timedelta(hours=2)

        if (
            retry_at
            > order["required_delivery_at"]
            + timedelta(days=7)
        ):

            self.picking_engine.block_task(
                reference,
                now,
                reason,
            )

            task = self.picking_engine.tasks[reference]

            reservation_reference = (
                task["reservation_reference"]
            )

            reservation = (
                self.reservation_engine.reservations[
                    reservation_reference
                ]
            )

            remaining = (
                self.reservation_engine
                .remaining_quantity(reservation)
            )

            if remaining > ZERO:

                self.reservation_engine.release_reservation(
                    reservation_reference,
                    remaining,
                    now,
                    reason,
                )

            self.metrics["blocked_picks"] += 1

            self.refresh_order(number, now)

            return

        self.scheduler.schedule(
            "PICK",
            retry_at,
            {
                "call_off_number": number,
                "task_reference": reference,
            },
        )

        self.metrics["picking_retries"] += 1

    # ----------------------------------------------
    # Event 4: Dispatch
    # ----------------------------------------------

    def handle_dispatch(self, event, scheduler):

        shipment_number = event.payload[
            "shipment_number"
        ]

        number = self.shipment_orders[shipment_number]

        order = self.orders[number]

        now = event.scheduled_at

        worker = self.choose_worker(
            order["warehouse_code"],
            ("OUTBOUND", "TRANSPORT"),
        )

        self.dispatch_engine.dispatch_shipment(
            shipment_number,
            worker,
            now,
        )

        for line in (
            self.dispatch_engine
            .shipment_lines[shipment_number]
        ):

            line_key = self.get_shipment_line_key(line)

            self.dispatched_by_line[line_key] += (
                line["dispatched_quantity"]
            )

        self.metrics["dispatched_shipments"] += 1

        self.refresh_order(number, now)

        delivery_at = (
            self.dispatch_engine.plan_delivery_time(
                shipment_number,
                self.rng,
                self.config.transport_delay_probability,
            )
        )

        scheduler.schedule(
            "DELIVERY",
            delivery_at,
            {"shipment_number": shipment_number},
        )

    # ----------------------------------------------
    # Event 5: Delivery
    # ----------------------------------------------

    def handle_delivery(self, event, scheduler):

        shipment_number = event.payload[
            "shipment_number"
        ]

        number = self.shipment_orders[shipment_number]

        order = self.orders[number]

        now = event.scheduled_at

        worker = self.choose_worker(
            order["warehouse_code"],
            (
                "OUTBOUND",
                "TRANSPORT",
                "ADMINISTRATION",
            ),
        )

        confirmations = (
            self.dispatch_engine.confirm_delivery(
                shipment_number,
                worker,
                now,
                self.rng,
                self.config.delivery_rejection_probability,
            )
        )

        shipment_lines = {

            line["line_number"]: line

            for line
            in self.dispatch_engine.shipment_lines[
                shipment_number
            ]
        }

        for confirmation in confirmations:

            _, line_number = confirmation[
                "shipment_line_key"
            ]

            line = shipment_lines[line_number]

            key = self.get_shipment_line_key(line)

            self.accepted_by_line[key] += (
                confirmation["accepted_quantity"]
            )

            if confirmation["rejected_quantity"] > ZERO:

                self.metrics[
                    "rejected_delivery_lines"
                ] += 1

        self.metrics["delivered_shipments"] += 1

        self.refresh_order(number, now)

    def get_shipment_line_key(self, shipment_line):

        task = self.picking_engine.tasks[
            shipment_line["picking_task_reference"]
        ]

        reservation = (
            self.reservation_engine.reservations[
                task["reservation_reference"]
            ]
        )

        return reservation["call_off_line_key"]

    # ----------------------------------------------
    # Reconcile line and order lifecycle
    # ----------------------------------------------

    def refresh_order(self, number, now):

        order = self.orders[number]

        states = []

        for line in self.lines_by_order[number]:

            key = (
                number,
                line["line_number"],
            )

            required = (
                line["requested_quantity"]
                - line["cancelled_quantity"]
            )

            references = (
                self.reservation_engine.by_line[key]
            )

            allocated = (
                self.reservation_engine
                .allocated_quantity(key)
            )

            picked = sum(

                (
                    self.reservation_engine
                    .reservations[reference][
                        "consumed_quantity"
                    ]

                    for reference in references
                ),

                ZERO,
            )

            dispatched = self.dispatched_by_line[key]

            accepted = self.accepted_by_line[key]

            if required == ZERO:
                state = "CANCELLED"

            elif accepted >= required:
                state = "DELIVERED"

            elif dispatched >= required:
                state = "DISPATCHED"

            elif dispatched > ZERO:
                state = "PARTIALLY_DISPATCHED"

            elif picked >= required:
                state = "PICKED"

            elif picked > ZERO:
                state = "PICKING"

            elif allocated >= required:
                state = "ALLOCATED"

            elif allocated > ZERO:
                state = "PARTIALLY_ALLOCATED"

            else:
                state = "OPEN"

            line["status"] = state
            line["updated_at"] = now

            if state != "CANCELLED":
                states.append(state)

        if not states:
            status = "CANCELLED"

        elif all(s == "DELIVERED" for s in states):
            status = "DELIVERED"

        elif all(
            s in ("DISPATCHED", "DELIVERED")
            for s in states
        ):
            status = "DISPATCHED"

        elif any(
            s in (
                "PARTIALLY_DISPATCHED",
                "DISPATCHED",
                "DELIVERED",
            )
            for s in states
        ):
            status = "PARTIALLY_DISPATCHED"

        elif all(s == "PICKED" for s in states):
            status = "PICKED"

        elif any(
            s in ("PICKING", "PICKED")
            for s in states
        ):
            status = "PICKING"

        elif all(s == "ALLOCATED" for s in states):
            status = "ALLOCATED"

        elif any(
            s in (
                "ALLOCATED",
                "PARTIALLY_ALLOCATED",
            )
            for s in states
        ):
            status = "PARTIALLY_ALLOCATED"

        else:
            status = "OPEN"

        order["status"] = status

        order["updated_at"] = now

    # ----------------------------------------------
    # Operational summary
    # ----------------------------------------------
    def handle_feature_snapshot(self, event, scheduler):

        number = event.payload["call_off_number"]

        feature = self.feature_engine.capture(
            number,
            event.scheduled_at,
        )

        if feature is not None:

            self.metrics["feature_snapshots"] += 1
            
    def summary(self):

        return {

            "call_offs": len(self.orders),

            "call_off_lines": sum(
                len(lines)
                for lines in self.lines_by_order.values()
            ),

            "reservations": len(
                self.reservation_engine.reservations
            ),

            "picking_tasks": len(
                self.picking_engine.tasks
            ),

            "outbound_shipments": len(
                self.dispatch_engine.shipments
            ),

            "delivery_confirmations": len(
                self.dispatch_engine.delivery_confirmations
            ),

            "order_statuses": dict(Counter(
                order["status"]
                for order in self.orders.values()
            )),

            "reservation_statuses": dict(Counter(
                row["status"]
                for row
                in self.reservation_engine.reservations.values()
            )),

            "picking_statuses": dict(Counter(
                row["status"]
                for row in self.picking_engine.tasks.values()
            )),

            "reservations_valid":
                self.reservation_engine.validate_reservations(),

            "metrics": dict(self.metrics),
        }