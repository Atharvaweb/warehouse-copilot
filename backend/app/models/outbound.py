from __future__ import annotations
from backend.app.models.inventory import Inventory, StockMovement
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import (
    PrimaryKeyMixin,
    TimestampMixin,
)
from backend.app.models.item import Item
from backend.app.models.partners import Customer, Worker
from backend.app.models.warehouse import Warehouse, Location

class CallOff(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Material request for a construction work package."""

    __tablename__ = "call_offs"

    __table_args__ = (
        CheckConstraint(
            "length(trim(call_off_number)) > 0",
            name="nonempty_call_off_number",
        ),
        CheckConstraint(
            "length(trim(work_package_reference)) > 0",
            name="nonempty_work_package",
        ),
        CheckConstraint(
            "length(trim(delivery_destination)) > 0",
            name="nonempty_delivery_destination",
        ),
        CheckConstraint(
            "priority IN "
            "('LOW', 'NORMAL', 'HIGH', 'CRITICAL')",
            name="valid_priority",
        ),
        CheckConstraint(
            "status IN ("
            "'DRAFT', 'OPEN', 'PARTIALLY_ALLOCATED', "
            "'ALLOCATED', 'PICKING', 'PICKED', "
            "'PARTIALLY_DISPATCHED', 'DISPATCHED', "
            "'DELIVERED', 'CLOSED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "required_delivery_at >= requested_at",
            name="valid_delivery_deadline",
        ),
        CheckConstraint(
            "planned_dispatch_at IS NULL OR "
            "(planned_dispatch_at >= requested_at "
            "AND planned_dispatch_at <= required_delivery_at)",
            name="valid_dispatch_schedule",
        ),
        Index(
            "ix_call_offs_warehouse_status",
            "warehouse_id",
            "status",
        ),
        Index(
            "ix_call_offs_status_deadline",
            "status",
            "required_delivery_at",
        ),
        Index(
            "ix_call_offs_customer_requested",
            "customer_id",
            "requested_at",
        ),
        Index(
            "ix_call_offs_work_package",
            "work_package_reference",
        ),
    )

    call_off_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey(
            "customers.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey(
            "warehouses.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    project_reference: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    work_package_reference: Mapped[str] = (
        mapped_column(
            String(100),
            nullable=False,
        )
    )

    delivery_destination: Mapped[str] = (
        mapped_column(
            String(200),
            nullable=False,
        )
    )

    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    required_delivery_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
        )
    )

    planned_dispatch_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="NORMAL",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="DRAFT",
    )

    coordinator_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id",
                ondelete="RESTRICT",
            )
        )
    )

    external_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    notes: Mapped[str | None] = mapped_column(Text)

    customer: Mapped[Customer] = relationship()

    warehouse: Mapped[Warehouse] = relationship()

    coordinator: Mapped[Worker | None] = relationship()

    lines: Mapped[list[CallOffLine]] = relationship(
        back_populates="call_off",
        passive_deletes="all",
    )


class CallOffLine(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Individual engineering material requirement."""

    __tablename__ = "call_off_lines"

    __table_args__ = (
        UniqueConstraint(
            "call_off_id",
            "line_number",
        ),
        CheckConstraint(
            "line_number > 0",
            name="positive_line_number",
        ),
        CheckConstraint(
            "requested_quantity > 0",
            name="positive_requested_quantity",
        ),
        CheckConstraint(
            "cancelled_quantity >= 0",
            name="nonnegative_cancelled_quantity",
        ),
        CheckConstraint(
            "cancelled_quantity <= requested_quantity",
            name="valid_cancelled_quantity",
        ),
        CheckConstraint(
            "status IN ("
            "'OPEN', 'PARTIALLY_ALLOCATED', "
            "'ALLOCATED', 'PICKING', 'PICKED', "
            "'PARTIALLY_DISPATCHED', 'DISPATCHED', "
            "'DELIVERED', 'CLOSED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        Index(
            "ix_call_off_lines_item_status",
            "item_id",
            "status",
        ),
    )

    call_off_id: Mapped[int] = mapped_column(
        ForeignKey(
            "call_offs.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    item_id: Mapped[int] = mapped_column(
        ForeignKey(
            "items.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    requested_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
        )
    )

    cancelled_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
            server_default="0",
        )
    )

    required_delivery_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    installation_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="OPEN",
    )

    notes: Mapped[str | None] = mapped_column(Text)

    call_off: Mapped[CallOff] = relationship(
        back_populates="lines"
    )

    item: Mapped[Item] = relationship()

    @property
    def net_requested_quantity(self) -> Decimal:
        """Requested quantity after cancellations."""

        return (
            self.requested_quantity
            - self.cancelled_quantity
        )

