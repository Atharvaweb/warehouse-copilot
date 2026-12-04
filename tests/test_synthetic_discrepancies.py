from collections import Counter
from decimal import Decimal as D
from random import Random

import pytest

from scripts.synthetic.discrepancies import (
    simulate_physical_count,
    simulate_recount,
    classify_discrepancy_severity,
    generate_variance_magnitude,
)


# TEST 01 - Accurate count

def test_accurate_count():

    result = simulate_physical_count(
        D("100"),
        Random(42),
        discrepancy_probability=0,
    )

    assert result.expected_quantity == 100

    assert result.actual_physical_quantity == 100

    assert result.counted_quantity == 100

    assert result.variance_quantity == 0

    assert not result.discrepancy_detected

    assert result.severity is None


# TEST 02 - Guaranteed discrepancy

def test_guaranteed_discrepancy():

    rng = Random(42)

    for _ in range(100):

        result = simulate_physical_count(
            D("100"),
            rng,
            discrepancy_probability=1,
        )

        assert result.discrepancy_detected

        assert result.variance_quantity != 0


# TEST 03 - Deterministic generation

def test_reproducibility():

    first = Random(42)

    second = Random(42)

    results_a = [

        simulate_physical_count(
            D("100"),
            first,
        )

        for _ in range(1000)
    ]

    results_b = [

        simulate_physical_count(
            D("100"),
            second,
        )

        for _ in range(1000)
    ]

    assert results_a == results_b


# TEST 04 - Signed variance reconciliation

def test_signed_variance():

    rng = Random(42)

    for _ in range(100):

        result = simulate_physical_count(
            D("100"),
            rng,
            discrepancy_probability=1,
        )

        assert result.variance_quantity == (

            result.counted_quantity

            - result.expected_quantity
        )

        assert result.physical_variance_quantity == (

            result.actual_physical_quantity

            - result.expected_quantity
        )


# TEST 05 - All scenario types generated

def test_scenario_coverage():

    rng = Random(42)

    results = [

        simulate_physical_count(
            D("100"),
            rng,
            discrepancy_probability=1,
        )

        for _ in range(1000)
    ]

    assert {

        result.simulated_scenario

        for result in results

    } == {

        "ACTUAL_SHORTAGE",

        "ACTUAL_EXCESS",

        "COUNTING_ERROR",
    }


# TEST 06 - Actual shortage

def test_actual_shortage():

    rng = Random(42)

    results = [

        simulate_physical_count(
            D("100"),
            rng,
            discrepancy_probability=1,
        )

        for _ in range(500)
    ]

    shortages = [

        result

        for result in results

        if result.simulated_scenario
        == "ACTUAL_SHORTAGE"
    ]

    assert shortages

    for result in shortages:

        assert result.actual_physical_quantity < 100

        assert result.counted_quantity == (
            result.actual_physical_quantity
        )

        assert result.variance_quantity < 0


# TEST 07 - Actual excess

def test_actual_excess():

    rng = Random(42)

    results = [

        simulate_physical_count(
            D("100"),
            rng,
            discrepancy_probability=1,
        )

        for _ in range(500)
    ]

    excesses = [

        result

        for result in results

        if result.simulated_scenario
        == "ACTUAL_EXCESS"
    ]

    assert excesses

    for result in excesses:

        assert result.actual_physical_quantity > 100

        assert result.counted_quantity == (
            result.actual_physical_quantity
        )

        assert result.variance_quantity > 0


# TEST 08 - Counting error preserves physical stock

def test_counting_error():

    rng = Random(42)

    results = [

        simulate_physical_count(
            D("100"),
            rng,
            discrepancy_probability=1,
        )

        for _ in range(500)
    ]

    errors = [

        result

        for result in results

        if result.simulated_scenario
        == "COUNTING_ERROR"
    ]

    assert errors

    for result in errors:

        assert result.actual_physical_quantity == 100

        assert result.physical_variance_quantity == 0

        assert result.counted_quantity != 100

        assert result.latent_root_cause == (
            "COUNTING_ERROR"
        )


# TEST 09 - Nonnegative physical counts

def test_nonnegative_quantities():

    rng = Random(42)

    for _ in range(500):

        result = simulate_physical_count(
            D("1"),
            rng,
            discrepancy_probability=1,
        )

        assert result.actual_physical_quantity >= 0

        assert result.counted_quantity >= 0


# TEST 10 - Zero expected quantity

def test_zero_quantity():

    result = simulate_physical_count(
        D("0"),
        Random(42),
        discrepancy_probability=1,
    )

    assert result.counted_quantity == 0

    assert not result.discrepancy_detected


