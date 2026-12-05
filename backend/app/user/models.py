"""
User and Role ORM models — Section 11 of the PRD (single-tenant, no TenantID).

Role is a lookup table seeded at startup with the 5 default system roles.
User holds credentials + role assignment.
Driver is a specialisation of User (same UserID, extra license fields).
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

import enum


class RoleName(str, enum.Enum):
    """The 5 default system roles — matches Section 7 RBAC matrix."""
    DRIVER = "Driver"
    ADMIN = "Admin"
    ACCOUNTS = "Accounts"
    MANAGER = "Manager"
    SUPERADMIN = "SuperAdmin"


class UserStatus(str, enum.Enum):
    ACTIVE = "Active"
    DEACTIVATED = "Deactivated"


# ---------------------------------------------------------------------------
# Role
# ---------------------------------------------------------------------------

class Role(Base):
    """
    Default system roles seeded at startup.
    Phase 2: custom roles can be added (FR-UM-02) without schema change.
    """
    __tablename__ = "roles"

    role_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(
        SAEnum(RoleName), unique=True, nullable=False
    )
    is_system_role: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="role")

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class User(Base):
    """
    Core user entity — Section 11.2.
    PasswordHash uses bcrypt (algorithm confirmed in Section 9.4).
    MFA: stored but not enforced at MVP — enforcement added in middleware later.
    """
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    role_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("roles.role_id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        SAEnum(UserStatus), default=UserStatus.ACTIVE, nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # relationships
    role: Mapped["Role"] = relationship("Role", back_populates="users")
    driver_profile: Mapped["Driver | None"] = relationship(
        "Driver", back_populates="user", uselist=False
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role_id})>"


# ---------------------------------------------------------------------------
# Driver (specialisation of User)
# ---------------------------------------------------------------------------

class Driver(Base):
    """
    Extra fields for users whose role is Driver — Section 11.2.
    driver_id == user_id (1-to-1).
    """
    __tablename__ = "drivers"

    driver_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id"), primary_key=True
    )
    license_no: Mapped[str | None] = mapped_column(String(50), nullable=True)
    license_class: Mapped[str | None] = mapped_column(String(20), nullable=True)
    license_expiry: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # relationships
    user: Mapped["User"] = relationship("User", back_populates="driver_profile")

    def __repr__(self) -> str:
        return f"<Driver {self.driver_id} license={self.license_no}>"


# ---------------------------------------------------------------------------
# RefreshToken  (stored in DB so we can revoke on logout)
# ---------------------------------------------------------------------------

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    token_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # relationships
    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")


# ---------------------------------------------------------------------------
# CustomRole (Phase 2 — FR-UM-02)
# ---------------------------------------------------------------------------

class CustomRole(Base):
    """
    Granular custom roles created by SuperAdmin (FR-UM-02).
    Permissions are stored as JSON: {"vehicles": ["R", "C", "U"], ...}.
    """
    __tablename__ = "custom_roles"

    custom_role_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    permissions_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
