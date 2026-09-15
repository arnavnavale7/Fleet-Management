"""
Compliance service — business logic for FR-CL-01 through FR-CL-04.
"""

from datetime import date, datetime
from typing import Optional

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.compliance.models import Compliance, ComplianceStatus, Document
from app.compliance.schemas import ComplianceUpdateRequest, DocumentUploadRequest
from app.user.models import Driver, User
from app.vehicle.models import Vehicle


# Thresholds for proactive alerts (FR-CL-02 acceptance criteria)
ALERT_DAYS_THRESHOLDS = [30, 15, 7, 1, 0]


# ---------------------------------------------------------------------------
# FR-CL-01 — Vehicle Compliance Tracking
# ---------------------------------------------------------------------------

def _determine_compliance_status(record: Compliance) -> str:
    """Evaluate overall status based on expiries."""
    today = date.today()
    expiries = [
        e for e in [record.registration_expiry, record.emission_expiry, record.insurance_expiry]
        if e is not None
    ]
    if not expiries:
        return ComplianceStatus.COMPLIANT.value

    min_expiry = min(expiries)
    days_left = (min_expiry - today).days

    if days_left < 0:
        return ComplianceStatus.EXPIRED.value
    elif days_left <= 30:
        return ComplianceStatus.DUE.value
    else:
        return ComplianceStatus.COMPLIANT.value


async def upsert_vehicle_compliance(
    vehicle_id: str,
    payload: ComplianceUpdateRequest,
    actor_user_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Compliance:
    """
    Update or create a compliance record for a vehicle.
    """
    v_result = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == vehicle_id))
    if not v_result.scalar_one_or_none():
        raise ValueError("Vehicle not found.")

    c_result = await db.execute(select(Compliance).where(Compliance.vehicle_id == vehicle_id))
    record = c_result.scalar_one_or_none()

    before_state = None
    if record:
        before_state = {
            "registration_expiry": str(record.registration_expiry) if record.registration_expiry else None,
            "emission_expiry": str(record.emission_expiry) if record.emission_expiry else None,
            "insurance_expiry": str(record.insurance_expiry) if record.insurance_expiry else None,
            "status": record.status,
        }
        if payload.registration_expiry is not None:
            record.registration_expiry = payload.registration_expiry
        if payload.emission_expiry is not None:
            record.emission_expiry = payload.emission_expiry
        if payload.insurance_expiry is not None:
            record.insurance_expiry = payload.insurance_expiry
        if payload.insurance_provider is not None:
            record.insurance_provider = payload.insurance_provider
        if payload.policy_number is not None:
            record.policy_number = payload.policy_number
    else:
        record = Compliance(
            vehicle_id=vehicle_id,
            registration_expiry=payload.registration_expiry,
            emission_expiry=payload.emission_expiry,
            insurance_expiry=payload.insurance_expiry,
            insurance_provider=payload.insurance_provider,
            policy_number=payload.policy_number,
        )
        db.add(record)

    record.status = _determine_compliance_status(record)
    await db.flush()

    after_state = {
        "registration_expiry": str(record.registration_expiry) if record.registration_expiry else None,
        "emission_expiry": str(record.emission_expiry) if record.emission_expiry else None,
        "insurance_expiry": str(record.insurance_expiry) if record.insurance_expiry else None,
        "status": record.status,
    }

    await write_audit_log(
        db=db,
        actor_user_id=actor_user_id,
        action="compliance.upsert",
        entity_type="Compliance",
        entity_id=record.compliance_id,
        before_state=before_state,
        after_state=after_state,
        request=request,
    )

    await db.commit()
    await db.refresh(record)
    return record


async def get_vehicle_compliance(vehicle_id: str, db: AsyncSession) -> Optional[Compliance]:
    result = await db.execute(select(Compliance).where(Compliance.vehicle_id == vehicle_id))
    return result.scalar_one_or_none()


# ---------------------------------------------------------------------------
# FR-CL-02 — Proactive renewal alerts
# ---------------------------------------------------------------------------

