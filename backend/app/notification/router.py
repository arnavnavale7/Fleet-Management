from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.user.models import User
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
