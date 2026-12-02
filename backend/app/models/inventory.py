from __future__ import annotations

from datetime import date, datetime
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
from backend.app.models.inbound import GoodsReceiptLine
from backend.app.models.warehouse import Location, Warehouse


class Batch(PrimaryKeyMixin, TimestampMixin, Base):
    """Manufacturing batch and material traceability."""

    __tablename__ = "batches"

    __table_args__ = (
        UniqueConstraint("item_id", "batch_number"),
        CheckConstraint(
            "length(trim(batch_number)) > 0",
            name="nonempty_batch_number",
        ),
        CheckConstraint(
            "expiry_date IS NULL OR "
            "manufacture_date IS NULL OR "
            "expiry_date >= manufacture_date",
            name="valid_expiry_date",
        ),
        Index(
            "ix_batches_heat_number",
            "heat_number",
        ),
        Index(
            "ix_batches_supplier_reference",
            "supplier_id",
            "supplier_batch_reference",
        ),
        Index(
            "ix_batches_expiry_date",
            "expiry_date",
        ),
    )

    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"),
        nullable=False,
    )

    batch_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT")
    )

    supplier_batch_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    manufacturer_name: Mapped[str | None] = (
        mapped_column(String(150))
    )

    heat_number: Mapped[str | None] = mapped_column(
        String(100)
    )

    manufacture_date: Mapped[date | None] = (
        mapped_column(Date)
    )

    expiry_date: Mapped[date | None] = mapped_column(
        Date
    )

    notes: Mapped[str | None] = mapped_column(Text)

    item: Mapped[Item] = relationship()

    supplier: Mapped[Supplier | None] = relationship()


class HandlingUnit(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Identifiable physical logistics or storage unit."""

    __tablename__ = "handling_units"

    __table_args__ = (
        CheckConstraint(
            "length(trim(lpn)) > 0",
            name="nonempty_lpn",
        ),
        CheckConstraint(
            "unit_type IN ("
            "'PALLET', 'BUNDLE', 'CRATE', "
            "'DRUM', 'CONTAINER', 'STILLAGE', "
            "'CARTON'"
            ")",
            name="valid_unit_type",
        ),
        CheckConstraint(
            "status IN ("
            "'EMPTY', 'IN_USE', 'IN_TRANSIT', "
            "'DISPATCHED', 'DAMAGED', 'RETIRED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "tare_weight_kg IS NULL OR "
            "tare_weight_kg >= 0",
            name="valid_tare_weight",
        ),
        CheckConstraint(
            "max_payload_kg IS NULL OR "
            "max_payload_kg > 0",
            name="positive_payload",
        ),
        Index(
            "ix_handling_units_location_status",
            "current_location_id",
            "status",
        ),
    )

    lpn: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    unit_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    current_location_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "locations.id",
                ondelete="RESTRICT",
            )
        )
    )

    external_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="EMPTY",
    )

    tare_weight_kg: Mapped[Decimal | None] = (
        mapped_column(Numeric(12, 3))
    )

    max_payload_kg: Mapped[Decimal | None] = (
        mapped_column(Numeric(12, 3))
    )

    notes: Mapped[str | None] = mapped_column(Text)

    current_location: Mapped[Location | None] = (
        relationship()
    )

class Inventory(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Current physical warehouse inventory balance."""

    __tablename__ = "inventory"

    __table_args__ = (
        UniqueConstraint(
            "item_id",
            "location_id",
            "batch_id",
            "handling_unit_id",
            "stock_status",
            name="uq_inventory_stock_identity",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(
            "on_hand_quantity >= 0",
            name="nonnegative_on_hand_quantity",
        ),
        CheckConstraint(
            "stock_status IN ("
            "'AVAILABLE', 'QUALITY_HOLD', "
            "'QUARANTINED', 'DAMAGED', "
            "'BLOCKED', 'EXPIRED'"
            ")",
            name="valid_stock_status",
        ),
        Index(
            "ix_inventory_item_status",
            "item_id",
            "stock_status",
        ),
        Index(
            "ix_inventory_location_status",
            "location_id",
            "stock_status",
        ),
        Index(
            "ix_inventory_batch_id",
            "batch_id",
        ),
        Index(
            "ix_inventory_handling_unit_id",
            "handling_unit_id",
        ),
    )

    item_id: Mapped[int] = mapped_column(
        ForeignKey(
            "items.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    location_id: Mapped[int] = mapped_column(
        ForeignKey(
            "locations.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "batches.id",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )

    handling_unit_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "handling_units.id",
                ondelete="RESTRICT",
            ),
            nullable=True,
        )
    )

    stock_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="QUALITY_HOLD",
    )

    on_hand_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        server_default="0",
    )

    last_movement_at: Mapped[datetime | None] = (
        mapped_column(
            DateTime(timezone=True)
        )
    )

    last_counted_at: Mapped[datetime | None] = (
        mapped_column(
            DateTime(timezone=True)
        )
    )

    notes: Mapped[str | None] = mapped_column(
        Text
    )

    item: Mapped[Item] = relationship()

    location: Mapped[Location] = relationship()

    batch: Mapped[Batch | None] = relationship()

    handling_unit: Mapped[HandlingUnit | None] = (
        relationship()
    )