class StockReservation(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Allocation of physical inventory to a call-off line."""

    __tablename__ = "stock_reservations"

    __table_args__ = (
        CheckConstraint(
            "length(trim(reservation_reference)) > 0",
            name="nonempty_reservation_reference",
        ),
        CheckConstraint(
            "reserved_quantity > 0",
            name="positive_reserved_quantity",
        ),
        CheckConstraint(
            "consumed_quantity >= 0",
            name="nonnegative_consumed_quantity",
        ),
        CheckConstraint(
            "released_quantity >= 0",
            name="nonnegative_released_quantity",
        ),
        CheckConstraint(
            "consumed_quantity + released_quantity "
            "<= reserved_quantity",
            name="valid_quantity_reconciliation",
        ),
        CheckConstraint(
            "status IN ("
            "'ACTIVE', 'PARTIALLY_CONSUMED', "
            "'CONSUMED', 'RELEASED', "
            "'EXPIRED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "expires_at IS NULL OR "
            "expires_at > reserved_at",
            name="valid_expiry_timestamp",
        ),
        CheckConstraint(
            "closed_at IS NULL OR "
            "closed_at >= reserved_at",
            name="valid_closure_timestamp",
        ),
        CheckConstraint(
            "status <> 'ACTIVE' OR "
            "(consumed_quantity = 0 AND "
            "released_quantity < reserved_quantity "
            "AND closed_at IS NULL)",
            name="valid_active_reservation",
        ),
        CheckConstraint(
            "status <> 'PARTIALLY_CONSUMED' OR "
            "(consumed_quantity > 0 AND "
            "consumed_quantity + released_quantity "
            "< reserved_quantity AND "
            "closed_at IS NULL)",
            name="valid_partial_consumption",
        ),
        CheckConstraint(
            "status <> 'CONSUMED' OR "
            "(consumed_quantity = reserved_quantity "
            "AND released_quantity = 0)",
            name="valid_full_consumption",
        ),
        CheckConstraint(
            "status NOT IN "
            "('RELEASED', 'EXPIRED', 'CANCELLED') OR "
            "(released_quantity > 0 AND "
            "consumed_quantity + released_quantity "
            "= reserved_quantity)",
            name="valid_closed_quantities",
        ),
        CheckConstraint(
            "status NOT IN "
            "('CONSUMED', 'RELEASED', "
            "'EXPIRED', 'CANCELLED') OR "
            "closed_at IS NOT NULL",
            name="closed_requires_timestamp",
        ),
        CheckConstraint(
            "released_quantity = 0 OR "
            "(release_reason IS NOT NULL AND "
            "length(trim(release_reason)) > 0)",
            name="release_requires_reason",
        ),
        Index(
            "ix_stock_reservations_inventory_status",
            "inventory_id",
            "status",
        ),
        Index(
            "ix_stock_reservations_call_off_status",
            "call_off_line_id",
            "status",
        ),
        Index(
            "ix_stock_reservations_expiry",
            "expires_at",
        ),
    )

    reservation_reference: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    call_off_line_id: Mapped[int] = mapped_column(
        ForeignKey(
            "call_off_lines.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    inventory_id: Mapped[int] = mapped_column(
        ForeignKey(
            "inventory.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    reserved_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )

    consumed_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        server_default="0",
    )

    released_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        server_default="0",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="ACTIVE",
    )

    reserved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    expires_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    closed_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    reserved_by_worker_id: Mapped[int] = mapped_column(
        ForeignKey(
            "workers.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    release_reason: Mapped[str | None] = (
        mapped_column(Text)
    )

    notes: Mapped[str | None] = mapped_column(Text)

    call_off_line: Mapped[CallOffLine] = relationship()

    inventory: Mapped[Inventory] = relationship()

    reserved_by: Mapped[Worker] = relationship()

    @property
    def outstanding_quantity(self) -> Decimal:
        """Quantity still reserved against inventory."""

        return (
            self.reserved_quantity
            - self.consumed_quantity
            - self.released_quantity
        )

class PickingTask(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Operational task for picking reserved materials."""

    __tablename__ = "picking_tasks"

    __table_args__ = (
        CheckConstraint(
            "length(trim(task_reference)) > 0",
            name="nonempty_task_reference",
        ),
        CheckConstraint(
            "required_quantity > 0",
            name="positive_required_quantity",
        ),
        CheckConstraint(
            "picked_quantity >= 0",
            name="nonnegative_picked_quantity",
        ),
        CheckConstraint(
            "picked_quantity <= required_quantity",
            name="valid_picked_quantity",
        ),
        CheckConstraint(
            "priority IN "
            "('LOW', 'NORMAL', 'HIGH', 'CRITICAL')",
            name="valid_priority",
        ),
        CheckConstraint(
            "status IN ("
            "'PENDING', 'ASSIGNED', 'IN_PROGRESS', "
            "'COMPLETED', 'BLOCKED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "due_at >= scheduled_start_at",
            name="valid_task_deadline",
        ),
        CheckConstraint(
            "completed_at IS NULL OR "
            "(started_at IS NOT NULL AND "
            "completed_at >= started_at)",
            name="valid_completion_timestamp",
        ),
        CheckConstraint(
            "status NOT IN "
            "('ASSIGNED', 'IN_PROGRESS', 'COMPLETED') OR "
            "assigned_worker_id IS NOT NULL",
            name="assigned_task_requires_worker",
        ),
        CheckConstraint(
            "status NOT IN "
            "('IN_PROGRESS', 'COMPLETED') OR "
            "started_at IS NOT NULL",
            name="started_task_requires_timestamp",
        ),
        CheckConstraint(
            "status <> 'COMPLETED' OR "
            "(completed_at IS NOT NULL AND "
            "picked_quantity = required_quantity)",
            name="valid_completed_task",
        ),
        CheckConstraint(
            "status = 'COMPLETED' OR "
            "completed_at IS NULL",
            name="valid_completion_status",
        ),
        CheckConstraint(
            "status NOT IN ('BLOCKED', 'CANCELLED') OR "
            "(exception_reason IS NOT NULL AND "
            "length(trim(exception_reason)) > 0)",
            name="exception_requires_reason",
        ),
        Index(
            "ix_picking_tasks_worker_status",
            "assigned_worker_id",
            "status",
        ),
        Index(
            "ix_picking_tasks_status_due",
            "status",
            "due_at",
        ),
        Index(
            "ix_picking_tasks_reservation",
            "reservation_id",
        ),
        Index(
            "ix_picking_tasks_priority_status",
            "priority",
            "status",
        ),
    )

    task_reference: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    reservation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "stock_reservations.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    destination_location_id: Mapped[int] = (
        mapped_column(
            ForeignKey(
                "locations.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        )
    )

    assigned_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id",
                ondelete="RESTRICT",
            )
        )
    )

    required_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
        )
    )

    picked_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
            server_default="0",
        )
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="NORMAL",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="PENDING",
    )

    scheduled_start_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
        )
    )

    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    started_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    completed_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    exception_reason: Mapped[str | None] = (
        mapped_column(Text)
    )

    notes: Mapped[str | None] = mapped_column(Text)

    reservation: Mapped[StockReservation] = (
        relationship()
    )

    destination_location: Mapped[Location] = (
        relationship()
    )

    assigned_worker: Mapped[Worker | None] = (
        relationship()
    )

    @property
    def outstanding_quantity(self) -> Decimal:
        """Quantity remaining to be picked."""

        return (
            self.required_quantity
            - self.picked_quantity
        )

    @property
    def completion_percentage(self) -> float:
        """Percentage of required material picked."""

        if not self.required_quantity:
            return 0.0

        return float(
            self.picked_quantity
            / self.required_quantity
            * 100
        )

