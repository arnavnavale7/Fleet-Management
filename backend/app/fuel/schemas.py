"""
Fuel entry schemas — Pydantic request/response for FR-TF-02 and FR-TF-03.
"""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, field_validator

from app.fuel.models import FuelStatus


class FuelCreateRequest(BaseModel):
    """FR-TF-02: Driver logs a fuel purchase."""
    vehicle_id: str
    trip_id: Optional[str] = None   # optionally link to a trip
    quantity_litres: float
    unit_cost: float                 # INR per litre
    total_cost: float                # INR total — validated against quantity * unit_cost
    date: date
    fuel_station: Optional[str] = None
    bill_photo_url: Optional[str] = None   # Cloudinary URL after upload

    @field_validator("quantity_litres", "unit_cost", "total_cost")
    @classmethod
    def positive_values(cls, v: float, info) -> float:
        if v <= 0:
            raise ValueError(f"{info.field_name} must be greater than zero.")
        return v

    @field_validator("total_cost")
    @classmethod
    def total_matches_quantity_x_unit(cls, v: float, info) -> float:
        qty = info.data.get("quantity_litres")
        unit = info.data.get("unit_cost")
        if qty is not None and unit is not None:
            expected = round(qty * unit, 2)
            if abs(v - expected) > 0.50:   # allow ₹0.50 rounding tolerance
                raise ValueError(
                    f"total_cost ({v}) does not match quantity_litres × unit_cost "
                    f"({qty} × {unit} = {expected}). Difference exceeds ₹0.50 tolerance."
                )
        return v


class FuelApprovalRequest(BaseModel):
    """FR-TF-03: Accounts approves or rejects a fuel entry."""
    approved: bool
    rejection_reason: Optional[str] = None   # mandatory when approved=False

    @field_validator("rejection_reason")
    @classmethod
    def reason_required_on_reject(cls, v: Optional[str], info) -> Optional[str]:
        if not info.data.get("approved") and not v:
            raise ValueError("rejection_reason is required when rejecting a fuel entry.")
        return v


class FuelResponse(BaseModel):
    fuel_id: str
    vehicle_id: str
    driver_id: str
    trip_id: Optional[str]
    quantity_litres: float
    unit_cost: float
    total_cost: float
    date: str
    fuel_station: Optional[str]
    bill_photo_url: Optional[str]
    status: str
    anomaly_flag: Optional[str]
    reviewed_by: Optional[str]
    reviewed_at: Optional[str]
    rejection_reason: Optional[str]
    created_at: str

    model_config = {"from_attributes": True}


class FuelListResponse(BaseModel):
    total: int
    fuel_entries: list[FuelResponse]


class FuelEfficiencyReport(BaseModel):
    """FR-TF-04: Per-vehicle fuel efficiency summary."""
    vehicle_id: str
    registration_no: str
    total_trips: int
    total_distance_km: int
    total_fuel_litres: float
    total_fuel_cost_inr: float
    avg_kmpl: Optional[float]   # None if no fuel entries
