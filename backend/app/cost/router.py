"""
Cost router — FR-TCO-01 and FR-TCO-02.
"""

import csv
import io
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.cost import service as cost_svc
from app.cost.schemas import CostResponse, ThresholdAlertResponse
from app.database import get_db
from app.user.models import RoleName, User
from app.vehicle.models import Vehicle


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


@router.get(
    "/analytics",
    summary="Phase 2 — Fleet-wide TCO analytics summary",
)
async def get_fleet_tco_analytics(
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    v_res = await db.execute(select(Vehicle))
    vehicles = v_res.scalars().all()

    total_purchase = 0.0
    total_maintenance = 0.0
    total_fuel = 0.0
    total_insurance = 0.0
    total_tco = 0.0
    per_vehicle = []

    for v in vehicles:
        c = await cost_svc.get_or_calculate_cost(v.vehicle_id, db)
        p = float(c.purchase_cost)
        m = float(c.maintenance_cost_ytd)
        f = float(c.fuel_cost_ytd)
        i = float(c.insurance_cost_ytd)
        tco = float(c.tco)
        total_purchase += p
        total_maintenance += m
        total_fuel += f
        total_insurance += i
        total_tco += tco
        per_vehicle.append({
            "vehicle_id": v.vehicle_id,
            "registration_no": v.registration_no,
            "vehicle_type": v.vehicle_type,
            "purchase_cost": p,
            "maintenance_cost_ytd": m,
            "fuel_cost_ytd": f,
            "insurance_cost_ytd": i,
            "tco": tco,
        })

    return {
        "vehicle_count": len(vehicles),
        "totals": {
            "purchase_cost": round(total_purchase, 2),
            "maintenance_cost_ytd": round(total_maintenance, 2),
            "fuel_cost_ytd": round(total_fuel, 2),
            "insurance_cost_ytd": round(total_insurance, 2),
            "tco": round(total_tco, 2),
        },
        "vehicles": per_vehicle,
    }


@router.get(
    "/export",
    summary="Phase 2 — Export fleet TCO report as CSV",
)
async def export_fleet_tco_csv(
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    v_res = await db.execute(select(Vehicle))
    vehicles = v_res.scalars().all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Vehicle ID",
        "Registration No",
        "Type",
        "Fuel Type",
        "Purchase Cost (INR)",
        "Maintenance Cost YTD (INR)",
        "Fuel Cost YTD (INR)",
        "Insurance Cost YTD (INR)",
        "Total TCO (INR)",
    ])

    for v in vehicles:
        c = await cost_svc.get_or_calculate_cost(v.vehicle_id, db)
        writer.writerow([
            v.vehicle_id,
            v.registration_no,
            v.vehicle_type,
            v.fuel_type,
            f"{float(c.purchase_cost):.2f}",
            f"{float(c.maintenance_cost_ytd):.2f}",
            f"{float(c.fuel_cost_ytd):.2f}",
            f"{float(c.insurance_cost_ytd):.2f}",
            f"{float(c.tco):.2f}",
        ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=fleetmx_tco_report.csv"},
    )
