"""
Auth schemas — Pydantic request/response models for register and login.
"""

from pydantic import BaseModel, EmailStr, field_validator


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    phone: str | None = None
    password: str
    role_name: str  # one of: Driver, Admin, Accounts, Manager, SuperAdmin

    # Drivers may optionally provide license info at registration
    license_no: str | None = None
    license_class: str | None = None
    license_expiry: str | None = None   # ISO date string, e.g. "2026-12-31"

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return v


class RegisterResponse(BaseModel):
    user_id: str
    email: str
    role: str
    message: str = "Registration successful."


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user_id: str
    role: str


class RefreshRequest(BaseModel):
    refresh_token: str


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeResponse(BaseModel):
    user_id: str
    name: str
    email: str
    phone: str | None
    role: str
    status: str
