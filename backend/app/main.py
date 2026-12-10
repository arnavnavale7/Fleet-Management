"""
FleetMX Backend — FastAPI application entry point.

Architecture: single monolith, module folders per PRD §10.4.
Each module folder (auth/, vehicle/, trip/, etc.) maps to a future microservice
boundary but is served by one uvicorn process for this build phase.

Start with:
    uvicorn app.main:app --reload            (development)
    uvicorn app.main:app --host 0.0.0.0     (Railway/Render)
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

# ── Module routers ────────────────────────────────────────────────────────────
from app.auth.router import router as auth_router
from app.vehicle.router import router as vehicle_router
from app.trip.router import router as trip_router
from app.fuel.router import router as fuel_router
from app.maintenance.router import router as maintenance_router
from app.compliance.router import router as compliance_router
from app.cost.router import router as cost_router
from app.disposal.router import router as disposal_router
from app.integrations.upload_router import router as upload_router
from app.audit.router import router as audit_router
from app.user.router import router as user_router
from app.user.roles_router import router as roles_router
from app.notification.router import router as notification_router
from app.tenant.router import router as tenant_router
from app.workflow.router import router as workflow_router
from app.incident.router import router as incident_router
from app.scheduler import scheduler_loop


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start background scheduler for compliance, maintenance & SLA breach checks (Phase 2).
    scheduler_task = asyncio.create_task(scheduler_loop(interval_seconds=3600))
    yield
    scheduler_task.cancel()
    try:
        await scheduler_task
    except asyncio.CancelledError:
        pass
    from app.database import engine
    engine.sync_engine.dispose()


# ── App factory ───────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description=(
        "FleetMX Fleet Management API — single-tenant, India-only build. "
        "See PRD §10.4 for the authoritative stack decisions."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Tighten origins before going to production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.app_env == "development" else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Route registration ────────────────────────────────────────────────────────
API_PREFIX = "/api/v1"

app.include_router(auth_router,        prefix=API_PREFIX)
app.include_router(vehicle_router,     prefix=API_PREFIX)
app.include_router(trip_router,        prefix=API_PREFIX)
app.include_router(fuel_router,        prefix=API_PREFIX)
app.include_router(maintenance_router, prefix=API_PREFIX)
app.include_router(compliance_router,  prefix=API_PREFIX)
app.include_router(cost_router,        prefix=API_PREFIX)
app.include_router(disposal_router,    prefix=API_PREFIX)
app.include_router(upload_router,      prefix=API_PREFIX)
app.include_router(audit_router,       prefix=API_PREFIX)
app.include_router(user_router,        prefix=API_PREFIX)
app.include_router(roles_router,       prefix=API_PREFIX)
app.include_router(notification_router,prefix=API_PREFIX)
app.include_router(tenant_router,      prefix=API_PREFIX)
app.include_router(workflow_router,    prefix=API_PREFIX)
app.include_router(incident_router,    prefix=API_PREFIX)


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "version": settings.app_version}
