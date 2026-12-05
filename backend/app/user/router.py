from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.auth.dependencies import require_role
from app.database import get_db
from app.user.models import RoleName, User, UserStatus
from app.user.schemas import UserListResponse, UserResponse, UserUpdateRequest
from app.user import service as user_svc

router = APIRouter(prefix="/users", tags=["Users"])

_READ_ROLES = (RoleName.SUPERADMIN, RoleName.ADMIN)
_MANAGE_ROLES = (RoleName.SUPERADMIN,)

def _user_to_response(u: User) -> UserResponse:
    dp = None
    if u.driver_profile:
        dp = {
            "license_no": u.driver_profile.license_no,
            "license_class": u.driver_profile.license_class,
            "license_expiry": u.driver_profile.license_expiry.strftime("%Y-%m-%d") if u.driver_profile.license_expiry else None,
        }
    
    return UserResponse(
        user_id=u.user_id,
        name=u.name,
        email=u.email,
        phone=u.phone,
        role=u.role.name,
        status=u.status,
        last_login_at=u.last_login_at.isoformat() if u.last_login_at else None,
        created_at=u.created_at.isoformat(),
        driver_profile=dp
    )

@router.get(
    "",
    response_model=UserListResponse,
    summary="FR-UM-01 — List users",
)
async def list_users(
    role_name: Optional[RoleName] = Query(None, description="Filter by role"),
    status: Optional[UserStatus] = Query(None, description="Filter by status"),
    search: Optional[str] = Query(None, description="Search name/email"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    List all users with filtering.
    RBAC: SuperAdmin only.
    """
    total, users = await user_svc.list_users(
        db=db,
        role_name=role_name.value if role_name else None,
        status=status.value if status else None,
        search=search,
        skip=skip,
        limit=limit,
    )
    return UserListResponse(total=total, users=[_user_to_response(u) for u in users])


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user detail",
)
async def get_user(
    user_id: str,
    current_user: User = Depends(require_role(*_READ_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Get full user detail including driver profile.
    RBAC: SuperAdmin only.
    """
    user = await user_svc.get_user_by_id(user_id, db)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return _user_to_response(user)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update user profile and role",
)
async def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    request: Request,
    current_user: User = Depends(require_role(*_MANAGE_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """
    Update a user's details, role, status, or driver profile fields.
    Writes AuditLog entry.
    RBAC: SuperAdmin only.
    """
    user = await user_svc.update_user(
        user_id=user_id,
        payload=payload,
        actor_user_id=current_user.user_id,
        db=db,
        request=request,
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return _user_to_response(user)
