"""Pydantic schemas for Tenant provisioning and System Settings."""

from typing import Optional
from pydantic import BaseModel, Field

from app.tenant.models import TenantPlan, TenantStatus


class TenantCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    slug: str = Field(..., min_length=2, max_length=100, pattern=r"^[a-z0-9-]+$")
    plan: TenantPlan = TenantPlan.STARTER
    max_vehicles: int = Field(default=50, ge=1, le=100000)


class TenantUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    plan: Optional[TenantPlan] = None
    status: Optional[TenantStatus] = None
    max_vehicles: Optional[int] = Field(None, ge=1, le=100000)


class TenantResponse(BaseModel):
    tenant_id: str
    name: str
    slug: str
    plan: str
    status: str
    max_vehicles: int
    created_at: str


class SystemSettingsSchema(BaseModel):
    sla_hours: int = Field(default=48, ge=1, le=720)
    compliance_alert_days: int = Field(default=30, ge=1, le=180)
    maintenance_alert_days: int = Field(default=14, ge=1, le=90)
    tco_disposal_threshold_pct: float = Field(default=50.0, ge=10.0, le=200.0)
    enable_email_alerts: bool = True
    enable_sms_alerts: bool = False
    enable_push_alerts: bool = True


class SystemSettingsUpdateRequest(BaseModel):
    sla_hours: Optional[int] = Field(None, ge=1, le=720)
    compliance_alert_days: Optional[int] = Field(None, ge=1, le=180)
    maintenance_alert_days: Optional[int] = Field(None, ge=1, le=90)
    tco_disposal_threshold_pct: Optional[float] = Field(None, ge=10.0, le=200.0)
    enable_email_alerts: Optional[bool] = None
    enable_sms_alerts: Optional[bool] = None
    enable_push_alerts: Optional[bool] = None