# TEST 11 - Unexpected physical inventory

def test_unexpected_inventory():

    result = simulate_physical_count(

        D("0"),

        Random(42),

        actual_physical_quantity=D("5"),
    )

    assert result.discrepancy_detected

    assert result.variance_quantity == 5

    assert result.discrepancy_type == "EXCESS"

    assert result.absolute_variance_pct is None

    assert result.severity == "HIGH"


# TESTS 12-18 - Severity boundaries

@pytest.mark.parametrize(

    "counted,expected_severity",

    [
        ("100", None),
        ("99", "LOW"),
        ("98", "MEDIUM"),
        ("96", "MEDIUM"),
        ("95", "HIGH"),
        ("85", "CRITICAL"),
        ("115", "CRITICAL"),
    ],
)
def test_severity_boundaries(
    counted,
    expected_severity,
):

    assert classify_discrepancy_severity(

        D("100"),

        D(counted),

    ) == expected_severity


# TEST 19 - Fractional quantities

def test_fractional_quantities():

    result = simulate_physical_count(

        D("10.500"),

        Random(42),

        discrepancy_probability=1,

        quantity_increment=D("0.001"),
    )

    assert result.discrepancy_detected

    assert result.counted_quantity >= 0

    assert result.counted_quantity == (
        result.counted_quantity.quantize(
            D("0.001")
        )
    )


# TEST 20 - Whole-unit increment enforcement

def test_quantity_increment():

    with pytest.raises(
        ValueError,
        match="does not match increment",
    ):

        simulate_physical_count(
            D("10.500"),
            Random(42),
        )


# TEST 21 - Existing physical state preserved

def test_existing_physical_state():

    result = simulate_physical_count(

        D("100"),

        Random(42),

        discrepancy_probability=1,

        actual_physical_quantity=D("94"),
    )

    assert result.actual_physical_quantity == 94

    assert result.counted_quantity == 94

    assert result.variance_quantity == -6


# TEST 22 - Recount resolves counting error

def test_recount_resolves_counting_error():

    rng = Random(42)

    errors = [

        result

        for result in (

            simulate_physical_count(
                D("100"),
                rng,
                discrepancy_probability=1,
            )

            for _ in range(500)
        )

        if result.simulated_scenario
        == "COUNTING_ERROR"
    ]

    assert errors

    for error in errors:

        recount = simulate_recount(error)

        assert recount.counted_quantity == 100

        assert not recount.discrepancy_detected


# TEST 23 - Recount confirms physical discrepancy

def test_recount_confirms_shortage():

    original = simulate_physical_count(

        D("100"),

        Random(42),

        actual_physical_quantity=D("94"),
    )

    recount = simulate_recount(original)

    assert recount.counted_quantity == 94

    assert recount.variance_quantity == -6

    assert recount.discrepancy_detected


# TESTS 24-25 - Invalid probability

@pytest.mark.parametrize(
    "probability",
    [-0.01, 1.01],
)
def test_invalid_probability(probability):

    with pytest.raises(
        ValueError,
        match="must be between",
    ):

        simulate_physical_count(

            D("100"),

            Random(42),

            discrepancy_probability=probability,
        )


# TEST 26 - Negative quantity

def test_negative_quantity():

    with pytest.raises(
        ValueError,
        match="cannot be negative",
    ):

        simulate_physical_count(
            D("-1"),
            Random(42),
        )


# TEST 27 - Invalid precision

def test_invalid_precision():

    with pytest.raises(
        ValueError,
        match="supported precision",
    ):

        simulate_physical_count(
            D("1.0001"),
            Random(42),
        )


# TEST 28 - Non-finite quantity

def test_nonfinite_quantity():

    with pytest.raises(
        ValueError,
        match="must be finite",
    ):

        simulate_physical_count(
            D("NaN"),
            Random(42),
        )


# TEST 29 - Magnitude boundaries

def test_variance_magnitude():

    rng = Random(42)

    for _ in range(500):

        magnitude = generate_variance_magnitude(
            D("100"),
            rng,
        )

        assert D("1") <= magnitude <= D("30")

        assert magnitude == (
            magnitude.to_integral_value()
        )


# TEST 30 - Statistical discrepancy frequency

def test_discrepancy_frequency():

    rng = Random(42)

    sample_size = 10000

    outcomes = Counter(

        simulate_physical_count(

            D("100"),

            rng,

            discrepancy_probability=0.06,

        ).discrepancy_detected

        for _ in range(sample_size)
    )

    observed_rate = (
        outcomes[True] / sample_size
    )

    assert 0.045 <= observed_rate <= 0.075