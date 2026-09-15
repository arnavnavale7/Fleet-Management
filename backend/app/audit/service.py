"""
Shared audit helper — used by every module to write AuditLog entries.

Usage:
    from app.audit.service import write_audit_log

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="vehicle.create",
        entity_type="Vehicle",
        entity_id=vehicle.vehicle_id,
        before_state=None,
        after_state=vehicle_dict,
        request=request,          # FastAPI Request — used to extract IP
    )
"""

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditLog


async def write_audit_log(
    db: AsyncSession,
    action: str,
    entity_type: str,
    entity_id: str,
    actor_user_id: str | None = None,
    before_state: dict | None = None,
    after_state: dict | None = None,
    remarks: str | None = None,
    request: Request | None = None,
) -> AuditLog:
    """
    Write a single, immutable AuditLog row.

    Called synchronously within the same DB session as the action that
    triggered it — guarantees the log entry is written in the same
    transaction (FR-AU-01 acceptance criteria).
    """
    ip_address: str | None = None
    if request:
        # Respect X-Forwarded-For when behind Railway/Render proxy
        forwarded = request.headers.get("x-forwarded-for")
        ip_address = forwarded.split(",")[0].strip() if forwarded else request.client.host

    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_state=before_state,
        after_state=after_state,
        ip_address=ip_address,
        remarks=remarks,
    )
    db.add(entry)
    # Caller is responsible for committing — do not commit here so the
    # audit entry rolls back with the parent transaction on failure.
    return entry
