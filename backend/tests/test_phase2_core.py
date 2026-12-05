"""
Automated tests for Phase 2 Core Functional Features:
- FR-VA-04: CSV Bulk Vehicle Import
- FR-UM-02: Custom Roles & Granular Permissions
- FR-UM-03: Tenant Provisioning & Settings
- FR-WF-01 / FR-WF-02: Multi-step Workflow & SLA Escalation
- FR-DM-02: Document OCR Extraction
- TCO Analytics & CSV Export + Background Scheduler
"""

from datetime import datetime, timedelta
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.disposal.models import ApprovalRequest, ApprovalRequestStatus, ApprovalRequestType
from app.notification.models import Notification
from app.scheduler import run_periodic_checks_once


@pytest.fixture
async def superadmin_token(client: AsyncClient, admin_token: str):
    resp = await client.post("/api/v1/auth/register", json={
        "name": "Test SuperAdmin",
        "email": "superadmin.p2@example.com",
        "password": "Passw0rd!",
        "role_name": "SuperAdmin",
    })
    assert resp.status_code == 201, resp.text
    login = await client.post("/api/v1/auth/login", json={
        "email": "superadmin.p2@example.com",
        "password": "Passw0rd!",
    })
    return login.json()["access_token"]


@pytest.fixture
async def accounts_token(client: AsyncClient, admin_token: str):
    resp = await client.post("/api/v1/auth/register", json={
        "name": "Test Accounts",
        "email": "accounts.p2@example.com",
        "password": "Passw0rd!",
        "role_name": "Accounts",
    })
    assert resp.status_code == 201, resp.text
    login = await client.post("/api/v1/auth/login", json={
        "email": "accounts.p2@example.com",
        "password": "Passw0rd!",
    })
    return login.json()["access_token"]


