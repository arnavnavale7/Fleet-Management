"""
Maintenance service — business logic for FR-PM-01 through FR-PM-04.

FR-PM-01: Schedule maintenance (mileage + date interval, whichever first).
FR-PM-02: Reminder detection helper (used by a future scheduled job or by GET queries).
FR-PM-03: Complete a maintenance record → update cost, recalculate next-due.
FR-PM-04: History query per vehicle.
"""

from datetime import date, timedelta
from typing import Optional

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.maintenance.models import Maintenance, MaintenanceStatus
from app.maintenance.schemas import MaintenanceCompleteRequest, MaintenanceCreateRequest
from app.vehicle.models import Vehicle, VehicleStatus


# Default reminder window (FR-PM-02 acceptance criteria: 7 days)
REMINDER_DAYS = 7


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _maintenance_to_dict(m: Maintenance) -> dict:
    return {
        "maintenance_id": m.maintenance_id,
        "vehicle_id": m.vehicle_id,
        "type": m.type,
        "status": m.status,
        "cost": float(m.cost) if m.cost else None,
        "date_scheduled": str(m.date_scheduled) if m.date_scheduled else None,
        "date_completed": str(m.date_completed) if m.date_completed else None,
        "next_due_mileage": m.next_due_mileage,
        "next_due_date": str(m.next_due_date) if m.next_due_date else None,
    }


def _calculate_next_due(
    m: Maintenance,
    completed_date: date,
    completed_odometer: int,
) -> tuple[Optional[int], Optional[date]]:
    """
    After completion, compute the next-due mileage and date from the same intervals.
    Used by FR-PM-03.
    """
    next_mileage = (completed_odometer + m.interval_km) if m.interval_km else None
    next_date    = (completed_date + timedelta(days=m.interval_days)) if m.interval_days else None
    return next_mileage, next_date


# ---------------------------------------------------------------------------
# FR-PM-01 — Schedule a maintenance event
# ---------------------------------------------------------------------------

async def create_maintenance(
    payload: MaintenanceCreateRequest,
    actor_user_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Maintenance:
    """
    Create a Maintenance record with status Scheduled.
    Validates the vehicle exists.
    Writes AuditLog in the same transaction.
    """
    v_result = await db.execute(
        select(Vehicle).where(Vehicle.vehicle_id == payload.vehicle_id)
    )
    vehicle = v_result.scalar_one_or_none()
    if not vehicle:
        raise ValueError(f"Vehicle '{payload.vehicle_id}' not found.")

    # Compute next_due from current vehicle odometer if interval_km given
    current_odo = vehicle.odometer_reading_current or 0
    next_due_mileage = (current_odo + payload.interval_km) if payload.interval_km else None

    today = date.today()
    next_due_date = (
        (payload.date_scheduled or today) + timedelta(days=payload.interval_days)
        if payload.interval_days
        else payload.date_scheduled
    )

    record = Maintenance(
        vehicle_id=payload.vehicle_id,
        type=payload.type.value,
        description=payload.description,
        service_provider=payload.service_provider,
        date_scheduled=payload.date_scheduled,
        interval_km=payload.interval_km,
        interval_days=payload.interval_days,
        trigger_odometer=payload.trigger_odometer or current_odo,
        next_due_mileage=next_due_mileage,
        next_due_date=next_due_date,
        status=MaintenanceStatus.SCHEDULED.value,
    )
    db.add(record)
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=actor_user_id,
        action="maintenance.schedule",
        entity_type="Maintenance",
        entity_id=record.maintenance_id,
        before_state=None,
        after_state=_maintenance_to_dict(record),
        request=request,
    )

    await db.commit()
    await db.refresh(record)
    return record


# ---------------------------------------------------------------------------
# FR-PM-03 — Complete a maintenance record
# ---------------------------------------------------------------------------

