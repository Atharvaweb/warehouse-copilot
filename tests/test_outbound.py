from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from test_inventory import (
    db,
    stock,
    unique_code,
    assert_constraint_violation,
    create_movement,
)

from backend.app.models import (
    Customer,
    CallOff,
    CallOffLine,
    StockReservation,
    PickingTask,
    OutboundShipment,
    OutboundShipmentLine,
    DeliveryConfirmation,
)


@pytest.fixture
def outbound(db, stock):
    """Create a synthetic outbound fulfilment scenario."""

    now = stock.now

    customer = Customer(
        customer_code=unique_code("CUS"),
        customer_name="Synthetic Electrical Installation",
        customer_type="INSTALLATION_TEAM",
        delivery_region="South West",
        country_code="GB",
        project_reference="PRJ-SYN-001",
    )

    db.add(customer)
    db.flush()

    call_off = CallOff(
        call_off_number=unique_code("CO"),
        customer_id=customer.id,
        warehouse_id=stock.warehouse.id,
        project_reference="PRJ-SYN-001",
        work_package_reference="WP-SYN-ELECTRICAL",
        delivery_destination="Building A Level 03",
        requested_at=now,
        required_delivery_at=now + timedelta(hours=12),
        planned_dispatch_at=now + timedelta(hours=8),
        priority="HIGH",
        status="OPEN",
        coordinator_worker_id=stock.worker.id,
    )

    db.add(call_off)
    db.flush()

    line = CallOffLine(
        call_off_id=call_off.id,
        line_number=1,
        item_id=stock.item.id,
        requested_quantity=Decimal("200"),
        installation_reference="INSTALL-SYN-001",
    )

    db.add(line)
    db.flush()

    reservation = StockReservation(
        reservation_reference=unique_code("RES"),
        call_off_line_id=line.id,
        inventory_id=stock.source.id,
        reserved_quantity=Decimal("150"),
        reserved_at=now + timedelta(minutes=30),
        expires_at=now + timedelta(hours=10),
        reserved_by_worker_id=stock.worker.id,
    )

    db.add(reservation)
    db.flush()

    task = PickingTask(
        task_reference=unique_code("PICK"),
        reservation_id=reservation.id,
        destination_location_id=(
            stock.destination_location.id
        ),
        assigned_worker_id=stock.worker.id,
        required_quantity=Decimal("150"),
        priority="HIGH",
        status="ASSIGNED",
        scheduled_start_at=now + timedelta(hours=1),
        due_at=now + timedelta(hours=5),
    )

    db.add(task)
    db.flush()

    shipment = OutboundShipment(
        shipment_number=unique_code("SHP"),
        warehouse_id=stock.warehouse.id,
        delivery_destination="Building A Level 03",
        carrier_name="Synthetic Logistics",
        vehicle_registration="SYN-TRUCK-01",
        planned_dispatch_at=now + timedelta(hours=8),
        expected_delivery_at=now + timedelta(hours=10),
        status="PLANNED",
    )

    db.add(shipment)
    db.flush()

    shipment_line = OutboundShipmentLine(
        outbound_shipment_id=shipment.id,
        picking_task_id=task.id,
        line_number=1,
        staging_inventory_id=stock.destination.id,
        planned_quantity=Decimal("100"),
    )

    db.add(shipment_line)
    db.flush()

    return SimpleNamespace(
        now=now,
        customer=customer,
        call_off=call_off,
        line=line,
        reservation=reservation,
        task=task,
        shipment=shipment,
        shipment_line=shipment_line,
    )


