"""
Tests for Compliance & Licensing — FR-CL-01 through FR-CL-04.

Each test maps 1:1 to a Given/When/Then acceptance criterion in PRD §8.3.
"""

import pytest
from datetime import date, timedelta, datetime
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

COMP_URL = "/api/v1/compliance"
VEHICLES_URL = "/api/v1/vehicles"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _create_vehicle(client: AsyncClient, headers: dict) -> str:
    resp = await client.post(
        VEHICLES_URL,
        json={"registration_no": "MH12CL0001", "vehicle_type": "4W", "fuel_type": "Diesel"},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()["vehicle_id"]


async def _set_driver_license(db: AsyncSession, driver_id: str, expiry: date):
    """Bypass the API to set a driver's license expiry (no Driver CRUD API exists yet)."""
    from sqlalchemy import update
    from app.user.models import Driver
    await db.execute(
        update(Driver).where(Driver.driver_id == driver_id).values(
            license_expiry=datetime(expiry.year, expiry.month, expiry.day),
            license_no="DL-123456",
            license_class="LMV"
        )
    )
    await db.commit()


# ===========================================================================
# FR-CL-01 — Track registration, insurance, and emissions expiry
# ===========================================================================

class TestFRCL01VehicleCompliance:

    async def test_frcl01_admin_upserts_vehicle_compliance(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: A vehicle.
        When:  Admin PUTs /compliance/vehicles/{id} with future expiries.
        Then:  200 OK; status=Compliant; fields persisted.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        
        d = str(date.today() + timedelta(days=90))
        resp = await client.put(f"{COMP_URL}/vehicles/{vehicle_id}", json={
            "registration_expiry": d,
            "emission_expiry": d,
            "insurance_expiry": d,
            "insurance_provider": "ICICI Lombard",
            "policy_number": "POL12345"
        }, headers=headers)
        
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["status"] == "Compliant"
        assert data["insurance_provider"] == "ICICI Lombard"
        assert data["policy_number"] == "POL12345"

    async def test_frcl01_get_vehicle_compliance_returns_data(
        self, client: AsyncClient, admin_token: str
    ):
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        
        d = str(date.today() + timedelta(days=60))
        await client.put(f"{COMP_URL}/vehicles/{vehicle_id}", json={
            "registration_expiry": d
        }, headers=headers)
        
        resp = await client.get(f"{COMP_URL}/vehicles/{vehicle_id}", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["registration_expiry"] == d

    async def test_frcl01_driver_cannot_update_compliance(
        self, client: AsyncClient, admin_token: str, driver_token: str
    ):
        """RBAC: Driver must not update vehicle compliance."""
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)
        
        d = str(date.today() + timedelta(days=90))
        resp = await client.put(
            f"{COMP_URL}/vehicles/{vehicle_id}",
            json={"registration_expiry": d},
            headers={"Authorization": f"Bearer {driver_token}"}
        )
        assert resp.status_code == 403


# ===========================================================================
# FR-CL-02 — Proactive renewal alerts
# ===========================================================================

class TestFRCL02ProactiveAlerts:

    async def test_frcl02_vehicle_item_expiring_within_30_days_flagged(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Vehicle compliance with insurance expiring in 15 days.
        When:  GET /compliance/alerts.
        Then:  Item is returned with status=Due.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        
        d15 = str(date.today() + timedelta(days=15))
        await client.put(f"{COMP_URL}/vehicles/{vehicle_id}", json={
            "insurance_expiry": d15
        }, headers=headers)
        
        resp = await client.get(f"{COMP_URL}/alerts", headers=headers)
        assert resp.status_code == 200
        data = resp.json()["alerts"]
        
        # Find this specific alert
        alert = next((a for a in data if a["entity_id"] == vehicle_id and a["compliance_item"] == "Insurance"), None)
        assert alert is not None
        assert alert["days_remaining"] == 15
        assert alert["status"] == "Due"

    async def test_frcl02_vehicle_item_expired_flagged(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Vehicle compliance with emission expired 5 days ago.
        When:  GET /compliance/alerts.
        Then:  Item is returned with status=Expired.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        
        past = str(date.today() - timedelta(days=5))
        await client.put(f"{COMP_URL}/vehicles/{vehicle_id}", json={
            "emission_expiry": past
        }, headers=headers)
        
        resp = await client.get(f"{COMP_URL}/alerts", headers=headers)
        assert resp.status_code == 200
        data = resp.json()["alerts"]
        
        alert = next((a for a in data if a["entity_id"] == vehicle_id and a["compliance_item"] == "Emission"), None)
        assert alert is not None
        assert alert["days_remaining"] == -5
        assert alert["status"] == "Expired"

    async def test_frcl02_driver_license_expiring_within_30_days_flagged(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """
        Given: Driver license expiring in 10 days.
        When:  GET /compliance/alerts.
        Then:  Item is returned with entity_type=Driver and status=Due.
        """
        # Create a new driver user to test independently
        resp = await client.post("/api/v1/auth/register", json={
            "email": "expiring.driver@example.com",
            "password": "password123",
            "name": "Expiring Driver",
            "role_name": "Driver"
        })
        assert resp.status_code == 201, resp.text
        driver_id = resp.json()["user_id"]
        
        await _set_driver_license(db_session, driver_id, date.today() + timedelta(days=10))
        
        headers = {"Authorization": f"Bearer {admin_token}"}
        resp = await client.get(f"{COMP_URL}/alerts", headers=headers)
        assert resp.status_code == 200
        data = resp.json()["alerts"]
        
        alert = next((a for a in data if a["entity_id"] == driver_id and a["compliance_item"] == "License"), None)
        assert alert is not None
        assert alert["days_remaining"] == 10
        assert alert["status"] == "Due"


# ===========================================================================
# FR-CL-03 — Driver license compliance status
# ===========================================================================

class TestFRCL03DriverLicenseStatus:

    async def test_frcl03_driver_sees_own_license_status(
        self, client: AsyncClient, db_session: AsyncSession, driver_token: str
    ):
        """
        Given: Driver with valid license (>30 days).
        When:  Driver GETs /compliance/driver-license.
        Then:  status=Compliant.
        """
        # Register driver
        resp = await client.post("/api/v1/auth/register", json={
            "email": "compliant.driver@example.com",
            "password": "password123",
            "name": "Compliant Driver",
            "role_name": "Driver"
        })
        assert resp.status_code == 201, resp.text
        driver_id = resp.json()["user_id"]
        
        # Login
        resp_login = await client.post("/api/v1/auth/login", json={
            "email": "compliant.driver@example.com",
            "password": "password123"
        })
        token = resp_login.json()["access_token"]
        
        # Set license (60 days out)
        await _set_driver_license(db_session, driver_id, date.today() + timedelta(days=60))
        
        # Fetch status
        headers = {"Authorization": f"Bearer {token}"}
        resp_status = await client.get(f"{COMP_URL}/driver-license", headers=headers)
        
        assert resp_status.status_code == 200
        data = resp_status.json()
        assert data["driver_id"] == driver_id
        assert data["license_no"] == "DL-123456"
        assert data["status"] == "Compliant"

    async def test_frcl03_admin_cannot_access_driver_license_endpoint(
        self, client: AsyncClient, admin_token: str
    ):
        """RBAC: /compliance/driver-license is for Drivers only (self-serve)."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        resp = await client.get(f"{COMP_URL}/driver-license", headers=headers)
        assert resp.status_code == 403


# ===========================================================================
# FR-CL-04 — Compliance document repository
# ===========================================================================

class TestFRCL04ComplianceDocuments:

    async def test_frcl04_admin_uploads_document(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """
        Given: Vehicle exists.
        When:  Admin POSTs /compliance/Vehicle/{id}/docs with RC.
        Then:  201 Created; document is stored with version=1.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        
        resp = await client.post(f"{COMP_URL}/Vehicle/{vehicle_id}/docs", json={
            "entity_type": "Vehicle",
            "entity_id": vehicle_id,
            "document_type": "RC",
            "file_url": "https://cloudinary.com/dummy-rc.pdf",
            "expiry_date": str(date.today() + timedelta(days=365))
        }, headers=headers)
        
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["document_type"] == "RC"
        assert data["version"] == 1
        assert data["file_url"] == "https://cloudinary.com/dummy-rc.pdf"

    async def test_frcl04_document_version_increments(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Vehicle already has an Insurance document.
        When:  Admin POSTs another Insurance document for same vehicle.
        Then:  Version is automatically incremented to 2.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        
        # Upload version 1
        await client.post(f"{COMP_URL}/Vehicle/{vehicle_id}/docs", json={
            "entity_type": "Vehicle", "entity_id": vehicle_id,
            "document_type": "Insurance", "file_url": "https://url1"
        }, headers=headers)
        
        # Upload version 2
        resp = await client.post(f"{COMP_URL}/Vehicle/{vehicle_id}/docs", json={
            "entity_type": "Vehicle", "entity_id": vehicle_id,
            "document_type": "Insurance", "file_url": "https://url2"
        }, headers=headers)
        
        assert resp.status_code == 201
        assert resp.json()["version"] == 2

    async def test_frcl04_manager_can_list_documents(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        """RBAC: Manager can list documents, but driver cannot."""
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)
        
        await client.post(f"{COMP_URL}/Vehicle/{vehicle_id}/docs", json={
            "entity_type": "Vehicle", "entity_id": vehicle_id,
            "document_type": "Emission", "file_url": "https://url1"
        }, headers=headers_admin)
        
        # Manager lists
        resp_mgr = await client.get(
            f"{COMP_URL}/Vehicle/{vehicle_id}/docs",
            headers={"Authorization": f"Bearer {manager_token}"}
        )
        assert resp_mgr.status_code == 200
        assert resp_mgr.json()["total"] == 1
        
        # Driver registers and attempts to list
        resp_driver = await client.post("/api/v1/auth/register", json={
            "email": "doc.driver@example.com", "password": "password123", "name": "Driver", "role_name": "Driver"
        })
        assert resp_driver.status_code == 201, resp_driver.text
        driver_tok = (await client.post("/api/v1/auth/login", json={
            "email": "doc.driver@example.com", "password": "password123"
        })).json()["access_token"]
        
        resp_drv = await client.get(
            f"{COMP_URL}/Vehicle/{vehicle_id}/docs",
            headers={"Authorization": f"Bearer {driver_tok}"}
        )
        assert resp_drv.status_code == 403
