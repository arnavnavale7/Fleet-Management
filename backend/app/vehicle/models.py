"""
Vehicle ORM model — Section 11.2 of the PRD (single-tenant, no TenantID).
"""

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class VehicleType(str, enum.Enum):
    TWO_WHEELER = "2W"
    FOUR_WHEELER = "4W"
    LCV = "LCV"   # Light Commercial Vehicle
    HCV = "HCV"   # Heavy Commercial Vehicle
    OTHER = "Other"


class FuelType(str, enum.Enum):
    PETROL = "Petrol"
    DIESEL = "Diesel"
    CNG = "CNG"
    ELECTRIC = "Electric"   # Added per Section 4.7
    HYBRID = "Hybrid"


class VehicleStatus(str, enum.Enum):
    IN_ACQUISITION = "InAcquisition"
    ACTIVE = "Active"
    UNDER_MAINTENANCE = "UnderMaintenance"
    DISPOSAL_REQUESTED = "DisposalRequested"
    DISPOSAL_APPROVED = "DisposalApproved"
    DISPOSED = "Disposed"


class Vehicle(Base):
    """
    Core Vehicle entity — Section 11.2.

    RegistrationNo is unique across the entire system (single-tenant,
    so no TenantID scope needed — confirmed Section 19 Q1).

    OdometerReadingCurrent is derived from the latest Trip record;
    updated by the Trip service on each trip completion.
    """
    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("registration_no", name="uq_vehicle_registration_no"),
    )

    vehicle_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    registration_no: Mapped[str] = mapped_column(String(20), nullable=False)
    vin: Mapped[str | None] = mapped_column(String(50), nullable=True)
    vehicle_type: Mapped[str] = mapped_column(
        SAEnum(VehicleType), nullable=False
    )
    make: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fuel_type: Mapped[str] = mapped_column(SAEnum(FuelType), nullable=False)
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    purchase_cost: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    retirement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        SAEnum(VehicleStatus),
        default=VehicleStatus.IN_ACQUISITION,
        nullable=False,
    )
    color: Mapped[str | None] = mapped_column(String(50), nullable=True)
    odometer_reading_current: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assigned_driver_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
