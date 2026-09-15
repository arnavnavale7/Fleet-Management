"""
FastAPI dependencies for authentication and RBAC.

Usage in a router:
    from app.auth.dependencies import get_current_user, require_role
    from app.user.models import RoleName

    @router.get("/vehicles")
    async def list_vehicles(
        current_user: User = Depends(require_role(RoleName.ADMIN, RoleName.MANAGER)),
        db: AsyncSession = Depends(get_db),
    ):
        ...
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.utils import decode_access_token
from app.database import get_db
from app.user.models import RoleName, User, UserStatus

bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Decode the Bearer JWT and load the corresponding User from the DB.
    Raises HTTP 401 on any auth failure (expired, invalid, user not found/deactivated).
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id: str = payload.get("sub")
        if not user_id:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )
    return user


def require_role(*allowed_roles: RoleName):
    """
    Returns a FastAPI dependency that ensures the current user's role
    is one of the allowed roles.  Raises HTTP 403 otherwise.

    Usage:
        Depends(require_role(RoleName.ADMIN, RoleName.SUPERADMIN))
    """
    async def dependency(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        # Load the role name via the relationship
        from sqlalchemy.orm import selectinload
        from sqlalchemy import select as sa_select
        from app.user.models import Role

        result = await db.execute(
            sa_select(Role).where(Role.role_id == current_user.role_id)
        )
        role = result.scalar_one_or_none()
        if role is None or role.name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role(s): {[r.value for r in allowed_roles]}",
            )
        return current_user

    return dependency
