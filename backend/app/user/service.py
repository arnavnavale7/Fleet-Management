from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import Tuple, Optional
from datetime import datetime

from app.user.models import User, Role, RoleName, Driver, UserStatus
from app.user.schemas import UserUpdateRequest
from app.audit.service import write_audit_log

async def list_users(
    db: AsyncSession,
    role_name: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> Tuple[int, list[User]]:
    query = select(User).options(selectinload(User.role), selectinload(User.driver_profile))

    if role_name:
        query = query.join(Role).where(Role.name == role_name)
    if status:
        query = query.where(User.status == status)
    if search:
        search_term = f"%{search}%"
        query = query.where(User.name.ilike(search_term) | User.email.ilike(search_term))

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar_one()

    query = query.order_by(User.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    users = list(result.scalars().all())

    return total, users

async def get_user_by_id(user_id: str, db: AsyncSession) -> Optional[User]:
    query = select(User).options(
        selectinload(User.role),
        selectinload(User.driver_profile)
    ).where(User.user_id == user_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()

async def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    actor_user_id: str,
    db: AsyncSession,
    request: any
) -> Optional[User]:
    user = await get_user_by_id(user_id, db)
    if not user:
        return None

    before_state = {
        "name": user.name,
        "phone": user.phone,
        "status": user.status.value,
        "role": user.role.name.value
    }
    
    if user.driver_profile:
        before_state["license_no"] = user.driver_profile.license_no
        before_state["license_class"] = user.driver_profile.license_class
        before_state["license_expiry"] = str(user.driver_profile.license_expiry) if user.driver_profile.license_expiry else None

    # Update core fields
    if payload.name is not None:
        user.name = payload.name
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.status is not None:
        user.status = payload.status
        
    # Update role
    if payload.role_name is not None and payload.role_name.value != user.role.name.value:
        role_result = await db.execute(select(Role).where(Role.name == payload.role_name))
        new_role = role_result.scalar_one_or_none()
        if new_role:
            user.role_id = new_role.role_id
            
            # If changing to driver, create profile if it doesn't exist
            if new_role.name == RoleName.DRIVER and not user.driver_profile:
                driver = Driver(driver_id=user.user_id)
                db.add(driver)
                await db.flush()
                user.driver_profile = driver
            # Note: We don't delete driver profiles if they change away from driver, 
            # to preserve history (trips logged, etc.)

    # Update driver fields if they are a driver
    if (payload.license_no is not None or payload.license_class is not None or payload.license_expiry is not None) and user.driver_profile:
        if payload.license_no is not None:
            user.driver_profile.license_no = payload.license_no
        if payload.license_class is not None:
            user.driver_profile.license_class = payload.license_class
        if payload.license_expiry is not None:
            user.driver_profile.license_expiry = datetime.strptime(payload.license_expiry, "%Y-%m-%d")

    await db.commit()
    await db.refresh(user)

    after_state = {
        "name": user.name,
        "phone": user.phone,
        "status": user.status.value,
        "role": payload.role_name.value if payload.role_name else user.role.name.value
    }
    
    if user.driver_profile:
        after_state["license_no"] = user.driver_profile.license_no
        after_state["license_class"] = user.driver_profile.license_class
        after_state["license_expiry"] = str(user.driver_profile.license_expiry) if user.driver_profile.license_expiry else None

    # Log audit
    await write_audit_log(
        db=db,
        request=request,
        actor_user_id=actor_user_id,
        action="user.update",
        entity_type="User",
        entity_id=user.user_id,
        before_state=before_state,
        after_state=after_state,
        remarks="User profile updated via User Management UI"
    )

    return user