@pytest.fixture
def dispatched(db, stock, outbound):
    """Prepare consistent synthetic dispatch records."""

    now = outbound.now

    outbound.reservation.consumed_quantity = Decimal("150")
    outbound.reservation.status = "CONSUMED"
    outbound.reservation.closed_at = (
        now + timedelta(hours=3)
    )

    outbound.task.picked_quantity = Decimal("150")
    outbound.task.status = "COMPLETED"
    outbound.task.started_at = now + timedelta(hours=1)
    outbound.task.completed_at = now + timedelta(hours=3)

    pick_movement = create_movement(
        stock,
        movement_type="PICK",
        quantity=Decimal("150"),
        performed_at=now + timedelta(hours=3),
        reference_type="PICKING_TASK",
        reference_number=outbound.task.task_reference,
    )

    stock.source.on_hand_quantity -= Decimal("150")
    stock.destination.on_hand_quantity += Decimal("150")

    db.add(pick_movement)
    db.flush()

    dispatch_movement = create_movement(
        stock,
        movement_type="DISPATCH",
        source_inventory_id=stock.destination.id,
        destination_inventory_id=None,
        quantity=Decimal("100"),
        performed_at=now + timedelta(hours=8),
        reference_type="OUTBOUND_SHIPMENT",
        reference_number=outbound.shipment.shipment_number,
    )

    db.add(dispatch_movement)
    db.flush()

    stock.destination.on_hand_quantity -= Decimal("100")

    outbound.shipment_line.dispatched_quantity = (
        Decimal("100")
    )

    outbound.shipment_line.dispatch_movement_id = (
        dispatch_movement.id
    )

    outbound.shipment.status = "DISPATCHED"
    outbound.shipment.actual_dispatch_at = (
        now + timedelta(hours=8)
    )
    outbound.shipment.dispatched_by_worker_id = (
        stock.worker.id
    )

    outbound.call_off.status = "PARTIALLY_DISPATCHED"
    outbound.line.status = "PARTIALLY_DISPATCHED"

    db.flush()

    return SimpleNamespace(
        outbound=outbound,
        movement=dispatch_movement,
    )


def create_delivery(stock, dispatched, **overrides):
    """Construct a synthetic delivery confirmation."""

    data = {
        "confirmation_reference": unique_code("DEL"),
        "outbound_shipment_line_id": (
            dispatched.outbound.shipment_line.id
        ),
        "delivered_quantity": Decimal("100"),
        "accepted_quantity": Decimal("100"),
        "rejected_quantity": Decimal("0"),
        "delivery_status": "ACCEPTED",
        "delivered_at": (
            dispatched.outbound.now
            + timedelta(hours=10)
        ),
        "recipient_reference": "TEAM-SYN-001",
        "proof_of_delivery_reference": (
            unique_code("POD")
        ),
        "recorded_by_worker_id": stock.worker.id,
    }

    data.update(overrides)

    return DeliveryConfirmation(**data)


# TEST 01 - Valid outbound fulfilment

def test_valid_outbound_fulfilment(
    db, stock, dispatched
):
    delivery = create_delivery(stock, dispatched)

    db.add(delivery)
    db.flush()

    outbound = dispatched.outbound

    assert delivery.id is not None
    assert outbound.line.net_requested_quantity == Decimal("200")
    assert outbound.reservation.outstanding_quantity == Decimal("0")
    assert outbound.task.completion_percentage == 100.0
    assert delivery.acceptance_percentage == 100.0

    assert (
        delivery.shipment_line
        .picking_task
        .reservation
        .call_off_line
        .call_off.id
        == outbound.call_off.id
    )


# TEST 02 - Invalid delivery deadline

def test_invalid_call_off_deadline_rejected(
    db, outbound
):
    outbound.call_off.required_delivery_at = (
        outbound.now - timedelta(hours=1)
    )

    outbound.call_off.planned_dispatch_at = None

    assert_constraint_violation(
        db,
        outbound.call_off,
        "ck_call_offs_valid_delivery_deadline",
    )


# TEST 03 - Duplicate call-off number

def test_duplicate_call_off_number_rejected(
    db, stock, outbound
):
    duplicate = CallOff(
        call_off_number=outbound.call_off.call_off_number,
        customer_id=outbound.customer.id,
        warehouse_id=stock.warehouse.id,
        project_reference="PRJ-SYN-001",
        work_package_reference="WP-SYN-002",
        delivery_destination="Building B",
        requested_at=outbound.now,
        required_delivery_at=(
            outbound.now + timedelta(hours=12)
        ),
    )

    assert_constraint_violation(
        db,
        duplicate,
        "uq_call_offs_call_off_number",
    )


# TEST 04 - Excessive cancelled quantity

def test_excessive_cancelled_quantity_rejected(
    db, outbound
):
    outbound.line.cancelled_quantity = Decimal("250")

    assert_constraint_violation(
        db,
        outbound.line,
        "ck_call_off_lines_valid_cancelled_quantity",
    )


# TEST 05 - Duplicate call-off line number

def test_duplicate_call_off_line_rejected(
    db, stock, outbound
):
    duplicate = CallOffLine(
        call_off_id=outbound.call_off.id,
        line_number=1,
        item_id=stock.item.id,
        requested_quantity=Decimal("50"),
    )

    assert_constraint_violation(
        db,
        duplicate,
        "uq_call_off_lines_call_off_id_line_number",
    )


