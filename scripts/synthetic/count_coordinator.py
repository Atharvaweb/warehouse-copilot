from collections import Counter, defaultdict
from dataclasses import replace
from datetime import timedelta
from random import Random

from scripts.synthetic.cycle_counting import (
    schedule_cycle_count_events,
    select_cycle_count_candidates,
)

from scripts.synthetic.count_execution import (
    execute_cycle_count,
)

from scripts.synthetic.discrepancy_state import (
    DiscrepancyState,
)

from scripts.synthetic.investigations import (
    start_investigation,
    investigate_with_recount,
)

from scripts.synthetic.adjustments import (
    execute_authorised_adjustment,
    APPROVAL_ROLES,
    CRITICAL_APPROVAL_ROLES,
)


class CycleCountCoordinator:

    def __init__(self, simulation):

        self.simulation = simulation

        self.scheduler = simulation.scheduler

        self.ledger = simulation.ledger

        self.registry = DiscrepancyState()

        self.rng = Random(
            f"{simulation.config.seed}:cycle-counting"
        )

        # Operational records

        self.cycle_counts = {}

        self.cycle_count_lines = {}

        self.investigation_results = {}

        self.adjustment_results = {}

        self.deferred_cases = {}

        self.metrics = Counter()

        self.scheduled = False

        # Synthetic processing delays

        self.investigation_delay = timedelta(hours=2)

        self.recount_delay = timedelta(hours=2)

        self.approval_delay = timedelta(hours=4)

        self.daily_count_limit = 25

        # Group active workers by warehouse.

        self.stock_workers = defaultdict(list)

        self.approving_workers = defaultdict(list)

        for worker in simulation.workers.values():

            if not worker["is_active"]:
                continue

            warehouse = worker["warehouse_code"]

            department = worker["department"]

            if department == "STOCK_CONTROL":

                self.stock_workers[warehouse].append(
                    worker
                )

            elif (
                department == "MANAGEMENT"
                and worker["job_role"] in APPROVAL_ROLES
            ):

                self.approving_workers[warehouse].append(
                    worker
                )

        for groups in (
            self.stock_workers,
            self.approving_workers,
        ):

            for workers in groups.values():

                workers.sort(
                    key=lambda row: row["worker_code"]
                )

        # Register operational event handlers.

        self.scheduler.register_handler(
            "CYCLE_COUNT",
            self.handle_cycle_count,
        )

        self.scheduler.register_handler(
            "DISCREPANCY_INVESTIGATION",
            self.handle_investigation,
        )

        self.scheduler.register_handler(
            "DISCREPANCY_RECOUNT",
            self.handle_recount,
        )

        self.scheduler.register_handler(
            "DISCREPANCY_APPROVAL",
            self.handle_approval,
        )

    # ----------------------------------------------
    # Schedule initial routine counting events
    # ----------------------------------------------

    def schedule_events(self):

        if self.scheduled:

            raise RuntimeError(
                "Cycle count events already scheduled"
            )

        count = schedule_cycle_count_events(
            self.scheduler,
            self.simulation.master_data,
        )

        self.scheduled = True

        self.metrics["scheduled_count_sessions"] = count

        return count

    # ----------------------------------------------
    # Generate a globally unique count reference
    # ----------------------------------------------

    def next_count_reference(self):

        return (
            f"SYN-CC-{len(self.cycle_counts) + 1:08d}"
        )

    # ----------------------------------------------
    # Schedule a discrepancy workflow stage
    # ----------------------------------------------

    def schedule_stage(
        self,
        scheduler,
        reference,
        event_type,
        scheduled_at,
    ):

        event = scheduler.schedule(
            event_type=event_type,
            scheduled_at=scheduled_at,
            payload={
                "discrepancy_reference": reference,
            },
        )

        if event is None:

            self.deferred_cases[reference] = (
                f"HISTORICAL_CUTOFF:{event_type}"
            )

            self.metrics["cutoff_deferred_stages"] += 1

        return event

    # ----------------------------------------------
    # Select a counting or investigation worker
    # ----------------------------------------------

    def choose_stock_worker(
        self,
        warehouse_code,
        exclude_worker=None,
    ):

        workers = self.stock_workers[warehouse_code]

        if not workers:
            return None

        alternatives = [
            worker
            for worker in workers
            if worker["worker_code"] != exclude_worker
        ]

        return self.rng.choice(
            alternatives or workers
        )

    # ----------------------------------------------
    # Select an authorised approving worker
    # ----------------------------------------------

    def choose_approver(
        self,
        warehouse_code,
        discrepancy,
    ):

        allowed_roles = (
            CRITICAL_APPROVAL_ROLES
            if discrepancy["severity"] == "CRITICAL"
            else APPROVAL_ROLES
        )

        candidates = [

            worker

            for worker
            in self.approving_workers[warehouse_code]

            if worker["job_role"] in allowed_roles

            and worker["worker_code"]
            != discrepancy["assigned_worker_code"]
        ]

        if not candidates:
            return None

        return self.rng.choice(candidates)

    # ----------------------------------------------
    # Retrieve the current discrepancy context
    # ----------------------------------------------

    def get_case(self, reference):

        discrepancy = self.registry.get_record(
            reference
        )

        key = self.registry.positions_by_reference[
            reference
        ]

        line = self.cycle_count_lines[
            discrepancy["cycle_count_line_key"]
        ]

        warehouse = self.simulation.locations[
            key.location_code
        ]["warehouse_code"]

        return discrepancy, key, line, warehouse

    # ----------------------------------------------
    # Record a deferred workflow
    # ----------------------------------------------

    def defer_case(
        self,
        reference,
        reason,
        attempted_at,
    ):

        row = self.registry.get_record(reference)

        key = self.registry.positions_by_reference[
            reference
        ]

        existing_notes = (
            row.get("investigation_notes") or ""
        )

        row["investigation_notes"] = (

            existing_notes

            + f"\nDeferred at "
            f"{attempted_at.isoformat()}: {reason}."
        ).strip()

        row["updated_at"] = attempted_at

        self.registry.update(
            row,
            self.ledger.get_balance(key),
        )

        self.deferred_cases[reference] = reason

        self.metrics["deferred_workflows"] += 1

    # ----------------------------------------------
    # EVENT 1: Routine cycle counting
    # ----------------------------------------------

    def handle_cycle_count(
        self,
        event,
        scheduler,
    ):

        warehouse = event.payload["warehouse_code"]

        counted_at = event.scheduled_at

        self.metrics["count_sessions_attempted"] += 1

        worker = self.choose_stock_worker(
            warehouse
        )

        if worker is None:

            self.metrics[
                "sessions_without_stock_worker"
            ] += 1

            return

        # Retrieve all due candidates first.
        # Exclude active investigations before
        # applying the daily workload limit.

        candidates = select_cycle_count_candidates(

            ledger=self.ledger,

            locations=self.simulation.locations,

            warehouse_code=warehouse,

            as_of=counted_at,

            max_lines=max(
                1,
                len(self.ledger.positions),
            ),
        )

        eligible = [

            candidate

            for candidate in candidates

            if not self.registry.has_active_discrepancy(
                candidate.inventory_key
            )
        ]

        self.metrics[
            "active_discrepancy_candidates_skipped"
        ] += len(candidates) - len(eligible)

        # Do not count stock committed to outbound
        # reservations.

        outbound = getattr(
            self.simulation,
            "outbound_coordinator",
            None,
        )

        if outbound is not None:

            before = len(eligible)

            eligible = [

                candidate

                for candidate in eligible

                if outbound.reservation_engine
                .reserved_quantity(
                    candidate.inventory_key
                ) == 0
            ]

            self.metrics[
                "reserved_candidates_skipped"
            ] += before - len(eligible)
        
        eligible = eligible[:self.daily_count_limit]

        if not eligible:

            self.metrics["empty_count_sessions"] += 1

            return

        reference = self.next_count_reference()

        result = execute_cycle_count(

            ledger=self.ledger,

            candidates=eligible,

            count_reference=reference,

            warehouse_code=warehouse,

            worker=worker,

            items=self.simulation.items,

            locations=self.simulation.locations,

            counted_at=counted_at,

            rng=self.rng,

            discrepancy_probability=(
                self.simulation.config
                .stock_discrepancy_probability
            ),
        )

        self.cycle_counts[reference] = (
            result.cycle_count
        )

        self.metrics["routine_counts_completed"] += 1

        for line in result.cycle_count_lines:

            line_key = (
                reference,
                line["line_number"],
            )

            self.cycle_count_lines[line_key] = line

            self.metrics["routine_count_lines"] += 1

        for discrepancy in result.stock_discrepancies:

            line_key = discrepancy[
                "cycle_count_line_key"
            ]

            line = self.cycle_count_lines[line_key]

            observation = result.physical_observations[
                line_key
            ]

            key = line["inventory_key"]

            self.registry.register(
                key,
                discrepancy,
                observation,
            )

            discrepancy_reference = discrepancy[
                "discrepancy_reference"
            ]

            self.metrics["discrepancies_detected"] += 1

            self.schedule_stage(

                scheduler,

                discrepancy_reference,

                "DISCREPANCY_INVESTIGATION",

                counted_at + self.investigation_delay,
            )

    # ----------------------------------------------
    # EVENT 2: Assign investigation
    # ----------------------------------------------

    def handle_investigation(
        self,
        event,
        scheduler,
    ):

        reference = event.payload[
            "discrepancy_reference"
        ]

        discrepancy, key, line, warehouse = (
            self.get_case(reference)
        )

        worker = self.choose_stock_worker(

            warehouse,

            exclude_worker=line[
                "counted_by_worker_code"
            ],
        )

        if worker is None:

            self.defer_case(
                reference,
                "NO_INVESTIGATOR_AVAILABLE",
                event.scheduled_at,
            )

            return

        updated = start_investigation(

            discrepancy=discrepancy,

            worker=worker,

            warehouse_code=warehouse,

            started_at=event.scheduled_at,
        )

        self.registry.update(
            updated,
            self.ledger.get_balance(key),
        )

        self.metrics["investigations_started"] += 1

        self.schedule_stage(

            scheduler,

            reference,

            "DISCREPANCY_RECOUNT",

            event.scheduled_at + self.recount_delay,
        )

    # ----------------------------------------------
    # EVENT 3: Physical recount
    # ----------------------------------------------

    def handle_recount(
        self,
        event,
        scheduler,
    ):

        reference = event.payload[
            "discrepancy_reference"
        ]

        discrepancy, key, line, warehouse = (
            self.get_case(reference)
        )

        worker = self.simulation.workers[
            discrepancy["assigned_worker_code"]
        ]

        observation = self.registry.observations[
            reference
        ]

        # Do not apply stale physical observations
        # after a change in inventory.

        position = self.ledger.positions[key]

        if (

            self.ledger.get_balance(key)
            != line["expected_quantity"]

            or position.last_counted_at
            != line["counted_at"]

            or (

                position.last_movement_at is not None

                and position.last_movement_at
                > line["counted_at"]
            )
        ):

            self.defer_case(

                reference,

                "STALE_ORIGINAL_COUNT_REQUIRES_RECONCILIATION",

                event.scheduled_at,
            )

            return

        recount_reference = (
            self.next_count_reference()
        )

        result = investigate_with_recount(

            ledger=self.ledger,

            discrepancy=discrepancy,

            original_count_line=line,

            original_observation=observation,

            worker=worker,

            warehouse_code=warehouse,

            locations=self.simulation.locations,

            recount_reference=recount_reference,

            recounted_at=event.scheduled_at,
        )

        # Create the database-compatible recount
        # header required by the recount line.

        timestamp = event.scheduled_at

        self.cycle_counts[recount_reference] = {

            "count_reference": recount_reference,

            "warehouse_code": warehouse,

            "count_type": "RECOUNT",

            "status": "COMPLETED",

            "priority": (

                "CRITICAL"

                if discrepancy["severity"] == "CRITICAL"

                else "HIGH"
            ),

            "assigned_worker_code": (
                worker["worker_code"]
            ),

            "scheduled_at": timestamp,

            "started_at": timestamp,

            "completed_at": timestamp,

            "notes": (
                f"Recount for discrepancy {reference}."
            ),

            "created_at": timestamp,

            "updated_at": timestamp,
        }

        self.cycle_count_lines[
            (recount_reference, 1)
        ] = result.recount_line

        self.investigation_results[reference] = result

        self.registry.update(

            result.discrepancy,

            self.ledger.get_balance(key),
        )

        self.metrics["recounts_completed"] += 1

        if not result.adjustment_required:

            self.metrics["counting_errors_resolved"] += 1

            self.deferred_cases.pop(
                reference,
                None,
            )

            return

        self.metrics[
            "physical_discrepancies_confirmed"
        ] += 1

        self.schedule_stage(

            scheduler,

            reference,

            "DISCREPANCY_APPROVAL",

            timestamp + self.approval_delay,
        )

    # ----------------------------------------------
    # EVENT 4: Authorised stock adjustment
    # ----------------------------------------------

    def handle_approval(
        self,
        event,
        scheduler,
    ):

        reference = event.payload[
            "discrepancy_reference"
        ]

        discrepancy, key, _, warehouse = (
            self.get_case(reference)
        )

        approver = self.choose_approver(
            warehouse,
            discrepancy,
        )

        if approver is None:

            self.defer_case(

                reference,

                "NO_AUTHORISED_APPROVER",

                event.scheduled_at,
            )

            return

        investigation = self.investigation_results[
            reference
        ]

        investigation = replace(

            investigation,

            discrepancy=discrepancy,
        )

        recount = investigation.recount_line

        position = self.ledger.positions[key]

        if (

            self.ledger.get_balance(key)
            != recount["expected_quantity"]

            or position.last_counted_at
            != recount["counted_at"]

            or (

                position.last_movement_at is not None

                and position.last_movement_at
                > recount["counted_at"]
            )
        ):

            self.defer_case(

                reference,

                "STALE_RECOUNT_REQUIRES_RECONCILIATION",

                event.scheduled_at,
            )

            return

        # Verify the proposed correction agrees
        # with the retained physical truth before
        # committing the inventory adjustment.

        actual = self.registry.physical_quantities[key]

        if recount["counted_quantity"] != actual:

            raise RuntimeError(
                "Recount and physical state mismatch"
            )

        if discrepancy["status"] != "AWAITING_APPROVAL":

            raise RuntimeError(
                "Invalid approval workflow state"
            )

        self.metrics["adjustments_attempted"] += 1

        result = execute_authorised_adjustment(

            ledger=self.ledger,

            allocator=self.simulation.storage_allocator,

            investigation=investigation,

            handling_unit=self.simulation.handling_units[
                key.lpn
            ],

            item=self.simulation.items[key.sku],

            approving_worker=approver,

            warehouse_code=warehouse,

            approved_at=event.scheduled_at,
        )

        self.registry.update(

            result.discrepancy,

            self.ledger.get_balance(key),
        )

        self.adjustment_results[reference] = result

        if not result.success:

            self.deferred_cases[reference] = (
                result.reason
            )

            self.metrics["adjustments_deferred"] += 1

            return

        self.metrics["adjustments_completed"] += 1

        movement_type = (
            investigation.proposed_movement_type
        )

        self.metrics[movement_type] += 1

        self.deferred_cases.pop(
            reference,
            None,
        )

        # Quantity reductions may release capacity
        # for waiting inbound materials.

        if (

            result.released_weight_kg > 0

            or result.released_volume_m3 > 0

            or result.released_slots > 0
        ):

            self.simulation.schedule_backlog_retries(

                warehouse_code=warehouse,

                released_at=event.scheduled_at,

                max_retries=10,
            )

    # ----------------------------------------------
    # Produce simulation reporting metrics
    # ----------------------------------------------

    def summary(self):

        statuses = Counter(

            row["status"]

            for row in self.registry.records.values()
        )

        severities = Counter(

            row["severity"]

            for row in self.registry.records.values()
        )

        routine_lines = self.metrics[
            "routine_count_lines"
        ]

        detected = self.metrics[
            "discrepancies_detected"
        ]

        discrepancy_rate = (

            detected / routine_lines * 100

            if routine_lines else 0
        )

        return {

            "metrics": dict(self.metrics),

            "cycle_counts": len(self.cycle_counts),

            "cycle_count_lines": len(
                self.cycle_count_lines
            ),

            "stock_discrepancies": len(
                self.registry.records
            ),

            "active_discrepancies": len(
                self.registry.active_by_position
            ),

            "discrepancy_statuses": dict(statuses),

            "discrepancy_severities": dict(severities),

            "discrepancy_rate_pct": round(
                discrepancy_rate,
                2,
            ),

            "deferred_cases": len(
                self.deferred_cases
            ),

            "deferred_reasons": dict(
                Counter(self.deferred_cases.values())
            ),

            "registry_valid": (
                self.registry.validate_state()
            ),
        }