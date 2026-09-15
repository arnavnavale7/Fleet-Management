"""
Fuel router — FR-TF-02 (log fuel), FR-TF-03 (approve/reject), FR-TF-04 (efficiency report).

RBAC per §7:
  POST /fuel                    — Driver (own), Admin/SuperAdmin
  GET  /fuel                    — Admin, Accounts, Manager, SuperAdmin; Driver (own)
  GET  /fuel/pending            — Accounts, Admin, SuperAdmin (approval queue)
  POST /fuel/{id}/review        — Accounts only (FR-TF-03)
  GET  /fuel/report/efficiency  — Accounts, Manager, SuperAdmin (FR-TF-04)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.fuel import service as fuel_svc
from app.fuel.models import FuelStatus
from app.fuel.schemas import (
    FuelApprovalRequest,
    FuelCreateRequest,
    FuelEfficiencyReport,
    FuelListResponse,
    FuelResponse,
)
from app.user.models import RoleName, User

router = APIRouter(prefix="/fuel", tags=["Fuel"])

_ACCOUNTS_ROLES = (RoleName.ACCOUNTS, RoleName.ADMIN, RoleName.SUPERADMIN)
_REPORT_ROLES   = (RoleName.ACCOUNTS, RoleName.ADMIN, RoleName.MANAGER, RoleName.SUPERADMIN)
_ALL_ROLES      = (RoleName.DRIVER, RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)


def _fuel_to_response(e) -> FuelResponse:
    return FuelResponse(
        fuel_id=e.fuel_id,
        vehicle_id=e.vehicle_id,
        driver_id=e.driver_id,
        trip_id=e.trip_id,
        quantity_litres=float(e.quantity_litres),
        unit_cost=float(e.unit_cost),
        total_cost=float(e.total_cost),
        date=str(e.date),
        fuel_station=e.fuel_station,
        bill_photo_url=e.bill_photo_url,
        status=e.status,
        anomaly_flag=e.anomaly_flag,
        reviewed_by=e.reviewed_by,
        reviewed_at=e.reviewed_at.isoformat() if e.reviewed_at else None,
        rejection_reason=e.rejection_reason,
        created_at=e.created_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# POST /fuel — FR-TF-02
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=FuelResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-TF-02 — Log a fuel purchase",
)
async def create_fuel_entry(
    payload: FuelCreateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_ALL_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Driver logs fuel purchase. Driver ID taken from JWT for data integrity.
    FR-TF-05: anomaly check (quantity > tank capacity) → status PendingApproval + AuditLog.
    """
    try:
        entry = await fuel_svc.create_fuel_entry(
            payload=payload,
            driver_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    return _fuel_to_response(entry)


# ---------------------------------------------------------------------------
# GET /fuel/report/efficiency — FR-TF-04  (must be before /{fuel_id})
# ---------------------------------------------------------------------------

@router.get(
    "/report/efficiency",
    response_model=list[FuelEfficiencyReport],
    summary="FR-TF-04 — Fuel efficiency report per vehicle",
)
async def efficiency_report(
    vehicle_id: str | None = Query(None, description="Filter to a single vehicle"),
    current_user: User = Depends(require_role(*_REPORT_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns km-per-litre efficiency per vehicle from approved trips and fuel entries.
    RBAC: Accounts, Manager, SuperAdmin.
    """
    rows = await fuel_svc.fuel_efficiency_report(db=db, vehicle_id=vehicle_id)
    return [FuelEfficiencyReport(**r) for r in rows]


# ---------------------------------------------------------------------------
# GET /fuel/pending — approval queue for Accounts (FR-TF-03)
# ---------------------------------------------------------------------------

@router.get(
    "/pending",
    response_model=FuelListResponse,
    summary="FR-TF-03 — Pending-approval fuel entries (Accounts queue)",
)
async def list_pending_fuel(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(*_ACCOUNTS_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """Return all fuel entries awaiting approval. RBAC: Accounts, Admin, SuperAdmin."""
    total, entries = await fuel_svc.list_fuel_entries(
        db=db, pending_only=True, skip=skip, limit=limit
    )
    return FuelListResponse(total=total, fuel_entries=[_fuel_to_response(e) for e in entries])


# ---------------------------------------------------------------------------
# GET /fuel — list
# ---------------------------------------------------------------------------

@router.get("", response_model=FuelListResponse, summary="List fuel entries")
async def list_fuel(
    vehicle_id: str | None = Query(None),
    driver_id: str | None = Query(None),
    fuel_status: FuelStatus | None = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Drivers see only their own entries. Other roles see all."""
    from app.user.models import Role, RoleName as RN
    from sqlalchemy import select as sa_select
    role_result = await db.execute(sa_select(Role).where(Role.role_id == current_user.role_id))
    role = role_result.scalar_one()

    effective_driver_id = driver_id
    if role.name == RN.DRIVER:
        effective_driver_id = current_user.user_id

    total, entries = await fuel_svc.list_fuel_entries(
        db=db,
        vehicle_id=vehicle_id,
        driver_id=effective_driver_id,
        status=fuel_status.value if fuel_status else None,
        skip=skip,
        limit=limit,
    )
    return FuelListResponse(total=total, fuel_entries=[_fuel_to_response(e) for e in entries])


# ---------------------------------------------------------------------------
# GET /fuel/{fuel_id}
# ---------------------------------------------------------------------------

@router.get("/{fuel_id}", response_model=FuelResponse, summary="Get fuel entry detail")
async def get_fuel_entry(
    fuel_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.user.models import Role, RoleName as RN
    from sqlalchemy import select as sa_select
    role_result = await db.execute(sa_select(Role).where(Role.role_id == current_user.role_id))
    role = role_result.scalar_one()

    entry = await fuel_svc.get_fuel_entry_by_id(fuel_id, db)
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fuel entry not found.")

    if role.name == RN.DRIVER and entry.driver_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    return _fuel_to_response(entry)


# ---------------------------------------------------------------------------
# POST /fuel/{fuel_id}/review — FR-TF-03 Approve/Reject
# ---------------------------------------------------------------------------

@router.post(
    "/{fuel_id}/review",
    response_model=FuelResponse,
    summary="FR-TF-03 — Approve or reject a fuel entry (Accounts)",
)
async def review_fuel_entry(
    fuel_id: str,
    payload: FuelApprovalRequest,
    request: Request,
    current_user: User = Depends(require_role(RoleName.ACCOUNTS, RoleName.ADMIN, RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """
    Accounts reviews a PendingApproval fuel entry.
    - Approve: status → Approved; entry posts to cost ledger.
    - Reject: status → Rejected; rejection_reason mandatory.
    AuditLog written with before/after state.
    RBAC: Accounts, Admin, SuperAdmin.
    """
    try:
        entry = await fuel_svc.approve_or_reject_fuel(
            fuel_id=fuel_id,
            payload=payload,
            reviewer_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fuel entry not found.")

    # FR-NT-01 & FR-NT-02: Notify driver via SendGrid & In-App (best-effort)
    try:
        from sqlalchemy import select as sa_select
        from app.user.models import User as UserModel
        from app.vehicle.service import get_vehicle_by_id
        from app.integrations.email_service import send_fuel_approval_notification
        from app.notification.service import create_notification

        driver_result = await db.execute(sa_select(UserModel).where(UserModel.user_id == entry.driver_id))
        driver = driver_result.scalar_one_or_none()
        vehicle = await get_vehicle_by_id(entry.vehicle_id, db)
        vehicle_label = vehicle.registration_no if vehicle else entry.vehicle_id

        if driver:
            # Email (FR-NT-01)
            send_fuel_approval_notification(
                to_email=driver.email,
                to_name=driver.name,
                vehicle_label=vehicle_label,
                total_cost=float(entry.total_cost),
                date=str(entry.date),
                approved=payload.approved,
                rejection_reason=entry.rejection_reason,
            )
            # In-App Notification (FR-NT-02)
            await create_notification(
                db=db,
                user_id=driver.user_id,
                title=f"Fuel Entry {'Approved' if payload.approved else 'Rejected'}",
                message=f"Fuel log for {vehicle_label} on {entry.date} (₹{float(entry.total_cost):.2f}) was {'approved' if payload.approved else 'rejected'}."
            )
            await db.commit()
    except Exception as notify_err:
        import logging
        logging.getLogger(__name__).warning("Fuel approval email failed: %s", notify_err)

    return _fuel_to_response(entry)
