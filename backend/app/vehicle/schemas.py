"""
Vehicle Acquisition schemas — Pydantic request/response models.
Covers FR-VA-01 (create), FR-VA-02 (duplicate guard), FR-VA-03 (search/filter).
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel, field_validator

from app.vehicle.models import FuelType, VehicleStatus, VehicleType


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class VehicleCreateRequest(BaseModel):
    """
    FR-VA-01: fields required/optional when registering a new vehicle.
    registration_no is mandatory (uniqueness enforced at DB + app layer).
    """
    registration_no: str
    vin: Optional[str] = None
    vehicle_type: VehicleType
    make: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    fuel_type: FuelType
    purchase_date: Optional[date] = None
    purchase_cost: Optional[float] = None
    color: Optional[str] = None
    assigned_driver_id: Optional[str] = None

    @field_validator("registration_no")
    @classmethod
    def registration_no_format(cls, v: str) -> str:
        import re
        v = v.strip().upper()
        if not v:
            raise ValueError("registration_no cannot be empty.")
        if len(v) > 20:
            raise ValueError("registration_no must be 20 characters or fewer.")
        if not re.match(r"^(?=.*[A-Z])(?=.*[0-9])[A-Z0-9-]{6,20}$", v):
            raise ValueError(
                "registration_no must be 6-20 alphanumeric characters containing both letters and digits (e.g. MH12AB1234)."
            )
        return v

    @field_validator("make", "model")
    @classmethod
    def clean_make_model(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        if v and len(v) < 2:
            raise ValueError("Make/Model must be at least 2 characters.")
        return v or None

    @field_validator("year")
    @classmethod
    def year_range(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and not (1900 <= v <= 2100):
            raise ValueError("year must be between 1900 and 2100.")
        return v

    @field_validator("purchase_cost")
    @classmethod
    def cost_positive(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v < 0:
            raise ValueError("purchase_cost must be non-negative.")
        return v


class VehicleUpdateRequest(BaseModel):
    """Partial update — all fields optional. Used for PATCH."""
    vin: Optional[str] = None
    vehicle_type: Optional[VehicleType] = None
    make: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    fuel_type: Optional[FuelType] = None
    purchase_date: Optional[date] = None
    purchase_cost: Optional[float] = None
    color: Optional[str] = None
    status: Optional[VehicleStatus] = None
    assigned_driver_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class VehicleResponse(BaseModel):
    """Full vehicle record returned to the client."""
    vehicle_id: str
    registration_no: str
    vin: Optional[str]
    vehicle_type: str
    make: Optional[str]
    model: Optional[str]
    year: Optional[int]
    fuel_type: str
    purchase_date: Optional[date]
    purchase_cost: Optional[float]
    color: Optional[str]
    status: str
    odometer_reading_current: int
    assigned_driver_id: Optional[str]
    retirement_date: Optional[date]
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class VehicleListResponse(BaseModel):
    """Paginated list of vehicles — FR-VA-03."""
    total: int
    vehicles: list[VehicleResponse]
