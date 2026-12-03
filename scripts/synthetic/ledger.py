from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


ZERO = Decimal("0.000")

QUANTITY_PRECISION = Decimal("0.001")


VALID_STOCK_STATUSES = {
    "AVAILABLE",
    "QUALITY_HOLD",
    "QUARANTINED",
    "DAMAGED",
    "BLOCKED",
    "EXPIRED",
}


INBOUND_MOVEMENTS = {
    "RECEIPT",
    "RETURN",
    "ADJUSTMENT_IN",
}


INTERNAL_MOVEMENTS = {
    "PUTAWAY",
    "TRANSFER",
    "PICK",
    "QUALITY_HOLD",
    "QUALITY_RELEASE",
    "QUARANTINE",
    "REPACK",
}


OUTBOUND_MOVEMENTS = {
    "DISPATCH",
    "SCRAP",
    "ADJUSTMENT_OUT",
}


REASON_REQUIRED_MOVEMENTS = {
    "ADJUSTMENT_IN",
    "ADJUSTMENT_OUT",
    "SCRAP",
    "QUARANTINE",
    "QUALITY_HOLD",
    "QUALITY_RELEASE",
}


VALID_MOVEMENTS = (
    INBOUND_MOVEMENTS
    | INTERNAL_MOVEMENTS
    | OUTBOUND_MOVEMENTS
)


# --------------------------------------------------
# Logical inventory position identity
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class InventoryPositionKey:

    sku: str

    location_code: str

    batch_number: str | None

    lpn: str | None

    stock_status: str


# --------------------------------------------------
# In-memory inventory position
# --------------------------------------------------

@dataclass(slots=True)
class InventoryPosition:

    key: InventoryPositionKey

    on_hand_quantity: Decimal

    created_at: datetime

    updated_at: datetime

    last_movement_at: datetime | None = None

    last_counted_at: datetime | None = None


# --------------------------------------------------
# Stock movement ledger
# --------------------------------------------------

