"""
Vehicle service — business logic for FR-VA-01 through FR-VA-03.

Separated from the router so logic can be unit-tested without HTTP layer.
"""

from fastapi import Request
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.vehicle.models import Vehicle, VehicleStatus
from app.vehicle.schemas import VehicleCreateRequest, VehicleUpdateRequest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _vehicle_to_dict(v: Vehicle) -> dict:
    """Serialise a Vehicle ORM object to a plain dict for audit before/after state."""
    return {
        "vehicle_id": v.vehicle_id,
        "registration_no": v.registration_no,
        "vin": v.vin,
        "vehicle_type": v.vehicle_type,
        "make": v.make,
        "model": v.model,
        "year": v.year,
        "fuel_type": v.fuel_type,
        "purchase_date": str(v.purchase_date) if v.purchase_date else None,
        "purchase_cost": float(v.purchase_cost) if v.purchase_cost else None,
        "color": v.color,
        "status": v.status,
        "odometer_reading_current": v.odometer_reading_current,
        "assigned_driver_id": v.assigned_driver_id,
        "retirement_date": str(v.retirement_date) if v.retirement_date else None,
    }


# ---------------------------------------------------------------------------
# FR-VA-01 — Register a new vehicle
# ---------------------------------------------------------------------------

async def create_vehicle(
    payload: VehicleCreateRequest,
    actor_user_id: str,
    db: AsyncSession,
    request: Request | None = None,
) -> Vehicle:
    """
    Create a new Vehicle with status InAcquisition.
    Raises ValueError if the registration number already exists (FR-VA-02).
    Writes an AuditLog entry in the same transaction.
    """
    # FR-VA-02: app-layer duplicate check (DB constraint is defense-in-depth)
    existing = await db.execute(
        select(Vehicle).where(
            func.upper(Vehicle.registration_no) == payload.registration_no.upper()
        )
    )
    if existing.scalar_one_or_none():
        raise ValueError(
            f"A vehicle with registration number '{payload.registration_no}' already exists."
        )

    vehicle = Vehicle(
        registration_no=payload.registration_no,   # already normalised by validator
        vin=payload.vin,
        vehicle_type=payload.vehicle_type.value,
        make=payload.make,
        model=payload.model,
        year=payload.year,
        fuel_type=payload.fuel_type.value,
        purchase_date=payload.purchase_date,
        purchase_cost=payload.purchase_cost,
        color=payload.color,
        status=VehicleStatus.IN_ACQUISITION.value,
        assigned_driver_id=payload.assigned_driver_id,
    )
    db.add(vehicle)
    await db.flush()   # assign vehicle_id before audit write

    await write_audit_log(
        db=db,
        actor_user_id=actor_user_id,
        action="vehicle.create",
        entity_type="Vehicle",
        entity_id=vehicle.vehicle_id,
        before_state=None,
        after_state=_vehicle_to_dict(vehicle),
        request=request,
    )

    await db.commit()
    await db.refresh(vehicle)
    return vehicle


# ---------------------------------------------------------------------------
# FR-VA-03 — Search and filter vehicles
# ---------------------------------------------------------------------------

async def list_vehicles(
    db: AsyncSession,
    registration_no: str | None = None,
    vin: str | None = None,
    vehicle_type: str | None = None,
    fuel_type: str | None = None,
    status: str | None = None,
    search: str | None = None,   # free-text across registration_no + vin + make + model
    assigned_driver_id: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[int, list[Vehicle]]:
    """
    Return (total_count, page_of_vehicles) matching the given filters.
    Supports individual field filters AND a free-text `search` param.
    """
    query = select(Vehicle)

    # Exact / enum filters
    if registration_no:
        query = query.where(
            func.upper(Vehicle.registration_no) == registration_no.upper()
        )
    if vin:
        query = query.where(func.upper(Vehicle.vin) == vin.upper())
    if vehicle_type:
        query = query.where(Vehicle.vehicle_type == vehicle_type)
    if fuel_type:
        query = query.where(Vehicle.fuel_type == fuel_type)
    if status:
        query = query.where(Vehicle.status == status)
    if assigned_driver_id:
        query = query.where(Vehicle.assigned_driver_id == assigned_driver_id)

    # Free-text search across key string columns (MySQL LIKE, sufficient for MVP)
    if search:
        term = f"%{search}%"
        query = query.where(
            or_(
                Vehicle.registration_no.ilike(term),
                Vehicle.vin.ilike(term),
                Vehicle.make.ilike(term),
                Vehicle.model.ilike(term),
            )
        )

    # Count total (before pagination)
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Apply pagination
    query = query.order_by(Vehicle.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    vehicles = list(result.scalars().all())

    return total, vehicles


# ---------------------------------------------------------------------------
# Get single vehicle by ID
# ---------------------------------------------------------------------------

async def get_vehicle_by_id(vehicle_id: str, db: AsyncSession) -> Vehicle | None:
    result = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == vehicle_id))
    return result.scalar_one_or_none()


# ---------------------------------------------------------------------------
# PATCH vehicle (Admin / SuperAdmin)
# ---------------------------------------------------------------------------

async def update_vehicle(
    vehicle_id: str,
    payload: VehicleUpdateRequest,
    actor_user_id: str,
    db: AsyncSession,
    request: Request | None = None,
) -> Vehicle | None:
    """
    Partial update of a vehicle record.
    Only updates fields that are explicitly provided (non-None).
    Writes an AuditLog entry with before/after state.
    """
    vehicle = await get_vehicle_by_id(vehicle_id, db)
    if not vehicle:
        return None

    before = _vehicle_to_dict(vehicle)

    update_data = payload.model_dump(exclude_none=True)
    for field, value in update_data.items():
        # Convert enum values to their string representation for storage
        if hasattr(value, "value"):
            value = value.value
        setattr(vehicle, field, value)

    await write_audit_log(
        db=db,
        actor_user_id=actor_user_id,
        action="vehicle.update",
        entity_type="Vehicle",
        entity_id=vehicle.vehicle_id,
        before_state=before,
        after_state=_vehicle_to_dict(vehicle),
        request=request,
    )

    await db.commit()
    await db.refresh(vehicle)
    return vehicle
