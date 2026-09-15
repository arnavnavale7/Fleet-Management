"""
Compliance and Document ORM models — Section 11.2 of the PRD.

Compliance: tracks registration, emission, and insurance expiry per vehicle (FR-CL-01).
Document: polymorphic file attachment repository (FR-CL-04 / FR-DM-01).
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
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ComplianceStatus(str, enum.Enum):
    COMPLIANT = "Compliant"
    DUE       = "Due"
    EXPIRED   = "Expired"


class Compliance(Base):
    """
    Vehicle compliance tracker (FR-CL-01).
    There should be exactly one of these per Vehicle, or updated as needed.
    """
    __tablename__ = "compliance"

    compliance_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.vehicle_id"), nullable=False, unique=True
    )
    registration_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    emission_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    insurance_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    insurance_provider: Mapped[str | None] = mapped_column(String(200), nullable=True)
    policy_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(
        SAEnum(ComplianceStatus), default=ComplianceStatus.COMPLIANT, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class DocumentType(str, enum.Enum):
    RC             = "RC"
    INSURANCE      = "Insurance"
    EMISSION       = "Emission"
    BILL_PHOTO     = "BillPhoto"
    ODOMETER_PHOTO = "OdometerPhoto"
    OTHER          = "Other"


class Document(Base):
    """
    Polymorphic document repository (FR-CL-04, FR-DM-01).
    Used to attach RC/Insurance scans to a Vehicle, or photos to Trips/Fuel.
    """
    __tablename__ = "documents"

    document_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)   # e.g., "Vehicle"
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)     # e.g., vehicle_id
    document_type: Mapped[str] = mapped_column(SAEnum(DocumentType), nullable=False)
    file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    uploaded_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=False
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
