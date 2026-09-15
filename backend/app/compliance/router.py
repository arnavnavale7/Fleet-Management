"""
Compliance router — FR-CL-01 through FR-CL-04.

Endpoints:
  GET    /compliance/alerts                     FR-CL-02 Proactive alerts dashboard widget
  GET    /compliance/driver-license             FR-CL-03 Driver own license status
  GET    /compliance/vehicles/{id}              FR-CL-01 View vehicle compliance
  PUT    /compliance/vehicles/{id}              FR-CL-01 Update vehicle compliance (Admin)
  GET    /compliance/{entity_type}/{id}/docs    FR-CL-04 List documents
  POST   /compliance/{entity_type}/{id}/docs    FR-CL-04 Upload document (Admin)
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.compliance import service as comp_svc
from app.compliance.schemas import (
    ComplianceAlertsResponse,
    ComplianceResponse,
    ComplianceUpdateRequest,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadRequest,
    DriverLicenseStatusResponse,
)
from app.user.models import RoleName, User


router = APIRouter(prefix="/compliance", tags=["Compliance"])

_ADMIN_ROLES = (RoleName.ADMIN, RoleName.SUPERADMIN)
_READ_ROLES  = (RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)
_READ_WITH_DRIVER = (RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN, RoleName.DRIVER)


# ---------------------------------------------------------------------------
# GET /compliance/alerts — FR-CL-02
# ---------------------------------------------------------------------------

@router.get(
    "/alerts",
    response_model=ComplianceAlertsResponse,
    summary="FR-CL-02 — Proactive renewal alerts",
)
async def get_compliance_alerts(
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns items expiring within 30 days or already expired.
    Scans both Vehicle Compliance and Driver Licenses.
    Called by daily job or dashboard widget.
    **RBAC:** Admin, Accounts, Manager, SuperAdmin.
    """
    alerts = await comp_svc.check_expiring_items(db)
    return ComplianceAlertsResponse(alerts=alerts)


# ---------------------------------------------------------------------------
# GET /compliance/driver-license — FR-CL-03
# ---------------------------------------------------------------------------

@router.get(
    "/driver-license",
    response_model=DriverLicenseStatusResponse,
    summary="FR-CL-03 — Driver license compliance status",
)
async def get_driver_license_status(
    current_user: User = Depends(require_role(RoleName.DRIVER)),
    db: AsyncSession = Depends(get_db),
):
    """
    Driver views their own license expiry status.
    **RBAC:** Driver only.
    """
    try:
        data = await comp_svc.get_driver_license_status(current_user.user_id, db)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    return DriverLicenseStatusResponse(**data)


# ---------------------------------------------------------------------------
# GET/PUT /compliance/vehicles/{vehicle_id} — FR-CL-01
# ---------------------------------------------------------------------------

@router.get(
    "/vehicles/{vehicle_id}",
    response_model=ComplianceResponse,
    summary="FR-CL-01 — View vehicle compliance",
)
async def get_vehicle_compliance(
    vehicle_id: str,
    current_user: User = Depends(require_role(*_READ_WITH_DRIVER)),
    db: AsyncSession = Depends(get_db),
):
    # FR-CL-03: Driver may only view their own assigned vehicle's compliance
    from app.user.models import Role, RoleName as RN
    from app.vehicle.service import get_vehicle_by_id
    from sqlalchemy import select as sa_select
    role_result = await db.execute(sa_select(Role).where(Role.role_id == current_user.role_id))
    user_role = role_result.scalar_one()
    if user_role.name == RN.DRIVER:
        vehicle = await get_vehicle_by_id(vehicle_id, db)
        if not vehicle or vehicle.assigned_driver_id != current_user.user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    record = await comp_svc.get_vehicle_compliance(vehicle_id, db)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compliance record not found.")
    
    return ComplianceResponse(
        compliance_id=record.compliance_id,
        vehicle_id=record.vehicle_id,
        registration_expiry=str(record.registration_expiry) if record.registration_expiry else None,
        emission_expiry=str(record.emission_expiry) if record.emission_expiry else None,
        insurance_expiry=str(record.insurance_expiry) if record.insurance_expiry else None,
        insurance_provider=record.insurance_provider,
        policy_number=record.policy_number,
        status=record.status,
        created_at=record.created_at.isoformat(),
        updated_at=record.updated_at.isoformat(),
    )


@router.put(
    "/vehicles/{vehicle_id}",
    response_model=ComplianceResponse,
    summary="FR-CL-01 — Update vehicle compliance",
)
async def update_vehicle_compliance(
    vehicle_id: str,
    payload: ComplianceUpdateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_ADMIN_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Update registration, emission, or insurance expiry dates.
    **RBAC:** Admin, SuperAdmin.
    """
    try:
        record = await comp_svc.upsert_vehicle_compliance(
            vehicle_id=vehicle_id,
            payload=payload,
            actor_user_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    
    return ComplianceResponse(
        compliance_id=record.compliance_id,
        vehicle_id=record.vehicle_id,
        registration_expiry=str(record.registration_expiry) if record.registration_expiry else None,
        emission_expiry=str(record.emission_expiry) if record.emission_expiry else None,
        insurance_expiry=str(record.insurance_expiry) if record.insurance_expiry else None,
        insurance_provider=record.insurance_provider,
        policy_number=record.policy_number,
        status=record.status,
        created_at=record.created_at.isoformat(),
        updated_at=record.updated_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# FR-CL-04 — Documents
# ---------------------------------------------------------------------------

@router.get(
    "/{entity_type}/{entity_id}/docs",
    response_model=DocumentListResponse,
    summary="FR-CL-04 — List compliance documents",
)
async def list_documents(
    entity_type: str,
    entity_id: str,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    docs = await comp_svc.list_documents(db, entity_type, entity_id)
    return DocumentListResponse(
        total=len(docs),
        documents=[
            DocumentResponse(
                document_id=d.document_id,
                entity_type=d.entity_type,
                entity_id=d.entity_id,
                document_type=d.document_type,
                file_url=d.file_url,
                uploaded_by=d.uploaded_by,
                uploaded_at=d.uploaded_at.isoformat(),
                expiry_date=str(d.expiry_date) if d.expiry_date else None,
                version=d.version,
            ) for d in docs
        ]
    )


@router.post(
    "/{entity_type}/{entity_id}/docs",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-CL-04 — Upload a compliance document",
)
async def upload_document(
    entity_type: str,
    entity_id: str,
    payload: DocumentUploadRequest,
    current_user: User = Depends(require_role(*_ADMIN_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Attach an RC, Insurance, or Emission scan. File upload to storage is done out-of-band;
    this endpoint registers the URL and handles versioning.
    **RBAC:** Admin, SuperAdmin.
    """
    # Enforce URL matching for security
    if payload.entity_type != entity_type or payload.entity_id != entity_id:
        raise HTTPException(status_code=400, detail="Path and payload mismatch.")

    doc = await comp_svc.add_document(payload, current_user.user_id, db)
    return DocumentResponse(
        document_id=doc.document_id,
        entity_type=doc.entity_type,
        entity_id=doc.entity_id,
        document_type=doc.document_type,
        file_url=doc.file_url,
        uploaded_by=doc.uploaded_by,
        uploaded_at=doc.uploaded_at.isoformat(),
        expiry_date=str(doc.expiry_date) if doc.expiry_date else None,
        version=doc.version,
    )
