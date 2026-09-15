"""
Disposal and Workflow schemas — FR-TCO-03, FR-WF-03.
"""

from typing import Optional
from datetime import datetime

from pydantic import BaseModel, ConfigDict
from app.disposal.models import DisposalMethod, ApprovalRequestStatus


class DisposalRequestPayload(BaseModel):
    """Admin requests a disposal."""
    reason: str


class DisposalRequestResponse(BaseModel):
    disposal_id: str
    vehicle_id: str
    requested_by: str
    approved_by: Optional[str]
    reason: str
    threshold_exceeded: bool
    disposal_method: Optional[DisposalMethod]
    sale_value: float
    status: ApprovalRequestStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DisposalListResponse(BaseModel):
    total: int
    disposals: list[DisposalRequestResponse]


class ApprovalActionPayload(BaseModel):
    """Manager approves or rejects."""
    status: str  # Approved or Rejected
    remarks: str # FR-WF-03 mandatory remarks


class FinalizeDisposalPayload(BaseModel):
    """SuperAdmin/Manager finalizes actual sale/scrap value."""
    disposal_method: DisposalMethod
    sale_value: float
