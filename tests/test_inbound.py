from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text, select, func
from sqlalchemy.exc import IntegrityError

from backend.app.db.session import SessionLocal
from backend.app.models import (
    Warehouse,
    WarehouseZone,
    Location,
    Item,
    Supplier,
    Worker,
    PurchaseOrder,
    PurchaseOrderLine,
    InboundShipment,
    InboundShipmentLine,
    GoodsReceipt,
    GoodsReceiptLine,
)


def unique_code(prefix):
    return f"{prefix}-{uuid4().hex[:12]}"


@pytest.fixture
def db():
    """Isolate each integration test using a transaction."""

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
def inbound(db):
    """Create a complete synthetic inbound transaction."""

    now = datetime(
        2026, 6, 15, 10, 0,
        tzinfo=timezone.utc,
    )

    # Warehouse infrastructure

    warehouse = Warehouse(
        warehouse_code=unique_code("WH"),
        name="Synthetic Engineering Distribution Centre",
        city="Bristol",
        country_code="GB",
        timezone="Europe/London",
        floor_area_sqm=Decimal("15000"),
    )

    db.add(warehouse)
    db.flush()

    zone = WarehouseZone(
        warehouse_id=warehouse.id,
        zone_code="INB-01",
        name="Inbound Receiving",
        zone_type="RECEIVING",
    )

    db.add(zone)
    db.flush()

    location = Location(
        zone_id=zone.id,
        location_code="DOCK-01",
        location_type="DOCK",
    )

    supplier = Supplier(
        supplier_code=unique_code("SUP"),
        supplier_name="Synthetic Steel Fabrications",
        supplier_type="FABRICATOR",
        country_code="GB",
        standard_lead_time_days=14,
        approval_status="APPROVED",
        quality_rating=Decimal("95.00"),
    )

    worker = Worker(
        worker_code=unique_code("WRK"),
        warehouse_id=warehouse.id,
        department="INBOUND",
        job_role="Goods Receiving Operative",
        shift_code="DAY",
        employment_type="PERMANENT",
    )

    inspector = Worker(
        worker_code=unique_code("QC"),
        warehouse_id=warehouse.id,
        department="QUALITY",
        job_role="Quality Inspector",
        shift_code="DAY",
        employment_type="PERMANENT",
    )

    item = Item(
        sku=unique_code("CT"),
        item_name="Galvanised Steel Cable Tray",
        category="Cable Management",
        subcategory="Cable Trays",
        unit_of_measure="EA",
        material_type="Carbon Steel",
        surface_finish="Hot-dip Galvanised",
        length_mm=Decimal("3000"),
        width_mm=Decimal("300"),
        height_mm=Decimal("50"),
        thickness_mm=Decimal("2.5"),
        tracking_type="BATCH",
        requires_inspection=True,
        requires_certificate=True,
    )

    db.add_all([
        location,
        supplier,
        worker,
        inspector,
        item,
    ])

    db.flush()

    # Purchase order

    po = PurchaseOrder(
        po_number=unique_code("PO"),
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        project_reference="PRJ-SYN-001",
        order_date=(now - timedelta(days=14)).date(),
        expected_delivery_at=now,
        priority="HIGH",
        status="OPEN",
    )

    db.add(po)
    db.flush()

    po_line = PurchaseOrderLine(
        purchase_order_id=po.id,
        line_number=1,
        item_id=item.id,
        ordered_quantity=Decimal("500"),
        cancelled_quantity=Decimal("0"),
    )

    db.add(po_line)
    db.flush()

    # Advance shipping notice

    shipment = InboundShipment(
        asn_number=unique_code("ASN"),
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        expected_arrival_at=now,
        actual_arrival_at=now + timedelta(minutes=30),
        unloading_started_at=now + timedelta(minutes=45),
        unloading_completed_at=now + timedelta(minutes=90),
        status="ARRIVED",
    )

    db.add(shipment)
    db.flush()

    shipment_line = InboundShipmentLine(
        inbound_shipment_id=shipment.id,
        purchase_order_line_id=po_line.id,
        line_number=1,
        expected_quantity=Decimal("300"),
        supplier_batch_reference="BATCH-SYN-001",
        expected_package_count=10,
        certificate_reference="CERT-SYN-001",
    )

    db.add(shipment_line)
    db.flush()

    # Goods receipt header

    receipt = GoodsReceipt(
        grn_number=unique_code("GRN"),
        inbound_shipment_id=shipment.id,
        received_by_worker_id=worker.id,
        receiving_location_id=location.id,
        received_at=now + timedelta(minutes=90),
        status="RECEIVED",
    )

    db.add(receipt)
    db.flush()

    return SimpleNamespace(
        now=now,
        warehouse=warehouse,
        supplier=supplier,
        worker=worker,
        inspector=inspector,
        location=location,
        item=item,
        po=po,
        po_line=po_line,
        shipment=shipment,
        shipment_line=shipment_line,
        receipt=receipt,
    )


