from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from scripts.synthetic.config import SimulationConfig

from scripts.synthetic.outbound_coordinator import (
    OutboundCoordinator,
)

from scripts.synthetic.count_coordinator import (
    CycleCountCoordinator,
)

from scripts.synthetic.putaway import (
    PutawayResult,
    execute_putaway,
)

from scripts.synthetic.quality import (
    plan_quality_segregation,
)

from scripts.synthetic.repacking import (
    RepackingResult,
    execute_quality_repacking,
)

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
        enable_cycle_counts: bool = False,
        outbound_demand: dict | None = None,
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

        self.repacking_results: dict[
            tuple[str, int],
            RepackingResult,
        ] = {}

                # Put-away operational state

        self.putaway_results: dict[
            str, PutawayResult
        ] = {}

        self.putaway_backlog: dict[
            str, dict
        ] = {}

        self.scheduled_putaway_lpns = set()

        self.deferred_putaway_lpns = set()

        self.putaway_allocations = {}

        self.pending_retry_lpns = set()

        self.putaway_attempt_history = defaultdict(list)

        self.putaway_retry_delay = timedelta(minutes=15)
        # Deterministic processing delays

        self.accepted_putaway_delay = (
            timedelta(minutes=30)
        )

        self.restricted_putaway_delay = (
            timedelta(minutes=15)
        )
        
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

        self.scheduler.register_handler(
            "PUTAWAY",
            self.handle_putaway,
        )

        self.scheduler.register_handler(
            "RETRY_PUTAWAY",
            self.handle_putaway,
        )

        self.enable_cycle_counts = enable_cycle_counts

        self.cycle_count_coordinator = (

            CycleCountCoordinator(self)

            if enable_cycle_counts

            else None
        )

        self.outbound_coordinator = (

            OutboundCoordinator(
                self,
                outbound_demand,
            )

            if outbound_demand is not None

            else None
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
        # ------------------------------------------
        # Generate physical quality segregation plan
        # ------------------------------------------

        original_allocations = (
            self.handling_result
            .receipt_line_allocations[
                receipt_key
            ]
        )

        segregation_plan = (
            plan_quality_segregation(

                handling_allocations=(
                    original_allocations
                ),

                accepted_quantity=accepted,

                held_quantity=held,

                rejected_quantity=rejected,
            )
        )

        # Resolve original inventory positions
        # belonging to this receipt line.

        source_positions = {

            position.lpn: position

            for position in self.receipt_positions[
                receipt_key
            ]
        }

        # ------------------------------------------
        # Execute physical repacking
        # ------------------------------------------

        repacking_result = (
            execute_quality_repacking(

                ledger=self.ledger,

                plan=segregation_plan,

                handling_units=self.handling_units,

                source_positions=source_positions,

                items=self.items,

                receipt_line_key=receipt_key,

                worker_code=inspector,

                performed_at=event.scheduled_at,
            )
        )

        self.repacking_results[
            receipt_key
        ] = repacking_result

        # ------------------------------------------
        # Record operational metrics
        # ------------------------------------------

        self.metrics[
            "segregated_receipt_lines"
        ] += 1

        self.metrics[
            "new_repacked_handling_units"
        ] += len(
            repacking_result.new_handling_units
        )

        self.metrics[
            "repack_movements"
        ] += len(
            repacking_result.movement_references
        )

        if repacking_result.new_handling_units:

            self.metrics[
                "receipt_lines_requiring_repack"
            ] += 1

        for allocation in (
            repacking_result.allocations
        ):

            self.metrics[
                f"hu_disposition_"
                f"{allocation.disposition.lower()}"
            ] += 1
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

            # ------------------------------------------
        # Schedule restricted material segregation
        # after the completed inspection.
        # ------------------------------------------

        for allocation in repacking_result.allocations:

            if allocation.disposition != "ACCEPTED":

                self.schedule_handling_unit_putaway(

                    receipt_key=receipt_key,

                    allocation=allocation,

                    scheduler=scheduler,

                    eligible_at=event.scheduled_at,
                )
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

                # ------------------------------------------
        # Schedule accepted handling units only
        # after administrative posting.
        # ------------------------------------------

        for line in self.lines_by_receipt[grn_number]:

            receipt_key = (

                grn_number,

                line["line_number"],
            )

            repacking_result = (
                self.repacking_results.get(
                    receipt_key
                )
            )

            if repacking_result is None:

                continue

            for allocation in (
                repacking_result.allocations
            ):

                if allocation.disposition == "ACCEPTED":

                    self.schedule_handling_unit_putaway(

                        receipt_key=receipt_key,

                        allocation=allocation,

                        scheduler=scheduler,

                        eligible_at=event.scheduled_at,
                    )
        # ----------------------------------------------
    # Schedule an individual handling unit
    # for physical put-away
    # ----------------------------------------------

    def schedule_handling_unit_putaway(
        self,
        receipt_key: tuple[str, int],
        allocation,
        scheduler: EventScheduler,
        eligible_at: datetime,
    ) -> None:

        lpn = allocation.lpn

        if lpn in self.scheduled_putaway_lpns:

            return

        if lpn in self.deferred_putaway_lpns:

            return

        if lpn in self.putaway_results:

            return

        state = self.runtime_lines[
            receipt_key
        ]

        if not state.inspection_completed:

            raise ValueError(
                "Cannot schedule uninspected stock"
            )

        # Accepted stock must wait for posting.

        if allocation.disposition == "ACCEPTED":

            if state.posted_at is None:

                return

            if state.posted_at > eligible_at:

                raise ValueError(
                    "Future posting state encountered"
                )

            delay = self.accepted_putaway_delay

        else:

            # Held and rejected materials can
            # be segregated before posting.

            delay = self.restricted_putaway_delay

        scheduled_at = eligible_at + delay

        self.putaway_allocations[lpn] = (
            receipt_key,
            allocation,
        )

        event = scheduler.schedule(

            event_type="PUTAWAY",

            scheduled_at=scheduled_at,

            payload={
                "lpn": lpn,
            },
        )

        if event is None:

            self.deferred_putaway_lpns.add(lpn)

            self.metrics[
                "putaway_beyond_cutoff"
            ] += 1

            return

        self.scheduled_putaway_lpns.add(lpn)

        self.metrics[
            "putaway_events_scheduled"
        ] += 1

    # ----------------------------------------------
    # Execute capacity-aware put-away event
    # ----------------------------------------------

    def handle_putaway(
        self,
        event: OperationalEvent,
        scheduler: EventScheduler,
    ) -> None:

        lpn = event.payload["lpn"]

        previous_result = self.putaway_results.get(lpn)

        if event.event_type == "RETRY_PUTAWAY":

            if lpn not in self.pending_retry_lpns:

                raise ValueError(
                    f"Unscheduled put-away retry: {lpn}"
                )

            self.pending_retry_lpns.remove(lpn)

            if lpn not in self.putaway_backlog:

                raise ValueError(
                    f"Handling unit is not in backlog: {lpn}"
                )

            if previous_result is None or previous_result.success:

                raise ValueError(
                    "Retry requires a failed previous attempt"
                )

            self.metrics["putaway_retries"] += 1

        elif previous_result is not None:

            raise ValueError(
                f"Duplicate initial put-away event: {lpn}"
            )

        receipt_key, allocation = (
            self.putaway_allocations[lpn]
        )

        state = self.runtime_lines[
            receipt_key
        ]

        if not state.inspection_completed:

            raise ValueError(
                "Put-away before inspection"
            )

        if state.inspected_at > event.scheduled_at:

            raise ValueError(
                "Put-away chronology violation"
            )

        receipt = self.receipts[
            receipt_key[0]
        ]

        receipt_line = self.receipt_lines[
            receipt_key
        ]

        item = self.items[
            allocation.inventory_key.sku
        ]

        handling_unit = self.handling_units[lpn]

        receiving_location = self.locations[
            allocation.inventory_key.location_code
        ]

        warehouse_code = receiving_location[
            "warehouse_code"
        ]

        # Resolve material batch metadata.

        batch_number = (
            allocation.inventory_key.batch_number
        )

        batch = (
            self.batches[batch_number]

            if batch_number is not None

            else None
        )

        # Initially reuse the receiving worker
        # for put-away operations.

        worker_code = receipt[
            "received_by_worker_code"
        ]

        worker = self.workers[worker_code]

        if worker["warehouse_code"] != warehouse_code:

            raise ValueError(
                "Put-away worker warehouse mismatch"
            )

        # ------------------------------------------
        # Execute physical storage allocation
        # ------------------------------------------

        result = execute_putaway(

            ledger=self.ledger,

            allocator=self.storage_allocator,

            allocation=allocation,

            handling_unit=handling_unit,

            item=item,

            warehouse_code=warehouse_code,

            receipt_line_key=receipt_key,

            receipt_line=receipt_line,

            batch=batch,

            posted_at=state.posted_at,

            worker_code=worker_code,

            performed_at=event.scheduled_at,
        )

        self.putaway_results[lpn] = result

        self.putaway_attempt_history[lpn].append(result)

        self.metrics[
            "putaway_attempts"
        ] += 1

        # ------------------------------------------
        # Record successful storage operations
        # ------------------------------------------

        if result.success:

            self.metrics[
                "putaway_successful"
            ] += 1

            self.metrics[
                f"putaway_status_"
                f"{result.final_stock_status.lower()}"
            ] += 1

            self.putaway_backlog.pop(
                lpn,
                None,
            )

        # ------------------------------------------
        # Preserve unsuccessful allocations
        # ------------------------------------------

        else:

            self.metrics[
                "putaway_unsuccessful"
            ] += 1

            self.metrics[
                f"putaway_failure_"
                f"{result.reason.lower()}"
            ] += 1

            previous_backlog = self.putaway_backlog.get(lpn)

            first_attempt_at = (
                previous_backlog["first_attempt_at"]
                if previous_backlog is not None
                else event.scheduled_at
            )

            attempt_count = (
                previous_backlog["attempt_count"] + 1
                if previous_backlog is not None
                else 1
            )

            self.putaway_backlog[lpn] = {

                "lpn": lpn,

                "receipt_line_key": receipt_key,

                "sku": allocation.inventory_key.sku,

                "batch_number": allocation.inventory_key.batch_number,

                "warehouse_code": warehouse_code,

                "quantity": allocation.quantity,

                "disposition": allocation.disposition,

                "reason": result.reason,

                "first_attempt_at": first_attempt_at,

                "last_attempt_at": event.scheduled_at,

                "attempt_count": attempt_count,
            }
        # ------------------------------------------
        # Reconcile completion at receipt-line level
        # ------------------------------------------

        repacking = self.repacking_results[
            receipt_key
        ]

        state.putaway_completed = all(

            part.lpn in self.putaway_results

            and self.putaway_results[
                part.lpn
            ].success

            for part in repacking.allocations
        )

        # ----------------------------------------------
        # Schedule backlog retries after capacity release
        # ----------------------------------------------

    def schedule_backlog_retries(
        self,
        warehouse_code: str,
        released_at: datetime,
        max_retries: int = 100,
    ) -> int:

        if max_retries <= 0:

            raise ValueError(
                "Maximum retries must be positive"
            )

        self.scheduler._validate_timestamp(released_at)

        if released_at < self.scheduler.current_time:

            raise ValueError(
                "Capacity release timestamp is in the past"
            )

        # Oldest outstanding handling units first.

        candidates = sorted(

            (

                entry

                for entry
                in self.putaway_backlog.values()

                if entry["warehouse_code"]
                == warehouse_code

                and entry["reason"]
                == "INSUFFICIENT_STORAGE_CAPACITY"

                and entry["lpn"]
                not in self.pending_retry_lpns
            ),

            key=lambda entry: (
                entry["first_attempt_at"],
                entry["lpn"],
            ),
        )

        scheduled_count = 0

        for entry in candidates[:max_retries]:

            lpn = entry["lpn"]

            event = self.scheduler.schedule(

                event_type="RETRY_PUTAWAY",

                scheduled_at=(
                    released_at
                    + self.putaway_retry_delay
                ),

                payload={
                    "lpn": lpn,
                },
            )

            if event is None:

                self.metrics[
                    "retry_beyond_cutoff"
                ] += 1

                continue

            self.pending_retry_lpns.add(lpn)

            scheduled_count += 1

            self.metrics[
                "putaway_retries_scheduled"
            ] += 1

        return scheduled_count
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
        scheduled_cycle_counts = 0

        if self.cycle_count_coordinator is not None:

            scheduled_cycle_counts = (
                self.cycle_count_coordinator
                .schedule_events()
            )

        scheduled_outbound_events = 0

        if self.outbound_coordinator is not None:

            scheduled_outbound_events = (
                self.outbound_coordinator.schedule_events()
            )

        processed = self.scheduler.run()

        if not self.ledger.validate_balances():

            raise RuntimeError(
                "Stock ledger reconciliation failed"
            )
        if not self.storage_allocator.validate_capacity():

            raise RuntimeError(
                "Storage capacity validation failed"
            )
                
        if self.cycle_count_coordinator is not None:

            if not (
                self.cycle_count_coordinator
                .registry.validate_state()
            ):

                raise RuntimeError(
                    "Discrepancy registry validation failed"
                )
            
        return {
            "scheduled_events": scheduled,

            "scheduled_cycle_count_events": (
                scheduled_cycle_counts
            ),

            "cycle_counting": (
                self.cycle_count_coordinator.summary()
                if self.cycle_count_coordinator is not None
                else None
            ),

            "processed_events": processed,
            "metrics": dict(self.metrics),
            "inventory_positions": len(
                self.ledger.positions
            ),
            "stock_movements": len(
                self.ledger.movements
            ),

            "handling_units": len(
                self.handling_units
            ),

            "repacked_receipt_lines": sum(
                bool(result.new_handling_units)

                for result
                in self.repacking_results.values()
            ),

            "quality_segregation_results": len(
                self.repacking_results
            ),

            "putaway_attempts": sum(
                len(attempts)

                for attempts
                in self.putaway_attempt_history.values()
            ),

            "unique_putaway_handling_units": len(
                self.putaway_results
            ),

            "successful_putaways": sum(
                result.success

                for result
                in self.putaway_results.values()
            ),

            "putaway_backlog": len(
                self.putaway_backlog
            ),

            "deferred_putaways": len(
                self.deferred_putaway_lpns
            ),

            "occupied_storage_locations": sum(
                occupancy.used_weight_kg > ZERO

                for occupancy
                in self.storage_allocator.occupancy.values()
            ),

            "storage_capacity_valid": (
                self.storage_allocator.validate_capacity()
            ),
            "scheduler": self.scheduler.summary(),
        }