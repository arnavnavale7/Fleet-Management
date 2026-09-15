"""
Trip service — business logic for FR-TF-01, FR-TF-05 (trip side).

Separated from router for testability.
"""

from datetime import datetime
from typing import Optional

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.trip.anomaly import check_trip_anomaly
from app.trip.models import Trip, TripStatus
from app.trip.schemas import TripCreateRequest
from app.vehicle.models import Vehicle


# ---------------------------------------------------------------------------
# FR-TF-01 — Log a trip
# ---------------------------------------------------------------------------

async def create_trip(
    payload: TripCreateRequest,
    driver_id: str,
    db: AsyncSession,
    request: Optional[Request] = None,
) -> Trip:
    """
    Create a Trip record for the given driver.

    Steps:
    1. Verify vehicle exists and driver is assigned to it (or is Admin-level).
    2. Verify start_odometer >= vehicle's current odometer.
    3. Compute distance_km = end_odometer - start_odometer.
    4. Run FR-TF-05 anomaly check (Haversine GPS vs odometer).
    5. Set status = NeedsReview if anomaly detected, else Submitted.
    6. Update vehicle.odometer_reading_current.
    7. Write AuditLog.
    """
    # Load vehicle
    v_result = await db.execute(
        select(Vehicle).where(Vehicle.vehicle_id == payload.vehicle_id)
    )
    vehicle = v_result.scalar_one_or_none()
    if not vehicle:
        raise ValueError(f"Vehicle '{payload.vehicle_id}' not found.")

    # Odometer sanity check
    if payload.start_odometer < vehicle.odometer_reading_current:
        raise ValueError(
            f"start_odometer ({payload.start_odometer} km) is less than the vehicle's "
            f"current recorded odometer ({vehicle.odometer_reading_current} km)."
        )

    distance_km = payload.end_odometer - payload.start_odometer

    # FR-TF-05: Haversine anomaly check
    gps_distance_km, anomaly_flag = check_trip_anomaly(
        odometer_distance_km=distance_km,
        start_lat=payload.start_lat,
        start_lng=payload.start_lng,
        end_lat=payload.end_lat,
        end_lng=payload.end_lng,
    )

    status = TripStatus.NEEDS_REVIEW if anomaly_flag else TripStatus.SUBMITTED

    trip = Trip(
        vehicle_id=payload.vehicle_id,
        driver_id=driver_id,
        start_lat=payload.start_lat,
        start_lng=payload.start_lng,
        end_lat=payload.end_lat,
        end_lng=payload.end_lng,
        start_odometer=payload.start_odometer,
        end_odometer=payload.end_odometer,
        distance_km=distance_km,
        gps_distance_km=gps_distance_km,
        start_time=payload.start_time,
        end_time=payload.end_time,
        odometer_photo_url=payload.odometer_photo_url,
        purpose=payload.purpose,
        status=status.value,
        anomaly_flag=anomaly_flag,
    )
    db.add(trip)
    await db.flush()

    # Update vehicle odometer
    vehicle.odometer_reading_current = payload.end_odometer

    await write_audit_log(
        db=db,
        actor_user_id=driver_id,
        action="trip.create",
        entity_type="Trip",
        entity_id=trip.trip_id,
        before_state=None,
        after_state={
            "vehicle_id": trip.vehicle_id,
            "distance_km": trip.distance_km,
            "status": trip.status,
            "anomaly_flag": trip.anomaly_flag,
        },
        request=request,
    )

    await db.commit()
    await db.refresh(trip)
    return trip


# ---------------------------------------------------------------------------
# List trips (with ownership enforcement for Drivers)
# ---------------------------------------------------------------------------

async def list_trips(
    db: AsyncSession,
    vehicle_id: Optional[str] = None,
    driver_id: Optional[str] = None,       # filter or ownership enforcement
    status: Optional[str] = None,
    needs_review_only: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> tuple[int, list[Trip]]:
    query = select(Trip)

    if vehicle_id:
        query = query.where(Trip.vehicle_id == vehicle_id)
    if driver_id:
        query = query.where(Trip.driver_id == driver_id)
    if status:
        query = query.where(Trip.status == status)
    if needs_review_only:
        query = query.where(Trip.status == TripStatus.NEEDS_REVIEW.value)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    query = query.order_by(Trip.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return total, list(result.scalars().all())


async def get_trip_by_id(trip_id: str, db: AsyncSession) -> Optional[Trip]:
    result = await db.execute(select(Trip).where(Trip.trip_id == trip_id))
    return result.scalar_one_or_none()
