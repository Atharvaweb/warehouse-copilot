from __future__ import annotations

from datetime import datetime, date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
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
from backend.app.models.partners import Supplier, Worker
from backend.app.models.warehouse import Warehouse, Location


class PurchaseOrder(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Purchase order for engineering materials."""

    __tablename__ = "purchase_orders"

    __table_args__ = (
        CheckConstraint(
            "length(trim(po_number)) > 0",
            name="nonempty_po_number",
        ),
        CheckConstraint(
            "priority IN ('LOW', 'NORMAL', 'HIGH', 'CRITICAL')",
            name="valid_priority",
        ),
        CheckConstraint(
            "status IN ("
            "'DRAFT', 'OPEN', 'PARTIALLY_RECEIVED', "
            "'RECEIVED', 'CLOSED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        Index(
            "ix_purchase_orders_supplier_status",
            "supplier_id",
            "status",
        ),
        Index(
            "ix_purchase_orders_warehouse_expected",
            "warehouse_id",
            "expected_delivery_at",
        ),
    )

    po_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )

    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False,
    )

    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey("warehouses.id", ondelete="RESTRICT"),
        nullable=False,
    )

    project_reference: Mapped[str | None] = (
        mapped_column(String(50))
    )

    order_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    expected_delivery_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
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
        server_default="DRAFT",
    )

    buyer_reference: Mapped[str | None] = (
        mapped_column(String(50))
    )

    notes: Mapped[str | None] = mapped_column(Text)

    supplier: Mapped[Supplier] = relationship()

    warehouse: Mapped[Warehouse] = relationship()

    lines: Mapped[list[PurchaseOrderLine]] = relationship(
        back_populates="purchase_order",
        passive_deletes="all",
    )


class PurchaseOrderLine(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Individual material requirement on a purchase order."""

    __tablename__ = "purchase_order_lines"

    __table_args__ = (
        UniqueConstraint(
            "purchase_order_id",
            "line_number",
        ),
        CheckConstraint(
            "line_number > 0",
            name="positive_line_number",
        ),
        CheckConstraint(
            "ordered_quantity > 0",
            name="positive_ordered_quantity",
        ),
        CheckConstraint(
            "cancelled_quantity >= 0",
            name="nonnegative_cancelled_quantity",
        ),
        CheckConstraint(
            "cancelled_quantity <= ordered_quantity",
            name="valid_cancelled_quantity",
        ),
        CheckConstraint(
            "status IN ("
            "'OPEN', 'PARTIALLY_RECEIVED', "
            "'RECEIVED', 'CLOSED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        Index(
            "ix_purchase_order_lines_item_status",
            "item_id",
            "status",
        ),
    )

    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey(
            "purchase_orders.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"),
        nullable=False,
    )

    ordered_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )

    cancelled_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        server_default="0",
    )

    required_delivery_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="OPEN",
    )

    notes: Mapped[str | None] = mapped_column(Text)

    purchase_order: Mapped[PurchaseOrder] = relationship(
        back_populates="lines"
    )

    item: Mapped[Item] = relationship()