async def complete_maintenance(
    maintenance_id: str,
    payload: MaintenanceCompleteRequest,
    actor_user_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Optional[Maintenance]:
    """
    Mark a Scheduled maintenance record as Completed.

    Steps (per FR-PM-03 acceptance criteria):
    1. Set status → Completed, record cost + date.
    2. Restore Vehicle.Status → Active if it was UnderMaintenance.
    3. Recalculate next_due_mileage and next_due_date from the same intervals.
    4. Write AuditLog.
    """
    result = await db.execute(
        select(Maintenance).where(Maintenance.maintenance_id == maintenance_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        return None

    if record.status == MaintenanceStatus.COMPLETED.value:
        raise ValueError("Maintenance record is already completed.")

    before = _maintenance_to_dict(record)

    record.status        = MaintenanceStatus.COMPLETED.value
    record.date_completed = payload.date_completed
    record.cost           = payload.cost
    if payload.service_provider:
        record.service_provider = payload.service_provider
    if payload.description:
        record.description = payload.description

    # Load vehicle and restore status (FR-PM-03)
    v_result = await db.execute(
        select(Vehicle).where(Vehicle.vehicle_id == record.vehicle_id)
    )
    vehicle = v_result.scalar_one_or_none()
    if vehicle and vehicle.status == VehicleStatus.UNDER_MAINTENANCE.value:
        vehicle.status = VehicleStatus.ACTIVE.value

    # Recalculate next-due (FR-PM-03)
    current_odo = vehicle.odometer_reading_current if vehicle else 0
    next_mileage, next_date = _calculate_next_due(record, payload.date_completed, current_odo)
    record.next_due_mileage = next_mileage
    record.next_due_date    = next_date

    await write_audit_log(
        db=db,
        actor_user_id=actor_user_id,
        action="maintenance.complete",
        entity_type="Maintenance",
        entity_id=maintenance_id,
        before_state=before,
        after_state=_maintenance_to_dict(record),
        request=request,
    )

    await db.commit()
    await db.refresh(record)
    return record


# ---------------------------------------------------------------------------
# FR-PM-02 — Identify records in the reminder window
# ---------------------------------------------------------------------------

async def get_upcoming_maintenance(
    db: AsyncSession,
    vehicle_id: Optional[str] = None,
    reminder_days: int = REMINDER_DAYS,
) -> list[Maintenance]:
    """
    Return Scheduled records whose date_scheduled falls within `reminder_days`
    from today — used by FR-PM-02 reminder detection.
    """
    today = date.today()
    window_end = today + timedelta(days=reminder_days)

    query = select(Maintenance).where(
        Maintenance.status == MaintenanceStatus.SCHEDULED.value,
        Maintenance.date_scheduled.between(today, window_end),
    )
    if vehicle_id:
        query = query.where(Maintenance.vehicle_id == vehicle_id)

    result = await db.execute(query)
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# FR-PM-04 — History query
# ---------------------------------------------------------------------------

async def list_maintenance(
    db: AsyncSession,
    vehicle_id: Optional[str] = None,
    status: Optional[str] = None,
    maint_type: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[int, list[Maintenance]]:
    query = select(Maintenance)
    if vehicle_id:
        query = query.where(Maintenance.vehicle_id == vehicle_id)
    if status:
        query = query.where(Maintenance.status == status)
    if maint_type:
        query = query.where(Maintenance.type == maint_type)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    query = query.order_by(Maintenance.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return total, list(result.scalars().all())


async def get_maintenance_by_id(maintenance_id: str, db: AsyncSession) -> Optional[Maintenance]:
    result = await db.execute(
        select(Maintenance).where(Maintenance.maintenance_id == maintenance_id)
    )
    return result.scalar_one_or_none()


# ---------------------------------------------------------------------------
# Mark overdue (called by a scheduled job — stubbed at MVP)
# ---------------------------------------------------------------------------

async def mark_overdue(db: AsyncSession) -> int:
    """
    Set status=Overdue on all Scheduled records whose date_scheduled < today.
    Returns the count of records updated.
    Called by a cron/scheduled endpoint (Phase 2: Temporal workflow).
    """
    today = date.today()
    result = await db.execute(
        select(Maintenance).where(
            Maintenance.status == MaintenanceStatus.SCHEDULED.value,
            Maintenance.date_scheduled < today,
        )
    )
    records = result.scalars().all()
    for r in records:
        r.status = MaintenanceStatus.OVERDUE.value
    await db.commit()
    return len(records)
