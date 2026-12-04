from copy import deepcopy
from dataclasses import replace
from decimal import Decimal as D

import pytest

from scripts.synthetic.storage import (
    StorageAllocator,
    StorageDemand,
)


LOCATION = "TEST-GEN-001"

LPN = "TEST-HU-001"


@pytest.fixture
def environment():

    locations = [
        {
            "location_code": LOCATION,
            "warehouse_code": "TEST-WH",
            "zone_code": "GEN",
            "location_type": "RACK",
            "is_active": True,
            "is_blocked": False,
            "is_pickable": True,
            "max_weight_kg": D("500"),
            "max_volume_m3": D("10"),
            "max_pallets": 5,
        }
    ]

    allocator = StorageAllocator(locations)

    demand = StorageDemand(
        lpn=LPN,
        warehouse_code="TEST-WH",
        category="FASTENERS",
        unit_type="PALLET",
        quantity=D("100"),
        gross_weight_kg=D("225"),
        volume_m3=D("1.200"),
        stock_status="AVAILABLE",
        storage_slots=1,
    )

    result = allocator.allocate(demand)

    assert result.success

    return allocator, demand


def test_quantity_reduction(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        quantity=D("94"),
        gross_weight_kg=D("213"),
        volume_m3=D("1.128"),
    )

    result = allocator.resize_allocation(
        LPN,
        resized,
    )

    assert result.success

    assert allocator.occupancy[
        LOCATION
    ].used_weight_kg == D("213")

    assert allocator.allocations[LPN][1] == resized

    assert allocator.validate_capacity()


def test_quantity_increase(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        quantity=D("110"),
        gross_weight_kg=D("245"),
        volume_m3=D("1.320"),
    )

    result = allocator.resize_allocation(
        LPN,
        resized,
    )

    assert result.success

    assert allocator.occupancy[
        LOCATION
    ].used_weight_kg == D("245")


def test_location_preserved(environment):

    allocator, demand = environment

    result = allocator.resize_allocation(
        LPN,
        demand,
    )

    assert result.location_code == LOCATION

    assert allocator.allocations[LPN][0] == LOCATION


def test_storage_slots_preserved(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        quantity=D("50"),
        gross_weight_kg=D("125"),
        volume_m3=D("0.600"),
    )

    allocator.resize_allocation(
        LPN,
        resized,
    )

    assert allocator.occupancy[
        LOCATION
    ].used_slots == 1


def test_weight_overflow_rejected(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        gross_weight_kg=D("501"),
    )

    result = allocator.resize_allocation(
        LPN,
        resized,
    )

    assert not result.success

    assert result.reason == (
        "INSUFFICIENT_STORAGE_CAPACITY"
    )


def test_volume_overflow_rejected(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        volume_m3=D("11"),
    )

    result = allocator.resize_allocation(
        LPN,
        resized,
    )

    assert not result.success


def test_failed_resize_preserves_state(environment):

    allocator, demand = environment

    original_occupancy = deepcopy(
        allocator.occupancy
    )

    original_allocations = deepcopy(
        allocator.allocations
    )

    resized = replace(
        demand,
        gross_weight_kg=D("1000"),
    )

    allocator.resize_allocation(
        LPN,
        resized,
    )

    assert allocator.occupancy == (
        original_occupancy
    )

    assert allocator.allocations == (
        original_allocations
    )


def test_dry_run_preserves_state(environment):

    allocator, demand = environment

    before = deepcopy(allocator.occupancy)

    resized = replace(
        demand,
        quantity=D("90"),
        gross_weight_kg=D("205"),
    )

    result = allocator.resize_allocation(
        LPN,
        resized,
        dry_run=True,
    )

    assert result.success

    assert allocator.occupancy == before

    assert allocator.allocations[LPN][1] == demand


def test_unknown_lpn_rejected(environment):

    allocator, demand = environment

    with pytest.raises(KeyError):

        allocator.resize_allocation(
            "UNKNOWN-LPN",
            demand,
        )


def test_changed_identity_rejected(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        stock_status="QUALITY_HOLD",
    )

    with pytest.raises(
        ValueError,
        match="identity mismatch",
    ):

        allocator.resize_allocation(
            LPN,
            resized,
        )


def test_zero_quantity_rejected(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        quantity=D("0"),
    )

    with pytest.raises(
        ValueError,
        match="Invalid resized",
    ):

        allocator.resize_allocation(
            LPN,
            resized,
        )


def test_release_after_resize(environment):

    allocator, demand = environment

    resized = replace(
        demand,
        quantity=D("50"),
        gross_weight_kg=D("125"),
        volume_m3=D("0.600"),
    )

    allocator.resize_allocation(
        LPN,
        resized,
    )

    allocator.release(LPN)

    occupied = allocator.occupancy[LOCATION]

    assert occupied.used_weight_kg == 0

    assert occupied.used_volume_m3 == 0

    assert occupied.used_slots == 0

    assert LPN not in allocator.allocations


def test_other_allocations_preserved(environment):

    allocator, demand = environment

    second = replace(
        demand,
        lpn="TEST-HU-002",
    )

    assert allocator.allocate(second).success

    resized = replace(
        demand,
        quantity=D("50"),
        gross_weight_kg=D("125"),
        volume_m3=D("0.600"),
    )

    assert allocator.resize_allocation(
        LPN,
        resized,
    ).success

    assert allocator.occupancy[
        LOCATION
    ].used_weight_kg == D("350")

    assert allocator.allocations[
        "TEST-HU-002"
    ][1] == second

    assert allocator.validate_capacity()


def test_blocked_location_increase_rejected(
    environment,
):

    allocator, demand = environment

    allocator.locations[LOCATION][
        "is_blocked"
    ] = True

    resized = replace(
        demand,
        quantity=D("110"),
        gross_weight_kg=D("245"),
    )

    result = allocator.resize_allocation(
        LPN,
        resized,
    )

    assert not result.success

    assert result.reason == "NO_COMPATIBLE_LOCATION"