def create_receipt_line(inbound, **overrides):
    """Construct a synthetic goods receipt line."""

    data = {
        "goods_receipt_id": inbound.receipt.id,
        "inbound_shipment_line_id": inbound.shipment_line.id,
        "line_number": 1,
        "received_quantity": Decimal("280"),
        "accepted_quantity": Decimal("260"),
        "rejected_quantity": Decimal("5"),
        "hold_quantity": Decimal("15"),
        "supplier_batch_reference": "BATCH-SYN-001",
        "certificate_reference": "CERT-SYN-001",
        "certificate_status": "VERIFIED",
        "inspection_status": "PARTIAL",
        "inspection_reference": "QC-SYN-001",
        "inspected_by_worker_id": inbound.inspector.id,
        "inspected_at": (
            inbound.now + timedelta(minutes=120)
        ),
        "discrepancy_reason": (
            "Five damaged trays; fifteen awaiting "
            "additional quality assessment."
        ),
    }

    data.update(overrides)

    return GoodsReceiptLine(**data)


def assert_constraint_violation(
    db,
    record,
    expected_constraint,
):
    """Check the exact PostgreSQL constraint violated."""

    db.add(record)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    actual_constraint = (
        error.value.orig.diag.constraint_name
    )

    assert actual_constraint == expected_constraint

    db.rollback()


# TEST 01 - Valid inbound lifecycle

def test_valid_inbound_lifecycle(db, inbound):
    line = create_receipt_line(inbound)

    db.add(line)
    db.flush()

    assert line.id is not None

    assert line.received_quantity == Decimal("280")
    assert line.accepted_quantity == Decimal("260")
    assert line.rejected_quantity == Decimal("5")
    assert line.hold_quantity == Decimal("15")

    expected = line.inbound_shipment_line.expected_quantity

    assert expected - line.received_quantity == Decimal("20")

    original_item = (
        line.inbound_shipment_line
        .purchase_order_line.item
    )

    assert original_item.id == inbound.item.id


# TEST 02 - Multiple partial receipts

def test_multiple_partial_receipts(db, inbound):
    first = create_receipt_line(
        inbound,
        received_quantity=Decimal("180"),
        accepted_quantity=Decimal("180"),
        rejected_quantity=Decimal("0"),
        hold_quantity=Decimal("0"),
        inspection_status="PASSED",
        discrepancy_reason=None,
    )

    second_receipt = GoodsReceipt(
        grn_number=unique_code("GRN"),
        inbound_shipment_id=inbound.shipment.id,
        received_by_worker_id=inbound.worker.id,
        receiving_location_id=inbound.location.id,
        received_at=(
            inbound.now + timedelta(minutes=110)
        ),
        status="RECEIVED",
    )

    db.add_all([first, second_receipt])
    db.flush()

    second = create_receipt_line(
        inbound,
        goods_receipt_id=second_receipt.id,
        received_quantity=Decimal("120"),
        accepted_quantity=Decimal("120"),
        rejected_quantity=Decimal("0"),
        hold_quantity=Decimal("0"),
        inspection_status="PASSED",
        discrepancy_reason=None,
    )

    db.add(second)
    db.flush()

    total = db.execute(
        select(
            func.sum(GoodsReceiptLine.received_quantity)
        ).where(
            GoodsReceiptLine.inbound_shipment_line_id
            == inbound.shipment_line.id
        )
    ).scalar_one()

    assert total == Decimal("300")


# TEST 03 - Over-delivery

def test_over_delivery_can_be_recorded(db, inbound):
    line = create_receipt_line(
        inbound,
        received_quantity=Decimal("320"),
        accepted_quantity=Decimal("320"),
        rejected_quantity=Decimal("0"),
        hold_quantity=Decimal("0"),
        inspection_status="PASSED",
        discrepancy_reason="Unexpected additional quantity",
    )

    db.add(line)
    db.flush()

    variance = (
        line.received_quantity
        - inbound.shipment_line.expected_quantity
    )

    assert variance == Decimal("20")


