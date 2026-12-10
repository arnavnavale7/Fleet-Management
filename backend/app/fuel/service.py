"""
Fuel service — business logic for FR-TF-02, FR-TF-03, FR-TF-04, FR-TF-05 (fuel side).
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.fuel.models import FuelEntry, FuelStatus
from app.fuel.schemas import FuelCreateRequest, FuelApprovalRequest
from app.trip.anomaly import check_fuel_anomaly
from app.vehicle.models import Vehicle


# ---------------------------------------------------------------------------
# FR-TF-02 — Log a fuel purchase
# ---------------------------------------------------------------------------

async def create_fuel_entry(
    payload: FuelCreateRequest,
    driver_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> FuelEntry:
    """
    Create a FuelEntry record.

    FR-TF-05: If quantity exceeds tank capacity, set status=PendingApproval
    and write anomaly_flag; otherwise status=Approved immediately.
    """
    # Validate vehicle exists
    v_result = await db.execute(
        select(Vehicle).where(Vehicle.vehicle_id == payload.vehicle_id)
    )
    vehicle = v_result.scalar_one_or_none()
    if not vehicle:
        raise ValueError(f"Vehicle '{payload.vehicle_id}' not found.")

    # FR-TF-05: anomaly check for fuel quantity; all fuel entries require manual review
    anomaly_flag = check_fuel_anomaly(payload.quantity_litres)
    status = FuelStatus.PENDING_APPROVAL

    entry = FuelEntry(
        vehicle_id=payload.vehicle_id,
        driver_id=driver_id,
        trip_id=payload.trip_id,
        quantity_litres=payload.quantity_litres,
        unit_cost=payload.unit_cost,
        total_cost=payload.total_cost,
        date=payload.date,
        fuel_station=payload.fuel_station,
        bill_photo_url=payload.bill_photo_url,
        status=status.value,
        anomaly_flag=anomaly_flag,
    )
    db.add(entry)
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=driver_id,
        action="fuel.create",
        entity_type="FuelEntry",
        entity_id=entry.fuel_id,
        before_state=None,
        after_state={
            "vehicle_id": entry.vehicle_id,
            "quantity_litres": float(entry.quantity_litres),
            "total_cost": float(entry.total_cost),
            "status": entry.status,
            "anomaly_flag": entry.anomaly_flag,
        },
        request=request,
    )

    await db.commit()
    await db.refresh(entry)
    return entry


# ---------------------------------------------------------------------------
# FR-TF-03 — Approve / reject a fuel entry (Accounts role)
# ---------------------------------------------------------------------------

async def approve_or_reject_fuel(
    fuel_id: str,
    payload: FuelApprovalRequest,
    reviewer_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Optional[FuelEntry]:
    """
    Accounts reviews a PendingApproval fuel entry.
    - Approve: status → Approved
    - Reject:  status → Rejected, rejection_reason required
    AuditLog written with before/after state.
    """
    result = await db.execute(
        select(FuelEntry).where(FuelEntry.fuel_id == fuel_id)
    )
    entry = result.scalar_one_or_none()
    if not entry:
        return None

    if entry.status != FuelStatus.PENDING_APPROVAL.value:
        raise ValueError(
            f"Fuel entry is not in PendingApproval status (current: {entry.status}). "
            "Only PendingApproval entries can be reviewed."
        )

    before = {
        "status": entry.status,
        "reviewed_by": entry.reviewed_by,
        "rejection_reason": entry.rejection_reason,
    }

    entry.status = FuelStatus.APPROVED.value if payload.approved else FuelStatus.REJECTED.value
    entry.reviewed_by = reviewer_id
    entry.reviewed_at = datetime.now(timezone.utc)
    entry.rejection_reason = payload.rejection_reason if not payload.approved else None

    await write_audit_log(
        db=db,
        actor_user_id=reviewer_id,
        action="fuel.approve" if payload.approved else "fuel.reject",
        entity_type="FuelEntry",
        entity_id=fuel_id,
        before_state=before,
        after_state={"status": entry.status, "rejection_reason": entry.rejection_reason},
        request=request,
    )

    await db.commit()
    await db.refresh(entry)
    return entry


# ---------------------------------------------------------------------------
# List fuel entries
# ---------------------------------------------------------------------------

async def list_fuel_entries(
    db: AsyncSession,
    vehicle_id: Optional[str] = None,
    driver_id: Optional[str] = None,
    status: Optional[str] = None,
    pending_only: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> tuple[int, list[FuelEntry]]:
    query = select(FuelEntry)

    if vehicle_id:
        query = query.where(FuelEntry.vehicle_id == vehicle_id)
    if driver_id:
        query = query.where(FuelEntry.driver_id == driver_id)
    if status:
        query = query.where(FuelEntry.status == status)
    if pending_only:
        query = query.where(FuelEntry.status == FuelStatus.PENDING_APPROVAL.value)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    query = query.order_by(FuelEntry.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return total, list(result.scalars().all())


async def get_fuel_entry_by_id(fuel_id: str, db: AsyncSession) -> Optional[FuelEntry]:
    result = await db.execute(select(FuelEntry).where(FuelEntry.fuel_id == fuel_id))
    return result.scalar_one_or_none()


# ---------------------------------------------------------------------------
# FR-TF-04 — Fuel efficiency report per vehicle
# ---------------------------------------------------------------------------

async def fuel_efficiency_report(
    db: AsyncSession,
    vehicle_id: Optional[str] = None,
) -> list[dict]:
    """
    Compute km-per-litre efficiency per vehicle from approved trip + fuel data.
    Returns a list of per-vehicle dicts matching FuelEfficiencyReport schema.
    """
    from sqlalchemy import and_
    from app.trip.models import Trip, TripStatus

    # Query approved trips grouped by vehicle
    trip_query = (
        select(
            Trip.vehicle_id,
            func.count(Trip.trip_id).label("total_trips"),
            func.coalesce(func.sum(Trip.distance_km), 0).label("total_distance_km"),
        )
        .where(Trip.status.in_([TripStatus.APPROVED.value, TripStatus.SUBMITTED.value]))
        .group_by(Trip.vehicle_id)
    )
    if vehicle_id:
        trip_query = trip_query.where(Trip.vehicle_id == vehicle_id)

    trip_result = await db.execute(trip_query)
    trip_rows = {row.vehicle_id: row for row in trip_result}

    # Query approved fuel entries grouped by vehicle
    fuel_query = (
        select(
            FuelEntry.vehicle_id,
            func.coalesce(func.sum(FuelEntry.quantity_litres), 0).label("total_litres"),
            func.coalesce(func.sum(FuelEntry.total_cost), 0).label("total_cost"),
        )
        .where(FuelEntry.status == FuelStatus.APPROVED.value)
        .group_by(FuelEntry.vehicle_id)
    )
    if vehicle_id:
        fuel_query = fuel_query.where(FuelEntry.vehicle_id == vehicle_id)

    fuel_result = await db.execute(fuel_query)
    fuel_rows = {row.vehicle_id: row for row in fuel_result}

    # Load vehicle registration numbers
    all_vehicle_ids = set(trip_rows.keys()) | set(fuel_rows.keys())
    if not all_vehicle_ids:
        return []

    from app.vehicle.models import Vehicle
    veh_result = await db.execute(
        select(Vehicle.vehicle_id, Vehicle.registration_no).where(
            Vehicle.vehicle_id.in_(all_vehicle_ids)
        )
    )
    veh_map = {row.vehicle_id: row.registration_no for row in veh_result}

    reports = []
    for vid in all_vehicle_ids:
        t = trip_rows.get(vid)
        f = fuel_rows.get(vid)
        total_dist = int(t.total_distance_km) if t else 0
        total_litres = float(f.total_litres) if f else 0.0
        total_cost = float(f.total_cost) if f else 0.0
        avg_kmpl = round(total_dist / total_litres, 2) if total_litres > 0 else None

        reports.append({
            "vehicle_id": vid,
            "registration_no": veh_map.get(vid, ""),
            "total_trips": int(t.total_trips) if t else 0,
            "total_distance_km": total_dist,
            "total_fuel_litres": total_litres,
            "total_fuel_cost_inr": total_cost,
            "avg_kmpl": avg_kmpl,
        })

    return sorted(reports, key=lambda r: r["registration_no"])
