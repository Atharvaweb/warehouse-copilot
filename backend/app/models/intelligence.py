from __future__ import annotations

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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import (
    PrimaryKeyMixin,
    TimestampMixin,
)
from backend.app.models.outbound import CallOff


class OrderFeatureSnapshot(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Point-in-time operational features for delay prediction."""

    __tablename__ = "order_feature_snapshots"

    __table_args__ = (
        UniqueConstraint(
            "call_off_id",
            "snapshot_at",
            "feature_version",
        ),
        CheckConstraint(
            "length(trim(feature_version)) > 0",
            name="nonempty_feature_version",
        ),
        CheckConstraint(
            "priority IN "
            "('LOW', 'NORMAL', 'HIGH', 'CRITICAL')",
            name="valid_priority",
        ),
        CheckConstraint(
            "snapshot_at < deadline_at",
            name="snapshot_before_deadline",
        ),
        CheckConstraint(
            "hours_until_deadline > 0",
            name="positive_remaining_time",
        ),
        CheckConstraint(
            "active_line_count > 0",
            name="positive_active_line_count",
        ),
        CheckConstraint(
            "allocation_ratio BETWEEN 0 AND 1",
            name="valid_allocation_ratio",
        ),
        CheckConstraint(
            "picking_ratio BETWEEN 0 AND 1",
            name="valid_picking_ratio",
        ),
        CheckConstraint(
            "dispatch_ratio BETWEEN 0 AND 1",
            name="valid_dispatch_ratio",
        ),
        CheckConstraint(
            "acceptance_ratio BETWEEN 0 AND 1",
            name="valid_acceptance_ratio",
        ),
        CheckConstraint(
            "stock_coverage_ratio BETWEEN 0 AND 1",
            name="valid_stock_coverage_ratio",
        ),
        CheckConstraint(
            "quality_hold_line_count >= 0 AND "
            "quality_hold_line_count <= active_line_count",
            name="valid_quality_hold_count",
        ),
        CheckConstraint(
            "pending_picking_tasks >= 0",
            name="nonnegative_pending_tasks",
        ),
        CheckConstraint(
            "blocked_picking_tasks >= 0 AND "
            "blocked_picking_tasks <= pending_picking_tasks",
            name="valid_blocked_tasks",
        ),
        CheckConstraint(
            "overdue_picking_tasks >= 0 AND "
            "overdue_picking_tasks <= pending_picking_tasks",
            name="valid_overdue_tasks",
        ),
        CheckConstraint(
            "warehouse_task_backlog >= pending_picking_tasks",
            name="valid_warehouse_backlog",
        ),
        Index(
            "ix_order_feature_snapshots_order_time",
            "call_off_id",
            "snapshot_at",
        ),
        Index(
            "ix_order_feature_snapshots_time",
            "snapshot_at",
        ),
        Index(
            "ix_order_feature_snapshots_version_time",
            "feature_version",
            "snapshot_at",
        ),
    )

    call_off_id: Mapped[int] = mapped_column(
        ForeignKey(
            "call_offs.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    snapshot_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    feature_version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    deadline_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    hours_until_deadline: Mapped[Decimal] = (
        mapped_column(
            Numeric(12, 6),
            nullable=False,
        )
    )

    active_line_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    allocation_ratio: Mapped[Decimal] = mapped_column(
        Numeric(8, 6),
        nullable=False,
    )

    picking_ratio: Mapped[Decimal] = mapped_column(
        Numeric(8, 6),
        nullable=False,
    )

    dispatch_ratio: Mapped[Decimal] = mapped_column(
        Numeric(8, 6),
        nullable=False,
    )

    acceptance_ratio: Mapped[Decimal] = mapped_column(
        Numeric(8, 6),
        nullable=False,
    )

    stock_coverage_ratio: Mapped[Decimal] = (
        mapped_column(
            Numeric(8, 6),
            nullable=False,
        )
    )

    quality_hold_line_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
        )
    )

    pending_picking_tasks: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
        )
    )

    blocked_picking_tasks: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
        )
    )

    overdue_picking_tasks: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
        )
    )

    warehouse_task_backlog: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
        )
    )

    call_off: Mapped[CallOff] = relationship()

class OrderRiskPrediction(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Persisted machine learning prediction for order delay."""

    __tablename__ = "order_risk_predictions"

    __table_args__ = (
        CheckConstraint(
            "length(trim(prediction_reference)) > 0",
            name="nonempty_prediction_reference",
        ),
        CheckConstraint(
            "length(trim(model_name)) > 0",
            name="nonempty_model_name",
        ),
        CheckConstraint(
            "length(trim(model_version)) > 0",
            name="nonempty_model_version",
        ),
        CheckConstraint(
            "model_artifact_sha256 ~ '^[0-9a-f]{64}$'",
            name="valid_model_artifact_hash",
        ),
        CheckConstraint(
            "delay_probability BETWEEN 0 AND 1",
            name="valid_delay_probability",
        ),
        CheckConstraint(
            "decision_threshold > 0 AND "
            "decision_threshold < 1",
            name="valid_decision_threshold",
        ),
        CheckConstraint(
            "predicted_class IN (0, 1)",
            name="valid_predicted_class",
        ),
        CheckConstraint(
            "(predicted_class = 1 AND "
            "delay_probability >= decision_threshold) OR "
            "(predicted_class = 0 AND "
            "delay_probability < decision_threshold)",
            name="valid_classification_decision",
        ),
        CheckConstraint(
            "risk_level IN "
            "('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="valid_risk_level",
        ),
        CheckConstraint(
            "(risk_level = 'LOW' AND "
            "delay_probability < 0.30) OR "
            "(risk_level = 'MEDIUM' AND "
            "delay_probability >= 0.30 AND "
            "delay_probability < 0.60) OR "
            "(risk_level = 'HIGH' AND "
            "delay_probability >= 0.60 AND "
            "delay_probability < 0.85) OR "
            "(risk_level = 'CRITICAL' AND "
            "delay_probability >= 0.85)",
            name="valid_risk_classification",
        ),
        CheckConstraint(
            "inference_latency_ms >= 0",
            name="nonnegative_inference_latency",
        ),
        Index(
            "ix_order_risk_predictions_snapshot_time",
            "feature_snapshot_id",
            "predicted_at",
        ),
        Index(
            "ix_order_risk_predictions_risk_time",
            "risk_level",
            "predicted_at",
        ),
        Index(
            "ix_order_risk_predictions_model_version",
            "model_name",
            "model_version",
        ),
        Index(
            "ix_order_risk_predictions_time",
            "predicted_at",
        ),
    )

    prediction_reference: Mapped[str] = (
        mapped_column(
            String(50),
            unique=True,
            nullable=False,
        )
    )

    feature_snapshot_id: Mapped[int] = (
        mapped_column(
            ForeignKey(
                "order_feature_snapshots.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        )
    )

    model_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    model_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    model_artifact_sha256: Mapped[str] = (
        mapped_column(
            String(64),
            nullable=False,
        )
    )

    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    delay_probability: Mapped[Decimal] = (
        mapped_column(
            Numeric(8, 6),
            nullable=False,
        )
    )

    decision_threshold: Mapped[Decimal] = (
        mapped_column(
            Numeric(8, 6),
            nullable=False,
        )
    )

    predicted_class: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    inference_latency_ms: Mapped[Decimal] = (
        mapped_column(
            Numeric(14, 3),
            nullable=False,
        )
    )

    feature_snapshot: Mapped[OrderFeatureSnapshot] = (
        relationship()
    )

    @property
    def is_predicted_delayed(self) -> bool:
        """Whether the classifier predicts an order delay."""

        return self.predicted_class == 1

    @property
    def probability_percentage(self) -> float:
        """Delay probability expressed as a percentage."""

        return float(self.delay_probability * 100)