"""
Trip router — FR-TF-01 (log trip), FR-TF-05 (anomaly status visible in response).

RBAC per §7:
  POST /trips         — Driver (own trips only), Admin/SuperAdmin
  GET  /trips         — Admin, Manager, Accounts, SuperAdmin (all); Driver (own only)
  GET  /trips/{id}    — same as above, ownership enforced for Driver
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.trip import service as trip_svc
from app.trip.models import TripStatus
from app.trip.schemas import TripCreateRequest, TripListResponse, TripResponse
from app.user.models import RoleName, User

router = APIRouter(prefix="/trips", tags=["Trips"])

_READ_ROLES = (RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)
_ALL_ROLES = (RoleName.DRIVER, RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)


def _trip_to_response(t) -> TripResponse:
    return TripResponse(
        trip_id=t.trip_id,
        vehicle_id=t.vehicle_id,
        driver_id=t.driver_id,
        start_odometer=t.start_odometer,
        end_odometer=t.end_odometer,
        distance_km=t.distance_km,
        gps_distance_km=float(t.gps_distance_km) if t.gps_distance_km else None,
        start_lat=float(t.start_lat) if t.start_lat else None,
        start_lng=float(t.start_lng) if t.start_lng else None,
        end_lat=float(t.end_lat) if t.end_lat else None,
        end_lng=float(t.end_lng) if t.end_lng else None,
        start_time=t.start_time.isoformat() if t.start_time else None,
        end_time=t.end_time.isoformat() if t.end_time else None,
        odometer_photo_url=t.odometer_photo_url,
        purpose=t.purpose,
        status=t.status,
        anomaly_flag=t.anomaly_flag,
        created_at=t.created_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# POST /trips — FR-TF-01
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=TripResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-TF-01 — Log a trip (Driver)",
)
async def create_trip(
    payload: TripCreateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_ALL_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Driver logs a trip with odometer readings and optional GPS coordinates.
    Distance is computed from end_odometer - start_odometer.
    FR-TF-05: anomaly check runs automatically; flagged trips get status NeedsReview.

    **RBAC:** All authenticated roles. Drivers may only log for vehicles assigned to them.
    """
    # Drivers can only submit trips for their own driver_id
    # (Fine-grained check — Admin can log on behalf of any driver in theory,
    #  but driver_id is always taken from JWT for data integrity)
    try:
        trip = await trip_svc.create_trip(
            payload=payload,
            driver_id=current_user.user_id,
            db=db,
            request=request,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    return _trip_to_response(trip)


# ---------------------------------------------------------------------------
# GET /trips — list
# ---------------------------------------------------------------------------

@router.get("", response_model=TripListResponse, summary="List trips")
async def list_trips(
    vehicle_id: str | None = Query(None),
    driver_id: str | None = Query(None),
    trip_status: TripStatus | None = Query(None, alias="status"),
    needs_review_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List trips. Drivers see only their own trips.
    Admin/Manager/Accounts/SuperAdmin see all.
    """
    from app.user.models import Role, RoleName as RN
    from sqlalchemy import select as sa_select
    role_result = await db.execute(sa_select(Role).where(Role.role_id == current_user.role_id))
    role = role_result.scalar_one()

    # RBAC: Drivers see only own trips
    effective_driver_id = driver_id
    if role.name == RN.DRIVER:
        effective_driver_id = current_user.user_id

    total, trips = await trip_svc.list_trips(
        db=db,
        vehicle_id=vehicle_id,
        driver_id=effective_driver_id,
        status=trip_status.value if trip_status else None,
        needs_review_only=needs_review_only,
        skip=skip,
        limit=limit,
    )
    return TripListResponse(total=total, trips=[_trip_to_response(t) for t in trips])


# ---------------------------------------------------------------------------
# GET /trips/{trip_id}
# ---------------------------------------------------------------------------

@router.get("/{trip_id}", response_model=TripResponse, summary="Get trip detail")
async def get_trip(
    trip_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Driver can only view their own trips; other roles see any trip."""
    from app.user.models import Role, RoleName as RN
    from sqlalchemy import select as sa_select
    role_result = await db.execute(sa_select(Role).where(Role.role_id == current_user.role_id))
    role = role_result.scalar_one()

    trip = await trip_svc.get_trip_by_id(trip_id, db)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")

    # Fine-grained ownership check for Driver
    if role.name == RN.DRIVER and trip.driver_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    return _trip_to_response(trip)
