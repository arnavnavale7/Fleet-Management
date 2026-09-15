"""
Maintenance schemas — FR-PM-01 through FR-PM-04.
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel, field_validator, model_validator

from app.maintenance.models import MaintenanceStatus, MaintenanceType


class MaintenanceCreateRequest(BaseModel):
    """
    FR-PM-01: Schedule a maintenance event.
    At least one of interval_km or interval_days must be provided.
    """
    vehicle_id: str
    type: MaintenanceType
    description: Optional[str] = None
    service_provider: Optional[str] = None
    date_scheduled: Optional[date] = None

    # Recurrence interval (whichever fires first)
    interval_km: Optional[int] = None
    interval_days: Optional[int] = None

    # Odometer reading at which this service was/is triggered
    trigger_odometer: Optional[int] = None

    @model_validator(mode="after")
    def at_least_one_interval(self) -> "MaintenanceCreateRequest":
        if not self.interval_km and not self.interval_days and not self.date_scheduled:
            raise ValueError(
                "At least one of interval_km, interval_days, or date_scheduled must be provided."
            )
        return self


class MaintenanceCompleteRequest(BaseModel):
    """
    FR-PM-03: Mark a Scheduled maintenance record as Completed.
    cost and date_completed are required at completion time.
    """
    date_completed: date
    cost: float
    service_provider: Optional[str] = None
    description: Optional[str] = None

    @field_validator("cost")
    @classmethod
    def cost_non_negative(cls, v: float) -> float:
        if v < 0:
            raise ValueError("cost must be non-negative.")
        return v


class MaintenanceResponse(BaseModel):
    maintenance_id: str
    vehicle_id: str
    type: str
    description: Optional[str]
    service_provider: Optional[str]
    date_scheduled: Optional[str]
    date_completed: Optional[str]
    interval_km: Optional[int]
    interval_days: Optional[int]
    trigger_odometer: Optional[int]
    next_due_mileage: Optional[int]
    next_due_date: Optional[str]
    cost: Optional[float]
    status: str
    created_at: str

    model_config = {"from_attributes": True}


class MaintenanceListResponse(BaseModel):
    total: int
    records: list[MaintenanceResponse]
