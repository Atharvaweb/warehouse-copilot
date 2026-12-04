from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from random import Random


ZERO = Decimal("0.000")

QUANTITY_PRECISION = Decimal("0.001")

DEFAULT_DISCREPANCY_PROBABILITY = 0.06


# --------------------------------------------------
# Synthetic discrepancy scenarios
# --------------------------------------------------

DISCREPANCY_SCENARIOS = (
    "ACTUAL_SHORTAGE",
    "ACTUAL_EXCESS",
    "COUNTING_ERROR",
)

DISCREPANCY_WEIGHTS = (
    50,
    25,
    25,
)


# --------------------------------------------------
# Physical count observation
# --------------------------------------------------

@dataclass(frozen=True, slots=True)
class PhysicalCountResult:

    expected_quantity: Decimal

    actual_physical_quantity: Decimal

    counted_quantity: Decimal

    variance_quantity: Decimal

    physical_variance_quantity: Decimal

    absolute_variance_pct: Decimal | None

    discrepancy_detected: bool

    discrepancy_type: str | None

    severity: str | None

    simulated_scenario: str | None

    latent_root_cause: str | None


# --------------------------------------------------
# Validate quantities
# --------------------------------------------------

def validate_count_quantity(
    quantity,
) -> Decimal:

    value = Decimal(str(quantity))

    if not value.is_finite():

        raise ValueError(
            "Quantity must be finite"
        )

    if value < ZERO:

        raise ValueError(
            "Quantity cannot be negative"
        )

    if value != value.quantize(
        QUANTITY_PRECISION
    ):

        raise ValueError(
            "Quantity exceeds supported precision"
        )

    return value.quantize(
        QUANTITY_PRECISION
    )


# --------------------------------------------------
# Calculate discrepancy severity
# --------------------------------------------------

def classify_discrepancy_severity(
    expected_quantity: Decimal,
    counted_quantity: Decimal,
) -> str | None:

    expected = validate_count_quantity(
        expected_quantity
    )

    counted = validate_count_quantity(
        counted_quantity
    )

    variance = abs(
        counted - expected
    )

    if variance == ZERO:

        return None

    # Unexpected inventory where the expected
    # balance is zero has no defined percentage
    # variance. Treat it as high severity.

    if expected == ZERO:

        return "HIGH"

    percentage = (
        variance / expected
        * Decimal("100")
    )

    if percentage < Decimal("2"):

        return "LOW"

    if percentage < Decimal("5"):

        return "MEDIUM"

    if percentage < Decimal("15"):

        return "HIGH"

    return "CRITICAL"


# --------------------------------------------------
# Generate a realistic discrepancy magnitude
# --------------------------------------------------

def generate_variance_magnitude(
    expected_quantity: Decimal,
    rng: Random,
    quantity_increment: Decimal = Decimal("1"),
) -> Decimal:

    expected = validate_count_quantity(
        expected_quantity
    )

    increment = validate_count_quantity(
        quantity_increment
    )

    if increment <= ZERO:

        raise ValueError(
            "Quantity increment must be positive"
        )

    if expected <= ZERO:

        raise ValueError(
            "Expected quantity must be positive"
        )

    if expected % increment != ZERO:

        raise ValueError(
            "Expected quantity does not match increment"
        )

    # Small discrepancies are more common
    # than large discrepancies.

    band = rng.choices(

        population=(
            "MINOR",
            "MODERATE",
            "MAJOR",
        ),

        weights=(
            70,
            25,
            5,
        ),

        k=1,
    )[0]

    ranges = {

        "MINOR": (0.01, 0.05),

        "MODERATE": (0.05, 0.15),

        "MAJOR": (0.15, 0.30),
    }

    minimum, maximum = ranges[band]

    percentage = Decimal(
        str(rng.uniform(minimum, maximum))
    )

    raw_quantity = (
        expected * percentage
    )

    increments = (
        raw_quantity / increment
    ).to_integral_value(
        rounding=ROUND_CEILING
    )

    variance = max(
        increment,
        increments * increment,
    )

    # A shortage can never exceed the entire
    # physical quantity of the handling unit.

    variance = min(
        expected,
        variance,
    )

    return variance.quantize(
        QUANTITY_PRECISION
    )


# --------------------------------------------------
# Generate physical count observation
# --------------------------------------------------

