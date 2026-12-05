"""
Vehicle Acquisition router — FR-VA-01 through FR-VA-03.

Endpoints:
  POST   /api/v1/vehicles              FR-VA-01 Register a new vehicle (Admin/SuperAdmin)
  GET    /api/v1/vehicles              FR-VA-03 List/search/filter vehicles (Admin/Manager/SuperAdmin/Accounts)
  GET    /api/v1/vehicles/{id}         Get vehicle detail (Admin/Manager/Accounts/SuperAdmin)
  PATCH  /api/v1/vehicles/{id}         Update vehicle fields (Admin/SuperAdmin)

RBAC per §7:
  Create/Edit → Admin, SuperAdmin
  View (all)  → Admin, Accounts, Manager, SuperAdmin
"""

import csv
import io
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.user.models import RoleName, User
from app.vehicle import service as vehicle_svc
from app.vehicle.models import FuelType, VehicleStatus, VehicleType
from app.vehicle.schemas import (
    VehicleCreateRequest,
    VehicleListResponse,
    VehicleResponse,
    VehicleUpdateRequest,
)

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])

# Roles allowed to read vehicle data (§7: Admin, Accounts, Manager, SuperAdmin, Driver own-assigned)
_READ_ROLES = (RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN, RoleName.DRIVER)
# Roles allowed to create/edit vehicles (§7: Admin, SuperAdmin)
_WRITE_ROLES = (RoleName.ADMIN, RoleName.SUPERADMIN)


