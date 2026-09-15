"""
Cost service — FR-TCO-01 and FR-TCO-02.
"""

from typing import Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cost.models import Cost
from app.fuel.models import FuelEntry, FuelStatus
from app.maintenance.models import Maintenance, MaintenanceStatus
from app.vehicle.models import Vehicle


async def get_or_calculate_cost(vehicle_id: str, db: AsyncSession) -> Cost:
    """
    FR-TCO-01: Consolidated cost dashboard per vehicle.
    Calculates dynamic rollup of Maintenance and Fuel, and updates Cost record.
    """
    v_result = await db.execute(select(Vehicle).where(Vehicle.vehicle_id == vehicle_id))
    vehicle = v_result.scalar_one_or_none()
    if not vehicle:
        raise ValueError("Vehicle not found.")

    c_result = await db.execute(select(Cost).where(Cost.vehicle_id == vehicle_id))
    cost = c_result.scalar_one_or_none()

    if not cost:
        cost = Cost(
            vehicle_id=vehicle_id,
            purchase_cost=float(vehicle.purchase_cost) if vehicle.purchase_cost else 0.0
        )
        db.add(cost)

    # Re-calculate MaintenanceCostYTD
    m_result = await db.execute(
        select(func.sum(Maintenance.cost))
        .where(
            Maintenance.vehicle_id == vehicle_id,
            Maintenance.status == MaintenanceStatus.COMPLETED.value
        )
    )
    m_sum = m_result.scalar() or 0.0
    cost.maintenance_cost_ytd = float(m_sum)

    # Re-calculate FuelCostYTD
    f_result = await db.execute(
        select(func.sum(FuelEntry.total_cost))
        .where(
            FuelEntry.vehicle_id == vehicle_id,
            FuelEntry.status == FuelStatus.APPROVED.value
        )
    )
    f_sum = f_result.scalar() or 0.0
    cost.fuel_cost_ytd = float(f_sum)

    await db.commit()
    await db.refresh(cost)
    return cost


async def check_disposal_thresholds(threshold_percentage: float, db: AsyncSession) -> list[dict]:
    """
    FR-TCO-02: Alert when cumulative maintenance+fuel as a % of purchase cost exceeds threshold.
    """
    # Fetch all vehicles and filter in memory to bypass SQLite Numeric comparison issues
    v_result = await db.execute(select(Vehicle))
    vehicles = v_result.scalars().all()
    
    alerts = []
    for vehicle in vehicles:
        cost = await get_or_calculate_cost(vehicle.vehicle_id, db)
        print("CHECKING VEHICLE:", vehicle.vehicle_id, "PURCHASE COST:", cost.purchase_cost, "MAINT:", cost.maintenance_cost_ytd)
        if float(cost.purchase_cost) > 0:
            cumulative = float(cost.maintenance_cost_ytd + cost.fuel_cost_ytd)
            percentage = (cumulative / float(cost.purchase_cost)) * 100.0
            
            if percentage >= threshold_percentage:
                alerts.append({
                    "vehicle_id": vehicle.vehicle_id,
                    "registration_no": vehicle.registration_no,
                    "purchase_cost": cost.purchase_cost,
                    "cumulative_cost": cumulative,
                    "percentage": percentage,
                    "threshold": threshold_percentage,
                })
                
    return alerts
