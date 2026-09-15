"""
Cost ORM models — Section 11.2 of the PRD.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Cost(Base):
    """
    Cost rollup per vehicle (FR-TCO-01).
    TCO is computed dynamically based on the sum of costs minus disposal value.
    """
    __tablename__ = "costs"

    cost_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.vehicle_id"), nullable=False, unique=True
    )
    purchase_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0)
    maintenance_cost_ytd: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0)
    insurance_cost_ytd: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0)
    fuel_cost_ytd: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0)
    disposal_value: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    @property
    def tco(self) -> float:
        """Computed TCO: sum of all costs minus disposal value."""
        return float(
            self.purchase_cost
            + self.maintenance_cost_ytd
            + self.insurance_cost_ytd
            + self.fuel_cost_ytd
            - self.disposal_value
        )
