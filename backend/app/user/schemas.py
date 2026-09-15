from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional
from app.user.models import UserStatus, RoleName

class DriverProfileResponse(BaseModel):
    license_no: Optional[str]
    license_class: Optional[str]
    license_expiry: Optional[str]

    model_config = ConfigDict(from_attributes=True)

class UserResponse(BaseModel):
    user_id: str
    name: str
    email: EmailStr
    phone: Optional[str]
    role: RoleName
    status: UserStatus
    last_login_at: Optional[str]
    created_at: str
    driver_profile: Optional[DriverProfileResponse]

    model_config = ConfigDict(from_attributes=True)

class UserListResponse(BaseModel):
    total: int
    users: list[UserResponse]

class UserUpdateRequest(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    role_name: Optional[RoleName] = None
    status: Optional[UserStatus] = None
    # Driver profile fields
    license_no: Optional[str] = None
    license_class: Optional[str] = None
    license_expiry: Optional[str] = None # YYYY-MM-DD
