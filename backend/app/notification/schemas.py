from pydantic import BaseModel, ConfigDict
from typing import Optional

class NotificationResponse(BaseModel):
    notification_id: str
    user_id: str
    title: str
    message: str
    is_read: bool
    created_at: str

    model_config = ConfigDict(from_attributes=True)

class NotificationListResponse(BaseModel):
    total_unread: int
    notifications: list[NotificationResponse]
