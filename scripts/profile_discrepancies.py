from collections import Counter
from decimal import Decimal
from random import Random
from time import perf_counter

from scripts.synthetic.discrepancies import (
    simulate_physical_count,
    simulate_recount,
)


def main():

    started = perf_counter()

    rng = Random(42)

    sample_size = 10000

    results = []

    for _ in range(sample_size):

        expected_quantity = Decimal(
            rng.randint(1, 1000)
        )

        result = simulate_physical_count(

            expected_quantity=expected_quantity,

            rng=rng,

            discrepancy_probability=0.06,
        )

        results.append(result)

    discrepancies = [

        result

        for result in results

        if result.discrepancy_detected
    ]

    print("\n========== COUNT STATISTICS ==========")

    print("Total physical counts:", len(results))

    print(

        "Accurate counts:",

        len(results) - len(discrepancies),
    )

    print(

        "Discrepancies:",

        len(discrepancies),
    )

    print(

        "Observed discrepancy rate:",

        round(
            len(discrepancies)
            / sample_size * 100,
            2,
        ),
        "%",
    )

    print(

        "Discrepancy directions:",

        dict(Counter(

            result.discrepancy_type

            for result in discrepancies
        )),
    )

    print(

        "Synthetic scenarios:",

        dict(Counter(

            result.simulated_scenario

            for result in discrepancies
        )),
    )

    print(

        "Severity distribution:",

        dict(Counter(

            result.severity

            for result in discrepancies
        )),
    )

    print(

        "Latent root causes:",

        dict(Counter(

            result.latent_root_cause

            for result in discrepancies
        )),
    )

    recounts = [

        simulate_recount(result)

        for result in discrepancies
    ]

    cleared = sum(

        not result.discrepancy_detected

        for result in recounts
    )

    confirmed = sum(

        result.discrepancy_detected

        for result in recounts
    )

    print("\n========== RECOUNT STATISTICS ==========")

    print("Recounts performed:", len(recounts))

    print("Discrepancies cleared:", cleared)

    print("Discrepancies confirmed:", confirmed)

    print("\n========== VALIDATION ==========")

    checks = {

        "All quantities nonnegative":

            all(

                min(

                    result.expected_quantity,

                    result.actual_physical_quantity,

                    result.counted_quantity,

                ) >= 0

                for result in results
            ),

        "Observed variance reconciles":

            all(

                result.variance_quantity

                == result.counted_quantity
                - result.expected_quantity

                for result in results
            ),

        "Physical variance reconciles":

            all(

                result.physical_variance_quantity

                == result.actual_physical_quantity
                - result.expected_quantity

                for result in results
            ),

        "All discrepancies classified":

            all(

                result.severity is not None

                and result.discrepancy_type is not None

                and result.latent_root_cause is not None

                for result in discrepancies
            ),

        "Accurate counts have no discrepancy":

            all(

                result.variance_quantity == 0

                for result in results

                if not result.discrepancy_detected
            ),

        "Counting errors preserve physical stock":

            all(

                result.physical_variance_quantity == 0

                for result in discrepancies

                if result.simulated_scenario
                == "COUNTING_ERROR"
            ),

        "Recounts reconcile":

            cleared + confirmed == len(discrepancies),

        "Recounts clear counting errors":

            all(

                not recount.discrepancy_detected

                for original, recount

                in zip(discrepancies, recounts)

                if original.simulated_scenario
                == "COUNTING_ERROR"
            ),

        "Recounts confirm physical discrepancies":

            all(

                recount.discrepancy_detected

                for original, recount

                in zip(discrepancies, recounts)

                if original.simulated_scenario
                in ("ACTUAL_SHORTAGE", "ACTUAL_EXCESS")
            ),
    }

    for name, passed in checks.items():

        print(f"{name}: {passed}")

    print(

        "Validation checks passed:",

        f"{sum(checks.values())}/{len(checks)}",
    )

    print(

        "Runtime seconds:",

        round(perf_counter() - started, 3),
    )

    if not all(checks.values()):

        raise RuntimeError(
            "Discrepancy validation failed"
        )


if __name__ == "__main__":

    main()