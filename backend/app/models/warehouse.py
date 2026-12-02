from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    true,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import (
    PrimaryKeyMixin,
    TimestampMixin,
)


class Warehouse(PrimaryKeyMixin, TimestampMixin, Base):
    """Physical warehouse or distribution centre."""

    __tablename__ = "warehouses"

    __table_args__ = (
        CheckConstraint(
            "floor_area_sqm > 0",
            name="positive_floor_area",
        ),
        CheckConstraint(
            "char_length(country_code) = 2",
            name="valid_country_code",
        ),
    )

    warehouse_code: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    city: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    country_code: Mapped[str] = mapped_column(
        String(2),
        nullable=False,
        default="GB",
    )

    timezone: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="Europe/London",
    )

    floor_area_sqm: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )

    zones: Mapped[list[WarehouseZone]] = relationship(
        back_populates="warehouse",
        passive_deletes="all",
    )


class WarehouseZone(
    PrimaryKeyMixin, TimestampMixin, Base
):
    """Functional operational area within a warehouse."""

    __tablename__ = "warehouse_zones"

    __table_args__ = (
        UniqueConstraint(
            "warehouse_id",
            "zone_code",
        ),
        CheckConstraint(
            "zone_type IN ("
            "'RECEIVING', "
            "'BULK_STORAGE', "
            "'PICKING', "
            "'QUALITY_CONTROL', "
            "'QUARANTINE', "
            "'PACKING', "
            "'STAGING', "
            "'DISPATCH', "
            "'RETURNS'"
            ")",
            name="valid_zone_type",
        ),
    )

    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey(
            "warehouses.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    zone_code: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    zone_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )

    warehouse: Mapped[Warehouse] = relationship(
        back_populates="zones",
    )

    locations: Mapped[list[Location]] = relationship(
        back_populates="zone",
        passive_deletes="all",
    )


class Location(PrimaryKeyMixin, TimestampMixin, Base):
    """Individual physical storage or operational position."""

    __tablename__ = "locations"

    __table_args__ = (
        UniqueConstraint(
            "zone_id",
            "location_code",
        ),
        CheckConstraint(
            "location_type IN ("
            "'RACK', "
            "'BIN', "
            "'FLOOR', "
            "'DOCK', "
            "'STAGING', "
            "'QUARANTINE', "
            "'WORKSTATION'"
            ")",
            name="valid_location_type",
        ),
        CheckConstraint(
            "max_weight_kg IS NULL OR max_weight_kg > 0",
            name="positive_weight_capacity",
        ),
        CheckConstraint(
            "max_volume_m3 IS NULL OR max_volume_m3 > 0",
            name="positive_volume_capacity",
        ),
        CheckConstraint(
            "max_pallets IS NULL OR max_pallets >= 0",
            name="valid_pallet_capacity",
        ),
        CheckConstraint(
            "pick_sequence IS NULL OR pick_sequence > 0",
            name="valid_pick_sequence",
        ),
        CheckConstraint(
            "NOT is_blocked OR "
            "(blocked_reason IS NOT NULL "
            "AND length(trim(blocked_reason)) > 0)",
            name="blocked_location_requires_reason",
        ),
    )

    zone_id: Mapped[int] = mapped_column(
        ForeignKey(
            "warehouse_zones.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    location_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    location_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    aisle: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    rack: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    level: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    bin: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    max_weight_kg: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3),
        nullable=True,
    )

    max_volume_m3: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3),
        nullable=True,
    )

    max_pallets: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    pick_sequence: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    is_pickable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )

    is_blocked: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )

    blocked_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )

    zone: Mapped[WarehouseZone] = relationship(
        back_populates="locations",
    )