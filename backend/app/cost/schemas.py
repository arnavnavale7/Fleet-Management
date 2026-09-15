"""
Cost schemas — FR-TCO-01.
"""

from typing import Optional
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CostResponse(BaseModel):
    cost_id: str
    vehicle_id: str
    purchase_cost: float
    maintenance_cost_ytd: float
    insurance_cost_ytd: float
    fuel_cost_ytd: float
    disposal_value: float
    tco: float
    last_updated: datetime

    model_config = ConfigDict(from_attributes=True)


class ThresholdAlertResponse(BaseModel):
    """FR-TCO-02: Alert when cumulative maintenance+fuel as a % of purchase cost exceeds threshold."""
    vehicle_id: str
    registration_no: str
    purchase_cost: float
    cumulative_cost: float
    percentage: float
    threshold: float
