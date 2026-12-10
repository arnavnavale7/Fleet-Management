"""Incident / Accident reporting router."""

import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.incident.models import Incident, IncidentSeverity, IncidentStatus
from app.integrations.sms_push_service import send_push, send_sms
from app.notification.models import Notification
from app.user.models import Role, RoleName, User, UserStatus
from app.vehicle.models import Vehicle

router = APIRouter(prefix="/incidents", tags=["Incidents"])


class IncidentCreateRequest(BaseModel):
    vehicle_id: str
    trip_id: Optional[str] = None
    severity: IncidentSeverity = IncidentSeverity.MODERATE
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=3, max_length=2000)
    lat: Optional[float] = None
    lng: Optional[float] = None
    location_text: Optional[str] = Field(None, max_length=255)
    photos: list[str] = Field(default_factory=list)


class IncidentUpdateRequest(BaseModel):
    status: IncidentStatus


class IncidentResponse(BaseModel):
    incident_id: str
    vehicle_id: str
    driver_id: str
    trip_id: Optional[str] = None
    severity: str
    title: str
    description: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    location_text: Optional[str] = None
    photos: list[str]
    status: str
    created_at: str


def _to_response(inc: Incident) -> IncidentResponse:
    try:
        photos = json.loads(inc.photos_json or "[]")
        if not isinstance(photos, list):
            photos = []
    except json.JSONDecodeError:
        photos = []

    return IncidentResponse(
        incident_id=inc.incident_id,
        vehicle_id=inc.vehicle_id,
        driver_id=inc.driver_id,
        trip_id=inc.trip_id,
        severity=inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity),
        title=inc.title,
        description=inc.description,
        lat=inc.lat,
        lng=inc.lng,
        location_text=inc.location_text,
        photos=photos,
        status=inc.status.value if hasattr(inc.status, "value") else str(inc.status),
        created_at=inc.created_at.isoformat(),
    )


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Report a trip accident / incident with photos and GPS location",
)
async def report_incident(
    payload: IncidentCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    v_res = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == payload.vehicle_id))
    vehicle = v_res.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    inc = Incident(
        vehicle_id=payload.vehicle_id,
        driver_id=current_user.user_id,
        trip_id=payload.trip_id,
        severity=payload.severity,
        title=payload.title.strip(),
        description=payload.description.strip(),
        lat=payload.lat,
        lng=payload.lng,
        location_text=payload.location_text.strip() if payload.location_text else None,
        photos_json=json.dumps(payload.photos[:6]),  # up to 6 photos
        status=IncidentStatus.REPORTED,
    )
    db.add(inc)
    await db.flush()

    gps_info = (
        f"GPS: {payload.lat:.5f}, {payload.lng:.5f}"
        if payload.lat is not None and payload.lng is not None
        else (payload.location_text or "Location not provided")
    )
    alert_msg = (
        f"[{payload.severity.value}] {vehicle.registration_no} — {inc.title}. "
        f"Reported by {current_user.name}. {gps_info}."
    )

    # Notify active Admin, Manager, SuperAdmin users
    rec_res = await db.execute(
        select(User)
        .join(Role, User.role_id == Role.role_id)
        .where(
            Role.name.in_([RoleName.ADMIN, RoleName.MANAGER, RoleName.SUPERADMIN]),
            User.status == UserStatus.ACTIVE,
        )
    )
    for rec in rec_res.scalars().all():
        db.add(
            Notification(
                user_id=rec.user_id,
                title=f"🚨 Accident Reported ({payload.severity.value})",
                message=alert_msg,
            )
        )
        await send_push(rec.user_id, "🚨 Accident Reported", alert_msg)
        if rec.phone and payload.severity in (IncidentSeverity.SEVERE, IncidentSeverity.CRITICAL):
            await send_sms(rec.phone, alert_msg)

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="incident.report",
        entity_type="Incident",
        entity_id=inc.incident_id,
        after_state={
            "vehicle_id": inc.vehicle_id,
            "severity": payload.severity.value,
            "title": inc.title,
            "photo_count": len(payload.photos[:6]),
        },
        request=request,
    )
    await db.commit()
    await db.refresh(inc)
    return _to_response(inc)


@router.get("", response_model=list[IncidentResponse], summary="List reported accidents/incidents")
async def list_incidents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    role_res = await db.execute(select(Role).where(Role.role_id == current_user.role_id))
    role_obj = role_res.scalar_one()

    query = select(Incident).order_by(Incident.created_at.desc())
    if role_obj.name == RoleName.DRIVER:
        query = query.where(Incident.driver_id == current_user.user_id)

    result = await db.execute(query)
    return [_to_response(inc) for inc in result.scalars().all()]


@router.patch(
    "/{incident_id}",
    response_model=IncidentResponse,
    summary="Update accident/incident status (Admin/Manager/SuperAdmin)",
)
async def update_incident_status(
    incident_id: str,
    payload: IncidentUpdateRequest,
    request: Request,
    current_user: User = Depends(
        require_role(RoleName.ADMIN, RoleName.MANAGER, RoleName.SUPERADMIN)
    ),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Incident).where(Incident.incident_id == incident_id))
    inc = res.scalar_one_or_none()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    before_status = inc.status.value if hasattr(inc.status, "value") else str(inc.status)
    inc.status = payload.status
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="incident.update_status",
        entity_type="Incident",
        entity_id=inc.incident_id,
        before_state={"status": before_status},
        after_state={"status": payload.status.value},
        request=request,
    )
    await db.commit()
    await db.refresh(inc)
    return _to_response(inc)
