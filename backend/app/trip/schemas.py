"""
Trip schemas — Pydantic request/response models for FR-TF-01 and FR-TF-03.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator

from app.trip.models import TripStatus


class TripCreateRequest(BaseModel):
    """FR-TF-01: Driver submits a trip log."""
    vehicle_id: str
    start_odometer: int
    end_odometer: int
    start_lat: Optional[float] = None
    start_lng: Optional[float] = None
    end_lat: Optional[float] = None
    end_lng: Optional[float] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    odometer_photo_url: Optional[str] = None   # Cloudinary URL after upload
    purpose: Optional[str] = None

    @field_validator("end_odometer")
    @classmethod
    def end_greater_than_start(cls, v: int, info) -> int:
        start = info.data.get("start_odometer")
        if start is not None and v <= start:
            raise ValueError("end_odometer must be greater than start_odometer.")
        return v

    @field_validator("start_odometer", "end_odometer")
    @classmethod
    def odometer_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("Odometer reading cannot be negative.")
        return v


class TripResponse(BaseModel):
    trip_id: str
    vehicle_id: str
    driver_id: str
    start_odometer: int
    end_odometer: Optional[int]
    distance_km: Optional[int]
    gps_distance_km: Optional[float]
    start_lat: Optional[float]
    start_lng: Optional[float]
    end_lat: Optional[float]
    end_lng: Optional[float]
    start_time: Optional[str]
    end_time: Optional[str]
    odometer_photo_url: Optional[str]
    purpose: Optional[str]
    status: str
    anomaly_flag: Optional[str]
    created_at: str

    model_config = {"from_attributes": True}


class TripListResponse(BaseModel):
    total: int
    trips: list[TripResponse]
