"""
Accident / Incident ORM model.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class IncidentSeverity(str, enum.Enum):
    MINOR = "Minor"
    MODERATE = "Moderate"
    SEVERE = "Severe"
    CRITICAL = "Critical"


class IncidentStatus(str, enum.Enum):
    REPORTED = "Reported"
    UNDER_REVIEW = "UnderReview"
    RESOLVED = "Resolved"


class Incident(Base):
    """Accident or road incident reported during a trip."""

    __tablename__ = "incidents"

    incident_id: Mapped[str] = mapped_column(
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
    severity: Mapped[str] = mapped_column(
        SAEnum(IncidentSeverity), default=IncidentSeverity.MODERATE, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    photos_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(
        SAEnum(IncidentStatus), default=IncidentStatus.REPORTED, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
