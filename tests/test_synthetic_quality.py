from copy import deepcopy
from decimal import Decimal as D

import pytest

from scripts.synthetic.quality import (
    plan_quality_segregation,
)


def make_unit(lpn, quantity):

    return {
        "lpn": lpn,
        "sku": "TEST-ITEM-001",
        "batch_number": "TEST-BATCH-001",
        "quantity": D(str(quantity)),
    }


@pytest.fixture
def handling_units():

    return [
        make_unit("TEST-HU-001", 40),
        make_unit("TEST-HU-002", 40),
        make_unit("TEST-HU-003", 20),
    ]


# TEST 01 - Fully accepted material

def test_fully_accepted(handling_units):

    plan = plan_quality_segregation(
        handling_units,
        D("100"),
        D("0"),
        D("0"),
    )

    assert plan.new_handling_units == 0

    assert plan.resulting_handling_units == 3

    assert all(
        row.disposition == "ACCEPTED"
        for row in plan.allocations
    )


# TEST 02 - Fully held material

def test_fully_held(handling_units):

    plan = plan_quality_segregation(
        handling_units,
        D("0"),
        D("100"),
        D("0"),
    )

    assert plan.new_handling_units == 0

    assert all(
        row.disposition == "HELD"
        for row in plan.allocations
    )


# TEST 03 - Fully rejected material

def test_fully_rejected(handling_units):

    plan = plan_quality_segregation(
        handling_units,
        D("0"),
        D("0"),
        D("100"),
    )

    assert plan.new_handling_units == 0

    assert all(
        row.disposition == "REJECTED"
        for row in plan.allocations
    )


# TEST 04 - Mixed quality outcome

def test_mixed_quality_outcome(
    handling_units,
):

    plan = plan_quality_segregation(
        handling_units,
        D("70"),
        D("20"),
        D("10"),
    )

    assert plan.original_handling_units == 3

    assert plan.resulting_handling_units == 5

    assert plan.new_handling_units == 2

    assert sum(
        row.quantity
        for row in plan.allocations
    ) == D("100")


# TEST 05 - Single HU with three dispositions

def test_single_unit_three_dispositions():

    units = [
        make_unit("TEST-HU-001", 100),
    ]

    plan = plan_quality_segregation(
        units,
        D("80"),
        D("15"),
        D("5"),
    )

    assert plan.resulting_handling_units == 3

    assert plan.new_handling_units == 2

    assert {
        row.target_lpn
        for row in plan.allocations
    } == {
        "TEST-HU-001",
        "TEST-HU-001-R01",
        "TEST-HU-001-R02",
    }


# TEST 06 - Batch identity preservation

def test_batch_identity_preserved(
    handling_units,
):

    plan = plan_quality_segregation(
        handling_units,
        D("70"),
        D("20"),
        D("10"),
    )

    assert all(
        row.batch_number == "TEST-BATCH-001"
        and row.sku == "TEST-ITEM-001"
        for row in plan.allocations
    )


# TEST 07 - Quantity mismatch rejection

def test_quantity_mismatch_rejected(
    handling_units,
):

    with pytest.raises(
        ValueError,
        match="do not reconcile",
    ):

        plan_quality_segregation(
            handling_units,
            D("70"),
            D("20"),
            D("20"),
        )


# TEST 08 - Negative quantity rejection

def test_negative_quantity_rejected(
    handling_units,
):

    with pytest.raises(
        ValueError,
        match="cannot be negative",
    ):

        plan_quality_segregation(
            handling_units,
            D("-10"),
            D("100"),
            D("10"),
        )


# TEST 09 - Duplicate source LPN rejection

def test_duplicate_lpn_rejected():

    units = [
        make_unit("TEST-HU-001", 40),
        make_unit("TEST-HU-001", 60),
    ]

    with pytest.raises(
        ValueError,
        match="Duplicate source",
    ):

        plan_quality_segregation(
            units,
            D("100"),
            D("0"),
            D("0"),
        )


# TEST 10 - Mixed batch rejection

def test_mixed_batch_rejected(
    handling_units,
):

    handling_units[0][
        "batch_number"
    ] = "OTHER-BATCH"

    with pytest.raises(
        ValueError,
        match="Mixed material or batch",
    ):

        plan_quality_segregation(
            handling_units,
            D("100"),
            D("0"),
            D("0"),
        )


# TEST 11 - Original data preservation

def test_original_data_preserved(
    handling_units,
):

    original = deepcopy(handling_units)

    plan_quality_segregation(
        handling_units,
        D("70"),
        D("20"),
        D("10"),
    )

    assert handling_units == original


# TEST 12 - Deterministic segregation

def test_reproducibility(handling_units):

    first = plan_quality_segregation(
        handling_units,
        D("70"),
        D("20"),
        D("10"),
    )

    second = plan_quality_segregation(
        list(reversed(handling_units)),
        D("70"),
        D("20"),
        D("10"),
    )

    assert first == second


# TEST 13 - Empty receipt

def test_empty_receipt():

    plan = plan_quality_segregation(
        [],
        D("0"),
        D("0"),
        D("0"),
    )

    assert plan.allocations == []

    assert plan.new_handling_units == 0


# TEST 14 - Fractional quantity conservation

def test_fractional_quantities():

    units = [
        make_unit("TEST-HU-001", "10.500"),
    ]

    plan = plan_quality_segregation(
        units,
        D("7.250"),
        D("2.125"),
        D("1.125"),
    )

    assert sum(
        row.quantity
        for row in plan.allocations
    ) == D("10.500")


# TEST 15 - Excess precision rejection

def test_excess_precision_rejected():

    units = [
        make_unit("TEST-HU-001", 10),
    ]

    with pytest.raises(
        ValueError,
        match="supported precision",
    ):

        plan_quality_segregation(
            units,
            D("9.9999"),
            D("0.0001"),
            D("0"),
        )


# TEST 16 - Non-finite quantity rejection

def test_nonfinite_quantity_rejected(
    handling_units,
):

    with pytest.raises(
        ValueError,
        match="must be finite",
    ):

        plan_quality_segregation(
            handling_units,
            D("NaN"),
            D("0"),
            D("0"),
        )