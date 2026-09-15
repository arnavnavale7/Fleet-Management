"""
Maintenance ORM model — Section 11.2 of the PRD.

FR-PM-01: Schedule by mileage or time interval.
FR-PM-03: Record completion with cost → triggers Cost/TCO update.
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
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MaintenanceType(str, enum.Enum):
    INSPECTION = "Inspection"
    SERVICE    = "Service"
    REPAIR     = "Repair"


class MaintenanceStatus(str, enum.Enum):
    SCHEDULED = "Scheduled"
    COMPLETED = "Completed"
    OVERDUE   = "Overdue"


class Maintenance(Base):
    """
    One maintenance event for a vehicle.

    interval_km / interval_days define the recurrence window used by FR-PM-01.
    After completion, next_due_mileage and next_due_date are recalculated (FR-PM-03).
    """
    __tablename__ = "maintenance"

    maintenance_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.vehicle_id"), nullable=False
    )
    type: Mapped[str] = mapped_column(SAEnum(MaintenanceType), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    service_provider: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Scheduling
    date_scheduled: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_completed: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Mileage/time trigger thresholds
    interval_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    interval_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    trigger_odometer: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Next-due values (recalculated after completion — FR-PM-03)
    next_due_mileage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Cost (recorded at completion — FR-PM-03)
    cost: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)

    status: Mapped[str] = mapped_column(
        SAEnum(MaintenanceStatus), default=MaintenanceStatus.SCHEDULED, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
