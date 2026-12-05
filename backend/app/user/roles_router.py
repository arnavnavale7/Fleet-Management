"""Custom Roles & Granular Permissions router (Phase 2 — FR-UM-02)."""

import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.auth.dependencies import require_role
from app.database import get_db
from app.user.models import CustomRole, RoleName, User

router = APIRouter(prefix="/roles", tags=["Roles & Permissions"])

# Canonical §7 RBAC default system role permission matrix
SYSTEM_ROLE_PERMISSIONS: dict[str, dict[str, list[str]]] = {
    "Driver": {
        "vehicles": ["R (own)"],
        "trips": ["C (own)", "R (own)"],
        "fuel": ["C (own)", "R (own)"],
        "compliance": ["R (own)"],
    },
    "Admin": {
        "vehicles": ["C", "R", "U"],
        "trips": ["R"],
        "fuel": ["R"],
        "maintenance": ["C", "R", "U"],
        "compliance": ["C", "R", "U"],
        "tco": ["R"],
        "disposal": ["C"],
    },
    "Accounts": {
        "vehicles": ["R"],
        "trips": ["R"],
        "fuel": ["R", "Approve"],
        "maintenance": ["R"],
        "compliance": ["R"],
        "tco": ["C", "R", "U"],
        "disposal": ["R"],
    },
    "Manager": {
        "vehicles": ["R"],
        "trips": ["R"],
        "fuel": ["R"],
        "maintenance": ["R"],
        "compliance": ["R"],
        "tco": ["R"],
        "disposal": ["R", "Approve", "Reject"],
        "audit": ["R (team)"],
    },
    "SuperAdmin": {
        "vehicles": ["R"],
        "trips": ["R"],
        "fuel": ["R"],
        "maintenance": ["R"],
        "compliance": ["R"],
        "tco": ["R"],
        "disposal": ["R", "Approve", "Reject"],
        "users": ["C", "R", "U", "D"],
        "settings": ["C", "R", "U"],
        "audit": ["R (full)"],
    },
}


class RoleResponse(BaseModel):
    role_id: str
    name: str
    description: Optional[str] = None
    is_system_role: bool
    permissions: dict[str, list[str]]
    created_at: Optional[str] = None


class CustomRoleCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    permissions: dict[str, list[str]] = Field(default_factory=dict)


class CustomRoleUpdateRequest(BaseModel):
    description: Optional[str] = Field(None, max_length=255)
    permissions: Optional[dict[str, list[str]]] = None


def _custom_to_response(r: CustomRole) -> RoleResponse:
    try:
        perms = json.loads(r.permissions_json or "{}")
    except json.JSONDecodeError:
        perms = {}
    return RoleResponse(
        role_id=r.custom_role_id,
        name=r.name,
        description=r.description,
        is_system_role=False,
        permissions=perms,
        created_at=r.created_at.isoformat(),
    )


@router.get("", response_model=list[RoleResponse], summary="FR-UM-02 — List system and custom roles")
async def list_roles(
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    system_roles = [
        RoleResponse(
            role_id=f"system-{name.lower()}",
            name=name,
            description="Default §7 system role template",
            is_system_role=True,
            permissions=perms,
        )
        for name, perms in SYSTEM_ROLE_PERMISSIONS.items()
    ]

    result = await db.execute(select(CustomRole).order_by(CustomRole.created_at.desc()))
    custom_roles = [_custom_to_response(r) for r in result.scalars().all()]
    return system_roles + custom_roles


@router.post(
    "",
    response_model=RoleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-UM-02 — Create custom role",
)
async def create_custom_role(
    payload: CustomRoleCreateRequest,
    request: Request,
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    if payload.name in SYSTEM_ROLE_PERMISSIONS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{payload.name}' is a reserved system role name.",
        )

    existing = await db.execute(select(CustomRole).where(CustomRole.name == payload.name))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Custom role '{payload.name}' already exists.",
        )

    role = CustomRole(
        name=payload.name,
        description=payload.description,
        permissions_json=json.dumps(payload.permissions),
    )
    db.add(role)
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="CREATE_CUSTOM_ROLE",
        entity_type="CustomRole",
        entity_id=role.custom_role_id,
        after_state={"name": role.name, "permissions": payload.permissions},
        request=request,
    )
    return _custom_to_response(role)


@router.patch("/{role_id}", response_model=RoleResponse, summary="Update custom role permissions")
async def update_custom_role(
    role_id: str,
    payload: CustomRoleUpdateRequest,
    request: Request,
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    if role_id.startswith("system-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="System role templates cannot be modified.",
        )

    result = await db.execute(select(CustomRole).where(CustomRole.custom_role_id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom role not found.")

    before = {"description": role.description, "permissions": role.permissions_json}
    if payload.description is not None:
        role.description = payload.description
    if payload.permissions is not None:
        role.permissions_json = json.dumps(payload.permissions)
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="UPDATE_CUSTOM_ROLE",
        entity_type="CustomRole",
        entity_id=role.custom_role_id,
        before_state=before,
        after_state={"description": role.description, "permissions": role.permissions_json},
        request=request,
    )
    return _custom_to_response(role)


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete custom role")
async def delete_custom_role(
    role_id: str,
    request: Request,
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    if role_id.startswith("system-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="System role templates cannot be deleted.",
        )

    result = await db.execute(select(CustomRole).where(CustomRole.custom_role_id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom role not found.")

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="DELETE_CUSTOM_ROLE",
        entity_type="CustomRole",
        entity_id=role.custom_role_id,
        before_state={"name": role.name},
        request=request,
    )
    await db.delete(role)
    await db.flush()
