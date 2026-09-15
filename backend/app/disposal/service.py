"""
Disposal service — FR-TCO-03, FR-WF-03.
"""

from typing import Optional
from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.cost.service import get_or_calculate_cost
from app.disposal.models import (
    ApprovalRequest,
    ApprovalRequestStatus,
    ApprovalRequestType,
    Disposal,
    DisposalMethod,
)
from app.disposal.schemas import (
    ApprovalActionPayload,
    DisposalRequestPayload,
    FinalizeDisposalPayload,
)
from app.vehicle.models import Vehicle, VehicleStatus


async def request_disposal(
    vehicle_id: str,
    payload: DisposalRequestPayload,
    actor_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Disposal:
    """
    Admin requests disposal.
    Creates Disposal record and ApprovalRequest workflow item.
    """
    v_result = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == vehicle_id))
    vehicle = v_result.scalar_one_or_none()
    if not vehicle:
        raise ValueError("Vehicle not found.")

    if vehicle.status == VehicleStatus.DISPOSAL_REQUESTED.value:
        raise ValueError("Vehicle is already pending disposal.")
    if vehicle.status in (VehicleStatus.DISPOSED.value, VehicleStatus.DISPOSAL_APPROVED.value):
        raise ValueError("Vehicle is already disposed or approved for disposal.")

    # Check threshold logic implicitly (if we had a tenant threshold, we'd evaluate it here)
    cost = await get_or_calculate_cost(vehicle_id, db)
    # Hardcode threshold exceeded check to True if cumulative > purchase (for MVP simplicity)
    cumulative = cost.maintenance_cost_ytd + cost.fuel_cost_ytd
    threshold_exceeded = False
    if cost.purchase_cost > 0 and cumulative > cost.purchase_cost:
        threshold_exceeded = True

    disposal = Disposal(
        vehicle_id=vehicle_id,
        requested_by=actor_id,
        reason=payload.reason,
        threshold_exceeded=threshold_exceeded,
    )
    db.add(disposal)
    await db.flush()  # to get disposal_id

    # Create ApprovalRequest (FR-TCO-03)
    approval_req = ApprovalRequest(
        request_type=ApprovalRequestType.DISPOSAL_APPROVAL,
        entity_id=disposal.disposal_id,
        requested_by=actor_id,
        status=ApprovalRequestStatus.PENDING,
    )
    db.add(approval_req)
    
    # Update vehicle status
    before_vehicle_status = vehicle.status
    vehicle.status = VehicleStatus.DISPOSAL_REQUESTED.value

    await write_audit_log(
        db=db,
        actor_user_id=actor_id,
        action="disposal.request",
        entity_type="Vehicle",
        entity_id=vehicle_id,
        before_state={"status": before_vehicle_status},
        after_state={"status": vehicle.status, "disposal_id": disposal.disposal_id},
        request=request,
    )

    await db.commit()
    await db.refresh(disposal)
    return disposal


async def approve_or_reject_disposal(
    disposal_id: str,
    payload: ApprovalActionPayload,
    actor_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Disposal:
    """
    Manager approves or rejects disposal request (FR-WF-03 requires remarks).
    """
    d_result = await db.execute(select(Disposal).where(Disposal.disposal_id == disposal_id))
    disposal = d_result.scalar_one_or_none()
    if not disposal:
        raise ValueError("Disposal request not found.")

    if disposal.status != ApprovalRequestStatus.PENDING.value:
        raise ValueError("Disposal is not pending.")

    # Find the linked approval request
    req_result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.entity_id == disposal_id,
            ApprovalRequest.request_type == ApprovalRequestType.DISPOSAL_APPROVAL.value
        )
    )
    approval_req = req_result.scalar_one_or_none()
    if not approval_req:
        raise ValueError("Approval request not found.")

    v_result = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == disposal.vehicle_id))
    vehicle = v_result.scalar_one()

    before_vehicle_status = vehicle.status

    if payload.status == ApprovalRequestStatus.APPROVED.value:
        disposal.status = ApprovalRequestStatus.APPROVED.value
        disposal.approved_by = actor_id
        approval_req.status = ApprovalRequestStatus.APPROVED.value
        vehicle.status = VehicleStatus.DISPOSAL_APPROVED.value
    elif payload.status == ApprovalRequestStatus.REJECTED.value:
        disposal.status = ApprovalRequestStatus.REJECTED.value
        approval_req.status = ApprovalRequestStatus.REJECTED.value
        vehicle.status = VehicleStatus.ACTIVE.value
    else:
        raise ValueError("Invalid status. Must be Approved or Rejected.")

    approval_req.current_approver = actor_id
    approval_req.remarks = payload.remarks

    await write_audit_log(
        db=db,
        actor_user_id=actor_id,
        action=f"disposal.{payload.status.lower()}",
        entity_type="Vehicle",
        entity_id=vehicle.vehicle_id,
        before_state={"status": before_vehicle_status},
        after_state={"status": vehicle.status, "remarks": payload.remarks},
        request=request,
    )

    await db.commit()
    await db.refresh(disposal)
    return disposal


async def finalize_disposal(
    disposal_id: str,
    payload: FinalizeDisposalPayload,
    actor_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Disposal:
    """
    After approval, record actual sale/scrap value and finalize TCO.
    """
    d_result = await db.execute(select(Disposal).where(Disposal.disposal_id == disposal_id))
    disposal = d_result.scalar_one_or_none()
    if not disposal:
        raise ValueError("Disposal request not found.")

    if disposal.status != ApprovalRequestStatus.APPROVED.value:
        raise ValueError("Disposal must be approved before finalizing.")

    v_result = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == disposal.vehicle_id))
    vehicle = v_result.scalar_one()
    
    before_status = vehicle.status

    disposal.disposal_method = payload.disposal_method.value
    disposal.sale_value = payload.sale_value

    cost = await get_or_calculate_cost(vehicle.vehicle_id, db)
    cost.disposal_value = payload.sale_value

    vehicle.status = VehicleStatus.DISPOSED.value

    await write_audit_log(
        db=db,
        actor_user_id=actor_id,
        action="disposal.finalize",
        entity_type="Vehicle",
        entity_id=vehicle.vehicle_id,
        before_state={"status": before_status},
        after_state={"status": vehicle.status, "sale_value": payload.sale_value},
        request=request,
    )

    await db.commit()
    await db.refresh(disposal)
    return disposal

async def list_disposals(
    db: AsyncSession,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[int, list[Disposal]]:
    """List disposal requests."""
    from sqlalchemy import func
    
    query = select(Disposal)
    if status:
        query = query.where(Disposal.status == status)
        
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)
    
    query = query.order_by(Disposal.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    disposals = result.scalars().all()
    
    return total or 0, list(disposals)