class InboundShipment(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Advance shipping notice for an inbound delivery."""

    __tablename__ = "inbound_shipments"

    __table_args__ = (
        CheckConstraint(
            "length(trim(asn_number)) > 0",
            name="nonempty_asn_number",
        ),
        CheckConstraint(
            "status IN ("
            "'EXPECTED', 'IN_TRANSIT', 'ARRIVED', "
            "'UNLOADING', 'PARTIALLY_RECEIVED', "
            "'RECEIVED', 'CLOSED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "priority IN ('LOW', 'NORMAL', 'HIGH', 'CRITICAL')",
            name="valid_priority",
        ),
        CheckConstraint(
            "unloading_started_at IS NULL OR "
            "(actual_arrival_at IS NOT NULL AND "
            "unloading_started_at >= actual_arrival_at)",
            name="valid_unloading_start",
        ),
        CheckConstraint(
            "unloading_completed_at IS NULL OR "
            "(unloading_started_at IS NOT NULL AND "
            "unloading_completed_at >= unloading_started_at)",
            name="valid_unloading_completion",
        ),
        Index(
            "ix_inbound_shipments_warehouse_arrival",
            "warehouse_id",
            "expected_arrival_at",
        ),
        Index(
            "ix_inbound_shipments_supplier_status",
            "supplier_id",
            "status",
        ),
    )

    asn_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )

    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False,
    )

    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey("warehouses.id", ondelete="RESTRICT"),
        nullable=False,
    )

    delivery_note_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    carrier_name: Mapped[str | None] = mapped_column(
        String(150)
    )

    vehicle_registration: Mapped[str | None] = (
        mapped_column(String(20))
    )

    tracking_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    expected_arrival_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
        )
    )

    actual_arrival_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    unloading_started_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    unloading_completed_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="EXPECTED",
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="NORMAL",
    )

    notes: Mapped[str | None] = mapped_column(Text)

    supplier: Mapped[Supplier] = relationship()

    warehouse: Mapped[Warehouse] = relationship()

    lines: Mapped[list[InboundShipmentLine]] = relationship(
        back_populates="shipment",
        passive_deletes="all",
    )


class InboundShipmentLine(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Expected material line within an inbound shipment."""

    __tablename__ = "inbound_shipment_lines"

    __table_args__ = (
        UniqueConstraint(
            "inbound_shipment_id",
            "line_number",
        ),
        CheckConstraint(
            "line_number > 0",
            name="positive_line_number",
        ),
        CheckConstraint(
            "expected_quantity > 0",
            name="positive_expected_quantity",
        ),
        CheckConstraint(
            "expected_package_count IS NULL OR "
            "expected_package_count > 0",
            name="positive_package_count",
        ),
        Index(
            "ix_inbound_shipment_lines_po_line",
            "purchase_order_line_id",
        ),
    )

    inbound_shipment_id: Mapped[int] = mapped_column(
        ForeignKey(
            "inbound_shipments.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    purchase_order_line_id: Mapped[int] = mapped_column(
        ForeignKey(
            "purchase_order_lines.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    expected_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )

    supplier_batch_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    expected_package_count: Mapped[int | None] = (
        mapped_column(Integer)
    )

    certificate_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    notes: Mapped[str | None] = mapped_column(Text)

    shipment: Mapped[InboundShipment] = relationship(
        back_populates="lines"
    )

    purchase_order_line: Mapped[PurchaseOrderLine] = (
        relationship()
    )

class GoodsReceipt(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Actual goods receiving transaction."""

    __tablename__ = "goods_receipts"

    __table_args__ = (
        CheckConstraint(
            "length(trim(grn_number)) > 0",
            name="nonempty_grn_number",
        ),
        CheckConstraint(
            "status IN ("
            "'DRAFT', 'RECEIVED', "
            "'UNDER_INSPECTION', 'POSTED', "
            "'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "posted_at IS NULL OR "
            "posted_at >= received_at",
            name="valid_posting_timestamp",
        ),
        CheckConstraint(
            "status <> 'POSTED' OR posted_at IS NOT NULL",
            name="posted_receipt_requires_timestamp",
        ),
        Index(
            "ix_goods_receipts_shipment_received",
            "inbound_shipment_id",
            "received_at",
        ),
        Index(
            "ix_goods_receipts_status_received",
            "status",
            "received_at",
        ),
    )

    grn_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )

    inbound_shipment_id: Mapped[int] = mapped_column(
        ForeignKey(
            "inbound_shipments.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    received_by_worker_id: Mapped[int] = mapped_column(
        ForeignKey("workers.id", ondelete="RESTRICT"),
        nullable=False,
    )

    receiving_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"),
        nullable=False,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    posted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="DRAFT",
    )

    delivery_note_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    notes: Mapped[str | None] = mapped_column(Text)

    shipment: Mapped[InboundShipment] = relationship()

    received_by: Mapped[Worker] = relationship()

    receiving_location: Mapped[Location] = relationship()

    lines: Mapped[list[GoodsReceiptLine]] = relationship(
        back_populates="goods_receipt",
        passive_deletes="all",
    )


class GoodsReceiptLine(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Actual material quantities and quality disposition."""

    __tablename__ = "goods_receipt_lines"

    __table_args__ = (
        UniqueConstraint(
            "goods_receipt_id",
            "line_number",
        ),
        CheckConstraint(
            "line_number > 0",
            name="positive_line_number",
        ),
        CheckConstraint(
            "received_quantity >= 0",
            name="nonnegative_received_quantity",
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
            "hold_quantity >= 0",
            name="nonnegative_hold_quantity",
        ),
        CheckConstraint(
            "received_quantity = accepted_quantity "
            "+ rejected_quantity + hold_quantity",
            name="quantity_reconciliation",
        ),
        CheckConstraint(
            "certificate_status IN ("
            "'NOT_REQUIRED', 'PENDING', 'MISSING', "
            "'VERIFIED', 'REJECTED'"
            ")",
            name="valid_certificate_status",
        ),
        CheckConstraint(
            "inspection_status IN ("
            "'NOT_REQUIRED', 'PENDING', 'PASSED', "
            "'FAILED', 'PARTIAL'"
            ")",
            name="valid_inspection_status",
        ),
        CheckConstraint(
            "certificate_status <> 'VERIFIED' OR "
            "(certificate_reference IS NOT NULL AND "
            "length(trim(certificate_reference)) > 0)",
            name="verified_certificate_requires_reference",
        ),
        CheckConstraint(
            "accepted_quantity = 0 OR "
            "certificate_status IN "
            "('VERIFIED', 'NOT_REQUIRED')",
            name="accepted_stock_requires_certificate_clearance",
        ),
        CheckConstraint(
            "accepted_quantity = 0 OR "
            "inspection_status IN "
            "('PASSED', 'PARTIAL', 'NOT_REQUIRED')",
            name="accepted_stock_requires_inspection_clearance",
        ),
        CheckConstraint(
            "inspection_status NOT IN "
            "('PASSED', 'FAILED', 'PARTIAL') OR "
            "(inspected_at IS NOT NULL AND "
            "inspected_by_worker_id IS NOT NULL)",
            name="completed_inspection_requires_audit",
        ),
        CheckConstraint(
            "rejected_quantity = 0 OR "
            "(discrepancy_reason IS NOT NULL AND "
            "length(trim(discrepancy_reason)) > 0)",
            name="rejected_stock_requires_reason",
        ),
        Index(
            "ix_goods_receipt_lines_asn_line",
            "inbound_shipment_line_id",
        ),
        Index(
            "ix_goods_receipt_lines_quality_status",
            "inspection_status",
            "certificate_status",
        ),
        Index(
            "ix_goods_receipt_lines_supplier_batch",
            "supplier_batch_reference",
        ),
    )

    goods_receipt_id: Mapped[int] = mapped_column(
        ForeignKey(
            "goods_receipts.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    inbound_shipment_line_id: Mapped[int] = mapped_column(
        ForeignKey(
            "inbound_shipment_lines.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    received_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )

    accepted_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        server_default="0",
    )

    rejected_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        server_default="0",
    )

    hold_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        server_default="0",
    )

    supplier_batch_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    certificate_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    certificate_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="PENDING",
    )

    inspection_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="PENDING",
    )

    inspection_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    inspected_by_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id",
                ondelete="RESTRICT",
            )
        )
    )

    inspected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    discrepancy_reason: Mapped[str | None] = (
        mapped_column(Text)
    )

    notes: Mapped[str | None] = mapped_column(Text)

    goods_receipt: Mapped[GoodsReceipt] = relationship(
        back_populates="lines"
    )

    inbound_shipment_line: Mapped[
        InboundShipmentLine
    ] = relationship()

    inspected_by: Mapped[Worker | None] = relationship()