"""
Background periodic scheduler — Phase 2.

Runs periodic checks for:
1. Workflow SLA breach escalations (FR-WF-02)
2. Expiring compliance documents (FR-CL-02/03)
3. Upcoming preventative maintenance schedules (FR-PM-02)
Dispatches in-app notifications + SMS/Push dev-mode alerts according to Tenant settings.
"""

import asyncio
import logging
from datetime import date, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compliance.models import Compliance, ComplianceStatus
from app.database import AsyncSessionLocal
from app.integrations.sms_push_service import send_push, send_sms
from app.maintenance.models import Maintenance, MaintenanceStatus
from app.notification.models import Notification
from app.tenant.models import DEFAULT_SETTINGS, Tenant
from app.user.models import Role, RoleName, User, UserStatus
from app.workflow.service import check_and_escalate_sla_breaches

logger = logging.getLogger("fleetmx.scheduler")


async def run_periodic_checks_once(db: AsyncSession) -> dict:
    """Execute one pass of compliance, maintenance, and SLA checks."""
    # Load tenant settings
    t_res = await db.execute(select(Tenant).order_by(Tenant.created_at.asc()))
    tenant = t_res.scalars().first()
    cfg = tenant.get_settings() if tenant else DEFAULT_SETTINGS

    # 1. SLA breach escalation
    sla_escalated = await check_and_escalate_sla_breaches(db=db)

    # 2. Compliance expiring within `compliance_alert_days`
    today = date.today()
    cutoff_comp = today + timedelta(days=int(cfg.get("compliance_alert_days", 30)))
    comp_res = await db.execute(
        select(Compliance).where(
            or_(
                Compliance.registration_expiry <= cutoff_comp,
                Compliance.emission_expiry <= cutoff_comp,
                Compliance.insurance_expiry <= cutoff_comp,
            ),
            Compliance.status != ComplianceStatus.EXPIRED,
        )
    )
    expiring_docs = comp_res.scalars().all()

    # 3. Upcoming maintenance within `maintenance_alert_days`
    cutoff_maint = today + timedelta(days=int(cfg.get("maintenance_alert_days", 14)))
    maint_res = await db.execute(
        select(Maintenance).where(
            Maintenance.next_due_date.is_not(None),
            Maintenance.next_due_date <= cutoff_maint,
            Maintenance.status == MaintenanceStatus.SCHEDULED,
        )
    )
    upcoming_maint = maint_res.scalars().all()

    # Notify active Admins if there are expiring docs or due maintenance
    alerts_sent = 0
    if expiring_docs or upcoming_maint:
        admin_res = await db.execute(
            select(User)
            .join(Role, User.role_id == Role.role_id)
            .where(Role.name == RoleName.ADMIN, User.status == UserStatus.ACTIVE)
        )
        admins = admin_res.scalars().all()
        for admin in admins:
            if expiring_docs:
                msg = f"{len(expiring_docs)} compliance document(s) expiring within {cfg.get('compliance_alert_days', 30)} days."
                db.add(Notification(user_id=admin.user_id, title="Compliance Expiry Alert", message=msg))
                if cfg.get("enable_push_alerts", True):
                    await send_push(admin.user_id, "Compliance Expiry Alert", msg)
                if cfg.get("enable_sms_alerts", False):
                    await send_sms(admin.phone, msg)
                alerts_sent += 1

            if upcoming_maint:
                msg = f"{len(upcoming_maint)} maintenance schedule(s) due within {cfg.get('maintenance_alert_days', 14)} days."
                db.add(Notification(user_id=admin.user_id, title="Maintenance Due Alert", message=msg))
                alerts_sent += 1

    await db.flush()
    return {
        "sla_escalated": sla_escalated,
        "expiring_compliance_count": len(expiring_docs),
        "upcoming_maintenance_count": len(upcoming_maint),
        "alerts_sent": alerts_sent,
    }


async def scheduler_loop(interval_seconds: int = 3600):
    """Background asyncio loop started during FastAPI lifespan."""
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            async with AsyncSessionLocal() as db:
                summary = await run_periodic_checks_once(db)
                await db.commit()
                logger.info(f"Periodic check completed: {summary}")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"Scheduler pass failed: {e}")
