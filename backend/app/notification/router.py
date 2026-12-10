from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.integrations.sms_push_service import send_push, send_sms
from app.notification.models import Notification
from app.user.models import Role, RoleName, User, UserStatus
from app.vehicle.models import Vehicle
from app.notification.schemas import NotificationListResponse, NotificationResponse
from app.notification import service as notification_svc

router = APIRouter(prefix="/notifications", tags=["Notifications"])

def _notif_to_response(n) -> NotificationResponse:
    return NotificationResponse(
        notification_id=n.notification_id,
        user_id=n.user_id,
        title=n.title,
        message=n.message,
        is_read=n.is_read,
        created_at=n.created_at.isoformat()
    )

@router.get(
    "",
    response_model=NotificationListResponse,
    summary="FR-NT-02 — List user notifications",
)
async def list_notifications(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List notifications for the logged-in user.
    """
    total_unread, notifs = await notification_svc.list_notifications(
        db=db,
        user_id=current_user.user_id,
        skip=skip,
        limit=limit
    )
    return NotificationListResponse(
        total_unread=total_unread,
        notifications=[_notif_to_response(n) for n in notifs]
    )

@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark notification as read",
)
async def mark_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    notif = await notification_svc.mark_as_read(
        db=db,
        user_id=current_user.user_id,
        notification_id=notification_id
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    return _notif_to_response(notif)


class SosAlertRequest(BaseModel):
    vehicle_id: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    message: Optional[str] = None


@router.post(
    "/sos",
    status_code=status.HTTP_201_CREATED,
    summary="Eagle Security SOS / Panic Alert from Driver App",
)
async def trigger_sos_alert(
    payload: SosAlertRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    vehicle_label = "Unassigned Vehicle"
    if payload.vehicle_id:
        v_res = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == payload.vehicle_id))
        v = v_res.scalar_one_or_none()
        if v:
            vehicle_label = f"{v.registration_no} ({v.make or ''} {v.model or ''})".strip()

    gps_text = (
        f"GPS: {payload.lat:.5f}, {payload.lng:.5f}"
        if payload.lat is not None and payload.lng is not None
        else "GPS: Unavailable"
    )
    extra = f" Note: {payload.message}" if payload.message else ""
    alert_msg = f"Driver {current_user.name} ({current_user.email}) triggered an SOS alert on {vehicle_label}. {gps_text}.{extra}"

    # Notify all active Admin, Manager, SuperAdmin users
    rec_res = await db.execute(
        select(User)
        .join(Role, User.role_id == Role.role_id)
        .where(
            Role.name.in_([RoleName.ADMIN, RoleName.MANAGER, RoleName.SUPERADMIN]),
            User.status == UserStatus.ACTIVE,
        )
    )
    recipients = rec_res.scalars().all()

    for rec in recipients:
        db.add(
            Notification(
                user_id=rec.user_id,
                title="🚨 SOS PANIC ALERT",
                message=alert_msg,
            )
        )
        await send_push(rec.user_id, "🚨 SOS PANIC ALERT", alert_msg)
        if rec.phone:
            await send_sms(rec.phone, alert_msg)

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="sos.panic_alert",
        entity_type="User",
        entity_id=current_user.user_id,
        after_state={
            "vehicle": vehicle_label,
            "lat": payload.lat,
            "lng": payload.lng,
            "notified_count": len(recipients),
        },
        request=request,
    )
    await db.commit()
    return {"status": "dispatched", "notified_count": len(recipients), "message": alert_msg}
