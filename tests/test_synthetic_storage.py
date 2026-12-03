from dataclasses import replace
from decimal import Decimal as D

import pytest

from scripts.synthetic.storage import (
    StorageAllocator,
    StorageDemand,
)


@pytest.fixture
def location():

    return {
        "location_code": "TEST-GEN-001",
        "warehouse_code": "TEST-WH-001",
        "zone_code": "GEN",
        "location_type": "RACK",
        "is_active": True,
        "is_blocked": False,
        "is_pickable": True,
        "max_weight_kg": D("1000"),
        "max_volume_m3": D("3"),
        "max_pallets": 2,
    }


@pytest.fixture
def demand():

    return StorageDemand(
        lpn="TEST-HU-001",
        warehouse_code="TEST-WH-001",
        category="FASTENERS",
        unit_type="PALLET",
        quantity=D("100"),
        gross_weight_kg=D("500"),
        volume_m3=D("1"),
        stock_status="AVAILABLE",
        storage_slots=1,
    )


def test_successful_allocation(location, demand):

    allocator = StorageAllocator([location])

    result = allocator.allocate(demand)

    assert result.success

    assert result.location_code == (
        location["location_code"]
    )

    assert allocator.validate_capacity()


def test_weight_capacity(location, demand):

    allocator = StorageAllocator([location])

    demand = replace(
        demand,
        gross_weight_kg=D("1001"),
    )

    result = allocator.allocate(demand)

    assert not result.success

    assert result.reason == (
        "INSUFFICIENT_STORAGE_CAPACITY"
    )


def test_volume_capacity(location, demand):

    allocator = StorageAllocator([location])

    demand = replace(
        demand,
        volume_m3=D("3.001"),
    )

    assert not allocator.allocate(demand).success


def test_slot_capacity(location, demand):

    allocator = StorageAllocator([location])

    demand = replace(
        demand,
        storage_slots=3,
    )

    assert not allocator.allocate(demand).success


def test_blocked_location(location, demand):

    location["is_blocked"] = True

    allocator = StorageAllocator([location])

    result = allocator.allocate(demand)

    assert not result.success

    assert result.reason == (
        "NO_COMPATIBLE_LOCATION"
    )


def test_inactive_location(location, demand):

    location["is_active"] = False

    allocator = StorageAllocator([location])

    assert not allocator.allocate(demand).success


def test_cross_warehouse_rejection(
    location,
    demand,
):

    allocator = StorageAllocator([location])

    demand = replace(
        demand,
        warehouse_code="TEST-WH-002",
    )

    assert not allocator.allocate(demand).success


def test_incompatible_packaging(location, demand):

    location["location_type"] = "BIN"

    allocator = StorageAllocator([location])

    assert not allocator.allocate(demand).success


def test_quality_stock_segregation(
    location,
    demand,
):

    allocator = StorageAllocator([location])

    demand = replace(
        demand,
        stock_status="QUALITY_HOLD",
    )

    assert not allocator.allocate(demand).success


def test_duplicate_allocation(location, demand):

    allocator = StorageAllocator([location])

    assert allocator.allocate(demand).success

    with pytest.raises(
        ValueError,
        match="already allocated",
    ):

        allocator.allocate(demand)


def test_cumulative_capacity(location, demand):

    allocator = StorageAllocator([location])

    assert allocator.allocate(demand).success

    second = replace(
        demand,
        lpn="TEST-HU-002",
    )

    assert allocator.allocate(second).success

    third = replace(
        demand,
        lpn="TEST-HU-003",
    )

    assert not allocator.allocate(third).success

    assert allocator.validate_capacity()


def test_capacity_release(location, demand):

    allocator = StorageAllocator([location])

    assert allocator.allocate(demand).success

    allocator.release(demand.lpn)

    occupied = allocator.occupancy[
        location["location_code"]
    ]

    assert occupied.used_weight_kg == 0

    assert occupied.used_volume_m3 == 0

    assert occupied.used_slots == 0

    assert allocator.allocate(demand).success


def test_failed_allocation_preserves_state(
    location,
    demand,
):

    allocator = StorageAllocator([location])

    excessive = replace(
        demand,
        gross_weight_kg=D("2000"),
    )

    assert not allocator.allocate(excessive).success

    assert len(allocator.allocations) == 0

    occupied = allocator.occupancy[
        location["location_code"]
    ]

    assert occupied.used_weight_kg == 0
    assert occupied.used_volume_m3 == 0
    assert occupied.used_slots == 0


def test_unknown_capacity_rejected(
    location,
    demand,
):

    location["max_weight_kg"] = None

    allocator = StorageAllocator([location])

    assert not allocator.allocate(demand).success