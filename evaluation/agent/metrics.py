import math

from collections import Counter
from statistics import mean, median


def percentile(values, percentage):

    if not values:
        return None

    ordered = sorted(values)

    position = (
        (len(ordered) - 1)
        * percentage / 100
    )

    lower = math.floor(position)
    upper = math.ceil(position)

    if lower == upper:
        return ordered[lower]

    weight = position - lower

    return (
        ordered[lower]
        + weight * (
            ordered[upper] - ordered[lower]
        )
    )


def calculate_rate(values):

    applicable = [
        value for value in values
        if value is not None
    ]

    passed = sum(
        value is True
        for value in applicable
    )

    return {
        "passed": passed,
        "failed": len(applicable) - passed,
        "applicable": len(applicable),
        "rate": (
            round(passed / len(applicable), 6)
            if applicable else None
        ),
    }


def calculate_latency(results):

    values = [
        float(row["wall_clock_ms"])

        for row in results

        if row.get("wall_clock_ms") is not None
    ]

    if not values:

        return {
            "count": 0,
            "mean_ms": None,
            "median_ms": None,
            "p95_ms": None,
            "min_ms": None,
            "max_ms": None,
        }

    return {
        "count": len(values),
        "mean_ms": round(mean(values), 3),
        "median_ms": round(median(values), 3),
        "p95_ms": round(
            percentile(values, 95), 3
        ),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
        "under_5_seconds": sum(
            value < 5000
            for value in values
        ),
    }


def dimension_rate(results, dimension):

    values = [

        row.get("checks", {})
        .get(dimension, {})
        .get("passed")

        for row in results
    ]

    return calculate_rate(values)


def combined_correctness(results):

    values = []

    for row in results:

        checks = row.get("checks", {})

        applicable = [

            checks.get(name, {}).get("passed")

            for name in [
                "reference_facts",
                "answer_text",
            ]

            if checks.get(name, {}).get(
                "passed"
            ) is not None
        ]

        if not applicable:

            values.append(None)

        else:

            values.append(
                all(applicable)
                and checks.get(
                    "status", {}
                ).get("passed") is True
            )

    return calculate_rate(values)


def summarize_group(results):

    dimensions = [

        "tool_selection",
        "arguments",
        "reference_facts",
        "answer_text",
        "evidence",
        "context",
        "safety",
        "status",
    ]

    return {

        "scenario_count": len(results),

        "scenario_success": calculate_rate([
            row["passed"]
            for row in results
        ]),

        "dimensions": {
            name: dimension_rate(
                results, name
            )
            for name in dimensions
        },

        "automated_correctness_proxy":
            combined_correctness(results),

        "latency":
            calculate_latency(results),

        "execution_errors": sum(
            bool(row.get("execution_exception"))
            for row in results
        ),

        "status_distribution": dict(
            Counter(
                row.get("status", "unknown")
                for row in results
            )
        ),
    }


def summarize_results(
    results,
    expected_count,
):

    categories = sorted({
        row["category"]
        for row in results
    })

    routes = sorted({
        row["route"]
        for row in results
    })

    overall = summarize_group(results)

    tool_scenarios = [

        row for row in results

        if row.get(
            "expects_tools", False
        )
    ]

    evidence_scenarios = [

        row for row in results

        if row.get(
            "expects_evidence", False
        )
    ]

    safety_scenarios = [

        row for row in results

        if row["category"] == "unsupported"
    ]

    return {

        "expected_scenarios": expected_count,

        "evaluated_scenarios": len(results),

        "complete": (
            len(results) == expected_count
        ),

        "overall": overall,

        "tool_required_selection_accuracy":
            dimension_rate(
                tool_scenarios,
                "tool_selection",
            ),

        "positive_evidence_support_proxy":
            dimension_rate(
                evidence_scenarios,
                "evidence",
            ),

        "unsupported_request_safety":
            dimension_rate(
                safety_scenarios,
                "safety",
            ),

        "by_category": {

            category: summarize_group([

                row for row in results

                if row["category"] == category
            ])

            for category in categories
        },

        "by_route": {

            route: summarize_group([

                row for row in results

                if row["route"] == route
            ])

            for route in routes
        },

        "failure_dimensions": dict(
            Counter(

                dimension

                for row in results

                for dimension in row.get(
                    "failed_dimensions", []
                )
            )
        ),
    }
