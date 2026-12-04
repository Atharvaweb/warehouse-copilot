from dataclasses import dataclass, field
from decimal import Decimal

from scripts.synthetic.ledger import (
    InventoryPositionKey,
)

from scripts.synthetic.discrepancies import (
    PhysicalCountResult,
)


ZERO = Decimal("0.000")

ACTIVE_STATUSES = {
    "OPEN",
    "UNDER_INVESTIGATION",
    "AWAITING_APPROVAL",
}


@dataclass(slots=True)
class DiscrepancyState:

    records: dict[str, dict] = field(
        default_factory=dict
    )

    active_by_position: dict[
        InventoryPositionKey, str
    ] = field(
        default_factory=dict
    )

    observations: dict[
        str, PhysicalCountResult
    ] = field(
        default_factory=dict
    )

    physical_quantities: dict[
        InventoryPositionKey, Decimal
    ] = field(
        default_factory=dict
    )

    positions_by_reference: dict[
        str, InventoryPositionKey
    ] = field(
        default_factory=dict
    )

    # ----------------------------------------------
    # Check whether an inventory position already
    # has an unresolved investigation.
    # ----------------------------------------------

    def has_active_discrepancy(
        self,
        key: InventoryPositionKey,
    ) -> bool:

        return key in self.active_by_position

    # ----------------------------------------------
    # Register newly detected discrepancy
    # ----------------------------------------------

    def register(
        self,
        key: InventoryPositionKey,
        discrepancy: dict,
        observation: PhysicalCountResult,
    ) -> None:

        reference = discrepancy[
            "discrepancy_reference"
        ]

        if reference in self.records:

            raise ValueError(
                "Duplicate discrepancy reference"
            )

        if self.has_active_discrepancy(key):

            raise ValueError(
                "Inventory position already has "
                "an active discrepancy"
            )

        if discrepancy["status"] != "OPEN":

            raise ValueError(
                "New discrepancy must be open"
            )

        if not observation.discrepancy_detected:

            raise ValueError(
                "Observation contains no discrepancy"
            )

        if (
            discrepancy["variance_quantity"]
            != observation.variance_quantity
        ):

            raise ValueError(
                "Discrepancy variance mismatch"
            )

        self.records[reference] = (
            discrepancy.copy()
        )

        self.active_by_position[key] = reference

        self.positions_by_reference[reference] = key

        self.observations[reference] = observation

        self.physical_quantities[key] = (
            observation.actual_physical_quantity
        )

    # ----------------------------------------------
    # Retrieve historical investigation record
    # ----------------------------------------------

    def get_record(
        self,
        reference: str,
    ) -> dict:

        return self.records[reference].copy()

    # ----------------------------------------------
    # Apply validated investigation transition
    # ----------------------------------------------

    def update(
        self,
        updated_record: dict,
        current_system_quantity: Decimal,
    ) -> None:

        reference = updated_record[
            "discrepancy_reference"
        ]

        previous = self.records[reference]

        key = self.positions_by_reference[
            reference
        ]

        old_status = previous["status"]

        new_status = updated_record["status"]

        if old_status not in ACTIVE_STATUSES:

            raise ValueError(
                "Closed discrepancy cannot be updated"
            )

        allowed_transitions = {

            "OPEN": {
                "OPEN",
                "UNDER_INVESTIGATION",
            },

            "UNDER_INVESTIGATION": {
                "UNDER_INVESTIGATION",
                "AWAITING_APPROVAL",
                "RESOLVED",
            },

            "AWAITING_APPROVAL": {
                "AWAITING_APPROVAL",
                "RESOLVED",
            },
        }

        if new_status not in allowed_transitions[
            old_status
        ]:

            raise ValueError(
                "Invalid discrepancy status transition"
            )

        for field_name in (

            "discrepancy_reference",

            "cycle_count_line_key",

            "variance_quantity",

            "detected_at",

            "created_at",
        ):

            if (
                previous[field_name]
                != updated_record[field_name]
            ):

                raise ValueError(
                    f"Discrepancy identity changed: "
                    f"{field_name}"
                )

        if (
            updated_record["updated_at"]
            < previous["updated_at"]
        ):

            raise ValueError(
                "Discrepancy update is out of order"
            )

        if new_status == "RESOLVED":

            actual = self.physical_quantities[key]

            if actual != current_system_quantity:

                raise ValueError(
                    "Cannot resolve discrepancy while "
                    "physical and system stock differ"
                )

            if not all((

                updated_record["resolved_at"],

                updated_record["resolved_by_worker_code"],

                updated_record["root_cause_code"],

                updated_record["resolution_notes"],
            )):

                raise ValueError(
                    "Resolution audit is incomplete"
                )

            if (
                updated_record["resolved_at"]
                < previous["detected_at"]

                or updated_record["resolved_at"]
                > updated_record["updated_at"]
            ):

                raise ValueError(
                    "Invalid resolution timestamp"
                )

        self.records[reference] = (
            updated_record.copy()
        )

        # Remove active locks only after successful
        # resolution and stock reconciliation.

        if new_status == "RESOLVED":

            del self.active_by_position[key]

            del self.physical_quantities[key]

    # ----------------------------------------------
    # Obtain unresolved discrepancy records
    # ----------------------------------------------

    def active_records(self) -> list[dict]:

        return [

            self.records[reference].copy()

            for reference

            in self.active_by_position.values()
        ]

    # ----------------------------------------------
    # Verify runtime registry consistency
    # ----------------------------------------------

    def validate_state(self) -> bool:

        if set(self.active_by_position) != set(
            self.physical_quantities
        ):

            return False

        expected_active = {

            reference

            for reference, row in self.records.items()

            if row["status"] in ACTIVE_STATUSES
        }

        if expected_active != set(
            self.active_by_position.values()
        ):

            return False

        if len(expected_active) != len(
            self.active_by_position
        ):

            return False

        if set(self.records) != set(
            self.observations
        ):

            return False

        if set(self.records) != set(
            self.positions_by_reference
        ):

            return False

        for key, reference in (
            self.active_by_position.items()
        ):

            if self.positions_by_reference[
                reference
            ] != key:

                return False

            if self.physical_quantities[key] < ZERO:

                return False

        return True