class StockMovement(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Historical record of a physical stock transaction."""

    __tablename__ = "stock_movements"

    __table_args__ = (
        CheckConstraint(
            "length(trim(movement_reference)) > 0",
            name="nonempty_movement_reference",
        ),
        CheckConstraint(
            "quantity > 0",
            name="positive_quantity",
        ),
        CheckConstraint(
            "movement_type IN ("
            "'RECEIPT', 'PUTAWAY', 'TRANSFER', "
            "'PICK', 'RETURN', 'DISPATCH', "
            "'QUALITY_HOLD', 'QUALITY_RELEASE', "
            "'QUARANTINE', 'ADJUSTMENT_IN', "
            "'ADJUSTMENT_OUT', 'SCRAP', 'REPACK'"
            ")",
            name="valid_movement_type",
        ),
        CheckConstraint(
            "source_inventory_id IS NOT NULL OR "
            "destination_inventory_id IS NOT NULL",
            name="requires_inventory_position",
        ),
        CheckConstraint(
            "source_inventory_id IS NULL OR "
            "destination_inventory_id IS NULL OR "
            "source_inventory_id <> destination_inventory_id",
            name="distinct_inventory_positions",
        ),
        CheckConstraint(
            "movement_type NOT IN "
            "('RECEIPT', 'RETURN', 'ADJUSTMENT_IN') OR "
            "(source_inventory_id IS NULL AND "
            "destination_inventory_id IS NOT NULL)",
            name="valid_inbound_direction",
        ),
        CheckConstraint(
            "movement_type NOT IN "
            "('DISPATCH', 'SCRAP', 'ADJUSTMENT_OUT') OR "
            "(source_inventory_id IS NOT NULL AND "
            "destination_inventory_id IS NULL)",
            name="valid_outbound_direction",
        ),
        CheckConstraint(
            "movement_type NOT IN ("
            "'PUTAWAY', 'TRANSFER', 'PICK', "
            "'QUALITY_HOLD', 'QUALITY_RELEASE', "
            "'QUARANTINE', 'REPACK'"
            ") OR "
            "(source_inventory_id IS NOT NULL AND "
            "destination_inventory_id IS NOT NULL)",
            name="valid_internal_direction",
        ),
        CheckConstraint(
            "movement_type <> 'RECEIPT' OR "
            "goods_receipt_line_id IS NOT NULL",
            name="receipt_requires_grn_line",
        ),
        CheckConstraint(
            "movement_type NOT IN ("
            "'ADJUSTMENT_IN', 'ADJUSTMENT_OUT', "
            "'SCRAP', 'QUARANTINE', "
            "'QUALITY_HOLD', 'QUALITY_RELEASE'"
            ") OR "
            "(reason_code IS NOT NULL AND "
            "length(trim(reason_code)) > 0)",
            name="exception_requires_reason",
        ),
        CheckConstraint(
            "(reference_type IS NULL AND "
            "reference_number IS NULL) OR "
            "(reference_type IS NOT NULL AND "
            "reference_number IS NOT NULL AND "
            "length(trim(reference_type)) > 0 AND "
            "length(trim(reference_number)) > 0)",
            name="valid_document_reference",
        ),
        Index(
            "ix_stock_movements_item_time",
            "item_id",
            "performed_at",
        ),
        Index(
            "ix_stock_movements_source_time",
            "source_inventory_id",
            "performed_at",
        ),
        Index(
            "ix_stock_movements_destination_time",
            "destination_inventory_id",
            "performed_at",
        ),
        Index(
            "ix_stock_movements_type_time",
            "movement_type",
            "performed_at",
        ),
        Index(
            "ix_stock_movements_document",
            "reference_type",
            "reference_number",
        ),
        Index(
            "ix_stock_movements_grn_line",
            "goods_receipt_line_id",
        ),
    )

    movement_reference: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    movement_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    item_id: Mapped[int] = mapped_column(
        ForeignKey(
            "items.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    source_inventory_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "inventory.id",
                ondelete="RESTRICT",
            )
        )
    )

    destination_inventory_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "inventory.id",
                ondelete="RESTRICT",
            )
        )
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )

    performed_by_worker_id: Mapped[int] = (
        mapped_column(
            ForeignKey(
                "workers.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        )
    )

    goods_receipt_line_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "goods_receipt_lines.id",
                ondelete="RESTRICT",
            )
        )
    )

    reference_type: Mapped[str | None] = (
        mapped_column(String(30))
    )

    reference_number: Mapped[str | None] = (
        mapped_column(String(100))
    )

    reason_code: Mapped[str | None] = (
        mapped_column(String(50))
    )

    performed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    notes: Mapped[str | None] = mapped_column(Text)

    item: Mapped[Item] = relationship()

    source_inventory: Mapped[Inventory | None] = (
        relationship(
            foreign_keys=[source_inventory_id]
        )
    )

    destination_inventory: Mapped[Inventory | None] = (
        relationship(
            foreign_keys=[destination_inventory_id]
        )
    )

    performed_by: Mapped[Worker] = relationship()

    goods_receipt_line: Mapped[GoodsReceiptLine | None] = (
        relationship()
    )

class CycleCount(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Warehouse physical stock counting task."""

    __tablename__ = "cycle_counts"

    __table_args__ = (
        CheckConstraint(
            "length(trim(count_reference)) > 0",
            name="nonempty_count_reference",
        ),
        CheckConstraint(
            "count_type IN ("
            "'ROUTINE', 'SPOT_CHECK', "
            "'DISCREPANCY', 'AUDIT', 'RECOUNT'"
            ")",
            name="valid_count_type",
        ),
        CheckConstraint(
            "status IN ("
            "'PLANNED', 'IN_PROGRESS', "
            "'COMPLETED', 'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "priority IN "
            "('LOW', 'NORMAL', 'HIGH', 'CRITICAL')",
            name="valid_priority",
        ),
        CheckConstraint(
            "completed_at IS NULL OR "
            "(started_at IS NOT NULL AND "
            "completed_at >= started_at)",
            name="valid_completion_time",
        ),
        CheckConstraint(
            "status <> 'COMPLETED' OR "
            "completed_at IS NOT NULL",
            name="completed_requires_timestamp",
        ),
        Index(
            "ix_cycle_counts_warehouse_status",
            "warehouse_id",
            "status",
        ),
        Index(
            "ix_cycle_counts_scheduled_at",
            "scheduled_at",
        ),
    )

    count_reference: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )

    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey(
            "warehouses.id", ondelete="RESTRICT"
        ),
        nullable=False,
    )

    count_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="PLANNED",
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="NORMAL",
    )

    assigned_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id", ondelete="RESTRICT"
            )
        )
    )

    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    started_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    completed_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    notes: Mapped[str | None] = mapped_column(Text)

    warehouse: Mapped[Warehouse] = relationship()

    assigned_worker: Mapped[Worker | None] = (
        relationship()
    )

    lines: Mapped[list[CycleCountLine]] = relationship(
        back_populates="cycle_count",
        passive_deletes="all",
    )


