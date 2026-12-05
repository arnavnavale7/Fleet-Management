"""Tenant provisioning & System Settings router (Phase 2 — FR-UM-03)."""

import json
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import write_audit_log
from app.auth.dependencies import require_role
from app.database import get_db
from app.tenant.models import DEFAULT_SETTINGS, Tenant, TenantPlan, TenantStatus
from app.tenant.schemas import (
    SystemSettingsSchema,
    SystemSettingsUpdateRequest,
    TenantCreateRequest,
    TenantResponse,
    TenantUpdateRequest,
)
from app.user.models import RoleName, User

router = APIRouter(tags=["Tenants & Settings"])


async def _ensure_default_tenant(db: AsyncSession) -> Tenant:
    """Return the primary tenant, creating a default one if none exists yet."""
    result = await db.execute(select(Tenant).order_by(Tenant.created_at.asc()))
    tenant = result.scalars().first()
    if not tenant:
        tenant = Tenant(
            name="FleetMX Default Organization",
            slug="fleetmx-default",
            plan=TenantPlan.GROWTH,
            status=TenantStatus.ACTIVE,
            max_vehicles=200,
            settings_json=json.dumps(DEFAULT_SETTINGS),
        )
        db.add(tenant)
        await db.flush()
    return tenant


def _to_response(t: Tenant) -> TenantResponse:
    return TenantResponse(
        tenant_id=t.tenant_id,
        name=t.name,
        slug=t.slug,
        plan=t.plan.value if hasattr(t.plan, "value") else str(t.plan),
        status=t.status.value if hasattr(t.status, "value") else str(t.status),
        max_vehicles=t.max_vehicles,
        created_at=t.created_at.isoformat(),
    )


@router.get("/tenants", response_model=list[TenantResponse], summary="FR-UM-03 — List tenants")
async def list_tenants(
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_default_tenant(db)
    result = await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))
    return [_to_response(t) for t in result.scalars().all()]


@router.post(
    "/tenants",
    response_model=TenantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="FR-UM-03 — Provision new tenant",
)
async def create_tenant(
    payload: TenantCreateRequest,
    request: Request,
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(Tenant).where(Tenant.slug == payload.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tenant slug '{payload.slug}' already exists.",
        )

    tenant = Tenant(
        name=payload.name,
        slug=payload.slug,
        plan=payload.plan,
        status=TenantStatus.ACTIVE,
        max_vehicles=payload.max_vehicles,
        settings_json=json.dumps(DEFAULT_SETTINGS),
    )
    db.add(tenant)
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="CREATE_TENANT",
        entity_type="Tenant",
        entity_id=tenant.tenant_id,
        after_state={"name": tenant.name, "slug": tenant.slug, "plan": tenant.plan.value},
        request=request,
    )
    return _to_response(tenant)


@router.patch("/tenants/{tenant_id}", response_model=TenantResponse, summary="Update tenant plan/status")
async def update_tenant(
    tenant_id: str,
    payload: TenantUpdateRequest,
    request: Request,
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Tenant).where(Tenant.tenant_id == tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found.")

    before = {"name": tenant.name, "plan": str(tenant.plan), "status": str(tenant.status)}
    if payload.name is not None:
        tenant.name = payload.name
    if payload.plan is not None:
        tenant.plan = payload.plan
    if payload.status is not None:
        tenant.status = payload.status
    if payload.max_vehicles is not None:
        tenant.max_vehicles = payload.max_vehicles
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="UPDATE_TENANT",
        entity_type="Tenant",
        entity_id=tenant.tenant_id,
        before_state=before,
        after_state={"name": tenant.name, "plan": str(tenant.plan), "status": str(tenant.status)},
        request=request,
    )
    return _to_response(tenant)


@router.get("/settings", response_model=SystemSettingsSchema, summary="Get organization settings")
async def get_settings(
    current_user: User = Depends(
        require_role(RoleName.SUPERADMIN, RoleName.ADMIN, RoleName.MANAGER, RoleName.ACCOUNTS)
    ),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _ensure_default_tenant(db)
    return SystemSettingsSchema(**tenant.get_settings())


@router.patch("/settings", response_model=SystemSettingsSchema, summary="Update organization settings")
async def update_settings(
    payload: SystemSettingsUpdateRequest,
    request: Request,
    current_user: User = Depends(require_role(RoleName.SUPERADMIN)),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _ensure_default_tenant(db)
    before = tenant.get_settings()
    updated = {**before}
    for k, v in payload.model_dump(exclude_unset=True).items():
        if v is not None:
            updated[k] = v

    tenant.settings_json = json.dumps(updated)
    await db.flush()

    await write_audit_log(
        db=db,
        actor_user_id=current_user.user_id,
        action="UPDATE_SETTINGS",
        entity_type="Tenant",
        entity_id=tenant.tenant_id,
        before_state=before,
        after_state=updated,
        request=request,
    )
    return SystemSettingsSchema(**updated)
