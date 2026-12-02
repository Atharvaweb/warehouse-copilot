from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.app.db.session import SessionLocal
from backend.app.models import (
    Warehouse,
    WarehouseZone,
    Location,
    Item,
    Supplier,
    Worker,
    Batch,
    HandlingUnit,
    Inventory,
    StockMovement,
    CycleCount,
    CycleCountLine,
    StockDiscrepancy,
)


def unique_code(prefix):
    return f"{prefix}-{uuid4().hex[:12]}"


@pytest.fixture
def db():
    """Provide an isolated development database session."""

    session = SessionLocal()

    try:
        database_name = session.execute(
            text("SELECT current_database()")
        ).scalar_one()

        assert database_name == "warehouse_copilot"

        yield session

    finally:
        session.rollback()
        session.close()


@pytest.fixture
def stock(db):
    """Create a synthetic warehouse inventory scenario."""

    now = datetime(
        2026, 6, 15, 10, 0,
        tzinfo=timezone.utc,
    )

    warehouse = Warehouse(
        warehouse_code=unique_code("WH"),
        name="Synthetic Engineering Warehouse",
        city="Bristol",
        country_code="GB",
        timezone="Europe/London",
        floor_area_sqm=Decimal("15000"),
    )

    db.add(warehouse)
    db.flush()

    zone = WarehouseZone(
        warehouse_id=warehouse.id,
        zone_code="ST-01",
        name="Engineering Materials Storage",
        zone_type="RECEIVING",
    )

    db.add(zone)
    db.flush()

    source_location = Location(
        zone_id=zone.id,
        location_code="A01-R01",
        location_type="FLOOR",
    )

    destination_location = Location(
        zone_id=zone.id,
        location_code="A01-R02",
        location_type="FLOOR",
    )

    supplier = Supplier(
        supplier_code=unique_code("SUP"),
        supplier_name="Synthetic Steel Fabrications",
        supplier_type="FABRICATOR",
        country_code="GB",
        standard_lead_time_days=14,
        approval_status="APPROVED",
    )

    worker = Worker(
        worker_code=unique_code("WRK"),
        warehouse_id=warehouse.id,
        department="STOCK_CONTROL",
        job_role="Material Coordinator",
        shift_code="DAY",
        employment_type="PERMANENT",
    )

    item = Item(
        sku=unique_code("CT"),
        item_name="Galvanised Steel Cable Tray",
        category="Cable Management",
        unit_of_measure="EA",
        material_type="Carbon Steel",
        tracking_type="BATCH",
        requires_inspection=True,
        requires_certificate=True,
    )

    db.add_all([
        source_location,
        destination_location,
        supplier,
        worker,
        item,
    ])

    db.flush()

    batch = Batch(
        item_id=item.id,
        batch_number=unique_code("BAT"),
        supplier_id=supplier.id,
        supplier_batch_reference="LOT-SYN-001",
        heat_number="HT-SYN-001",
        manufacture_date=date(2026, 5, 15),
    )

    handling_unit = HandlingUnit(
        lpn=unique_code("LPN"),
        unit_type="BUNDLE",
        current_location_id=source_location.id,
        status="IN_USE",
        tare_weight_kg=Decimal("20"),
        max_payload_kg=Decimal("1000"),
    )

    db.add_all([batch, handling_unit])
    db.flush()

    source = Inventory(
        item_id=item.id,
        location_id=source_location.id,
        batch_id=batch.id,
        handling_unit_id=handling_unit.id,
        stock_status="AVAILABLE",
        on_hand_quantity=Decimal("250"),
    )

    destination = Inventory(
        item_id=item.id,
        location_id=destination_location.id,
        batch_id=batch.id,
        stock_status="AVAILABLE",
        on_hand_quantity=Decimal("50"),
    )

    db.add_all([source, destination])
    db.flush()

    return SimpleNamespace(
        now=now,
        warehouse=warehouse,
        worker=worker,
        supplier=supplier,
        item=item,
        batch=batch,
        handling_unit=handling_unit,
        source_location=source_location,
        destination_location=destination_location,
        source=source,
        destination=destination,
    )


def assert_constraint_violation(
    db, record, expected_constraint
):
    """Verify a specific PostgreSQL constraint violation."""

    db.add(record)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert (
        error.value.orig.diag.constraint_name
        == expected_constraint
    )

    db.rollback()


def create_movement(stock, **overrides):
    """Construct a synthetic stock movement."""

    data = {
        "movement_reference": unique_code("MOV"),
        "movement_type": "TRANSFER",
        "item_id": stock.item.id,
        "source_inventory_id": stock.source.id,
        "destination_inventory_id": stock.destination.id,
        "quantity": Decimal("25"),
        "performed_by_worker_id": stock.worker.id,
        "performed_at": stock.now,
    }

    data.update(overrides)

    return StockMovement(**data)