class OutboundShipment(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Outbound transportation of engineering materials."""

    __tablename__ = "outbound_shipments"

    __table_args__ = (
        CheckConstraint(
            "length(trim(shipment_number)) > 0",
            name="nonempty_shipment_number",
        ),
        CheckConstraint(
            "length(trim(delivery_destination)) > 0",
            name="nonempty_delivery_destination",
        ),
        CheckConstraint(
            "status IN ("
            "'PLANNED', 'LOADING', 'READY', "
            "'DISPATCHED', 'IN_TRANSIT', "
            "'DELIVERED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "expected_delivery_at >= planned_dispatch_at",
            name="valid_delivery_schedule",
        ),
        CheckConstraint(
            "status NOT IN "
            "('DISPATCHED', 'IN_TRANSIT', 'DELIVERED') OR "
            "(actual_dispatch_at IS NOT NULL AND "
            "dispatched_by_worker_id IS NOT NULL)",
            name="dispatched_requires_audit",
        ),
        CheckConstraint(
            "status NOT IN "
            "('PLANNED', 'LOADING', 'READY', 'CANCELLED') OR "
            "actual_dispatch_at IS NULL",
            name="valid_dispatch_status",
        ),
        Index(
            "ix_outbound_shipments_warehouse_status",
            "warehouse_id",
            "status",
        ),
        Index(
            "ix_outbound_shipments_status_schedule",
            "status",
            "planned_dispatch_at",
        ),
        Index(
            "ix_outbound_shipments_actual_dispatch",
            "actual_dispatch_at",
        ),
        Index(
            "ix_outbound_shipments_expected_delivery",
            "expected_delivery_at",
        ),
    )

    shipment_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey(
            "warehouses.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    delivery_destination: Mapped[str] = (
        mapped_column(
            String(200),
            nullable=False,
        )
    )

    carrier_name: Mapped[str | None] = (
        mapped_column(String(150))
    )

    vehicle_registration: Mapped[str | None] = (
        mapped_column(String(20))
    )

    tracking_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    planned_dispatch_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
        )
    )

    actual_dispatch_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    expected_delivery_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
        )
    )

    dispatched_by_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id",
                ondelete="RESTRICT",
            )
        )
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="PLANNED",
    )

    notes: Mapped[str | None] = mapped_column(Text)

    warehouse: Mapped[Warehouse] = relationship()

    dispatched_by: Mapped[Worker | None] = (
        relationship()
    )

    lines: Mapped[list[OutboundShipmentLine]] = (
        relationship(
            back_populates="shipment",
            passive_deletes="all",
        )
    )

    @property
    def dispatch_delay_minutes(self) -> float | None:
        """Actual departure compared with planned departure."""

        if self.actual_dispatch_at is None:
            return None

        return (
            self.actual_dispatch_at
            - self.planned_dispatch_at
        ).total_seconds() / 60


class OutboundShipmentLine(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Engineering material dispatched against a picking task."""

    __tablename__ = "outbound_shipment_lines"

    __table_args__ = (
        UniqueConstraint(
            "outbound_shipment_id",
            "line_number",
        ),
        CheckConstraint(
            "line_number > 0",
            name="positive_line_number",
        ),
        CheckConstraint(
            "planned_quantity > 0",
            name="positive_planned_quantity",
        ),
        CheckConstraint(
            "dispatched_quantity >= 0",
            name="nonnegative_dispatched_quantity",
        ),
        CheckConstraint(
            "dispatched_quantity <= planned_quantity",
            name="valid_dispatched_quantity",
        ),
        CheckConstraint(
            "(dispatched_quantity = 0 AND "
            "dispatch_movement_id IS NULL) OR "
            "(dispatched_quantity > 0 AND "
            "dispatch_movement_id IS NOT NULL)",
            name="valid_dispatch_movement_reference",
        ),
        Index(
            "ix_outbound_shipment_lines_picking_task",
            "picking_task_id",
        ),
        Index(
            "ix_outbound_shipment_lines_staging_inventory",
            "staging_inventory_id",
        ),
    )

    outbound_shipment_id: Mapped[int] = (
        mapped_column(
            ForeignKey(
                "outbound_shipments.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        )
    )

    picking_task_id: Mapped[int] = mapped_column(
        ForeignKey(
            "picking_tasks.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    staging_inventory_id: Mapped[int] = (
        mapped_column(
            ForeignKey(
                "inventory.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        )
    )

    planned_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
        )
    )

    dispatched_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
            server_default="0",
        )
    )

    dispatch_movement_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "stock_movements.id",
                ondelete="RESTRICT",
            ),
            unique=True,
        )
    )

    notes: Mapped[str | None] = mapped_column(Text)

    shipment: Mapped[OutboundShipment] = relationship(
        back_populates="lines"
    )

    picking_task: Mapped[PickingTask] = relationship()

    staging_inventory: Mapped[Inventory] = relationship()

    dispatch_movement: Mapped[StockMovement | None] = (
        relationship()
    )

    @property
    def outstanding_quantity(self) -> Decimal:
        """Planned quantity not yet dispatched."""

        return (
            self.planned_quantity
            - self.dispatched_quantity
        )
    