# TEST 06 - Invalid reservation quantity

def test_zero_reservation_quantity_rejected(
    db, outbound
):
    outbound.reservation.reserved_quantity = Decimal("0")

    outbound.reservation.status = "RELEASED"
    outbound.reservation.closed_at = outbound.now

    # Use a new reservation to isolate the quantity rule.
    db.refresh(outbound.reservation)

    reservation = StockReservation(
        reservation_reference=unique_code("RES"),
        call_off_line_id=outbound.line.id,
        inventory_id=outbound.reservation.inventory_id,
        reserved_quantity=Decimal("0"),
        reserved_at=outbound.now,
        reserved_by_worker_id=(
            outbound.reservation.reserved_by_worker_id
        ),
    )

    # Zero quantity violates more than one check,
    # so verify the PostgreSQL CHECK violation code.
    from sqlalchemy.exc import IntegrityError

    db.add(reservation)

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert error.value.orig.sqlstate == "23514"

    db.rollback()


# TEST 07 - Excessive reservation consumption

def test_excessive_reservation_consumption_rejected(
    db, outbound
):
    outbound.reservation.consumed_quantity = (
        Decimal("160")
    )

    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError) as error:
        db.flush()

    assert error.value.orig.sqlstate == "23514"

    db.rollback()


# TEST 08 - Reservation release without reason

def test_reservation_release_requires_reason(
    db, outbound
):
    outbound.reservation.released_quantity = (
        Decimal("20")
    )
    outbound.reservation.release_reason = None

    assert_constraint_violation(
        db,
        outbound.reservation,
        "ck_stock_reservations_release_requires_reason",
    )


# TEST 09 - Closed reservation requires timestamp

def test_closed_reservation_requires_timestamp(
    db, outbound
):
    outbound.reservation.status = "CONSUMED"
    outbound.reservation.consumed_quantity = Decimal("150")
    outbound.reservation.closed_at = None

    assert_constraint_violation(
        db,
        outbound.reservation,
        "ck_stock_reservations_closed_requires_timestamp",
    )


# TEST 10 - Valid partial reservation consumption

def test_partial_reservation_consumption(
    db, outbound
):
    outbound.reservation.consumed_quantity = Decimal("50")
    outbound.reservation.released_quantity = Decimal("20")
    outbound.reservation.release_reason = "Demand reduced"

    outbound.reservation.status = "PARTIALLY_CONSUMED"

    db.flush()

    assert (
        outbound.reservation.outstanding_quantity
        == Decimal("80")
    )


# TEST 11 - Picking exceeds required quantity

def test_excessive_picking_quantity_rejected(
    db, outbound
):
    outbound.task.picked_quantity = Decimal("160")

    assert_constraint_violation(
        db,
        outbound.task,
        "ck_picking_tasks_valid_picked_quantity",
    )


# TEST 12 - Assigned picking task requires worker

def test_assigned_task_requires_worker(
    db, outbound
):
    outbound.task.assigned_worker_id = None

    assert_constraint_violation(
        db,
        outbound.task,
        "ck_picking_tasks_assigned_task_requires_worker",
    )


# TEST 13 - Completed picking requires full quantity

def test_incomplete_picking_cannot_be_completed(
    db, outbound
):
    outbound.task.status = "COMPLETED"
    outbound.task.picked_quantity = Decimal("100")
    outbound.task.started_at = (
        outbound.now + timedelta(hours=1)
    )
    outbound.task.completed_at = (
        outbound.now + timedelta(hours=2)
    )

    assert_constraint_violation(
        db,
        outbound.task,
        "ck_picking_tasks_valid_completed_task",
    )


# TEST 14 - Blocked picking requires reason

def test_blocked_task_requires_reason(
    db, outbound
):
    outbound.task.status = "BLOCKED"
    outbound.task.exception_reason = None

    assert_constraint_violation(
        db,
        outbound.task,
        "ck_picking_tasks_exception_requires_reason",
    )


# TEST 15 - Invalid picking deadline

def test_invalid_picking_deadline_rejected(
    db, outbound
):
    outbound.task.due_at = outbound.now

    assert_constraint_violation(
        db,
        outbound.task,
        "ck_picking_tasks_valid_task_deadline",
    )


# TEST 16 - Dispatched shipment requires audit

