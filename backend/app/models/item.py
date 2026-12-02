from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base
from backend.app.db.mixins import (
    PrimaryKeyMixin,
    TimestampMixin,
)


class Item(PrimaryKeyMixin, TimestampMixin, Base):
    """Engineering and infrastructure material catalogue."""

    __tablename__ = "items"

    __table_args__ = (
        CheckConstraint(
            "length(trim(sku)) > 0",
            name="nonempty_sku",
        ),
        CheckConstraint(
            "length(trim(item_name)) > 0",
            name="nonempty_item_name",
        ),
        CheckConstraint(
            "unit_of_measure IN ("
            "'EA', 'BOX', 'PACK', 'SET', "
            "'KG', 'M', 'M2', 'M3', 'L', "
            "'ROLL', 'PALLET'"
            ")",
            name="valid_unit_of_measure",
        ),
        CheckConstraint(
            "tracking_type IN ('NONE', 'BATCH')",
            name="valid_tracking_type",
        ),
        CheckConstraint(
            "unit_weight_kg IS NULL OR unit_weight_kg > 0",
            name="positive_unit_weight",
        ),
        CheckConstraint(
            "unit_volume_m3 IS NULL OR unit_volume_m3 > 0",
            name="positive_unit_volume",
        ),
        CheckConstraint(
            "shelf_life_days IS NULL OR shelf_life_days > 0",
            name="positive_shelf_life",
        ),
        CheckConstraint(
            "shelf_life_days IS NULL OR "
            "tracking_type = 'BATCH'",
            name="shelf_life_requires_batch_tracking",
        ),
        CheckConstraint(
            "NOT is_hazardous OR "
            "(handling_instructions IS NOT NULL "
            "AND length(trim(handling_instructions)) > 0)",
            name="hazardous_item_requires_instructions",
        ),
        CheckConstraint(
            "length_mm IS NULL OR length_mm > 0",
            name="positive_length",
        ),
        CheckConstraint(
            "width_mm IS NULL OR width_mm > 0",
            name="positive_width",
        ),
        CheckConstraint(
            "height_mm IS NULL OR height_mm > 0",
            name="positive_height",
        ),
        CheckConstraint(
            "thickness_mm IS NULL OR thickness_mm > 0",
            name="positive_thickness",
        ),
        CheckConstraint(
            "drawing_revision IS NULL OR "
            "(drawing_reference IS NOT NULL AND "
            "length(trim(drawing_reference)) > 0)",
            name="revision_requires_drawing",
        ),
        Index(
            "ix_items_category_subcategory",
            "category",
            "subcategory",
        ),
        Index(
            "ix_items_manufacturer_part_number",
            "manufacturer_part_number",
        ),
        Index(
            "ix_items_drawing_reference",
            "drawing_reference",
        ),
    )

    # Material identification

    sku: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )

    item_name: Mapped[str] = mapped_column(
        String(200), nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text
    )

    category: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    subcategory: Mapped[str | None] = mapped_column(
        String(100)
    )

    manufacturer_part_number: Mapped[str | None] = (
        mapped_column(String(100))
    )

    barcode: Mapped[str | None] = mapped_column(
        String(100), unique=True
    )

    # Measurement and physical properties

    unit_of_measure: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    unit_weight_kg: Mapped[Decimal | None] = (
        mapped_column(Numeric(12, 3))
    )

    unit_volume_m3: Mapped[Decimal | None] = (
        mapped_column(Numeric(12, 6))
    )

    # Engineering properties

    material_type: Mapped[str | None] = mapped_column(
        String(100)
    )

    material_grade: Mapped[str | None] = mapped_column(
        String(50)
    )

    surface_finish: Mapped[str | None] = mapped_column(
        String(100)
    )

    length_mm: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3)
    )

    width_mm: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3)
    )

    height_mm: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3)
    )

    thickness_mm: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3)
    )

    technical_specification: Mapped[str | None] = (
        mapped_column(String(150))
    )

    drawing_reference: Mapped[str | None] = (
        mapped_column(String(100))
    )

    drawing_revision: Mapped[str | None] = (
        mapped_column(String(20))
    )

    # Traceability and shelf life

    tracking_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="NONE",
    )

    shelf_life_days: Mapped[int | None] = mapped_column(
        Integer
    )

    # Quality and certification

    requires_inspection: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )

    requires_certificate: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )

    # Handling and safety

    is_hazardous: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )

    handling_instructions: Mapped[str | None] = (
        mapped_column(Text)
    )

    # Lifecycle status

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )