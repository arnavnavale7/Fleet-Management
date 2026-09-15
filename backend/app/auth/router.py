"""
Auth router — register, login, refresh, logout, /me endpoints.

POST /api/v1/auth/register   — create a new user (SuperAdmin only in production;
                               open for seeding in development)
POST /api/v1/auth/login      — email + password → access + refresh tokens
POST /api/v1/auth/refresh    — exchange refresh token for new access token
POST /api/v1/auth/logout     — revoke the current refresh token
GET  /api/v1/auth/me         — return the current user's profile
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.schemas import (
    LoginRequest,
    LoginResponse,
    MeResponse,
    RefreshRequest,
    RefreshResponse,
    RegisterRequest,
    RegisterResponse,
)
from app.auth.utils import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    refresh_token_expiry,
    verify_password,
)
from app.config import settings
from app.database import get_db
from app.user.models import Driver, RefreshToken, Role, RoleName, User, UserStatus

router = APIRouter(prefix="/auth", tags=["Auth"])


# ---------------------------------------------------------------------------
# POST /register
# ---------------------------------------------------------------------------

@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Create a new user account.

    In production this should be restricted to SuperAdmin; for the development
    phase it is open so the first SuperAdmin can be seeded. Protect with
    require_role(RoleName.SUPERADMIN) once the initial admin is created.
    """
    # Validate role name
    try:
        role_enum = RoleName(payload.role_name)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{payload.role_name}'. Must be one of: {[r.value for r in RoleName]}",
        )

    # Check email uniqueness
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    # Resolve Role row
    role_result = await db.execute(select(Role).where(Role.name == role_enum))
    role = role_result.scalar_one_or_none()
    if not role:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Role '{payload.role_name}' not found in database. Run the seed script.",
        )

    # Create User
    user = User(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role_id=role.role_id,
        status=UserStatus.ACTIVE,
    )
    db.add(user)
    await db.flush()   # get user_id before creating Driver row

    # If role is Driver, create Driver profile
    if role_enum == RoleName.DRIVER:
        license_expiry = None
        if payload.license_expiry:
            try:
                from datetime import date
                license_expiry = datetime.strptime(payload.license_expiry, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="license_expiry must be in YYYY-MM-DD format.",
                )
        driver = Driver(
            driver_id=user.user_id,
            license_no=payload.license_no,
            license_class=payload.license_class,
            license_expiry=license_expiry,
        )
        db.add(driver)

    await db.commit()
    return RegisterResponse(user_id=user.user_id, email=user.email, role=role_enum.value)


# ---------------------------------------------------------------------------
# POST /login
# ---------------------------------------------------------------------------

@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    Authenticate with email + password.
    Returns a short-lived access token and a long-lived refresh token.
    """
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your administrator.",
        )

    # Fetch role name for JWT claim
    role_result = await db.execute(select(Role).where(Role.role_id == user.role_id))
    role = role_result.scalar_one()

    # Generate tokens
    access_token = create_access_token(user.user_id, role.name.value)
    raw_refresh, hashed_refresh = generate_refresh_token()

    # Store hashed refresh token
    rt = RefreshToken(
        user_id=user.user_id,
        token_hash=hashed_refresh,
        expires_at=refresh_token_expiry(),
    )
    db.add(rt)

    # Update last_login_at
    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    return LoginResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        user_id=user.user_id,
        role=role.name.value,
    )


# ---------------------------------------------------------------------------
# POST /refresh
# ---------------------------------------------------------------------------

@router.post("/refresh", response_model=RefreshResponse)
async def refresh_token(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """
    Exchange a valid refresh token for a new access token.
    The refresh token itself is NOT rotated (single-use rotation is Phase 2).
    """
    hashed = hash_refresh_token(payload.refresh_token)
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == hashed,
            RefreshToken.revoked == False,  # noqa: E712
        )
    )
    rt = result.scalar_one_or_none()

    if not rt:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.")

    now = datetime.now(timezone.utc)
    # Compare naive datetimes (DB stores UTC naive)
    expires_naive = rt.expires_at.replace(tzinfo=None) if rt.expires_at.tzinfo else rt.expires_at
    now_naive = now.replace(tzinfo=None)
    if expires_naive < now_naive:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has expired.")

    # Load user + role
    user_result = await db.execute(select(User).where(User.user_id == rt.user_id))
    user = user_result.scalar_one()
    role_result = await db.execute(select(Role).where(Role.role_id == user.role_id))
    role = role_result.scalar_one()

    new_access = create_access_token(user.user_id, role.name.value)
    return RefreshResponse(access_token=new_access)


# ---------------------------------------------------------------------------
# POST /logout
# ---------------------------------------------------------------------------

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """
    Revoke the refresh token so it cannot be used again.
    Client should discard the access token on their side (it will expire naturally).
    """
    hashed = hash_refresh_token(payload.refresh_token)
    result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == hashed))
    rt = result.scalar_one_or_none()
    if rt:
        rt.revoked = True
        await db.commit()
    # Always return 204 — don't leak whether the token existed


# ---------------------------------------------------------------------------
# GET /me
# ---------------------------------------------------------------------------

@router.get("/me", response_model=MeResponse)
async def me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the authenticated user's own profile."""
    role_result = await db.execute(select(Role).where(Role.role_id == current_user.role_id))
    role = role_result.scalar_one()
    return MeResponse(
        user_id=current_user.user_id,
        name=current_user.name,
        email=current_user.email,
        phone=current_user.phone,
        role=role.name.value,
        status=current_user.status.value,
    )
