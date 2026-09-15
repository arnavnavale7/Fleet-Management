from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from typing import Tuple, Optional
import logging

from app.notification.models import Notification

logger = logging.getLogger(__name__)

async def create_notification(
    db: AsyncSession,
    user_id: str,
    title: str,
    message: str,
) -> Notification:
    """Helper to create an in-app notification synchronously in the current transaction."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message
    )
    db.add(notif)
    return notif

async def list_notifications(
    db: AsyncSession,
    user_id: str,
    skip: int = 0,
    limit: int = 50,
) -> Tuple[int, list[Notification]]:
    """Returns unread count and the paginated list of notifications for a user."""
    
    # Get unread count
    count_q = select(func.count()).select_from(Notification).where(
        Notification.user_id == user_id, 
        Notification.is_read == False
    )
    total_unread = (await db.execute(count_q)).scalar_one()

    # Get notifications (newest first, optionally unread first)
    query = select(Notification).where(Notification.user_id == user_id)
    query = query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
    
    result = await db.execute(query)
    notifications = list(result.scalars().all())

    return total_unread, notifications

async def mark_as_read(
    db: AsyncSession,
    user_id: str,
    notification_id: str,
) -> Optional[Notification]:
    query = select(Notification).where(
        Notification.notification_id == notification_id,
        Notification.user_id == user_id
    )
    result = await db.execute(query)
    notif = result.scalar_one_or_none()
    
    if notif and not notif.is_read:
        notif.is_read = True
        await db.commit()
        await db.refresh(notif)
        
    return notif