class DeliveryConfirmation(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Actual delivery outcome for dispatched materials."""

    __tablename__ = "delivery_confirmations"

    __table_args__ = (
        CheckConstraint(
            "length(trim(confirmation_reference)) > 0",
            name="nonempty_confirmation_reference",
        ),
        CheckConstraint(
            "delivered_quantity >= 0",
            name="nonnegative_delivered_quantity",
        ),
        CheckConstraint(
            "accepted_quantity >= 0",
            name="nonnegative_accepted_quantity",
        ),
        CheckConstraint(
            "rejected_quantity >= 0",
            name="nonnegative_rejected_quantity",
        ),
        CheckConstraint(
            "delivered_quantity = "
            "accepted_quantity + rejected_quantity",
            name="quantity_reconciliation",
        ),
        CheckConstraint(
            "delivery_status IN ("
            "'ACCEPTED', 'PARTIALLY_ACCEPTED', "
            "'REJECTED', 'FAILED'"
            ")",
            name="valid_delivery_status",
        ),
        CheckConstraint(
            "delivery_status <> 'ACCEPTED' OR "
            "(delivered_quantity > 0 AND "
            "accepted_quantity = delivered_quantity "
            "AND rejected_quantity = 0)",
            name="valid_accepted_delivery",
        ),
        CheckConstraint(
            "delivery_status <> 'PARTIALLY_ACCEPTED' OR "
            "(accepted_quantity > 0 AND "
            "rejected_quantity > 0)",
            name="valid_partial_delivery",
        ),
        CheckConstraint(
            "delivery_status <> 'REJECTED' OR "
            "(delivered_quantity > 0 AND "
            "accepted_quantity = 0 AND "
            "rejected_quantity = delivered_quantity)",
            name="valid_rejected_delivery",
        ),
        CheckConstraint(
            "delivery_status <> 'FAILED' OR "
            "delivered_quantity = 0",
            name="valid_failed_delivery",
        ),
        CheckConstraint(
            "delivery_status = 'ACCEPTED' OR "
            "(exception_reason IS NOT NULL AND "
            "length(trim(exception_reason)) > 0)",
            name="delivery_exception_requires_reason",
        ),
        CheckConstraint(
            "delivered_quantity = 0 OR "
            "(recipient_reference IS NOT NULL AND "
            "length(trim(recipient_reference)) > 0)",
            name="delivery_requires_recipient",
        ),
        CheckConstraint(
            "accepted_quantity = 0 OR "
            "(proof_of_delivery_reference IS NOT NULL AND "
            "length(trim(proof_of_delivery_reference)) > 0)",
            name="acceptance_requires_proof",
        ),
        Index(
            "ix_delivery_confirmations_line_time",
            "outbound_shipment_line_id",
            "delivered_at",
        ),
        Index(
            "ix_delivery_confirmations_status_time",
            "delivery_status",
            "delivered_at",
        ),
        Index(
            "ix_delivery_confirmations_proof",
            "proof_of_delivery_reference",
        ),
    )

    confirmation_reference: Mapped[str] = (
        mapped_column(
            String(50),
            unique=True,
            nullable=False,
        )
    )

    outbound_shipment_line_id: Mapped[int] = (
        mapped_column(
            ForeignKey(
                "outbound_shipment_lines.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        )
    )

    delivered_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
        )
    )

    accepted_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
            server_default="0",
        )
    )

    rejected_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
            server_default="0",
        )
    )

    delivery_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    delivered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    recipient_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    proof_of_delivery_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    recorded_by_worker_id: Mapped[int] = (
        mapped_column(
            ForeignKey(
                "workers.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        )
    )

    exception_reason: Mapped[str | None] = (
        mapped_column(Text)
    )

    notes: Mapped[str | None] = mapped_column(Text)

    shipment_line: Mapped[OutboundShipmentLine] = (
        relationship()
    )

    recorded_by: Mapped[Worker] = relationship()

    @property
    def acceptance_percentage(self) -> float | None:
        """Percentage of delivered materials accepted."""

        if not self.delivered_quantity:
            return None

        return float(
            self.accepted_quantity
            / self.delivered_quantity
            * 100
        )