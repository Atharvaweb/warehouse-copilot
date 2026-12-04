from collections import defaultdict
from decimal import Decimal


ZERO = Decimal("0.000")


class ReservationEngine:

    def __init__(
        self,
        ledger,
        locations,
        discrepancy_registry=None,
    ):

        self.ledger = ledger

        self.locations = locations

        self.discrepancy_registry = (
            discrepancy_registry
        )

        self.reservations = {}

        self.by_position = defaultdict(list)

        self.by_line = defaultdict(list)

                # Indexed inventory lookup by warehouse and SKU.
        self.inventory_index = defaultdict(dict)

        self.indexed_movement_count = 0

        self.inventory_index_initialised = False

    def index_inventory_position(self, key):

        if key is None:
            return

        if key.stock_status != "AVAILABLE":
            return

        location = self.locations[key.location_code]

        group = (
            location["warehouse_code"],
            key.sku,
        )

        self.inventory_index[group][key] = None

    def refresh_inventory_index(self):

        movement_count = len(self.ledger.movements)

        # Build the initial index or rebuild if the
        # movement history has been shortened.

        if (
            not self.inventory_index_initialised
            or movement_count < self.indexed_movement_count
        ):

            self.inventory_index.clear()

            for key in self.ledger.positions:

                self.index_inventory_position(key)

            self.indexed_movement_count = movement_count

            self.inventory_index_initialised = True

            return

        # Process only movements added since the
        # previous inventory lookup.

        for index in range(
            self.indexed_movement_count,
            movement_count,
        ):

            movement = self.ledger.movements[index]

            self.index_inventory_position(
                movement["source_inventory_key"]
            )

            self.index_inventory_position(
                movement["destination_inventory_key"]
            )

        self.indexed_movement_count = movement_count

    def get_candidate_positions(
        self,
        warehouse_code,
        sku,
    ):

        self.refresh_inventory_index()

        group = (
            warehouse_code,
            sku,
        )

        for key in self.inventory_index.get(group, {}):

            position = self.ledger.positions.get(key)

            if position is not None:

                yield key, position
    def remaining_quantity(self, reservation):

        return (

            reservation["reserved_quantity"]

            - reservation["consumed_quantity"]

            - reservation["released_quantity"]
        )

    def reserved_quantity(self, inventory_key):

        return sum(

            (
                self.remaining_quantity(
                    self.reservations[reference]
                )

                for reference
                in self.by_position[inventory_key]
            ),

            ZERO,
        )

    def allocated_quantity(self, line_key):

        return sum(

            (
                self.reservations[reference][
                    "reserved_quantity"
                ]

                - self.reservations[reference][
                    "released_quantity"
                ]

                for reference
                in self.by_line[line_key]
            ),

            ZERO,
        )

    def is_eligible(
        self,
        key,
        warehouse_code,
        sku,
    ):

        if key.sku != sku:
            return False

        if key.stock_status != "AVAILABLE":
            return False

        location = self.locations[
            key.location_code
        ]

        if location["warehouse_code"] != warehouse_code:
            return False

        if not location["is_active"]:
            return False

        if location["is_blocked"]:
            return False

        if not location["is_pickable"]:
            return False

        if location["zone_code"] not in (
            "GEN",
            "HVY",
            "CBL",
        ):
            return False

        if self.discrepancy_registry is not None:

            if key in (
                self.discrepancy_registry
                .active_by_position
            ):
                return False

        return True

    def available_quantity(
        self,
        inventory_key,
    ):

        balance = self.ledger.get_balance(
            inventory_key
        )

        reserved = self.reserved_quantity(
            inventory_key
        )

        return max(
            ZERO,
            balance - reserved,
        )

    def reserve_line(
        self,
        order,
        line,
        worker,
        reserved_at,
    ):

        if reserved_at.utcoffset() is None:

            raise ValueError(
                "Reservation timestamp must be timezone aware"
            )

        if reserved_at < order["requested_at"]:

            raise ValueError(
                "Reservation cannot precede the request"
            )

        if (
            self.ledger.last_event_at is not None

            and reserved_at < self.ledger.last_event_at
        ):

            raise ValueError(
                "Reservation cannot use future inventory"
            )

        warehouse = order["warehouse_code"]

        if not worker["is_active"]:

            raise ValueError(
                "Reservation worker is inactive"
            )

        if worker["warehouse_code"] != warehouse:

            raise ValueError(
                "Reservation worker belongs to another warehouse"
            )

        if worker["department"] not in (
            "OUTBOUND",
            "STOCK_CONTROL",
        ):

            raise ValueError(
                "Unauthorised reservation worker"
            )

        if line["call_off_number"] != order["call_off_number"]:

            raise ValueError(
                "Call-off line does not belong to order"
            )

        if order["status"] not in (
            "OPEN",
            "PARTIALLY_ALLOCATED",
            "ALLOCATED",
        ):

            raise ValueError(
                "Order is not eligible for allocation"
            )

        line_key = (

            order["call_off_number"],

            line["line_number"],
        )

        required = (

            line["requested_quantity"]

            - line["cancelled_quantity"]
        )

        if required < ZERO:

            raise ValueError(
                "Invalid requested quantity"
            )

        already_allocated = (
            self.allocated_quantity(line_key)
        )

        remaining = required - already_allocated

        if remaining <= ZERO:

            return []

        candidates = []

        for key, position in self.get_candidate_positions(
            warehouse,
            line["sku"],
        ):

            if not self.is_eligible(

                key,

                warehouse,

                line["sku"],
            ):
                continue

            available = self.available_quantity(
                key
            )

            if available <= ZERO:
                continue

            candidates.append((

                position.created_at,

                key.location_code,

                key.lpn or "",

                key,

                available,
            ))

        # FIFO inventory selection.

        candidates.sort(

            key=lambda row: (
                row[0],
                row[1],
                row[2],
                row[3].batch_number or "",
            )
        )

        created = []

        for _, _, _, key, available in candidates:

            if remaining <= ZERO:
                break

            quantity = min(

                remaining,

                available,
            )

            reference = (

                f"SYN-RES-{len(self.reservations) + 1:09d}"
            )

            reservation = {

                "reservation_reference": reference,

                "call_off_line_key": line_key,

                "inventory_key": key,

                "reserved_quantity": quantity,

                "consumed_quantity": ZERO,

                "released_quantity": ZERO,

                "status": "ACTIVE",

                "reserved_at": reserved_at,

                "expires_at": None,

                "closed_at": None,

                "reserved_by_worker_code": (
                    worker["worker_code"]
                ),

                "release_reason": None,

                "notes": None,

                "created_at": reserved_at,

                "updated_at": reserved_at,
            }

            self.reservations[reference] = reservation

            self.by_position[key].append(reference)

            self.by_line[line_key].append(reference)

            created.append(reservation.copy())

            remaining -= quantity

        allocated = self.allocated_quantity(
            line_key
        )

        if allocated == required:

            line["status"] = "ALLOCATED"

        elif allocated > ZERO:

            line["status"] = "PARTIALLY_ALLOCATED"

        else:

            line["status"] = "OPEN"

        line["updated_at"] = reserved_at

        return created
    
    def consume_reservation(
        self,
        reference,
        quantity,
        consumed_at,
    ):

        reservation = self.reservations[reference]

        self.validate_reservation_change(
            reservation,
            quantity,
            consumed_at,
        )

        key = reservation["inventory_key"]

        if self.discrepancy_registry is not None:

            if key in self.discrepancy_registry.active_by_position:

                raise ValueError(
                    "Inventory has an active discrepancy"
                )

        reservation["consumed_quantity"] += quantity

        self.refresh_reservation_status(
            reservation,
            consumed_at,
        )

        return reservation.copy()

    def release_reservation(
        self,
        reference,
        quantity,
        released_at,
        reason,
    ):

        reservation = self.reservations[reference]

        self.validate_reservation_change(
            reservation,
            quantity,
            released_at,
        )

        if not reason or not reason.strip():

            raise ValueError(
                "Release reason is required"
            )

        reservation["released_quantity"] += quantity

        reservation["release_reason"] = reason

        self.refresh_reservation_status(
            reservation,
            released_at,
        )

        return reservation.copy()

    def validate_reservation_change(
        self,
        reservation,
        quantity,
        timestamp,
    ):

        if timestamp.utcoffset() is None:

            raise ValueError(
                "Timestamp must be timezone aware"
            )

        if timestamp < reservation["updated_at"]:

            raise ValueError(
                "Reservation update cannot move backwards"
            )

        if reservation["status"] not in (
            "ACTIVE",
            "PARTIALLY_CONSUMED",
        ):

            raise ValueError(
                "Reservation is already closed"
            )

        if not isinstance(quantity, Decimal):

            raise TypeError(
                "Quantity must be Decimal"
            )

        if not quantity.is_finite() or quantity <= ZERO:

            raise ValueError(
                "Quantity must be finite and positive"
            )

        if quantity != quantity.quantize(
            Decimal("0.001")
        ):

            raise ValueError(
                "Quantity exceeds supported precision"
            )

        if quantity > self.remaining_quantity(
            reservation
        ):

            raise ValueError(
                "Quantity exceeds remaining reservation"
            )

    def refresh_reservation_status(
        self,
        reservation,
        timestamp,
    ):

        remaining = self.remaining_quantity(
            reservation
        )

        consumed = reservation["consumed_quantity"]

        released = reservation["released_quantity"]

        if remaining == ZERO:

            if released > ZERO:

                reservation["status"] = "RELEASED"

            else:

                reservation["status"] = "CONSUMED"

            reservation["closed_at"] = timestamp

        elif consumed > ZERO:

            reservation["status"] = (
                "PARTIALLY_CONSUMED"
            )

        else:

            reservation["status"] = "ACTIVE"

        reservation["updated_at"] = timestamp

    def reconcile_order_status(
        self,
        order,
        lines,
        updated_at,
    ):

        if order["status"] not in (
            "OPEN",
            "PARTIALLY_ALLOCATED",
            "ALLOCATED",
        ):

            raise ValueError(
                "Order is outside allocation lifecycle"
            )

        if not lines:

            raise ValueError(
                "Order must contain lines"
            )

        allocation_states = []

        for line in lines:

            if line["call_off_number"] != order["call_off_number"]:

                raise ValueError(
                    "Line belongs to another order"
                )

            key = (
                order["call_off_number"],
                line["line_number"],
            )

            required = (
                line["requested_quantity"]
                - line["cancelled_quantity"]
            )

            allocated = self.allocated_quantity(key)

            if required == ZERO:

                state = "CANCELLED"

            elif allocated == required:

                state = "ALLOCATED"

            elif allocated > ZERO:

                state = "PARTIALLY_ALLOCATED"

            else:

                state = "OPEN"

            line["status"] = state

            line["updated_at"] = updated_at

            allocation_states.append(state)

        active_states = [

            state

            for state in allocation_states

            if state != "CANCELLED"
        ]

        if not active_states:

            order["status"] = "CANCELLED"

        elif all(
            state == "ALLOCATED"
            for state in active_states
        ):

            order["status"] = "ALLOCATED"

        elif any(
            state in (
                "ALLOCATED",
                "PARTIALLY_ALLOCATED",
            )
            for state in active_states
        ):

            order["status"] = "PARTIALLY_ALLOCATED"

        else:

            order["status"] = "OPEN"

        order["updated_at"] = updated_at

        return order["status"]
    def validate_reservations(self):

        for reference, reservation in (
            self.reservations.items()
        ):

            if reservation["reserved_quantity"] <= ZERO:
                return False

            if reservation["consumed_quantity"] < ZERO:
                return False

            if reservation["released_quantity"] < ZERO:
                return False

            if self.remaining_quantity(reservation) < ZERO:
                return False

            key = reservation["inventory_key"]

            if reference not in self.by_position[key]:
                return False

            line_key = reservation["call_off_line_key"]

            if reference not in self.by_line[line_key]:
                return False

        for key in self.by_position:

            if self.reserved_quantity(key) > (
                self.ledger.get_balance(key)
            ):

                return False

        return True