async def check_expiring_items(db: AsyncSession) -> list[dict]:
    """
    Returns items expiring within 30 days or already expired.
    Checks both Vehicle Compliance and Driver Licenses.
    """
    today = date.today()
    alerts = []

    # 1. Vehicles
    c_query = select(Compliance, Vehicle).join(Vehicle, Compliance.vehicle_id == Vehicle.vehicle_id)
    c_result = await db.execute(c_query)
    for comp, veh in c_result:
        items = [
            ("Registration", comp.registration_expiry),
            ("Emission", comp.emission_expiry),
            ("Insurance", comp.insurance_expiry),
        ]
        
        needs_update = False
        
        for name, exp in items:
            if not exp:
                continue
            days_left = (exp - today).days
            if days_left <= 30:
                alerts.append({
                    "entity_type": "Vehicle",
                    "entity_id": veh.vehicle_id,
                    "identifier": veh.registration_no,
                    "compliance_item": name,
                    "expiry_date": str(exp),
                    "days_remaining": days_left,
                    "status": ComplianceStatus.EXPIRED.value if days_left < 0 else ComplianceStatus.DUE.value
                })
        
        # If any item expired, update overall status
        new_status = _determine_compliance_status(comp)
        if comp.status != new_status:
            comp.status = new_status
            needs_update = True

    # 2. Drivers
    d_query = select(Driver, User).join(User, Driver.driver_id == User.user_id)
    d_result = await db.execute(d_query)
    for driver, user in d_result:
        if driver.license_expiry:
            # handle datetime to date conversion since license_expiry is DateTime in DB
            exp_date = driver.license_expiry.date() if isinstance(driver.license_expiry, datetime) else driver.license_expiry
            days_left = (exp_date - today).days
            if days_left <= 30:
                alerts.append({
                    "entity_type": "Driver",
                    "entity_id": driver.driver_id,
                    "identifier": user.name,
                    "compliance_item": "License",
                    "expiry_date": str(exp_date),
                    "days_remaining": days_left,
                    "status": ComplianceStatus.EXPIRED.value if days_left < 0 else ComplianceStatus.DUE.value
                })

    await db.commit()
    # Sort by most critical first
    alerts.sort(key=lambda x: x["days_remaining"])
    return alerts


# ---------------------------------------------------------------------------
# FR-CL-03 — Driver License Status
# ---------------------------------------------------------------------------

async def get_driver_license_status(driver_id: str, db: AsyncSession) -> dict:
    d_result = await db.execute(
        select(Driver, User)
        .join(User, Driver.driver_id == User.user_id)
        .where(Driver.driver_id == driver_id)
    )
    row = d_result.first()
    if not row:
        raise ValueError("Driver not found.")
    
    driver, user = row
    
    today = date.today()
    status = ComplianceStatus.COMPLIANT.value
    days_left = None
    exp_str = None
    
    if driver.license_expiry:
        exp_date = driver.license_expiry.date() if isinstance(driver.license_expiry, datetime) else driver.license_expiry
        exp_str = str(exp_date)
        days_left = (exp_date - today).days
        if days_left < 0:
            status = ComplianceStatus.EXPIRED.value
        elif days_left <= 30:
            status = ComplianceStatus.DUE.value

    return {
        "driver_id": driver.driver_id,
        "name": user.name,
        "license_no": driver.license_no,
        "license_class": driver.license_class,
        "license_expiry": exp_str,
        "days_remaining": days_left,
        "status": status,
    }


# ---------------------------------------------------------------------------
# FR-CL-04 — Document Repository
# ---------------------------------------------------------------------------

async def add_document(
    payload: DocumentUploadRequest,
    uploader_id: str,
    db: AsyncSession,
) -> Document:
    # Auto-increment version if a document of same type exists for this entity
    v_result = await db.execute(
        select(func.max(Document.version)).where(
            Document.entity_type == payload.entity_type,
            Document.entity_id == payload.entity_id,
            Document.document_type == payload.document_type.value
        )
    )
    max_version = v_result.scalar() or 0

    doc = Document(
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        document_type=payload.document_type.value,
        file_url=payload.file_url,
        uploaded_by=uploader_id,
        expiry_date=payload.expiry_date,
        version=max_version + 1,
    )
    db.add(doc)
    
    # Audit log
    await write_audit_log(
        db=db,
        actor_user_id=uploader_id,
        action="document.upload",
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        before_state=None,
        after_state={"document_type": doc.document_type, "version": doc.version, "url": doc.file_url},
    )
    
    await db.commit()
    await db.refresh(doc)
    return doc


async def list_documents(
    db: AsyncSession,
    entity_type: str,
    entity_id: str,
) -> list[Document]:
    query = select(Document).where(
        Document.entity_type == entity_type,
        Document.entity_id == entity_id
    ).order_by(Document.uploaded_at.desc())
    
    result = await db.execute(query)
    return list(result.scalars().all())