@pytest.mark.asyncio
class TestPhase2Core:

    async def test_bulk_csv_import_and_rbac(self, client: AsyncClient, admin_token: str, driver_token: str):
        csv_content = (
            "registration_no,vehicle_type,fuel_type,make,model,year,purchase_cost\n"
            "MH12CSV001,4W,Petrol,Tata,Nexon,2025,950000\n"
            "MH12CSV002,LCV,Diesel,Ashok,Dost,2024,1200000\n"
            "MH12CSV001,4W,Petrol,Tata,Nexon,2025,950000\n"  # duplicate reg_no
        ).encode("utf-8")

        # Driver must be denied (403)
        denied = await client.post(
            "/api/v1/vehicles/bulk-import",
            files={"file": ("fleet.csv", csv_content, "text/csv")},
            headers={"Authorization": f"Bearer {driver_token}"},
        )
        assert denied.status_code == 403

        # Admin succeeds with 2 created and 1 failed duplicate
        resp = await client.post(
            "/api/v1/vehicles/bulk-import",
            files={"file": ("fleet.csv", csv_content, "text/csv")},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["created_count"] == 2
        assert data["failed_count"] == 1

    async def test_custom_roles_crud_and_rbac(self, client: AsyncClient, superadmin_token: str, admin_token: str):
        # Admin denied (SuperAdmin only)
        denied = await client.get(
            "/api/v1/roles",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert denied.status_code == 403

        # SuperAdmin lists default 5 system roles
        list_resp = await client.get(
            "/api/v1/roles",
            headers={"Authorization": f"Bearer {superadmin_token}"},
        )
        assert list_resp.status_code == 200
        assert len(list_resp.json()) >= 5

        # Create custom role
        create_resp = await client.post(
            "/api/v1/roles",
            json={
                "name": "Regional Supervisor",
                "description": "Manages regional fleet maintenance",
                "permissions": {"vehicles": ["R"], "maintenance": ["C", "R", "U"]},
            },
            headers={"Authorization": f"Bearer {superadmin_token}"},
        )
        assert create_resp.status_code == 201, create_resp.text
        role_id = create_resp.json()["role_id"]
        assert create_resp.json()["is_system_role"] is False

        # Update custom role
        upd_resp = await client.patch(
            f"/api/v1/roles/{role_id}",
            json={"permissions": {"vehicles": ["R", "U"], "maintenance": ["C", "R", "U"]}},
            headers={"Authorization": f"Bearer {superadmin_token}"},
        )
        assert upd_resp.status_code == 200
        assert "U" in upd_resp.json()["permissions"]["vehicles"]

        # Delete custom role
        del_resp = await client.delete(
            f"/api/v1/roles/{role_id}",
            headers={"Authorization": f"Bearer {superadmin_token}"},
        )
        assert del_resp.status_code == 204

    async def test_tenant_provisioning_and_settings(self, client: AsyncClient, superadmin_token: str, admin_token: str):
        # SuperAdmin provisions a new tenant
        t_resp = await client.post(
            "/api/v1/tenants",
            json={"name": "Acme Fleet", "slug": "acme-fleet", "plan": "Enterprise", "max_vehicles": 500},
            headers={"Authorization": f"Bearer {superadmin_token}"},
        )
        assert t_resp.status_code == 201, t_resp.text
        assert t_resp.json()["slug"] == "acme-fleet"

        # SuperAdmin updates settings; Admin cannot update settings
        denied = await client.patch(
            "/api/v1/settings",
            json={"sla_hours": 24},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert denied.status_code == 403

        upd = await client.patch(
            "/api/v1/settings",
            json={"sla_hours": 24, "enable_sms_alerts": True},
            headers={"Authorization": f"Bearer {superadmin_token}"},
        )
        assert upd.status_code == 200
        assert upd.json()["sla_hours"] == 24
        assert upd.json()["enable_sms_alerts"] is True

    async def test_multistep_workflow_and_sla_escalation(
        self,
        client: AsyncClient,
        admin_token: str,
        accounts_token: str,
        manager_token: str,
        superadmin_token: str,
        db_session: AsyncSession,
    ):
        # Create 2-step workflow: Accounts -> Manager
        wf_resp = await client.post(
            "/api/v1/workflows/approvals",
            json={
                "request_type": "ExpenseApproval",
                "entity_id": "11111111-1111-1111-1111-111111111111",
                "chain_roles": ["Accounts", "Manager"],
                "sla_hours": 24,
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert wf_resp.status_code == 201, wf_resp.text
        req_id = wf_resp.json()["request_id"]
        assert wf_resp.json()["current_step_role"] == "Accounts"

        # Manager cannot approve step 0 (belongs to Accounts)
        wrong_step = await client.post(
            f"/api/v1/workflows/approvals/{req_id}/action",
            json={"action": "Approve", "remarks": "Trying out of order"},
            headers={"Authorization": f"Bearer {manager_token}"},
        )
        assert wrong_step.status_code == 403

        # Accounts approves step 0 -> advances to Manager
        step0 = await client.post(
            f"/api/v1/workflows/approvals/{req_id}/action",
            json={"action": "Approve", "remarks": "Verified invoice amount"},
            headers={"Authorization": f"Bearer {accounts_token}"},
        )
        assert step0.status_code == 200
        assert step0.json()["status"] == "Pending"
        assert step0.json()["current_step_role"] == "Manager"

        # Manager approves step 1 -> finalized Approved
        step1 = await client.post(
            f"/api/v1/workflows/approvals/{req_id}/action",
            json={"action": "Approve", "remarks": "Final manager sign-off"},
            headers={"Authorization": f"Bearer {manager_token}"},
        )
        assert step1.status_code == 200
        assert step1.json()["status"] == "Approved"

        # Test SLA Breach escalation (FR-WF-02)
        wf2_resp = await client.post(
            "/api/v1/workflows/approvals",
            json={
                "request_type": "DisposalApproval",
                "entity_id": "22222222-2222-2222-2222-222222222222",
                "chain_roles": ["Manager"],
                "sla_hours": 1,
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        req2_id = wf2_resp.json()["request_id"]

        # Force sla_deadline into the past
        res = await db_session.execute(
            select(ApprovalRequest).where(ApprovalRequest.request_id == req2_id)
        )
        req2_obj = res.scalar_one()
        req2_obj.sla_deadline = datetime.utcnow() - timedelta(hours=2)
        await db_session.commit()

        # Run SLA check (also exercised by scheduler)
        chk = await client.post(
            "/api/v1/workflows/check-sla",
            headers={"Authorization": f"Bearer {superadmin_token}"},
        )
        assert chk.status_code == 200
        assert chk.json()["escalated_count"] == 1

        # Verify SuperAdmin received notification
        notif_res = await db_session.execute(select(Notification))
        assert len(notif_res.scalars().all()) >= 1

    async def test_ocr_extraction_and_tco_export(
        self, client: AsyncClient, admin_token: str, driver_token: str, db_session: AsyncSession
    ):
        # OCR extraction with mismatch detection
        receipt_bytes = b"FUEL STATION RECEIPT\nDate: 2026-12-01\nTotal: Rs. 2500.00\n"
        ocr_resp = await client.post(
            "/api/v1/uploads/ocr",
            files={"file": ("fuel_receipt.txt", receipt_bytes, "text/plain")},
            data={"expected_amount": "3500.00"},
            headers={"Authorization": f"Bearer {driver_token}"},
        )
        assert ocr_resp.status_code == 200
        ocr_data = ocr_resp.json()
        assert ocr_data["ocr_extracted_amount"] == 2500.0
        assert ocr_data["amount_mismatch"] is True

        # TCO Analytics & CSV Export
        analytics = await client.get(
            "/api/v1/costs/analytics",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert analytics.status_code == 200
        assert "totals" in analytics.json()

        csv_resp = await client.get(
            "/api/v1/costs/export",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "Total TCO (INR)" in csv_resp.text

        # Periodic scheduler pass runs cleanly
        summary = await run_periodic_checks_once(db_session)
        assert "sla_escalated" in summary
