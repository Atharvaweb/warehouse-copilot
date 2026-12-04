from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from heapq import heappop, heappush
from itertools import count
from typing import Callable


# --------------------------------------------------
# Operational event configuration
# --------------------------------------------------

EVENT_PRIORITIES = {
    "RECEIPT": 10,
    "INSPECTION": 20,
    "RECEIPT_POSTING": 30,
    "BATCH_EXPIRY": 35,
    "PUTAWAY": 40,
    "CALL_OFF": 50,
    "RESERVATION": 60,
    "PICK": 70,
    "DISPATCH": 80,
    "DELIVERY": 85,
    "RETRY_PUTAWAY": 90,
    "CYCLE_COUNT": 100,
    "DISCREPANCY_INVESTIGATION": 110,
    "DISCREPANCY_RECOUNT": 120,
    "DISCREPANCY_APPROVAL": 130,
    "FEATURE_SNAPSHOT": 140,
}


# --------------------------------------------------
# Operational event representation
# --------------------------------------------------

@dataclass(order=True, frozen=True, slots=True)
class OperationalEvent:

    scheduled_at: datetime

    priority: int

    sequence: int

    event_type: str = field(compare=False)

    payload: dict = field(compare=False)


# --------------------------------------------------
# Chronological event scheduler
# --------------------------------------------------

class EventScheduler:

    def __init__(
        self,
        simulation_start: datetime,
        simulation_end: datetime,
    ):

        self._validate_timestamp(
            simulation_start
        )

        self._validate_timestamp(
            simulation_end
        )

        if simulation_end <= simulation_start:

            raise ValueError(
                "Simulation end must follow start"
            )

        self.simulation_start = simulation_start

        self.simulation_end = simulation_end

        self.current_time = simulation_start

        self.queue = []

        self.sequence = count(1)

        self.handlers = {}

        self.processed_counts = Counter()

        self.excluded_counts = Counter()

        self.last_processed_event = None

        self.failed_event = None

        self._running = False

    # ----------------------------------------------
    # Validate timezone-aware timestamps
    # ----------------------------------------------

    @staticmethod
    def _validate_timestamp(timestamp):

        if (
            timestamp.tzinfo is None
            or timestamp.utcoffset() is None
        ):

            raise ValueError(
                "Event timestamps must be timezone-aware"
            )

    # ----------------------------------------------
    # Register event handler
    # ----------------------------------------------

    def register_handler(
        self,
        event_type: str,
        handler: Callable,
    ):

        if event_type not in EVENT_PRIORITIES:

            raise ValueError(
                f"Unknown event type: {event_type}"
            )

        if not callable(handler):

            raise TypeError(
                "Event handler must be callable"
            )

        if event_type in self.handlers:

            raise ValueError(
                f"Handler already registered: "
                f"{event_type}"
            )

        self.handlers[event_type] = handler

    # ----------------------------------------------
    # Schedule an operational event
    # ----------------------------------------------

    def schedule(
        self,
        event_type: str,
        scheduled_at: datetime,
        payload: dict,
    ) -> OperationalEvent | None:

        if event_type not in EVENT_PRIORITIES:

            raise ValueError(
                f"Unknown event type: {event_type}"
            )

        if self.failed_event is not None:

            raise RuntimeError(
                "Scheduler is in failed state"
            )

        self._validate_timestamp(scheduled_at)

        if scheduled_at < self.current_time:

            raise ValueError(
                "Cannot schedule an event in the past"
            )

        # The simulation interval is:
        # [simulation_start, simulation_end)

        if scheduled_at >= self.simulation_end:

            self.excluded_counts[event_type] += 1

            return None

        priority = EVENT_PRIORITIES[event_type]

        # Prevent a handler from inserting an event
        # ahead of one already being processed at
        # the same timestamp.

        previous = self.last_processed_event

        if (
            previous is not None
            and scheduled_at == previous.scheduled_at
            and priority < previous.priority
        ):

            raise ValueError(
                "Same-time event priority regression"
            )

        event = OperationalEvent(
            scheduled_at=scheduled_at,
            priority=priority,
            sequence=next(self.sequence),
            event_type=event_type,
            payload=payload.copy(),
        )

        heappush(
            self.queue,
            event,
        )

        return event

    # ----------------------------------------------
    # Inspect pending event count
    # ----------------------------------------------

    @property
    def pending_count(self) -> int:

        return len(self.queue)

    # ----------------------------------------------
    # Process operational events
    # ----------------------------------------------

    def run(self) -> int:

        if self.failed_event is not None:

            raise RuntimeError(
                "Scheduler is in failed state"
            )

        if self._running:

            raise RuntimeError(
                "Scheduler is already running"
            )

        processed = 0

        self._running = True

        try:

            while self.queue:

                event = self.queue[0]

                handler = self.handlers.get(
                    event.event_type
                )

                if handler is None:

                    raise RuntimeError(
                        f"No handler registered for "
                        f"{event.event_type}"
                    )

                heappop(self.queue)

                self.current_time = (
                    event.scheduled_at
                )

                self.last_processed_event = event

                try:

                    handler(event, self)

                except Exception:

                    # Stop immediately because an
                    # operational handler may have
                    # partially modified state.

                    self.failed_event = event

                    raise

                self.processed_counts[
                    event.event_type
                ] += 1

                processed += 1

        finally:

            self._running = False

        return processed

    # ----------------------------------------------
    # Execution summary
    # ----------------------------------------------

    def summary(self) -> dict:

        return {
            "processed_events": sum(
                self.processed_counts.values()
            ),

            "processed_by_type": dict(
                self.processed_counts
            ),

            "excluded_by_type": dict(
                self.excluded_counts
            ),

            "pending_events": self.pending_count,

            "current_time": self.current_time,

            "failed": (
                self.failed_event is not None
            ),
        }
    # --------------------------------------------------
