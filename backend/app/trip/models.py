"""
Trip ORM model — Section 11.2 of the PRD.

Coordinates stored as DECIMAL(9,6) pairs (not spatial type) per Section 10.3
MySQL decision. Distance computed from odometer delta in application code.
Haversine used only for anomaly cross-checking (FR-TF-05), not as primary distance.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TripStatus(str, enum.Enum):
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    APPROVED = "Approved"
    DISPUTED = "Disputed"
    NEEDS_REVIEW = "NeedsReview"


class TripSource(str, enum.Enum):
    MANUAL = "Manual"
    # Telematics = "Telematics"  # Phase 3 only — FR-TF-06 WON'T-now


class Trip(Base):
    """
    Trip log entry created by a Driver (FR-TF-01).
    Status starts at Submitted; moves to Approved/Disputed via Accounts review (FR-TF-03).
    NeedsReview is set by the anomaly-flagging logic (FR-TF-05).
    """
    __tablename__ = "trips"

    trip_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.vehicle_id"), nullable=False
    )
    driver_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=False
    )
    start_lat: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    start_lng: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    end_lat: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    end_lng: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    start_odometer: Mapped[int] = mapped_column(Integer, nullable=False)
    end_odometer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Distance in km, computed from odometer delta (end_odometer - start_odometer)
    distance_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # GPS straight-line distance (Haversine) — stored for FR-TF-05 anomaly check
    gps_distance_km: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    start_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    odometer_photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        SAEnum(TripStatus), default=TripStatus.SUBMITTED, nullable=False
    )
    source: Mapped[str] = mapped_column(
        SAEnum(TripSource), default=TripSource.MANUAL, nullable=False
    )
    anomaly_flag: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # relationships
    fuel_entries: Mapped[list["FuelEntry"]] = relationship(
        "FuelEntry", back_populates="trip"
    )