def simulate_physical_count(
    expected_quantity: Decimal,
    rng: Random,
    discrepancy_probability: float = (
        DEFAULT_DISCREPANCY_PROBABILITY
    ),
    quantity_increment: Decimal = Decimal("1"),
    actual_physical_quantity: Decimal | None = None,
) -> PhysicalCountResult:

    expected = validate_count_quantity(
        expected_quantity
    )

    increment = validate_count_quantity(
        quantity_increment
    )

    if increment <= ZERO:

        raise ValueError(
            "Quantity increment must be positive"
        )

    if expected % increment != ZERO:

        raise ValueError(
            "Expected quantity does not match increment"
        )

    if not 0 <= discrepancy_probability <= 1:

        raise ValueError(
            "Discrepancy probability must be between 0 and 1"
        )

    scenario = None

    root_cause = None

    # Existing physical discrepancy state can be
    # supplied during subsequent counts.
    #
    # Do not generate another independent physical
    # stock incident when that state is supplied.

    if actual_physical_quantity is not None:

        actual = validate_count_quantity(
            actual_physical_quantity
        )

        if actual % increment != ZERO:

            raise ValueError(
                "Physical quantity does not match increment"
            )

        counted = actual

        if actual != expected:

            scenario = "EXISTING_DISCREPANCY"

    else:

        actual = expected

        counted = expected

        # Routine cycle counting currently selects
        # positive available inventory only.

        if (
            expected > ZERO
            and rng.random() < discrepancy_probability
        ):

            scenario = rng.choices(

                population=DISCREPANCY_SCENARIOS,

                weights=DISCREPANCY_WEIGHTS,

                k=1,
            )[0]

            magnitude = generate_variance_magnitude(

                expected_quantity=expected,

                rng=rng,

                quantity_increment=increment,
            )

            # --------------------------------------
            # Actual physical shortage
            # --------------------------------------

            if scenario == "ACTUAL_SHORTAGE":

                actual = max(
                    ZERO,
                    expected - magnitude,
                )

                counted = actual

                root_cause = rng.choices(

                    population=(
                        "LOSS",
                        "UNRECORDED_MOVEMENT",
                        "RECEIVING_ERROR",
                    ),

                    weights=(
                        40,
                        35,
                        25,
                    ),

                    k=1,
                )[0]

            # --------------------------------------
            # Actual physical excess
            # --------------------------------------

            elif scenario == "ACTUAL_EXCESS":

                actual = expected + magnitude

                counted = actual

                root_cause = rng.choices(

                    population=(
                        "RECEIVING_ERROR",
                        "UNRECORDED_MOVEMENT",
                        "SYSTEM_ERROR",
                    ),

                    weights=(
                        60,
                        25,
                        15,
                    ),

                    k=1,
                )[0]

            # --------------------------------------
            # Human counting error
            # --------------------------------------

            elif scenario == "COUNTING_ERROR":

                # Physical stock remains unchanged.

                actual = expected

                direction = rng.choice(
                    (-1, 1)
                )

                counted = max(

                    ZERO,

                    expected + (
                        magnitude * direction
                    ),
                )

                root_cause = "COUNTING_ERROR"

    # ----------------------------------------------
    # Reconcile the observed and actual quantities
    # ----------------------------------------------

    variance = (
        counted - expected
    ).quantize(
        QUANTITY_PRECISION
    )

    physical_variance = (
        actual - expected
    ).quantize(
        QUANTITY_PRECISION
    )

    detected = variance != ZERO

    if variance < ZERO:

        discrepancy_type = "SHORTAGE"

    elif variance > ZERO:

        discrepancy_type = "EXCESS"

    else:

        discrepancy_type = None

    if expected > ZERO:

        percentage = (
            abs(variance)
            / expected
            * Decimal("100")
        ).quantize(
            Decimal("0.01")
        )

    elif variance == ZERO:

        percentage = Decimal("0.00")

    else:

        percentage = None

    severity = classify_discrepancy_severity(
        expected,
        counted,
    )

    return PhysicalCountResult(

        expected_quantity=expected,

        actual_physical_quantity=actual,

        counted_quantity=counted,

        variance_quantity=variance,

        physical_variance_quantity=physical_variance,

        absolute_variance_pct=percentage,

        discrepancy_detected=detected,

        discrepancy_type=discrepancy_type,

        severity=severity,

        simulated_scenario=scenario,

        latent_root_cause=root_cause,
    )


# --------------------------------------------------
# Simulate an accurate physical recount
# --------------------------------------------------

def simulate_recount(
    previous_result: PhysicalCountResult,
) -> PhysicalCountResult:

    # An accurate recount reveals the existing
    # physical quantity instead of creating
    # a new random discrepancy.

    return simulate_physical_count(

        expected_quantity=(
            previous_result.expected_quantity
        ),

        rng=Random(0),

        discrepancy_probability=0,

        quantity_increment=QUANTITY_PRECISION,

        actual_physical_quantity=(
            previous_result.actual_physical_quantity
        ),
    )