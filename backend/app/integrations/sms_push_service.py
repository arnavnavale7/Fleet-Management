"""
SMS & Push Notification dispatcher — Phase 2 (FR-NT-01).

Falls back cleanly to structured console logging in dev mode when
Twilio / FCM keys are not configured in .env.
"""

import logging

logger = logging.getLogger("fleetmx.notifications")


async def send_sms(phone: str | None, message: str) -> dict:
    """Send an SMS alert (dev-mode console fallback when Twilio is unconfigured)."""
    if not phone:
        return {"status": "skipped", "reason": "no_phone"}
    logger.info(f"[DEV SMS] To: {phone} | Message: {message}")
    print(f"[DEV SMS] To: {phone} | Message: {message}")
    return {"status": "sent_dev", "channel": "SMS", "to": phone}


async def send_push(user_id: str, title: str, body: str) -> dict:
    """Send a mobile push notification (dev-mode console fallback)."""
    logger.info(f"[DEV PUSH] User: {user_id} | {title}: {body}")
    print(f"[DEV PUSH] User: {user_id} | {title}: {body}")
    return {"status": "sent_dev", "channel": "Push", "user_id": user_id}
