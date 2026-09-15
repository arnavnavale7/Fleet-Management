"""
Disposal router — FR-TCO-03, FR-WF-03.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.disposal import service as disposal_svc
from app.disposal.schemas import (
    ApprovalActionPayload,
    DisposalRequestPayload,
    DisposalRequestResponse,
    DisposalListResponse,
    FinalizeDisposalPayload,
)
from app.user.models import RoleName, User


router = APIRouter(prefix="/disposals", tags=["Disposal"])

@router.get(
    "",
    response_model=DisposalListResponse,
    summary="List disposal requests (Manager/SuperAdmin queue)",
)
async def list_disposals(
    status: str | None = None,
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_role(RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    total, disposals = await disposal_svc.list_disposals(db, status=status, skip=skip, limit=limit)
    return DisposalListResponse(
        total=total,
        disposals=[DisposalRequestResponse.model_validate(d) for d in disposals]
    )

@router.post(
    "/{vehicle_id}/request",
    response_model=DisposalRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-TCO-03 — Admin requests disposal",
)
async def request_disposal(
    vehicle_id: str,
    payload: DisposalRequestPayload,
    request: Request,
    current_user: User = Depends(require_role(RoleName.ADMIN, RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    try:
        disposal = await disposal_svc.request_disposal(
            vehicle_id=vehicle_id,
            payload=payload,
            actor_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return DisposalRequestResponse.model_validate(disposal)


@router.post(
    "/{disposal_id}/approve",
    response_model=DisposalRequestResponse,
    summary="FR-WF-03 — Manager approves or rejects disposal",
)
async def approve_or_reject_disposal(
    disposal_id: str,
    payload: ApprovalActionPayload,
    request: Request,
    current_user: User = Depends(require_role(RoleName.MANAGER, RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """
    Manager or SuperAdmin action. 
    Requires remarks (FR-WF-03).
    """
    if not payload.remarks or not payload.remarks.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Remarks are mandatory.")

    try:
        disposal = await disposal_svc.approve_or_reject_disposal(
            disposal_id=disposal_id,
            payload=payload,
            actor_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Notifications (best-effort)
    try:
        from app.integrations.email_service import send_disposal_status_notification
        from app.notification.service import create_notification
        from app.user.models import User as UserModel
        from sqlalchemy import select as sa_select
        
        # Notify the original requester
        if disposal.requested_by:
            requester_result = await db.execute(sa_select(UserModel).where(UserModel.user_id == disposal.requested_by))
            requester = requester_result.scalar_one_or_none()
            if requester:
                # Email
                send_disposal_status_notification(
                    to_email=requester.email,
                    to_name=requester.name,
                    vehicle_label=disposal.vehicle_id,
                    new_status=disposal.status,
                    notes=payload.remarks
                )
                # In-App
                await create_notification(
                    db=db,
                    user_id=requester.user_id,
                    title=f"Disposal Request {disposal.status}",
                    message=f"Your disposal request for vehicle {disposal.vehicle_id} has been {disposal.status}."
                )
                await db.commit()
    except Exception as notify_err:
        import logging
        logging.getLogger(__name__).warning("Disposal approval notification failed: %s", notify_err)

    return DisposalRequestResponse.model_validate(disposal)


@router.post(
    "/{disposal_id}/finalize",
    response_model=DisposalRequestResponse,
    summary="FR-TCO-03 — Finalize disposal and record sale value",
)
async def finalize_disposal(
    disposal_id: str,
    payload: FinalizeDisposalPayload,
    request: Request,
    current_user: User = Depends(require_role(RoleName.MANAGER, RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    try:
        disposal = await disposal_svc.finalize_disposal(
            disposal_id=disposal_id,
            payload=payload,
            actor_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Notifications (best-effort)
    try:
        from app.integrations.email_service import send_disposal_status_notification
        from app.notification.service import create_notification
        from app.user.models import User as UserModel
        from sqlalchemy import select as sa_select
        
        # Notify the original requester
        if disposal.requested_by:
            requester_result = await db.execute(sa_select(UserModel).where(UserModel.user_id == disposal.requested_by))
            requester = requester_result.scalar_one_or_none()
            if requester:
                # Email
                send_disposal_status_notification(
                    to_email=requester.email,
                    to_name=requester.name,
                    vehicle_label=disposal.vehicle_id,
                    new_status=disposal.status,
                    notes=f"Sale Value: {payload.sale_value}"
                )
                # In-App
                await create_notification(
                    db=db,
                    user_id=requester.user_id,
                    title=f"Disposal Request {disposal.status}",
                    message=f"Your disposal request for vehicle {disposal.vehicle_id} has been {disposal.status}."
                )
                await db.commit()
    except Exception as notify_err:
        import logging
        logging.getLogger(__name__).warning("Disposal finalize notification failed: %s", notify_err)

    return DisposalRequestResponse.model_validate(disposal)
