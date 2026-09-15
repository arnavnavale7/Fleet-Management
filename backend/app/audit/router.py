"""
Audit Log router — FR-AU-01 (Immutable Audit Trail).

GET /api/v1/audit-logs   — List audit log entries with filtering and pagination.

RBAC per §7:
  SuperAdmin  — Full access (all entries).
  Manager     — View own team entries only (filtered by actor_user_id scope in future Phase 2).
               For MVP, Manager sees all entries (same as SuperAdmin — scoping by team is Phase 2).
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_role
from app.database import get_db
from app.audit.models import AuditLog
from app.user.models import RoleName, User
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/audit-logs", tags=["Audit"])

_AUDIT_ROLES = (RoleName.SUPERADMIN, RoleName.MANAGER)


class AuditLogResponse(BaseModel):
    audit_log_id: str
    actor_user_id: Optional[str]
    action: str
    entity_type: str
    entity_id: str
    before_state: Optional[dict]
    after_state: Optional[dict]
    ip_address: Optional[str]
    remarks: Optional[str]
    timestamp: str

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    total: int
    logs: list[AuditLogResponse]


@router.get(
    "",
    response_model=AuditLogListResponse,
    summary="FR-AU-01 — List immutable audit log entries",
)
async def list_audit_logs(
    actor_user_id: Optional[str] = Query(None, description="Filter by actor user ID"),
    entity_type: Optional[str] = Query(None, description="Filter by entity type (e.g. Vehicle, Trip)"),
    entity_id: Optional[str] = Query(None, description="Filter by specific entity ID"),
    action: Optional[str] = Query(None, description="Filter by action (e.g. vehicle.create)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(*_AUDIT_ROLES)),
    db: AsyncSession = Depends(get_db),
) -> AuditLogListResponse:
    """
    Returns paginated, filtered audit log entries. Entries are immutable — no
    UPDATE or DELETE is possible at the database level (FR-AU-01).

    **RBAC:** SuperAdmin (full), Manager (full at MVP — team-scoping in Phase 2).
    """
    query = select(AuditLog)

    if actor_user_id:
        query = query.where(AuditLog.actor_user_id == actor_user_id)
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id:
        query = query.where(AuditLog.entity_id == entity_id)
    if action:
        query = query.where(AuditLog.action.ilike(f"%{action}%"))

    # Count before pagination
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar_one()

    # Apply order and pagination — newest first
    query = query.order_by(desc(AuditLog.timestamp)).offset(skip).limit(limit)
    result = await db.execute(query)
    logs = list(result.scalars().all())

    return AuditLogListResponse(
        total=total,
        logs=[
            AuditLogResponse(
                audit_log_id=log.audit_log_id,
                actor_user_id=log.actor_user_id,
                action=log.action,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                before_state=log.before_state,
                after_state=log.after_state,
                ip_address=log.ip_address,
                remarks=log.remarks,
                timestamp=log.timestamp.isoformat(),
            )
            for log in logs
        ],
    )
