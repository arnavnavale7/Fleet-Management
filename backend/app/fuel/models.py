"""
FuelEntry ORM model — Section 11.2 of the PRD.

Linked to a Vehicle and Driver; optionally linked to a Trip.
FR-TF-02: manual fuel purchase logging.
FR-TF-03: approval workflow (PendingApproval → Approved/Rejected via Accounts).
FR-TF-05: anomaly flag for entries exceeding tank capacity.
"""

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class FuelStatus(str, enum.Enum):
    PENDING_APPROVAL = "PendingApproval"
    APPROVED = "Approved"
    REJECTED = "Rejected"


class FuelEntry(Base):
    """
    Fuel purchase entry created by a Driver (FR-TF-02).
    Status starts at PendingApproval if an anomaly is detected (FR-TF-05),
    otherwise goes straight to Approved on submission.
    Accounts can Approve or Reject with mandatory remarks (FR-TF-03).
    """
    __tablename__ = "fuel_entries"

    fuel_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.vehicle_id"), nullable=False
    )
    driver_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=False
    )
    trip_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("trips.trip_id"), nullable=True
    )
    quantity_litres: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    unit_cost: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)   # INR per litre
    total_cost: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)  # INR
    date: Mapped[date] = mapped_column(Date, nullable=False)
    fuel_station: Mapped[str | None] = mapped_column(String(200), nullable=True)
    bill_photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # OCR-extracted amount from bill photo — Phase 2; stored nullable at MVP
    ocr_extracted_amount: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    status: Mapped[str] = mapped_column(
        SAEnum(FuelStatus), default=FuelStatus.APPROVED, nullable=False
    )
    anomaly_flag: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Approval fields (FR-TF-03)
    reviewed_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # relationships
    trip: Mapped["Trip | None"] = relationship(  # type: ignore[name-defined]
        "Trip", back_populates="fuel_entries"
    )