def test_dispatched_shipment_requires_audit(
    db, outbound
):
    outbound.shipment.status = "DISPATCHED"

    assert_constraint_violation(
        db,
        outbound.shipment,
        "ck_outbound_shipments_dispatched_requires_audit",
    )


# TEST 17 - Dispatch requires movement reference

def test_dispatch_requires_movement_reference(
    db, outbound
):
    outbound.shipment_line.dispatched_quantity = (
        Decimal("50")
    )

    assert_constraint_violation(
        db,
        outbound.shipment_line,
        "ck_outbound_shipment_lines_valid_dispatch_movement_reference",
    )


# TEST 18 - Excessive dispatched quantity

def test_excessive_dispatched_quantity_rejected(
    db, dispatched
):
    line = dispatched.outbound.shipment_line

    line.dispatched_quantity = Decimal("150")

    assert_constraint_violation(
        db,
        line,
        "ck_outbound_shipment_lines_valid_dispatched_quantity",
    )


# TEST 19 - Duplicate dispatch movement

def test_duplicate_dispatch_movement_rejected(
    db, stock, dispatched
):
    outbound = dispatched.outbound

    duplicate = OutboundShipmentLine(
        outbound_shipment_id=outbound.shipment.id,
        picking_task_id=outbound.task.id,
        line_number=2,
        staging_inventory_id=stock.destination.id,
        planned_quantity=Decimal("100"),
        dispatched_quantity=Decimal("100"),
        dispatch_movement_id=dispatched.movement.id,
    )

    assert_constraint_violation(
        db,
        duplicate,
        "uq_outbound_shipment_lines_dispatch_movement_id",
    )


# TEST 20 - Delivery quantity reconciliation

def test_invalid_delivery_reconciliation(
    db, stock, dispatched
):
    delivery = create_delivery(
        stock,
        dispatched,
        delivered_quantity=Decimal("100"),
        accepted_quantity=Decimal("60"),
        rejected_quantity=Decimal("20"),
        delivery_status="PARTIALLY_ACCEPTED",
        exception_reason="Synthetic quality rejection",
    )

    assert_constraint_violation(
        db,
        delivery,
        "ck_delivery_confirmations_quantity_reconciliation",
    )


# TEST 21 - Accepted delivery requires proof

def test_accepted_delivery_requires_proof(
    db, stock, dispatched
):
    delivery = create_delivery(
        stock,
        dispatched,
        proof_of_delivery_reference=None,
    )

    assert_constraint_violation(
        db,
        delivery,
        "ck_delivery_confirmations_acceptance_requires_proof",
    )


# TEST 22 - Failed delivery requires explanation

def test_failed_delivery_requires_reason(
    db, stock, dispatched
):
    delivery = create_delivery(
        stock,
        dispatched,
        delivered_quantity=Decimal("0"),
        accepted_quantity=Decimal("0"),
        rejected_quantity=Decimal("0"),
        delivery_status="FAILED",
        recipient_reference=None,
        proof_of_delivery_reference=None,
        exception_reason=None,
    )

    assert_constraint_violation(
        db,
        delivery,
        "ck_delivery_confirmations_delivery_exception_requires_reason",
    )


# TEST 23 - Valid partial delivery acceptance

def test_valid_partial_delivery_acceptance(
    db, stock, dispatched
):
    delivery = create_delivery(
        stock,
        dispatched,
        delivered_quantity=Decimal("100"),
        accepted_quantity=Decimal("90"),
        rejected_quantity=Decimal("10"),
        delivery_status="PARTIALLY_ACCEPTED",
        exception_reason="Damaged cable tray sections",
    )

    db.add(delivery)
    db.flush()

    assert delivery.id is not None
    assert delivery.acceptance_percentage == 90.0


# TEST 24 - Multiple delivery confirmations

def test_multiple_delivery_confirmations(
    db, stock, dispatched
):
    first = create_delivery(
        stock,
        dispatched,
        delivered_quantity=Decimal("60"),
        accepted_quantity=Decimal("60"),
    )

    second = create_delivery(
        stock,
        dispatched,
        delivered_quantity=Decimal("40"),
        accepted_quantity=Decimal("40"),
        delivered_at=(
            dispatched.outbound.now
            + timedelta(hours=11)
        ),
    )

    db.add_all([first, second])
    db.flush()

    assert first.id != second.id

    assert (
        first.accepted_quantity
        + second.accepted_quantity
        == Decimal("100")
    )

    assert (
        first.outbound_shipment_line_id
        == second.outbound_shipment_line_id
    )