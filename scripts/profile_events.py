from collections import Counter

from scripts.synthetic.config import get_config

from scripts.synthetic.randomness import (
    RandomContext,
)

from scripts.synthetic.master_data import (
    generate_master_data,
)

from scripts.synthetic.inbound import (
    generate_inbound_operations,
)

from scripts.synthetic.events import (
    EventScheduler,
    schedule_inbound_events,
)


def main():

    config = get_config("full")

    rng = RandomContext(config.seed)

    print("Generating master data...")

    master = generate_master_data(
        config,
        rng,
    )

    print("Generating inbound operations...")

    inbound = generate_inbound_operations(
        config,
        master,
        rng,
    )

    scheduler = EventScheduler(
        simulation_start=config.simulation_start,
        simulation_end=config.simulation_end,
    )

    print("Scheduling inbound events...")

    counts = schedule_inbound_events(
        scheduler,
        inbound,
    )

    print("\n========== EVENT QUEUE ==========")

    print("Events by type:", counts)

    print(
        "Total scheduled events:",
        scheduler.pending_count,
    )

    print(
        "First event:",
        scheduler.queue[0].scheduled_at,
    )

    print(
        "Last scheduled event:",
        max(
            event.scheduled_at
            for event in scheduler.queue
        ),
    )

    processed = []

    # Diagnostic handlers only.
    # No actual inventory changes occur here.

    def record_event(event, engine):

        processed.append(event)

    for event_type in counts:

        scheduler.register_handler(
            event_type,
            record_event,
        )

    print("\nProcessing event queue...")

    processed_count = scheduler.run()

    print("\n========== EVENT VALIDATION ==========")

    print(
        "Processed events:",
        processed_count,
    )

    print(
        "Processed event types:",
        dict(Counter(
            event.event_type
            for event in processed
        )),
    )

    print(
        "Chronological ordering:",
        all(
            first <= second
            for first, second in zip(
                processed,
                processed[1:],
            )
        ),
    )

    print(
        "Historical cutoff respected:",
        all(
            config.simulation_start
            <= event.scheduled_at
            < config.simulation_end

            for event in processed
        ),
    )

    print(
        "Unique event sequences:",
        len({
            event.sequence
            for event in processed
        }) == len(processed),
    )

    print(
        "All scheduled events processed:",
        processed_count == sum(
            counts.values()
        ),
    )

    print(
        "Remaining events:",
        scheduler.pending_count,
    )

    print(
        "Scheduler failed:",
        scheduler.failed_event is not None,
    )


if __name__ == "__main__":

    main()