"""
Disposal and Workflow ORM models — Section 11.2 of the PRD.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ApprovalRequestType(str, enum.Enum):
    DISPOSAL_APPROVAL = "DisposalApproval"
    EXPENSE_APPROVAL = "ExpenseApproval"
    FUEL_ANOMALY_APPROVAL = "FuelAnomalyApproval"


class ApprovalRequestStatus(str, enum.Enum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    SLA_BREACHED = "SLA_Breached"
    ESCALATED = "Escalated"


class ApprovalRequest(Base):
    """
    FR-WF-01, FR-WF-02, FR-TCO-03: Maker-checker workflow engine.
    """
    __tablename__ = "approval_requests"

    request_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    request_type: Mapped[str] = mapped_column(SAEnum(ApprovalRequestType), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    requested_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=False
    )
    current_approver: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        SAEnum(ApprovalRequestStatus), default=ApprovalRequestStatus.PENDING, nullable=False
    )
    sla_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array or string
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class DisposalMethod(str, enum.Enum):
    RESALE = "Resale"
    SCRAP = "Scrap"


class Disposal(Base):
    """
    FR-TCO-03: Disposal request record.
    """
    __tablename__ = "disposals"

    disposal_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.vehicle_id"), nullable=False, unique=True
    )
    requested_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=False
    )
    approved_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    threshold_exceeded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disposal_method: Mapped[str | None] = mapped_column(SAEnum(DisposalMethod), nullable=True)
    sale_value: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0)
    status: Mapped[str] = mapped_column(
        SAEnum(ApprovalRequestStatus), default=ApprovalRequestStatus.PENDING, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
