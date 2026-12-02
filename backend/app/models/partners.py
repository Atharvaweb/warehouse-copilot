from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.db.mixins import (
    PrimaryKeyMixin,
    TimestampMixin,
)
from backend.app.models.warehouse import Warehouse


class Supplier(PrimaryKeyMixin, TimestampMixin, Base):
    """Engineering material supplier or manufacturer."""

    __tablename__ = "suppliers"

    __table_args__ = (
        CheckConstraint(
            "standard_lead_time_days >= 0",
            name="nonnegative_lead_time",
        ),
        CheckConstraint(
            "supplier_type IN ("
            "'MANUFACTURER', 'DISTRIBUTOR', "
            "'FABRICATOR', 'WHOLESALER'"
            ")",
            name="valid_supplier_type",
        ),
        CheckConstraint(
            "approval_status IN ("
            "'APPROVED', 'CONDITIONAL', "
            "'PENDING', 'SUSPENDED'"
            ")",
            name="valid_approval_status",
        ),
        CheckConstraint(
            "quality_rating IS NULL OR "
            "quality_rating BETWEEN 0 AND 100",
            name="valid_quality_rating",
        ),
        CheckConstraint(
            "char_length(country_code) = 2",
            name="valid_country_code",
        ),
        CheckConstraint(
            "length(trim(supplier_code)) > 0",
            name="nonempty_supplier_code",
        ),
        Index(
            "ix_suppliers_approval_status",
            "approval_status",
        ),
    )

    supplier_code: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False
    )

    supplier_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    supplier_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    material_specialisation: Mapped[str | None] = (
        mapped_column(String(150))
    )

    country_code: Mapped[str] = mapped_column(
        String(2), nullable=False
    )

    city: Mapped[str | None] = mapped_column(
        String(100)
    )

    standard_lead_time_days: Mapped[int] = (
        mapped_column(Integer, nullable=False)
    )

    approval_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="PENDING",
    )

    quality_rating: Mapped[Decimal | None] = (
        mapped_column(Numeric(5, 2))
    )

    notes: Mapped[str | None] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )


class Customer(PrimaryKeyMixin, TimestampMixin, Base):
    """Construction contractor or material recipient."""

    __tablename__ = "customers"

    __table_args__ = (
        CheckConstraint(
            "customer_type IN ("
            "'CONTRACTOR', 'INSTALLATION_TEAM', "
            "'PROJECT_PACKAGE', 'INTERNAL_DEPARTMENT'"
            ")",
            name="valid_customer_type",
        ),
        CheckConstraint(
            "service_level IN ("
            "'STANDARD', 'PRIORITY', 'CRITICAL'"
            ")",
            name="valid_service_level",
        ),
        CheckConstraint(
            "char_length(country_code) = 2",
            name="valid_country_code",
        ),
        CheckConstraint(
            "length(trim(customer_code)) > 0",
            name="nonempty_customer_code",
        ),
        Index(
            "ix_customers_project_reference",
            "project_reference",
        ),
    )

    customer_code: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False
    )

    customer_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    customer_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    project_reference: Mapped[str | None] = (
        mapped_column(String(50))
    )

    work_package_reference: Mapped[str | None] = (
        mapped_column(String(50))
    )

    delivery_region: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    delivery_site: Mapped[str | None] = (
        mapped_column(String(150))
    )

    country_code: Mapped[str] = mapped_column(
        String(2), nullable=False
    )

    service_level: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="STANDARD",
    )

    delivery_instructions: Mapped[str | None] = (
        mapped_column(Text)
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )


class Worker(PrimaryKeyMixin, TimestampMixin, Base):
    """Fictional warehouse operational worker."""

    __tablename__ = "workers"

    __table_args__ = (
        CheckConstraint(
            "department IN ("
            "'INBOUND', 'OUTBOUND', "
            "'STOCK_CONTROL', 'QUALITY', "
            "'TRANSPORT', 'ADMINISTRATION', "
            "'MANAGEMENT'"
            ")",
            name="valid_department",
        ),
        CheckConstraint(
            "shift_code IN ("
            "'DAY', 'NIGHT', 'EARLY', 'LATE'"
            ")",
            name="valid_shift",
        ),
        CheckConstraint(
            "employment_type IN ("
            "'PERMANENT', 'AGENCY', 'CONTRACT'"
            ")",
            name="valid_employment_type",
        ),
        CheckConstraint(
            "length(trim(worker_code)) > 0",
            name="nonempty_worker_code",
        ),
        Index(
            "ix_workers_warehouse_department",
            "warehouse_id",
            "department",
        ),
    )

    worker_code: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False
    )

    warehouse_id: Mapped[int] = mapped_column(
        ForeignKey(
            "warehouses.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    department: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    job_role: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    shift_code: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    employment_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )

    warehouse: Mapped[Warehouse] = relationship()