# ---------------------------------------------------------------------------
# POST /vehicles — FR-VA-01 Register a new vehicle
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=VehicleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-VA-01 — Register a new vehicle",
)
async def create_vehicle(
    payload: VehicleCreateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Register a new vehicle with status `InAcquisition`.

    **Acceptance criteria (FR-VA-01):**
    - Given Admin submits a valid form → Vehicle created with status InAcquisition + AuditLog written.
    - Duplicate registration numbers are rejected (FR-VA-02).

    **RBAC:** Admin, SuperAdmin only.
    """
    try:
        vehicle = await vehicle_svc.create_vehicle(
            payload=payload,
            actor_user_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        # FR-VA-02: duplicate registration_no
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    return _to_response(vehicle)


# ---------------------------------------------------------------------------
# POST /vehicles/bulk-import — FR-VA-04 Bulk CSV vehicle import
# ---------------------------------------------------------------------------

@router.post(
    "/bulk-import",
    summary="FR-VA-04 — Bulk import vehicles from CSV",
)
async def bulk_import_vehicles(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Bulk register vehicles from a CSV file.
    Expected columns: registration_no, vehicle_type, fuel_type, make, model, year, purchase_cost, vin, color
    """
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        )

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "registration_no" not in reader.fieldnames:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must include a 'registration_no' header column.",
        )

    created_ids: list[str] = []
    errors: list[dict] = []

    for row_num, row in enumerate(reader, start=2):
        reg_no = (row.get("registration_no") or "").strip().upper()
        if not reg_no:
            errors.append({"row": row_num, "registration_no": "", "error": "Missing registration_no"})
            continue

        try:
            payload = VehicleCreateRequest(
                registration_no=reg_no,
                vehicle_type=VehicleType((row.get("vehicle_type") or "4W").strip()),
                fuel_type=FuelType((row.get("fuel_type") or "Petrol").strip()),
                make=(row.get("make") or "").strip() or None,
                model=(row.get("model") or "").strip() or None,
                year=int(row["year"]) if (row.get("year") or "").strip() else None,
                purchase_cost=float(row["purchase_cost"]) if (row.get("purchase_cost") or "").strip() else 0.0,
                vin=(row.get("vin") or "").strip() or None,
                color=(row.get("color") or "").strip() or None,
            )
            vehicle = await vehicle_svc.create_vehicle(
                payload=payload,
                actor_user_id=current_user.user_id,
                db=db,
                request=request,
            )
            created_ids.append(vehicle.vehicle_id)
        except Exception as e:
            errors.append({"row": row_num, "registration_no": reg_no, "error": str(e)})

    return {
        "created_count": len(created_ids),
        "failed_count": len(errors),
        "created_ids": created_ids,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# GET /vehicles — FR-VA-03 List / search / filter
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=VehicleListResponse,
    summary="FR-VA-03 — List and search vehicles",
)
async def list_vehicles(
    registration_no: str | None = Query(None, description="Exact match on registration number"),
    vin: str | None = Query(None, description="Exact match on VIN"),
    vehicle_type: VehicleType | None = Query(None, description="Filter by vehicle type"),
    fuel_type: FuelType | None = Query(None, description="Filter by fuel type"),
    status: VehicleStatus | None = Query(None, description="Filter by lifecycle status"),
    search: str | None = Query(None, description="Free-text search across registration, VIN, make, model"),
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(50, ge=1, le=200, description="Page size (max 200)"),
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Search and filter vehicles.

    **Acceptance criteria (FR-VA-03):**
    - Can filter by VIN, registration_no, vehicle_type, fuel_type individually.
    - Free-text `search` param searches across registration, VIN, make, model.
    - Results are paginated (skip/limit).

    **RBAC:** Admin, Accounts, Manager, SuperAdmin see all. Driver sees only assigned vehicles.
    """
    # Fine-grained: Drivers see only their assigned vehicles (§7)
    from app.user.models import Role, RoleName as RN
    from sqlalchemy import select as sa_select
    role_result = await db.execute(sa_select(Role).where(Role.role_id == current_user.role_id))
    user_role = role_result.scalar_one()
    driver_filter = current_user.user_id if user_role.name == RN.DRIVER else None

    total, vehicles = await vehicle_svc.list_vehicles(
        db=db,
        registration_no=registration_no,
        vin=vin,
        vehicle_type=vehicle_type.value if vehicle_type else None,
        fuel_type=fuel_type.value if fuel_type else None,
        status=status.value if status else None,
        search=search,
        assigned_driver_id=driver_filter,
        skip=skip,
        limit=limit,
    )
    return VehicleListResponse(total=total, vehicles=[_to_response(v) for v in vehicles])


# ---------------------------------------------------------------------------
# GET /vehicles/{vehicle_id} — Get vehicle detail
# ---------------------------------------------------------------------------

@router.get(
    "/{vehicle_id}",
    response_model=VehicleResponse,
    summary="Get vehicle detail",
)
async def get_vehicle(
    vehicle_id: str,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """Return a single vehicle record by ID. RBAC: Admin, Accounts, Manager, SuperAdmin."""
    vehicle = await vehicle_svc.get_vehicle_by_id(vehicle_id, db)
    if not vehicle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    return _to_response(vehicle)


# ---------------------------------------------------------------------------
# POST /vehicles/bulk-import — FR-VA-04 Bulk CSV vehicle import
# ---------------------------------------------------------------------------

@router.post(
    "/bulk-import",
    summary="FR-VA-04 — Bulk import vehicles from CSV",
)
async def bulk_import_vehicles(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Bulk register vehicles from a CSV file.
    Expected columns: registration_no, vehicle_type, fuel_type, make, model, year, purchase_cost, vin, color
    """
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        )

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "registration_no" not in reader.fieldnames:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must include a 'registration_no' header column.",
        )

    created_ids: list[str] = []
    errors: list[dict] = []

    for row_num, row in enumerate(reader, start=2):
        reg_no = (row.get("registration_no") or "").strip().upper()
        if not reg_no:
            errors.append({"row": row_num, "registration_no": "", "error": "Missing registration_no"})
            continue

        try:
            payload = VehicleCreateRequest(
                registration_no=reg_no,
                vehicle_type=VehicleType((row.get("vehicle_type") or "4W").strip()),
                fuel_type=FuelType((row.get("fuel_type") or "Petrol").strip()),
                make=(row.get("make") or "").strip() or None,
                model=(row.get("model") or "").strip() or None,
                year=int(row["year"]) if (row.get("year") or "").strip() else None,
                purchase_cost=float(row["purchase_cost"]) if (row.get("purchase_cost") or "").strip() else 0.0,
                vin=(row.get("vin") or "").strip() or None,
                color=(row.get("color") or "").strip() or None,
            )
            vehicle = await vehicle_svc.create_vehicle(
                payload=payload,
                actor_user_id=current_user.user_id,
                db=db,
                request=request,
            )
            created_ids.append(vehicle.vehicle_id)
        except Exception as e:
            errors.append({"row": row_num, "registration_no": reg_no, "error": str(e)})

    return {
        "created_count": len(created_ids),
        "failed_count": len(errors),
        "created_ids": created_ids,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# PATCH /vehicles/{vehicle_id} — Partial update
# ---------------------------------------------------------------------------

@router.patch(
    "/{vehicle_id}",
    response_model=VehicleResponse,
    summary="Update vehicle fields (Admin/SuperAdmin)",
)
async def update_vehicle(
    vehicle_id: str,
    payload: VehicleUpdateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Partially update a vehicle. Only provided fields are changed.
    Writes an AuditLog entry with before/after state.
    RBAC: Admin, SuperAdmin.
    """
    vehicle = await vehicle_svc.update_vehicle(
        vehicle_id=vehicle_id,
        payload=payload,
        actor_user_id=current_user.user_id,
        db=db,
        request=request,
    )
    if not vehicle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    return _to_response(vehicle)


# ---------------------------------------------------------------------------
# POST /vehicles/bulk-import — FR-VA-04 Bulk CSV vehicle import
# ---------------------------------------------------------------------------

@router.post(
    "/bulk-import",
    summary="FR-VA-04 — Bulk import vehicles from CSV",
)
async def bulk_import_vehicles(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(*_WRITE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Bulk register vehicles from a CSV file.
    Expected columns: registration_no, vehicle_type, fuel_type, make, model, year, purchase_cost, vin, color
    """
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        )

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "registration_no" not in reader.fieldnames:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must include a 'registration_no' header column.",
        )

    created_ids: list[str] = []
    errors: list[dict] = []

    for row_num, row in enumerate(reader, start=2):
        reg_no = (row.get("registration_no") or "").strip().upper()
        if not reg_no:
            errors.append({"row": row_num, "registration_no": "", "error": "Missing registration_no"})
            continue

        try:
            payload = VehicleCreateRequest(
                registration_no=reg_no,
                vehicle_type=VehicleType((row.get("vehicle_type") or "4W").strip()),
                fuel_type=FuelType((row.get("fuel_type") or "Petrol").strip()),
                make=(row.get("make") or "").strip() or None,
                model=(row.get("model") or "").strip() or None,
                year=int(row["year"]) if (row.get("year") or "").strip() else None,
                purchase_cost=float(row["purchase_cost"]) if (row.get("purchase_cost") or "").strip() else 0.0,
                vin=(row.get("vin") or "").strip() or None,
                color=(row.get("color") or "").strip() or None,
            )
            vehicle = await vehicle_svc.create_vehicle(
                payload=payload,
                actor_user_id=current_user.user_id,
                db=db,
                request=request,
            )
            created_ids.append(vehicle.vehicle_id)
        except Exception as e:
            errors.append({"row": row_num, "registration_no": reg_no, "error": str(e)})

    return {
        "created_count": len(created_ids),
        "failed_count": len(errors),
        "created_ids": created_ids,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------

def _to_response(v) -> VehicleResponse:
    return VehicleResponse(
        vehicle_id=v.vehicle_id,
        registration_no=v.registration_no,
        vin=v.vin,
        vehicle_type=v.vehicle_type,
        make=v.make,
        model=v.model,
        year=v.year,
        fuel_type=v.fuel_type,
        purchase_date=v.purchase_date,
        purchase_cost=float(v.purchase_cost) if v.purchase_cost else None,
        color=v.color,
        status=v.status,
        odometer_reading_current=v.odometer_reading_current,
        assigned_driver_id=v.assigned_driver_id,
        retirement_date=v.retirement_date,
        created_at=v.created_at.isoformat(),
        updated_at=v.updated_at.isoformat(),
    )