@pytest.fixture
def count(db, stock):
    """Create a completed physical count scenario."""

    cycle_count = CycleCount(
        count_reference=unique_code("CC"),
        warehouse_id=stock.warehouse.id,
        count_type="ROUTINE",
        status="COMPLETED",
        assigned_worker_id=stock.worker.id,
        scheduled_at=stock.now,
        started_at=stock.now,
        completed_at=(
            stock.now + timedelta(minutes=30)
        ),
    )

    db.add(cycle_count)
    db.flush()

    line = CycleCountLine(
        cycle_count_id=cycle_count.id,
        inventory_id=stock.source.id,
        line_number=1,
        expected_quantity=Decimal("250"),
        counted_quantity=Decimal("235"),
        snapshot_at=stock.now,
        counted_at=(
            stock.now + timedelta(minutes=20)
        ),
        counted_by_worker_id=stock.worker.id,
    )

    db.add(line)
    db.flush()

    return SimpleNamespace(
        header=cycle_count,
        line=line,
    )


# TEST 01 - Valid inventory lifecycle

def test_valid_inventory_creation(db, stock):
    assert stock.batch.id is not None
    assert stock.handling_unit.id is not None
    assert stock.source.id is not None

    assert (
        stock.source.on_hand_quantity
        == Decimal("250")
    )

    assert stock.source.batch.item.id == stock.item.id

    assert (
        stock.source.handling_unit.current_location_id
        == stock.source.location_id
    )


# TEST 02 - Invalid batch expiry

def test_invalid_batch_expiry_rejected(db, stock):
    stock.batch.expiry_date = date(2026, 1, 1)

    assert_constraint_violation(
        db,
        stock.batch,
        "ck_batches_valid_expiry_date",
    )


# TEST 03 - Duplicate LPN

def test_duplicate_lpn_rejected(db, stock):
    duplicate = HandlingUnit(
        lpn=stock.handling_unit.lpn,
        unit_type="PALLET",
    )

    assert_constraint_violation(
        db,
        duplicate,
        "uq_handling_units_lpn",
    )


# TEST 04 - Invalid payload

def test_negative_payload_rejected(db, stock):
    stock.handling_unit.max_payload_kg = Decimal("-100")

    assert_constraint_violation(
        db,
        stock.handling_unit,
        "ck_handling_units_positive_payload",
    )


# TEST 05 - Negative stock balance

def test_negative_inventory_rejected(db, stock):
    stock.source.on_hand_quantity = Decimal("-10")

    assert_constraint_violation(
        db,
        stock.source,
        "ck_inventory_nonnegative_on_hand_quantity",
    )


# TEST 06 - NULLS NOT DISTINCT

def test_duplicate_nullable_inventory_rejected(db, stock):
    first = Inventory(
        item_id=stock.item.id,
        location_id=stock.source_location.id,
        batch_id=None,
        handling_unit_id=None,
        stock_status="AVAILABLE",
        on_hand_quantity=Decimal("10"),
    )

    db.add(first)
    db.flush()

    duplicate = Inventory(
        item_id=stock.item.id,
        location_id=stock.source_location.id,
        batch_id=None,
        handling_unit_id=None,
        stock_status="AVAILABLE",
        on_hand_quantity=Decimal("20"),
    )

    assert_constraint_violation(
        db,
        duplicate,
        "uq_inventory_stock_identity",
    )


# TEST 07 - Multiple stock statuses

def test_distinct_stock_statuses_allowed(db, stock):
    held = Inventory(
        item_id=stock.source.item_id,
        location_id=stock.source.location_id,
        batch_id=stock.source.batch_id,
        handling_unit_id=stock.source.handling_unit_id,
        stock_status="QUALITY_HOLD",
        on_hand_quantity=Decimal("15"),
    )

    db.add(held)
    db.flush()

    assert held.id != stock.source.id
    assert held.stock_status == "QUALITY_HOLD"


# TEST 08 - Safe stock default

def test_inventory_defaults_to_quality_hold(db, stock):
    inventory = Inventory(
        item_id=stock.item.id,
        location_id=stock.destination_location.id,
        batch_id=stock.batch.id,
        on_hand_quantity=Decimal("10"),
    )

    db.add(inventory)
    db.flush()
    db.refresh(inventory)

    assert inventory.stock_status == "QUALITY_HOLD"


# TEST 09 - Valid transfer record

