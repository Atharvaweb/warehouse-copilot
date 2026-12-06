from decimal import Decimal, InvalidOperation

from evaluation.agent.schemas import (
    ExpectedFact,
)


def as_decimal(value):

    if isinstance(value, bool):

        raise ValueError(
            "Boolean is not a numeric quantity."
        )

    number = Decimal(str(value))

    if not number.is_finite():

        raise ValueError(
            "Non-finite numeric quantity."
        )

    return number


def extract_values(data, path):

    if not path:

        return [data]

    parts = path.split(".")

    def walk(value, index):

        if index == len(parts):

            return [value]

        token = parts[index]

        if token == "*":

            if not isinstance(value, list):

                return []

            results = []

            for item in value:

                results.extend(
                    walk(item, index + 1)
                )

            return results

        if isinstance(value, dict):

            if token not in value:

                return []

            return walk(
                value[token],
                index + 1,
            )

        if isinstance(value, list):

            if not token.isdigit():

                return []

            position = int(token)

            if position >= len(value):

                return []

            return walk(
                value[position],
                index + 1,
            )

        return []

    return walk(data, 0)


def resolve_fact_path(data, path):

    if path.startswith("sum:"):

        values = extract_values(
            data,
            path[4:],
        )

        if not values:

            return []

        try:

            total = sum(
                (
                    as_decimal(value)
                    for value in values
                ),
                Decimal("0"),
            )

        except (
            InvalidOperation,
            ValueError,
            TypeError,
        ):

            return []

        return [total]

    return extract_values(data, path)


def compare_value(
    actual,
    expected,
    comparison,
    tolerance=0.0,
):

    if comparison == "equals":

        if isinstance(expected, bool):

            return (
                isinstance(actual, bool)
                and actual == expected
            )

        if isinstance(actual, bool):

            return False

        return actual == expected

    if comparison == "contains":

        if isinstance(actual, str):

            return (
                str(expected).casefold()
                in actual.casefold()
            )

        if isinstance(
            actual,
            (list, tuple, set, dict),
        ):

            return expected in actual

        return False

    try:

        actual_number = as_decimal(actual)

        expected_number = as_decimal(
            expected
        )

        if comparison == "approximately":

            return abs(
                actual_number - expected_number
            ) <= as_decimal(tolerance)

        if comparison == "greater_than":

            return (
                actual_number > expected_number
            )

        if comparison == "less_than":

            return (
                actual_number < expected_number
            )

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        return False

    return False


def evaluate_fact(
    expectation: ExpectedFact,
    evidence: list[dict],
):

    matching_evidence = [

        item for item in evidence

        if (
            item.get("source_type")
            == expectation.evidence_source

            and item.get("tool_name")
            == expectation.tool_name
        )
    ]

    observed_values = []

    for item in matching_evidence:

        values = resolve_fact_path(
            item.get("content", {}),
            expectation.path,
        )

        observed_values.extend(values)

    passed = any(

        compare_value(
            value,
            expectation.expected_value,
            expectation.comparison,
            expectation.tolerance,
        )

        for value in observed_values
    )

    return {

        "description": expectation.description,

        "path": expectation.path,

        "expected": expectation.expected_value,

        "observed": observed_values,

        "comparison": expectation.comparison,

        "passed": passed,
    }