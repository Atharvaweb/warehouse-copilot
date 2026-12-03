from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from scripts.synthetic.config import SimulationConfig

from scripts.synthetic.events import (
    EventScheduler,
    OperationalEvent,
    schedule_inbound_events,
)

from scripts.synthetic.inventory import (
    BatchGenerationResult,
    HandlingUnitGenerationResult,
)

from scripts.synthetic.ledger import (
    InventoryPositionKey,
    StockLedger,
)

from scripts.synthetic.storage import (
    StorageAllocator,
)


ZERO = Decimal("0.000")


# --------------------------------------------------
# Runtime quality assessment
# --------------------------------------------------

@dataclass(slots=True)
class ReceiptLineRuntimeState:

    grn_number: str

    line_number: int

    received_quantity: Decimal

    received_at: datetime

    inspection_completed: bool = False

    inspected_at: datetime | None = None

    accepted_quantity: Decimal = ZERO

    rejected_quantity: Decimal = ZERO

    hold_quantity: Decimal = ZERO

    certificate_status: str = "PENDING"

    inspection_status: str = "PENDING"

    posted_at: datetime | None = None

    putaway_completed: bool = False


# --------------------------------------------------
# Operational inventory simulation
# --------------------------------------------------

class WarehouseSimulation:

    def __init__(
        self,
        config: SimulationConfig,
        master_data: dict,
        inbound_data: dict,
        batch_result: BatchGenerationResult,
        handling_result: HandlingUnitGenerationResult,
    ):

        self.config = config

        self.master_data = master_data

        self.inbound_data = inbound_data

        self.batch_result = batch_result

        self.handling_result = handling_result

        # ------------------------------------------
        # Core simulation components
        # ------------------------------------------

        self.scheduler = EventScheduler(
            simulation_start=config.simulation_start,
            simulation_end=config.simulation_end,
        )

        self.ledger = StockLedger()

        self.storage_allocator = StorageAllocator(
            master_data["locations"]
        )

        # ------------------------------------------
        # Master data lookups
        # ------------------------------------------

        self.items = {
            row["sku"]: row
            for row in master_data["items"]
        }

        self.locations = {
            row["location_code"]: row
            for row in master_data["locations"]
        }

        self.workers = {
            row["worker_code"]: row
            for row in master_data["workers"]
        }

        self.batches = {
            row["batch_number"]: row
            for row in batch_result.batches
        }

        self.handling_units = {
            row["lpn"]: row.copy()
            for row in handling_result.handling_units
        }

        # ------------------------------------------
        # Historical inbound lookups
        # ------------------------------------------

        self.receipts = {
            row["grn_number"]: row
            for row in inbound_data["goods_receipts"]
        }

        self.receipt_lines = {
            (
                row["grn_number"],
                row["line_number"],
            ): row

            for row in inbound_data[
                "goods_receipt_lines"
            ]
        }

        self.lines_by_receipt = defaultdict(list)

        for key, row in self.receipt_lines.items():

            self.lines_by_receipt[
                key[0]
            ].append(row)

        for rows in self.lines_by_receipt.values():

            rows.sort(
                key=lambda row: row["line_number"]
            )

        # ------------------------------------------
        # Runtime operational state
        # ------------------------------------------

        self.runtime_lines = {}

        self.processed_receipts = set()

        self.posted_receipts = set()

        self.receipt_positions = defaultdict(list)

        self.metrics = Counter()

        self.started = False

        # ------------------------------------------
        # Register operational event handlers
        # ------------------------------------------

        self.scheduler.register_handler(
            "RECEIPT",
            self.handle_receipt,
        )

        self.scheduler.register_handler(
            "INSPECTION",
            self.handle_inspection,
        )

        self.scheduler.register_handler(
            "RECEIPT_POSTING",
            self.handle_receipt_posting,
        )

    # ----------------------------------------------
    # Physical goods receipt processing
    # ----------------------------------------------

    def handle_receipt(
        self,
        event: OperationalEvent,
        scheduler: EventScheduler,
    ) -> None:

        grn_number = event.payload[
            "grn_number"
        ]

        if grn_number in self.processed_receipts:

            raise ValueError(
                f"Duplicate receipt event: {grn_number}"
            )

        receipt = self.receipts[grn_number]

        if event.scheduled_at != receipt["received_at"]:

            raise ValueError(
                "Receipt event timestamp mismatch"
            )

        worker_code = receipt[
            "received_by_worker_code"
        ]

        if worker_code not in self.workers:

            raise ValueError(
                f"Unknown receiving worker: {worker_code}"
            )

        location_code = receipt[
            "receiving_location_code"
        ]

        location = self.locations[location_code]

        if (
            location["zone_code"] != "RCV"
            or location["is_blocked"]
            or not location["is_active"]
        ):

            raise ValueError(
                "Invalid receiving location"
            )

        if self.workers[worker_code]["warehouse_code"] != (
            location["warehouse_code"]
        ):

            raise ValueError(
                "Receiving worker warehouse mismatch"
            )

        for line in self.lines_by_receipt[grn_number]:

            receipt_key = (
                grn_number,
                line["line_number"],
            )

            quantity = line["received_quantity"]

            allocations = (
                self.handling_result
                .receipt_line_allocations[
                    receipt_key
                ]
            )

            if quantity < ZERO:

                raise ValueError(
                    "Negative physical receipt quantity"
                )

            if sum(
                row["quantity"]
                for row in allocations
            ) != quantity:

                raise ValueError(
                    "Receipt handling unit mismatch"
                )

            # Inspection outcomes are deliberately
            # not applied during physical receipt.

            self.runtime_lines[receipt_key] = (
                ReceiptLineRuntimeState(
                    grn_number=grn_number,
                    line_number=line["line_number"],
                    received_quantity=quantity,
                    received_at=event.scheduled_at,
                    hold_quantity=quantity,
                )
            )

            for allocation in allocations:

                lpn = allocation["lpn"]

                handling_unit = self.handling_units[lpn]

                if allocation["warehouse_code"] != (
                    location["warehouse_code"]
                ):

                    raise ValueError(
                        "Handling unit warehouse mismatch"
                    )

                if allocation[
                    "receiving_location_code"
                ] != location_code:

                    raise ValueError(
                        "Handling unit location mismatch"
                    )

                if handling_unit[
                    "current_location_code"
                ] != location_code:

                    raise ValueError(
                        "Handling unit location mismatch"
                    )

                position = InventoryPositionKey(
                    sku=allocation["sku"],
                    location_code=location_code,
                    batch_number=allocation[
                        "batch_number"
                    ],
                    lpn=lpn,
                    stock_status="QUALITY_HOLD",
                )

                self.ledger.move(
                    movement_type="RECEIPT",
                    sku=allocation["sku"],
                    quantity=allocation["quantity"],
                    performed_by_worker_code=worker_code,
                    performed_at=event.scheduled_at,
                    destination=position,
                    goods_receipt_line_key=receipt_key,
                    reference_type="GRN",
                    reference_number=grn_number,
                    notes="Physical material received.",
                )

                self.receipt_positions[
                    receipt_key
                ].append(position)

                self.metrics["receipt_movements"] += 1

            self.metrics["receipt_lines"] += 1

        self.processed_receipts.add(grn_number)

        self.metrics["receipts"] += 1

    # ----------------------------------------------
    # Quality inspection processing
    # ----------------------------------------------

    def handle_inspection(
        self,
        event: OperationalEvent,
        scheduler: EventScheduler,
    ) -> None:

        receipt_key = (
            event.payload["grn_number"],
            event.payload["line_number"],
        )

        if receipt_key not in self.runtime_lines:

            raise ValueError(
                "Inspection before physical receipt"
            )

        state = self.runtime_lines[receipt_key]

        if state.inspection_completed:

            raise ValueError(
                f"Duplicate inspection: {receipt_key}"
            )

        source = self.receipt_lines[receipt_key]

        if source["inspected_at"] != event.scheduled_at:

            raise ValueError(
                "Inspection event timestamp mismatch"
            )

        accepted = source["accepted_quantity"]

        rejected = source["rejected_quantity"]

        held = source["hold_quantity"]

        certificate_status = source[
            "certificate_status"
        ]

        inspection_status = source[
            "inspection_status"
        ]

        if min(accepted, rejected, held) < ZERO:

            raise ValueError(
                "Negative inspection quantity"
            )

        if accepted + rejected + held != (
            state.received_quantity
        ):

            raise ValueError(
                "Inspection quantity reconciliation failed"
            )

        if inspection_status not in (
            "PASSED",
            "PARTIAL",
            "FAILED",
        ):

            raise ValueError(
                "Invalid completed inspection status"
            )

        if accepted > ZERO:

            if certificate_status not in (
                "VERIFIED",
                "NOT_REQUIRED",
            ):

                raise ValueError(
                    "Accepted material lacks certificate clearance"
                )

            if inspection_status not in (
                "PASSED",
                "PARTIAL",
            ):

                raise ValueError(
                    "Accepted material lacks inspection clearance"
                )

        inspector = source[
            "inspected_by_worker_code"
        ]

        if inspector not in self.workers:

            raise ValueError(
                "Unknown quality inspector"
            )

        receipt = self.receipts[
            receipt_key[0]
        ]

        receiving_location = self.locations[
            receipt["receiving_location_code"]
        ]

        if self.workers[inspector]["warehouse_code"] != (
            receiving_location["warehouse_code"]
        ):

            raise ValueError(
                "Inspector warehouse mismatch"
            )

        # Apply quality outcomes only when the
        # historical inspection event occurs.

        state.inspection_completed = True

        state.inspected_at = event.scheduled_at

        state.accepted_quantity = accepted

        state.rejected_quantity = rejected

        state.hold_quantity = held

        state.certificate_status = (
            certificate_status
        )

        state.inspection_status = (
            inspection_status
        )

        self.metrics[
            "completed_inspections"
        ] += 1

        self.metrics[
            f"inspection_{inspection_status.lower()}"
        ] += 1

        # Physical inventory remains at receiving
        # under QUALITY_HOLD until subsequent
        # segregation and put-away events.

    # ----------------------------------------------
    # Administrative receipt posting
    # ----------------------------------------------

    def handle_receipt_posting(
        self,
        event: OperationalEvent,
        scheduler: EventScheduler,
    ) -> None:

        grn_number = event.payload[
            "grn_number"
        ]

        if grn_number not in self.processed_receipts:

            raise ValueError(
                "Posting before physical receipt"
            )

        if grn_number in self.posted_receipts:

            raise ValueError(
                f"Duplicate receipt posting: {grn_number}"
            )

        receipt = self.receipts[grn_number]

        if receipt["posted_at"] != event.scheduled_at:

            raise ValueError(
                "Posting event timestamp mismatch"
            )

        for line in self.lines_by_receipt[grn_number]:

            receipt_key = (
                grn_number,
                line["line_number"],
            )

            state = self.runtime_lines[
                receipt_key
            ]

            if state.received_quantity > ZERO:

                if not state.inspection_completed:

                    raise ValueError(
                        "Positive posted receipt line "
                        "has no completed inspection"
                    )

                if state.inspected_at > (
                    event.scheduled_at
                ):

                    raise ValueError(
                        "Posting precedes inspection"
                    )

                if state.certificate_status == "PENDING":

                    raise ValueError(
                        "Cannot post pending certificate"
                    )

            state.posted_at = event.scheduled_at

        self.posted_receipts.add(grn_number)

        self.metrics["posted_receipts"] += 1

        # Posting alone does not make stock
        # available. Put-away is still required.

    # ----------------------------------------------
    # Execute the inbound simulation
    # ----------------------------------------------

    def run(self) -> dict:

        if self.started:

            raise RuntimeError(
                "Simulation has already started"
            )

        self.started = True

        scheduled = schedule_inbound_events(
            self.scheduler,
            self.inbound_data,
        )

        processed = self.scheduler.run()

        if not self.ledger.validate_balances():

            raise RuntimeError(
                "Stock ledger reconciliation failed"
            )

        return {
            "scheduled_events": scheduled,
            "processed_events": processed,
            "metrics": dict(self.metrics),
            "inventory_positions": len(
                self.ledger.positions
            ),
            "stock_movements": len(
                self.ledger.movements
            ),
            "scheduler": self.scheduler.summary(),
        }