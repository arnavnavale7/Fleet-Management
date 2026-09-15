"""
Compliance schemas — FR-CL-01 through FR-CL-04.
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field

from app.compliance.models import ComplianceStatus, DocumentType


# ---------------------------------------------------------------------------
# Compliance (Vehicle)
# ---------------------------------------------------------------------------

class ComplianceUpdateRequest(BaseModel):
    """
    FR-CL-01: Update compliance tracking details for a vehicle.
    UPSERT semantics: creates if not exists, otherwise updates.
    """
    registration_expiry: Optional[date] = None
    emission_expiry: Optional[date] = None
    insurance_expiry: Optional[date] = None
    insurance_provider: Optional[str] = None
    policy_number: Optional[str] = None


class ComplianceResponse(BaseModel):
    compliance_id: str
    vehicle_id: str
    registration_expiry: Optional[str]
    emission_expiry: Optional[str]
    insurance_expiry: Optional[str]
    insurance_provider: Optional[str]
    policy_number: Optional[str]
    status: str
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class ComplianceAlert(BaseModel):
    """
    FR-CL-02: Item expiring soon or already expired.
    Returned in the proactive renewal alerts dashboard widget.
    """
    entity_type: str        # 'Vehicle' or 'Driver'
    entity_id: str
    identifier: str         # Vehicle Registration No or Driver Name
    compliance_item: str    # 'Registration', 'Emission', 'Insurance', 'License'
    expiry_date: str
    days_remaining: int     # negative if expired
    status: str             # Due or Expired


class ComplianceAlertsResponse(BaseModel):
    alerts: list[ComplianceAlert]


# ---------------------------------------------------------------------------
# Driver License
# ---------------------------------------------------------------------------

class DriverLicenseStatusResponse(BaseModel):
    """FR-CL-03: Driver license compliance status."""
    driver_id: str
    name: str
    license_no: Optional[str]
    license_class: Optional[str]
    license_expiry: Optional[str]
    days_remaining: Optional[int]
    status: str             # Compliant, Due, or Expired


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

class DocumentUploadRequest(BaseModel):
    """
    FR-CL-04 / FR-DM-01: Record a document in the repository.
    The actual file is uploaded to Cloudinary directly; this just records the URL.
    """
    entity_type: str
    entity_id: str
    document_type: DocumentType
    file_url: str
    expiry_date: Optional[date] = None


class DocumentResponse(BaseModel):
    document_id: str
    entity_type: str
    entity_id: str
    document_type: str
    file_url: str
    uploaded_by: str
    uploaded_at: str
    expiry_date: Optional[str]
    version: int

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    total: int
    documents: list[DocumentResponse]
