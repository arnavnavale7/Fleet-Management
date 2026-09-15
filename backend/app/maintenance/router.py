"""
Maintenance router — FR-PM-01 through FR-PM-04.

Endpoints:
  POST   /maintenance                  FR-PM-01 Schedule maintenance (Admin)
  GET    /maintenance                  FR-PM-04 History list with filters (Admin/Manager)
  GET    /maintenance/upcoming         FR-PM-02 Records in reminder window (Admin/Manager)
  GET    /maintenance/{id}             Get single record
  POST   /maintenance/{id}/complete    FR-PM-03 Mark completed with cost (Admin)
  POST   /maintenance/mark-overdue     Mark past-due records Overdue (Admin/SuperAdmin — cron)

RBAC per §7:
  Schedule/Complete/Edit → Admin, SuperAdmin
  View history           → Admin, Accounts, Manager, SuperAdmin
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.maintenance import service as maint_svc
from app.maintenance.models import MaintenanceStatus, MaintenanceType
from app.maintenance.schemas import (
    MaintenanceCompleteRequest,
    MaintenanceCreateRequest,
    MaintenanceListResponse,
    MaintenanceResponse,
)
from app.user.models import RoleName, User

router = APIRouter(prefix="/maintenance", tags=["Maintenance"])

_READ_ROLES  = (RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)
_WRITE_ROLES = (RoleName.ADMIN, RoleName.SUPERADMIN)


def _to_response(m) -> MaintenanceResponse:
    return MaintenanceResponse(
        maintenance_id=m.maintenance_id,
        vehicle_id=m.vehicle_id,
        type=m.type,
        description=m.description,
        service_provider=m.service_provider,
        date_scheduled=str(m.date_scheduled) if m.date_scheduled else None,
        date_completed=str(m.date_completed) if m.date_completed else None,
        interval_km=m.interval_km,
        interval_days=m.interval_days,
        trigger_odometer=m.trigger_odometer,
        next_due_mileage=m.next_due_mileage,
        next_due_date=str(m.next_due_date) if m.next_due_date else None,
        cost=float(m.cost) if m.cost else None,
        status=m.status,
        created_at=m.created_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# POST /maintenance — FR-PM-01 Schedule
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=MaintenanceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-PM-01 — Schedule maintenance for a vehicle",
)
async def schedule_maintenance(
    payload: MaintenanceCreateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Schedule a maintenance event by mileage interval, date interval, or a fixed date.
    next_due_mileage and next_due_date are computed automatically from the
    vehicle's current odometer and the provided intervals.
    **RBAC:** Admin, SuperAdmin.
    """
    try:
        record = await maint_svc.create_maintenance(
            payload=payload,
            actor_user_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    return _to_response(record)


# ---------------------------------------------------------------------------
# GET /maintenance/upcoming — FR-PM-02 reminder window  (before /{id})
# ---------------------------------------------------------------------------

@router.get(
    "/upcoming",
    response_model=MaintenanceListResponse,
    summary="FR-PM-02 — Scheduled records within the reminder window",
)
async def upcoming_maintenance(
    vehicle_id: str | None = Query(None),
    reminder_days: int = Query(7, ge=1, le=90),
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Return Scheduled records whose date_scheduled falls within `reminder_days` from today.
    Default window: 7 days (FR-PM-02 acceptance criteria).
    **RBAC:** Admin, Accounts, Manager, SuperAdmin.
    """
    records = await maint_svc.get_upcoming_maintenance(
        db=db, vehicle_id=vehicle_id, reminder_days=reminder_days
    )
    return MaintenanceListResponse(total=len(records), records=[_to_response(r) for r in records])


# ---------------------------------------------------------------------------
# POST /maintenance/mark-overdue — cron/admin endpoint  (before /{id})
# ---------------------------------------------------------------------------

@router.post(
    "/mark-overdue",
    summary="Mark past-due Scheduled records as Overdue (Admin/cron)",
    status_code=status.HTTP_200_OK,
)
async def mark_overdue(
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Set status=Overdue on all Scheduled records whose date_scheduled < today.
    Phase 2: replaced by a Temporal workflow (FR-WF-01).
    **RBAC:** Admin, SuperAdmin.
    """
    count = await maint_svc.mark_overdue(db)
    return {"marked_overdue": count}


# ---------------------------------------------------------------------------
# GET /maintenance — FR-PM-04 history list
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=MaintenanceListResponse,
    summary="FR-PM-04 — Maintenance history",
)
async def list_maintenance(
    vehicle_id: str | None = Query(None),
    maint_status: MaintenanceStatus | None = Query(None, alias="status"),
    maint_type: MaintenanceType | None = Query(None, alias="type"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """Full maintenance history, filterable by vehicle, status, and type.
    **RBAC:** Admin, Accounts, Manager, SuperAdmin."""
    total, records = await maint_svc.list_maintenance(
        db=db,
        vehicle_id=vehicle_id,
        status=maint_status.value if maint_status else None,
        maint_type=maint_type.value if maint_type else None,
        skip=skip,
        limit=limit,
    )
    return MaintenanceListResponse(total=total, records=[_to_response(r) for r in records])


# ---------------------------------------------------------------------------
# GET /maintenance/{maintenance_id}
# ---------------------------------------------------------------------------

@router.get(
    "/{maintenance_id}",
    response_model=MaintenanceResponse,
    summary="Get maintenance record detail",
)
async def get_maintenance(
    maintenance_id: str,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    record = await maint_svc.get_maintenance_by_id(maintenance_id, db)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance record not found.")
    return _to_response(record)


# ---------------------------------------------------------------------------
# POST /maintenance/{maintenance_id}/complete — FR-PM-03
# ---------------------------------------------------------------------------

@router.post(
    "/{maintenance_id}/complete",
    response_model=MaintenanceResponse,
    summary="FR-PM-03 — Mark maintenance completed with cost",
)
async def complete_maintenance(
    maintenance_id: str,
    payload: MaintenanceCompleteRequest,
    request: Request,
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Mark a Scheduled maintenance record as Completed.
    - Vehicle.Status → Active (if UnderMaintenance)
    - next_due_mileage / next_due_date recalculated
    - AuditLog written with before/after state
    **RBAC:** Admin, SuperAdmin.
    """
    try:
        record = await maint_svc.complete_maintenance(
            maintenance_id=maintenance_id,
            payload=payload,
            actor_user_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance record not found.")
    return _to_response(record)
