"""
Workflow & SLA Escalation service — Phase 2 (FR-WF-01, FR-WF-02).

Uses the existing ApprovalRequest table and stores multi-step chain state
in `remarks` JSON:
{
    "chain": ["Accounts", "Manager"],
    "current_step": 0,
    "history": [{"step": 0, "role": "Accounts", "actor_id": "...", "action": "Approved", "remarks": "...", "at": "..."}]
}
"""

import json
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.disposal.models import (
    ApprovalRequest,
    ApprovalRequestStatus,
    ApprovalRequestType,
    Disposal,
)
from app.notification.models import Notification
from app.user.models import Role, RoleName, User, UserStatus


def parse_workflow_meta(raw_remarks: str | None) -> dict:
    """Safely parse workflow metadata JSON from ApprovalRequest.remarks."""
    if not raw_remarks:
        return {"chain": ["Manager"], "current_step": 0, "history": []}
    try:
        data = json.loads(raw_remarks)
        if isinstance(data, dict) and "chain" in data:
            return data
        if isinstance(data, list):
            return {"chain": ["Manager"], "current_step": 0, "history": data}
    except json.JSONDecodeError:
        pass
    return {"chain": ["Manager"], "current_step": 0, "history": [{"remarks": raw_remarks}]}


async def create_approval_workflow(
    db: AsyncSession,
    request_type: ApprovalRequestType,
    entity_id: str,
    requested_by: str,
    chain_roles: list[str] | None = None,
    sla_hours: int = 48,
    request: Optional[Request] = None,
) -> ApprovalRequest:
    """Create a multi-step approval workflow item with an SLA deadline."""
    chain = chain_roles if chain_roles else ["Accounts", "Manager"]
    meta = {"chain": chain, "current_step": 0, "history": []}
    req = ApprovalRequest(
        request_type=request_type,
        entity_id=entity_id,
        requested_by=requested_by,
        status=ApprovalRequestStatus.PENDING,
        sla_deadline=datetime.utcnow() + timedelta(hours=sla_hours),
        remarks=json.dumps(meta),
    )
    db.add(req)
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=requested_by,
        action="workflow.create",
        entity_type="ApprovalRequest",
        entity_id=req.request_id,
        after_state={"type": request_type.value, "chain": chain, "sla_hours": sla_hours},
        request=request,
    )
    return req


async def process_workflow_action(
    db: AsyncSession,
    request_id: str,
    action: str,
    remarks: str,
    actor_user: User,
    actor_role_name: str,
    request: Optional[Request] = None,
) -> ApprovalRequest:
    """
    Advance or finalize a multi-step ApprovalRequest (FR-WF-01, FR-WF-03).
    """
    result = await db.execute(
        select(ApprovalRequest).where(ApprovalRequest.request_id == request_id)
    )
    req = result.scalar_one_or_none()
    if not req:
        raise ValueError("Approval request not found.")

    if req.status in (ApprovalRequestStatus.APPROVED, ApprovalRequestStatus.REJECTED):
        raise ValueError(f"Approval request is already {req.status}.")

    meta = parse_workflow_meta(req.remarks)
    chain: list[str] = meta.get("chain", ["Manager"])
    step_idx: int = meta.get("current_step", 0)
    expected_role = chain[step_idx] if step_idx < len(chain) else "SuperAdmin"

    # Allow SuperAdmin override at any step (including SLA_Breached / Escalated)
    if actor_role_name != RoleName.SUPERADMIN.value and actor_role_name != expected_role:
        raise PermissionError(
            f"Current step requires '{expected_role}' role (or SuperAdmin)."
        )

    history = meta.get("history", [])
    history.append(
        {
            "step": step_idx,
            "role": actor_role_name,
            "actor_id": actor_user.user_id,
            "action": action,
            "remarks": remarks.strip(),
            "at": datetime.utcnow().isoformat(),
        }
    )
    meta["history"] = history

    before_status = str(req.status)
    if action == "Reject":
        req.status = ApprovalRequestStatus.REJECTED
    elif action == "Approve":
        if step_idx + 1 < len(chain):
            meta["current_step"] = step_idx + 1
            req.status = ApprovalRequestStatus.PENDING
        else:
            req.status = ApprovalRequestStatus.APPROVED
    else:
        raise ValueError("Action must be 'Approve' or 'Reject'.")

    req.current_approver = actor_user.user_id
    req.remarks = json.dumps(meta)
    await db.flush()

    # Sync linked Disposal if applicable and finalized
    if req.request_type == ApprovalRequestType.DISPOSAL_APPROVAL and req.status in (
        ApprovalRequestStatus.APPROVED,
        ApprovalRequestStatus.REJECTED,
    ):
        disp_res = await db.execute(select(Disposal).where(Disposal.disposal_id == req.entity_id))
        disposal = disp_res.scalar_one_or_none()
        if disposal:
            disposal.status = req.status
            disposal.approved_by = actor_user.user_id

    await write_audit_log(
        db=db,
        actor_user_id=actor_user.user_id,
        action=f"workflow.{action.lower()}",
        entity_type="ApprovalRequest",
        entity_id=req.request_id,
        before_state={"status": before_status, "step": step_idx},
        after_state={"status": str(req.status), "step": meta["current_step"], "remarks": remarks},
        request=request,
    )
    return req


async def check_and_escalate_sla_breaches(
    db: AsyncSession,
    actor_user_id: str | None = None,
) -> int:
    """
    FR-WF-02: Find all Pending ApprovalRequests past `sla_deadline`,
    mark them SLA_Breached, escalate to SuperAdmin, and notify SuperAdmins.
    Returns count of newly breached requests.
    """
    now = datetime.utcnow()
    result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.status == ApprovalRequestStatus.PENDING,
            ApprovalRequest.sla_deadline.is_not(None),
            ApprovalRequest.sla_deadline < now,
        )
    )
    overdue = result.scalars().all()
    if not overdue:
        return 0

    # Find SuperAdmins to notify
    sa_res = await db.execute(
        select(User)
        .join(Role, User.role_id == Role.role_id)
        .where(Role.name == RoleName.SUPERADMIN, User.status == UserStatus.ACTIVE)
    )
    superadmins = sa_res.scalars().all()

    count = 0
    for req in overdue:
        req.status = ApprovalRequestStatus.SLA_BREACHED
        meta = parse_workflow_meta(req.remarks)
        meta["history"].append(
            {
                "step": meta.get("current_step", 0),
                "role": "System",
                "action": "SLA_Breached",
                "remarks": "SLA deadline exceeded — escalated to SuperAdmin.",
                "at": now.isoformat(),
            }
        )
        req.remarks = json.dumps(meta)

        for sa in superadmins:
            db.add(
                Notification(
                    user_id=sa.user_id,
                    title="SLA Breach Escalation",
                    message=(
                        f"{req.request_type.value if hasattr(req.request_type, 'value') else req.request_type} "
                        f"({req.entity_id[:8]}...) breached its SLA deadline and was escalated."
                    ),
                )
            )

        await write_audit_log(
            db=db,
            actor_user_id=actor_user_id,
            action="workflow.sla_breach_escalate",
            entity_type="ApprovalRequest",
            entity_id=req.request_id,
            before_state={"status": ApprovalRequestStatus.PENDING.value},
            after_state={"status": ApprovalRequestStatus.SLA_BREACHED.value},
        )
        count += 1

    await db.flush()
    return count