def test_valid_stock_transfer_record(db, stock):
    movement = create_movement(stock)

    db.add(movement)
    db.flush()

    assert movement.id is not None
    assert movement.quantity == Decimal("25")

    assert (
        movement.source_inventory.id
        == stock.source.id
    )

    assert (
        movement.destination_inventory.id
        == stock.destination.id
    )


# TEST 10 - Non-positive movement quantity

def test_zero_movement_quantity_rejected(db, stock):
    movement = create_movement(
        stock,
        quantity=Decimal("0"),
    )

    assert_constraint_violation(
        db,
        movement,
        "ck_stock_movements_positive_quantity",
    )


# TEST 11 - Missing transfer destination

def test_transfer_requires_destination(db, stock):
    movement = create_movement(
        stock,
        destination_inventory_id=None,
    )

    assert_constraint_violation(
        db,
        movement,
        "ck_stock_movements_valid_internal_direction",
    )


# TEST 12 - Same inventory position

def test_transfer_to_same_inventory_rejected(db, stock):
    movement = create_movement(
        stock,
        destination_inventory_id=stock.source.id,
    )

    assert_constraint_violation(
        db,
        movement,
        "ck_stock_movements_distinct_inventory_positions",
    )


# TEST 13 - Receipt requires goods receipt line

def test_receipt_requires_grn_line(db, stock):
    movement = create_movement(
        stock,
        movement_type="RECEIPT",
        source_inventory_id=None,
        goods_receipt_line_id=None,
    )

    assert_constraint_violation(
        db,
        movement,
        "ck_stock_movements_receipt_requires_grn_line",
    )


# TEST 14 - Stock adjustment requires reason

def test_adjustment_requires_reason(db, stock):
    movement = create_movement(
        stock,
        movement_type="ADJUSTMENT_OUT",
        destination_inventory_id=None,
        reason_code=None,
    )

    assert_constraint_violation(
        db,
        movement,
        "ck_stock_movements_exception_requires_reason",
    )


# TEST 15 - Valid discrepancy investigation

def test_valid_stock_discrepancy(db, stock, count):
    assert count.line.variance_quantity == Decimal("-15")

    discrepancy = StockDiscrepancy(
        discrepancy_reference=unique_code("DISC"),
        cycle_count_line_id=count.line.id,
        variance_quantity=count.line.variance_quantity,
        status="OPEN",
        severity="HIGH",
        detected_at=count.line.counted_at,
        assigned_worker_id=stock.worker.id,
    )

    db.add(discrepancy)
    db.flush()

    assert discrepancy.id is not None

    assert (
        discrepancy.cycle_count_line.inventory.item.id
        == stock.item.id
    )


# TEST 16 - Negative counted quantity

def test_negative_counted_quantity_rejected(
    db, stock, count
):
    count.line.counted_quantity = Decimal("-1")

    assert_constraint_violation(
        db,
        count.line,
        "ck_cycle_count_lines_nonnegative_counted_quantity",
    )


# TEST 17 - Missing counting audit

def test_count_requires_audit_information(
    db, stock, count
):
    count.line.counted_by_worker_id = None

    assert_constraint_violation(
        db,
        count.line,
        "ck_cycle_count_lines_valid_count_audit",
    )


# TEST 18 - Duplicate inventory count

def test_duplicate_inventory_count_rejected(
    db, stock, count
):
    duplicate = CycleCountLine(
        cycle_count_id=count.header.id,
        inventory_id=stock.source.id,
        line_number=2,
        expected_quantity=Decimal("250"),
        snapshot_at=stock.now,
    )

    assert_constraint_violation(
        db,
        duplicate,
        "uq_cycle_count_lines_cycle_count_id_inventory_id",
    )


# TEST 19 - Zero variance discrepancy

def test_zero_variance_discrepancy_rejected(
    db, stock, count
):
    discrepancy = StockDiscrepancy(
        discrepancy_reference=unique_code("DISC"),
        cycle_count_line_id=count.line.id,
        variance_quantity=Decimal("0"),
        detected_at=count.line.counted_at,
    )

    assert_constraint_violation(
        db,
        discrepancy,
        "ck_stock_discrepancies_nonzero_variance",
    )


# TEST 20 - Discrepancy resolution requires audit

def test_resolved_discrepancy_requires_audit(
    db, stock, count
):
    discrepancy = StockDiscrepancy(
        discrepancy_reference=unique_code("DISC"),
        cycle_count_line_id=count.line.id,
        variance_quantity=Decimal("-15"),
        status="RESOLVED",
        detected_at=count.line.counted_at,
    )

    assert_constraint_violation(
        db,
        discrepancy,
        "ck_stock_discrepancies_resolved_requires_audit",
    )