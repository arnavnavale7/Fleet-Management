"""
Cost router — FR-TCO-01 and FR-TCO-02.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.cost import service as cost_svc
from app.cost.schemas import CostResponse, ThresholdAlertResponse
from app.database import get_db
from app.user.models import RoleName, User


router = APIRouter(prefix="/costs", tags=["Cost"])

_READ_ROLES = (RoleName.ADMIN, RoleName.ACCOUNTS, RoleName.MANAGER, RoleName.SUPERADMIN)


@router.get(
    "/vehicles/{vehicle_id}",
    response_model=CostResponse,
    summary="FR-TCO-01 — View consolidated cost (TCO) per vehicle",
)
async def get_vehicle_cost(
    vehicle_id: str,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    try:
        cost = await cost_svc.get_or_calculate_cost(vehicle_id, db)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    
    return CostResponse(
        cost_id=cost.cost_id,
        vehicle_id=cost.vehicle_id,
        purchase_cost=float(cost.purchase_cost),
        maintenance_cost_ytd=float(cost.maintenance_cost_ytd),
        insurance_cost_ytd=float(cost.insurance_cost_ytd),
        fuel_cost_ytd=float(cost.fuel_cost_ytd),
        disposal_value=float(cost.disposal_value),
        tco=cost.tco,
        last_updated=cost.last_updated.isoformat(),
    )


@router.get(
    "/alerts/disposal-threshold",
    response_model=list[ThresholdAlertResponse],
    summary="FR-TCO-02 — Disposal threshold alerting",
)
async def get_disposal_threshold_alerts(
    threshold: float = 50.0,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns vehicles whose cumulative maintenance+fuel cost exceeds `threshold` % of purchase cost.
    Default threshold is 50%.
    """
    alerts = await cost_svc.check_disposal_thresholds(threshold, db)
    return [ThresholdAlertResponse(**a) for a in alerts]