class StockLedger:

    def __init__(self):

        self.positions = {}

        self.movements = []

        self.last_event_at = None

    # ----------------------------------------------
    # Validate logical position
    # ----------------------------------------------

    def validate_position_key(
        self,
        key: InventoryPositionKey,
    ) -> None:

        if not key.sku.strip():

            raise ValueError(
                "SKU cannot be empty"
            )

        if not key.location_code.strip():

            raise ValueError(
                "Location cannot be empty"
            )

        if (
            key.stock_status
            not in VALID_STOCK_STATUSES
        ):

            raise ValueError(
                f"Invalid stock status: "
                f"{key.stock_status}"
            )

    # ----------------------------------------------
    # Obtain current stock balance
    # ----------------------------------------------

    def get_balance(
        self,
        key: InventoryPositionKey,
    ) -> Decimal:

        position = self.positions.get(key)

        if position is None:

            return ZERO

        return position.on_hand_quantity

    # ----------------------------------------------
    # Create inventory position when required
    # ----------------------------------------------

    def _get_or_create_position(
        self,
        key: InventoryPositionKey,
        event_at: datetime,
    ) -> InventoryPosition:

        if key not in self.positions:

            self.positions[key] = (
                InventoryPosition(
                    key=key,
                    on_hand_quantity=ZERO,
                    created_at=event_at,
                    updated_at=event_at,
                )
            )

        return self.positions[key]

    # ----------------------------------------------
    # Apply validated stock movement
    # ----------------------------------------------

    def move(
        self,
        movement_type: str,
        sku: str,
        quantity: Decimal,
        performed_by_worker_code: str,
        performed_at: datetime,
        source: InventoryPositionKey | None = None,
        destination: InventoryPositionKey | None = None,
        goods_receipt_line_key: tuple[str, int] | None = None,
        reference_type: str | None = None,
        reference_number: str | None = None,
        reason_code: str | None = None,
        notes: str | None = None,
    ) -> dict:

        # ------------------------------------------
        # 1. Validate basic movement attributes
        # ------------------------------------------

        if movement_type not in VALID_MOVEMENTS:

            raise ValueError(
                f"Invalid movement type: "
                f"{movement_type}"
            )

        quantity = Decimal(str(quantity))

        if not quantity.is_finite():

            raise ValueError(
                "Quantity must be finite"
            )

        if quantity <= ZERO:

            raise ValueError(
                "Movement quantity must be positive"
            )

        if quantity != quantity.quantize(
            QUANTITY_PRECISION
        ):

            raise ValueError(
                "Quantity exceeds supported precision"
            )

        quantity = quantity.quantize(
            QUANTITY_PRECISION
        )

        if (
            not performed_by_worker_code
            or not performed_by_worker_code.strip()
        ):

            raise ValueError(
                "Movement worker is required"
            )

        if (
            performed_at.tzinfo is None
            or performed_at.utcoffset() is None
        ):

            raise ValueError(
                "Movement timestamp must be "
                "timezone-aware"
            )

        if (
            self.last_event_at is not None
            and performed_at < self.last_event_at
        ):

            raise ValueError(
                "Movement events must be chronological"
            )

        # ------------------------------------------
        # 2. Validate movement direction
        # ------------------------------------------

        if movement_type in INBOUND_MOVEMENTS:

            if source is not None or destination is None:

                raise ValueError(
                    "Inbound movement requires "
                    "destination only"
                )

        elif movement_type in INTERNAL_MOVEMENTS:

            if source is None or destination is None:

                raise ValueError(
                    "Internal movement requires "
                    "source and destination"
                )

        elif movement_type in OUTBOUND_MOVEMENTS:

            if source is None or destination is not None:

                raise ValueError(
                    "Outbound movement requires "
                    "source only"
                )

        if (
            source is not None
            and source == destination
        ):

            raise ValueError(
                "Source and destination must differ"
            )

        # ------------------------------------------
        # 3. Validate inventory identity
        # ------------------------------------------

        for key in (source, destination):

            if key is None:

                continue

            self.validate_position_key(key)

            if key.sku != sku:

                raise ValueError(
                    "Movement item mismatch"
                )

        if (
            source is not None
            and destination is not None
            and source.batch_number
            != destination.batch_number
        ):

            raise ValueError(
                "Internal movement cannot change "
                "material batch identity"
            )

        # ------------------------------------------
        # 4. Validate reference requirements
        # ------------------------------------------

        if (
            movement_type == "RECEIPT"
            and goods_receipt_line_key is None
        ):

            raise ValueError(
                "Receipt movement requires "
                "goods receipt line"
            )

        if (
            (reference_type is None)
            != (reference_number is None)
        ):

            raise ValueError(
                "Document reference fields "
                "must be provided together"
            )

        if reference_type is not None:

            if (
                not reference_type.strip()
                or not reference_number.strip()
            ):

                raise ValueError(
                    "Document reference cannot be empty"
                )

        if (
            movement_type
            in REASON_REQUIRED_MOVEMENTS
            and (
                reason_code is None
                or not reason_code.strip()
            )
        ):

            raise ValueError(
                "Movement requires reason code"
            )

        # ------------------------------------------
        # 5. Prevent negative inventory
        # ------------------------------------------

        if source is not None:

            if self.get_balance(source) < quantity:

                raise ValueError(
                    "Insufficient source inventory"
                )

        # All validation is completed before
        # changing stock balances.

        # ------------------------------------------
        # 6. Deduct source stock
        # ------------------------------------------

        if source is not None:

            source_position = self.positions[source]

            source_position.on_hand_quantity -= (
                quantity
            )

            source_position.updated_at = (
                performed_at
            )

            source_position.last_movement_at = (
                performed_at
            )

        # ------------------------------------------
        # 7. Increase destination stock
        # ------------------------------------------

        if destination is not None:

            destination_position = (
                self._get_or_create_position(
                    destination,
                    performed_at,
                )
            )

            destination_position.on_hand_quantity += (
                quantity
            )

            destination_position.updated_at = (
                performed_at
            )

            destination_position.last_movement_at = (
                performed_at
            )

        # ------------------------------------------
        # 8. Record movement event
        # ------------------------------------------

        movement_reference = (
            f"SYN-MOV-{len(self.movements) + 1:09d}"
        )

        movement = {
            "movement_reference": movement_reference,
            "movement_type": movement_type,
            "sku": sku,

            "source_inventory_key": source,

            "destination_inventory_key": destination,

            "quantity": quantity,

            "performed_by_worker_code": (
                performed_by_worker_code
            ),

            "goods_receipt_line_key": (
                goods_receipt_line_key
            ),

            "reference_type": reference_type,

            "reference_number": reference_number,

            "reason_code": reason_code,

            "performed_at": performed_at,

            "notes": notes,

            "created_at": performed_at,

            "updated_at": performed_at,
        }

        self.movements.append(movement)

        self.last_event_at = performed_at

        return movement.copy()

    # ----------------------------------------------
    # Export inventory records
    # ----------------------------------------------

    def inventory_records(self) -> list[dict]:

        records = []

        for key, position in self.positions.items():

            records.append({

                "sku": key.sku,

                "location_code": key.location_code,

                "batch_number": key.batch_number,

                "lpn": key.lpn,

                "stock_status": key.stock_status,

                "on_hand_quantity": (
                    position.on_hand_quantity
                ),

                "last_movement_at": (
                    position.last_movement_at
                ),

                "last_counted_at": (
                    position.last_counted_at
                ),

                "notes": None,

                "created_at": position.created_at,

                "updated_at": position.updated_at,
            })

        return records

    # ----------------------------------------------
    # Independently reconstruct stock balances
    # from the movement ledger
    # ----------------------------------------------

    def validate_balances(self) -> bool:

        from collections import defaultdict

        reconstructed = defaultdict(Decimal)

        previous_event_at = None

        for movement in self.movements:

            event_at = movement["performed_at"]

            if (
                previous_event_at is not None
                and event_at < previous_event_at
            ):

                return False

            previous_event_at = event_at

            quantity = movement["quantity"]

            source = movement[
                "source_inventory_key"
            ]

            destination = movement[
                "destination_inventory_key"
            ]

            if source is not None:

                reconstructed[source] -= quantity

                if reconstructed[source] < ZERO:

                    return False

            if destination is not None:

                reconstructed[destination] += quantity

        if set(reconstructed) != set(self.positions):

            return False

        return all(
            position.on_hand_quantity
            == reconstructed[key]

            and position.on_hand_quantity >= ZERO

            for key, position
            in self.positions.items()
        )