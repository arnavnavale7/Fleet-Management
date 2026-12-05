"""
Tenant & System Settings ORM model — Phase 2 (FR-UM-03).
"""

import enum
import json
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum as SAEnum, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TenantPlan(str, enum.Enum):
    STARTER = "Starter"
    GROWTH = "Growth"
    ENTERPRISE = "Enterprise"


class TenantStatus(str, enum.Enum):
    ACTIVE = "Active"
    SUSPENDED = "Suspended"


DEFAULT_SETTINGS = {
    "sla_hours": 48,
    "compliance_alert_days": 30,
    "maintenance_alert_days": 14,
    "tco_disposal_threshold_pct": 50.0,
    "enable_email_alerts": True,
    "enable_sms_alerts": False,
    "enable_push_alerts": True,
}


class Tenant(Base):
    """Organization tenant record with per-tenant configuration."""

    __tablename__ = "tenants"

    tenant_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    plan: Mapped[str] = mapped_column(
        SAEnum(TenantPlan), default=TenantPlan.STARTER, nullable=False
    )
    status: Mapped[str] = mapped_column(
        SAEnum(TenantStatus), default=TenantStatus.ACTIVE, nullable=False
    )
    max_vehicles: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    settings_json: Mapped[str] = mapped_column(
        Text, default=lambda: json.dumps(DEFAULT_SETTINGS), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    def get_settings(self) -> dict:
        try:
            data = json.loads(self.settings_json or "{}")
        except json.JSONDecodeError:
            data = {}
        return {**DEFAULT_SETTINGS, **data}
