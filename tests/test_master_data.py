from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.db.session import SessionLocal
from backend.app.models import Item, Warehouse, Worker


@pytest.fixture
def db():
    """Provide an isolated database session for each test."""

    session = SessionLocal()

    try:
        yield session
    finally:
        session.rollback()
        session.close()


def unique_code(prefix):
    """Generate unique identifiers for test records."""

    return f"{prefix}-{uuid4().hex[:12]}"


def create_test_item(**overrides):
    """Build a fictional engineering material for testing."""

    data = {
        "sku": unique_code("TEST-CT"),
        "item_name": "Galvanised Steel Cable Tray",
        "category": "Cable Management",
        "subcategory": "Cable Trays",
        "unit_of_measure": "EA",
        "material_type": "Carbon Steel",
        "surface_finish": "Hot-dip Galvanised",
        "length_mm": Decimal("3000"),
        "width_mm": Decimal("300"),
        "height_mm": Decimal("50"),
        "thickness_mm": Decimal("2.5"),
        "tracking_type": "BATCH",
        "requires_inspection": True,
        "requires_certificate": True,
        "is_hazardous": False,
    }

    data.update(overrides)

    return Item(**data)


def assert_constraint_violation(
    db, record, expected_constraint
):
    """Verify that PostgreSQL rejects a specific violation."""

    db.add(record)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    actual_constraint = (
        error.value.orig.diag.constraint_name
    )

    assert actual_constraint == expected_constraint

    db.rollback()


def test_valid_engineering_material(db):
    item = create_test_item()

    db.add(item)
    db.flush()

    assert item.id is not None
    assert item.created_at is not None
    assert item.length_mm == Decimal("3000")


def test_duplicate_sku_rejected(db):
    sku = unique_code("TEST-DUP")

    first_item = create_test_item(sku=sku)

    db.add(first_item)
    db.flush()

    duplicate_item = create_test_item(sku=sku)

    assert_constraint_violation(
        db,
        duplicate_item,
        "uq_items_sku",
    )


def test_negative_dimensions_rejected(db):
    item = create_test_item(
        length_mm=Decimal("-3000")
    )

    assert_constraint_violation(
        db,
        item,
        "ck_items_positive_length",
    )


def test_invalid_unit_of_measure_rejected(db):
    item = create_test_item(
        unit_of_measure="INVALID"
    )

    assert_constraint_violation(
        db,
        item,
        "ck_items_valid_unit_of_measure",
    )


def test_hazardous_item_requires_instructions(db):
    item = create_test_item(
        is_hazardous=True,
        handling_instructions=None,
    )

    assert_constraint_violation(
        db,
        item,
        "ck_items_hazardous_item_requires_instructions",
    )


def test_drawing_revision_requires_reference(db):
    item = create_test_item(
        drawing_revision="C",
        drawing_reference=None,
    )

    assert_constraint_violation(
        db,
        item,
        "ck_items_revision_requires_drawing",
    )


def test_invalid_warehouse_reference_rejected(db):
    worker = Worker(
        worker_code=unique_code("TEST-WRK"),
        warehouse_id=-1,
        department="STOCK_CONTROL",
        job_role="Material Coordinator",
        shift_code="DAY",
        employment_type="PERMANENT",
    )

    assert_constraint_violation(
        db,
        worker,
        "fk_workers_warehouse_id_warehouses",
    )


def test_negative_warehouse_area_rejected(db):
    warehouse = Warehouse(
        warehouse_code=unique_code("TEST-WH"),
        name="Fictional Test Warehouse",
        city="Bristol",
        country_code="GB",
        timezone="Europe/London",
        floor_area_sqm=Decimal("-500"),
    )

    assert_constraint_violation(
        db,
        warehouse,
        "ck_warehouses_positive_floor_area",
    )