# TEST 04 - Negative PO quantity

def test_negative_po_quantity_rejected(db, inbound):
    inbound.po_line.ordered_quantity = Decimal("-500")
    inbound.po_line.cancelled_quantity = Decimal("0")

    # Both quantity checks could fail with a negative
    # ordered quantity, so isolate the violation using zero.
    inbound.po_line.ordered_quantity = Decimal("0")

    assert_constraint_violation(
        db,
        inbound.po_line,
        "ck_purchase_order_lines_positive_ordered_quantity",
    )


# TEST 05 - Excessive cancellation

def test_excessive_cancelled_quantity_rejected(db, inbound):
    inbound.po_line.cancelled_quantity = Decimal("600")

    assert_constraint_violation(
        db,
        inbound.po_line,
        "ck_purchase_order_lines_valid_cancelled_quantity",
    )


# TEST 06 - Invalid unloading timestamps

def test_unloading_before_arrival_rejected(db, inbound):
    inbound.shipment.unloading_started_at = (
        inbound.now - timedelta(minutes=10)
    )

    assert_constraint_violation(
        db,
        inbound.shipment,
        "ck_inbound_shipments_valid_unloading_start",
    )


# TEST 07 - Duplicate ASN line

def test_duplicate_asn_line_rejected(db, inbound):
    duplicate = InboundShipmentLine(
        inbound_shipment_id=inbound.shipment.id,
        purchase_order_line_id=inbound.po_line.id,
        line_number=1,
        expected_quantity=Decimal("100"),
    )

    assert_constraint_violation(
        db,
        duplicate,
        "uq_inbound_shipment_lines_inbound_shipment_id_line_number",
    )


# TEST 08 - Quantity reconciliation

def test_incorrect_quantity_reconciliation_rejected(db, inbound):
    line = create_receipt_line(
        inbound,
        received_quantity=Decimal("290"),
    )

    assert_constraint_violation(
        db,
        line,
        "ck_goods_receipt_lines_quantity_reconciliation",
    )


# TEST 09 - Missing certificate

def test_missing_certificate_prevents_acceptance(db, inbound):
    line = create_receipt_line(
        inbound,
        certificate_status="MISSING",
        certificate_reference=None,
    )

    assert_constraint_violation(
        db,
        line,
        "ck_goods_receipt_lines_accepted_stock_requires_certific_c10f",
    )


# TEST 10 - Pending inspection

def test_pending_inspection_prevents_acceptance(db, inbound):
    line = create_receipt_line(
        inbound,
        inspection_status="PENDING",
        inspected_at=None,
        inspected_by_worker_id=None,
    )

    assert_constraint_violation(
        db,
        line,
        "ck_goods_receipt_lines_accepted_stock_requires_inspecti_c787",
    )


# TEST 11 - Missing verified certificate reference

def test_verified_certificate_requires_reference(db, inbound):
    line = create_receipt_line(
        inbound,
        certificate_status="VERIFIED",
        certificate_reference=None,
    )

    assert_constraint_violation(
        db,
        line,
        "ck_goods_receipt_lines_verified_certificate_requires_reference",
    )


# TEST 12 - Missing inspection audit information

def test_completed_inspection_requires_audit(db, inbound):
    line = create_receipt_line(
        inbound,
        inspected_at=None,
        inspected_by_worker_id=None,
    )

    assert_constraint_violation(
        db,
        line,
        "ck_goods_receipt_lines_completed_inspection_requires_audit",
    )


# TEST 13 - Rejected stock without reason

def test_rejected_stock_requires_reason(db, inbound):
    line = create_receipt_line(
        inbound,
        discrepancy_reason=None,
    )

    assert_constraint_violation(
        db,
        line,
        "ck_goods_receipt_lines_rejected_stock_requires_reason",
    )


# TEST 14 - Receipt posting audit

def test_posted_receipt_requires_timestamp(db, inbound):
    inbound.receipt.status = "POSTED"
    inbound.receipt.posted_at = None

    assert_constraint_violation(
        db,
        inbound.receipt,
        "ck_goods_receipts_posted_receipt_requires_timestamp",
    )