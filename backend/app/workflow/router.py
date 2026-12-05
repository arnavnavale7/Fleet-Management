"""Workflow & SLA Escalation router (Phase 2 — FR-WF-01, FR-WF-02)."""

from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_role
from app.database import get_db
from app.disposal.models import ApprovalRequest, ApprovalRequestType
from app.user.models import Role, RoleName, User
from app.workflow import service as wf_svc

router = APIRouter(prefix="/workflows", tags=["Workflows & Approvals"])

_READ_ROLES = (RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)


class WorkflowCreateRequest(BaseModel):
    request_type: ApprovalRequestType = ApprovalRequestType.EXPENSE_APPROVAL
    entity_id: str = Field(..., min_length=1, max_length=36)
    chain_roles: list[str] = Field(default_factory=lambda: ["Accounts", "Manager"])
    sla_hours: int = Field(default=48, ge=1, le=720)


class WorkflowActionRequest(BaseModel):
    action: Literal["Approve", "Reject"]
    remarks: str = Field(..., min_length=2, max_length=1000)


class WorkflowResponse(BaseModel):
    request_id: str
    request_type: str
    entity_id: str
    requested_by: str
    status: str
    sla_deadline: Optional[str] = None
    chain: list[str]
    current_step: int
    current_step_role: str
    history: list[dict]
    created_at: str


def _to_response(req: ApprovalRequest) -> WorkflowResponse:
    meta = wf_svc.parse_workflow_meta(req.remarks)
    chain = meta.get("chain", ["Manager"])
    step_idx = meta.get("current_step", 0)
    step_role = chain[step_idx] if step_idx < len(chain) else "Completed"
    if str(req.status) in ("SLA_Breached", "ApprovalRequestStatus.SLA_BREACHED"):
        step_role = "SuperAdmin (Escalated)"

    return WorkflowResponse(
        request_id=req.request_id,
        request_type=req.request_type.value if hasattr(req.request_type, "value") else str(req.request_type),
        entity_id=req.entity_id,
        requested_by=req.requested_by,
        status=req.status.value if hasattr(req.status, "value") else str(req.status),
        sla_deadline=req.sla_deadline.isoformat() if req.sla_deadline else None,
        chain=chain,
        current_step=step_idx,
        current_step_role=step_role,
        history=meta.get("history", []),
        created_at=req.created_at.isoformat(),
    )


@router.get("/approvals", response_model=list[WorkflowResponse], summary="List workflow approval requests")
async def list_approvals(
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    query = select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc())
    if status_filter:
        query = query.where(ApprovalRequest.status == status_filter)
    result = await db.execute(query)
    return [_to_response(r) for r in result.scalars().all()]


@router.post(
    "/approvals",
    response_model=WorkflowResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-WF-01 — Create multi-step approval workflow",
)
async def create_approval(
    payload: WorkflowCreateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    req = await wf_svc.create_approval_workflow(
        db=db,
        request_type=payload.request_type,
        entity_id=payload.entity_id,
        requested_by=current_user.user_id,
        chain_roles=payload.chain_roles,
        sla_hours=payload.sla_hours,
        request=request,
    )
    return _to_response(req)


@router.post(
    "/approvals/{request_id}/action",
    response_model=WorkflowResponse,
    summary="FR-WF-01/03 — Approve or reject workflow step with mandatory remarks",
)
async def act_on_approval(
    request_id: str,
    payload: WorkflowActionRequest,
    request: Request,
    current_user: User = Depends(require_role(RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    role_res = await db.execute(select(Role).where(Role.role_id == current_user.role_id))
    role_obj = role_res.scalar_one()
    role_name = role_obj.name.value if hasattr(role_obj.name, "value") else str(role_obj.name)

    try:
        req = await wf_svc.process_workflow_action(
            db=db,
            request_id=request_id,
            action=payload.action,
            remarks=payload.remarks,
            actor_user=current_user,
            actor_role_name=role_name,
            request=request,
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return _to_response(req)


@router.post("/check-sla", summary="FR-WF-02 — Check & escalate overdue SLA approvals")
async def trigger_sla_check(
    current_user: User = Depends(require_role(RoleName.MANAGER, RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    escalated_count = await wf_svc.check_and_escalate_sla_breaches(
        db=db, actor_user_id=current_user.user_id
    )
    return {"escalated_count": escalated_count}