class CycleCountLine(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Physical count of an individual inventory position."""

    __tablename__ = "cycle_count_lines"

    __table_args__ = (
        UniqueConstraint(
            "cycle_count_id",
            "line_number",
        ),
        UniqueConstraint(
            "cycle_count_id",
            "inventory_id",
        ),
        CheckConstraint(
            "line_number > 0",
            name="positive_line_number",
        ),
        CheckConstraint(
            "expected_quantity >= 0",
            name="nonnegative_expected_quantity",
        ),
        CheckConstraint(
            "counted_quantity IS NULL OR "
            "counted_quantity >= 0",
            name="nonnegative_counted_quantity",
        ),
        CheckConstraint(
            "(counted_quantity IS NULL AND "
            "counted_at IS NULL AND "
            "counted_by_worker_id IS NULL) OR "
            "(counted_quantity IS NOT NULL AND "
            "counted_at IS NOT NULL AND "
            "counted_by_worker_id IS NOT NULL)",
            name="valid_count_audit",
        ),
        CheckConstraint(
            "counted_at IS NULL OR "
            "counted_at >= snapshot_at",
            name="valid_count_timestamp",
        ),
        Index(
            "ix_cycle_count_lines_inventory",
            "inventory_id",
        ),
        Index(
            "ix_cycle_count_lines_counted_at",
            "counted_at",
        ),
    )

    cycle_count_id: Mapped[int] = mapped_column(
        ForeignKey(
            "cycle_counts.id", ondelete="RESTRICT"
        ),
        nullable=False,
    )

    inventory_id: Mapped[int] = mapped_column(
        ForeignKey(
            "inventory.id", ondelete="RESTRICT"
        ),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    expected_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3), nullable=False
        )
    )

    counted_quantity: Mapped[Decimal | None] = (
        mapped_column(Numeric(14, 3))
    )

    snapshot_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    counted_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    counted_by_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id", ondelete="RESTRICT"
            )
        )
    )

    notes: Mapped[str | None] = mapped_column(Text)

    cycle_count: Mapped[CycleCount] = relationship(
        back_populates="lines"
    )

    inventory: Mapped[Inventory] = relationship()

    counted_by: Mapped[Worker | None] = relationship()

    @property
    def variance_quantity(self) -> Decimal | None:
        """Actual counted quantity minus expected quantity."""

        if self.counted_quantity is None:
            return None

        return (
            self.counted_quantity
            - self.expected_quantity
        )


class StockDiscrepancy(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Investigation of an identified stock discrepancy."""

    __tablename__ = "stock_discrepancies"

    __table_args__ = (
        CheckConstraint(
            "length(trim(discrepancy_reference)) > 0",
            name="nonempty_discrepancy_reference",
        ),
        CheckConstraint(
            "variance_quantity <> 0",
            name="nonzero_variance",
        ),
        CheckConstraint(
            "status IN ("
            "'OPEN', 'UNDER_INVESTIGATION', "
            "'AWAITING_APPROVAL', 'RESOLVED', "
            "'CANCELLED'"
            ")",
            name="valid_status",
        ),
        CheckConstraint(
            "severity IN "
            "('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="valid_severity",
        ),
        CheckConstraint(
            "root_cause_code IS NULL OR "
            "root_cause_code IN ("
            "'RECEIVING_ERROR', 'PICKING_ERROR', "
            "'UNRECORDED_MOVEMENT', 'MISPLACED_STOCK', "
            "'COUNTING_ERROR', 'SYSTEM_ERROR', "
            "'DAMAGE', 'LOSS', 'OTHER', 'UNKNOWN'"
            ")",
            name="valid_root_cause",
        ),
        CheckConstraint(
            "resolved_at IS NULL OR "
            "resolved_at >= detected_at",
            name="valid_resolution_time",
        ),
        CheckConstraint(
            "status <> 'RESOLVED' OR "
            "(resolved_at IS NOT NULL AND "
            "resolved_by_worker_id IS NOT NULL AND "
            "root_cause_code IS NOT NULL AND "
            "resolution_notes IS NOT NULL AND "
            "length(trim(resolution_notes)) > 0)",
            name="resolved_requires_audit",
        ),
        Index(
            "ix_stock_discrepancies_status_severity",
            "status",
            "severity",
        ),
        Index(
            "ix_stock_discrepancies_detected_at",
            "detected_at",
        ),
        Index(
            "ix_stock_discrepancies_root_cause",
            "root_cause_code",
        ),
    )

    discrepancy_reference: Mapped[str] = (
        mapped_column(
            String(50),
            unique=True,
            nullable=False,
        )
    )

    cycle_count_line_id: Mapped[int] = mapped_column(
        ForeignKey(
            "cycle_count_lines.id",
            ondelete="RESTRICT",
        ),
        unique=True,
        nullable=False,
    )

    variance_quantity: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
        )
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="OPEN",
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="MEDIUM",
    )

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    assigned_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id", ondelete="RESTRICT"
            )
        )
    )

    root_cause_code: Mapped[str | None] = (
        mapped_column(String(50))
    )

    investigation_notes: Mapped[str | None] = (
        mapped_column(Text)
    )

    resolution_notes: Mapped[str | None] = (
        mapped_column(Text)
    )

    resolved_at: Mapped[datetime | None] = (
        mapped_column(DateTime(timezone=True))
    )

    resolved_by_worker_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "workers.id", ondelete="RESTRICT"
            )
        )
    )

    adjustment_movement_id: Mapped[int | None] = (
        mapped_column(
            ForeignKey(
                "stock_movements.id",
                ondelete="RESTRICT",
            ),
            unique=True,
        )
    )

    cycle_count_line: Mapped[CycleCountLine] = (
        relationship()
    )

    assigned_worker: Mapped[Worker | None] = (
        relationship(
            foreign_keys=[assigned_worker_id]
        )
    )

    resolved_by: Mapped[Worker | None] = (
        relationship(
            foreign_keys=[resolved_by_worker_id]
        )
    )

    adjustment_movement: Mapped[
        StockMovement | None
    ] = relationship()