# Schedule existing inbound operational events
# --------------------------------------------------

def schedule_inbound_events(
    scheduler: EventScheduler,
    inbound_data: dict,
) -> dict:

    receipts = {
        row["grn_number"]: row

        for row in inbound_data[
            "goods_receipts"
        ]
    }

    scheduled_counts = Counter()

    # ----------------------------------------------
    # 1. Physical receipt and posting events
    # ----------------------------------------------

    for receipt in inbound_data["goods_receipts"]:

        if receipt["status"] in (
            "DRAFT",
            "CANCELLED",
        ):

            continue

        grn_number = receipt["grn_number"]

        event = scheduler.schedule(
            event_type="RECEIPT",

            scheduled_at=receipt["received_at"],

            payload={
                "grn_number": grn_number,
            },
        )

        if event is not None:

            scheduled_counts["RECEIPT"] += 1

        posted_at = receipt["posted_at"]

        if posted_at is not None:

            if posted_at < receipt["received_at"]:

                raise ValueError(
                    "Receipt posting precedes receipt"
                )

            event = scheduler.schedule(
                event_type="RECEIPT_POSTING",

                scheduled_at=posted_at,

                payload={
                    "grn_number": grn_number,
                },
            )

            if event is not None:

                scheduled_counts[
                    "RECEIPT_POSTING"
                ] += 1

    # ----------------------------------------------
    # 2. Completed inspection events
    # ----------------------------------------------

    for line in inbound_data[
        "goods_receipt_lines"
    ]:

        grn_number = line["grn_number"]

        receipt = receipts[grn_number]

        if receipt["status"] in (
            "DRAFT",
            "CANCELLED",
        ):

            continue

        inspected_at = line["inspected_at"]

        # Pending inspections have no completed
        # inspection event in this historical data.

        if inspected_at is None:

            continue

        if inspected_at < receipt["received_at"]:

            raise ValueError(
                "Inspection precedes physical receipt"
            )

        event = scheduler.schedule(
            event_type="INSPECTION",

            scheduled_at=inspected_at,

            payload={
                "grn_number": grn_number,

                "line_number": line["line_number"],
            },
        )

        if event is not None:

            scheduled_counts["INSPECTION"] += 1

    return dict(scheduled_counts)