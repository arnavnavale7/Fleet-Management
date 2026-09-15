"""
Tests for Cost & Disposal — FR-TCO-01 through FR-TCO-03.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

COSTS_URL = "/api/v1/costs"
DISPOSALS_URL = "/api/v1/disposals"
VEHICLES_URL = "/api/v1/vehicles"
TRIP_URL = "/api/v1/trip"
FUEL_URL = "/api/v1/fuel"
MAINT_URL = "/api/v1/maintenance"


async def _create_vehicle_with_cost(client: AsyncClient, token: str) -> str:
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.post(
        VEHICLES_URL,
        json={
            "registration_no": "MH14TCO001",
            "vehicle_type": "4W",
            "fuel_type": "Diesel",
            "purchase_cost": 500000.0,
        },
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()["vehicle_id"]


# ===========================================================================
# FR-TCO-01 — Consolidated cost dashboard per vehicle
# ===========================================================================

class TestFRTCO01CostDashboard:

    async def test_frtco01_cost_rollup_calculated_dynamically(
        self, client: AsyncClient, admin_token: str, driver_token: str, db_session: AsyncSession
    ):
        """
        Given: Vehicle with 5L purchase cost.
        When:  Fuel (Approved) for 1000 and Maintenance (Completed) for 2000 exist.
        Then:  GET /costs/vehicles/{id} shows TCO = 503000.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        headers_driver = {"Authorization": f"Bearer {driver_token}"}
        vehicle_id = await _create_vehicle_with_cost(client, admin_token)

        # 1. Add Approved Fuel
        f_resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 10.0,
            "unit_cost": 100.0,
            "total_cost": 1000.0,
            "date": "2026-01-01"
        }, headers=headers_driver)
        assert f_resp.status_code == 201, f_resp.text

        # 2. Add Completed Maintenance
        m_resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "date_scheduled": "2026-01-02",
            "interval_km": 5000
        }, headers=headers)
        assert m_resp.status_code == 201
        maint_id = m_resp.json()["maintenance_id"]

        m_comp = await client.post(f"{MAINT_URL}/{maint_id}/complete", json={
            "cost": 2000.0,
            "date_completed": "2026-01-02"
        }, headers=headers)
        assert m_comp.status_code == 200, m_comp.text

        # 3. Fetch Cost
        c_resp = await client.get(f"{COSTS_URL}/vehicles/{vehicle_id}", headers=headers)
        assert c_resp.status_code == 200
        
        data = c_resp.json()
        assert data["purchase_cost"] == 500000.0
        assert data["fuel_cost_ytd"] == 1000.0
        assert data["maintenance_cost_ytd"] == 2000.0
        assert data["tco"] == 503000.0


# ===========================================================================
# FR-TCO-02 — Disposal threshold alerting
# ===========================================================================

class TestFRTCO02DisposalAlerting:

    async def test_frtco02_alert_triggers_when_threshold_exceeded(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Vehicle purchase=10000, Maintenance=6000.
        When:  GET /costs/alerts/disposal-threshold?threshold=50.
        Then:  Vehicle is flagged since 6000 is 60% of 10000 (>50%).
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        
        resp = await client.post(VEHICLES_URL, json={
            "registration_no": "MH14TCO002", "vehicle_type": "4W", "fuel_type": "Diesel", "purchase_cost": 10000.0
        }, headers=headers)
        vehicle_id = resp.json()["vehicle_id"]

        m_resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id, "type": "Repair", "date_scheduled": "2026-01-02", "interval_km": 5000
        }, headers=headers)
        maint_id = m_resp.json()["maintenance_id"]

        m_comp = await client.post(f"{MAINT_URL}/{maint_id}/complete", json={
            "cost": 6000.0, "date_completed": "2026-01-02"
        }, headers=headers)
        assert m_comp.status_code == 200, m_comp.text

        # Check alerts
        a_resp = await client.get(f"{COSTS_URL}/alerts/disposal-threshold?threshold=50", headers=headers)
        assert a_resp.status_code == 200
        alerts = a_resp.json()
        
        # Note: the DB might have other vehicles from previous tests that got rolled back, 
        # but just in case, find our specific vehicle.
        alert = next((a for a in alerts if a["vehicle_id"] == vehicle_id), None)
        print("ALERTS:", alerts, "VEHICLE_ID:", vehicle_id)
        assert alert is not None
        assert alert["percentage"] == 60.0


# ===========================================================================
# FR-TCO-03 — Disposal request & approval workflow
# ===========================================================================

class TestFRTCO03DisposalWorkflow:

    async def test_frtco03_admin_requests_disposal(
        self, client: AsyncClient, admin_token: str
    ):
        """Admin requests disposal, status changes to DisposalRequested."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle_with_cost(client, admin_token)

        resp = await client.post(f"{DISPOSALS_URL}/{vehicle_id}/request", json={
            "reason": "Aging vehicle, frequent breakdowns."
        }, headers=headers)
        
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "Pending"
        
        # Verify Vehicle Status
        v_resp = await client.get(f"{VEHICLES_URL}/{vehicle_id}", headers=headers)
        assert v_resp.json()["status"] == "DisposalRequested"

    async def test_frtco03_manager_approves_disposal(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        headers_mgr = {"Authorization": f"Bearer {manager_token}"}
        
        vehicle_id = await _create_vehicle_with_cost(client, admin_token)
        req_resp = await client.post(f"{DISPOSALS_URL}/{vehicle_id}/request", json={"reason": "Test"}, headers=headers_admin)
        disposal_id = req_resp.json()["disposal_id"]

        # Manager approves
        appr_resp = await client.post(f"{DISPOSALS_URL}/{disposal_id}/approve", json={
            "status": "Approved", "remarks": "Approved due to cost."
        }, headers=headers_mgr)
        
        assert appr_resp.status_code == 200
        assert appr_resp.json()["status"] == "Approved"

        # Verify Vehicle Status
        v_resp = await client.get(f"{VEHICLES_URL}/{vehicle_id}", headers=headers_admin)
        assert v_resp.json()["status"] == "DisposalApproved"

    async def test_frtco03_manager_rejects_disposal_returns_to_active(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        headers_mgr = {"Authorization": f"Bearer {manager_token}"}
        
        vehicle_id = await _create_vehicle_with_cost(client, admin_token)
        req_resp = await client.post(f"{DISPOSALS_URL}/{vehicle_id}/request", json={"reason": "Test"}, headers=headers_admin)
        disposal_id = req_resp.json()["disposal_id"]

        # Manager rejects
        rej_resp = await client.post(f"{DISPOSALS_URL}/{disposal_id}/approve", json={
            "status": "Rejected", "remarks": "Too early to dispose."
        }, headers=headers_mgr)
        
        assert rej_resp.status_code == 200
        assert rej_resp.json()["status"] == "Rejected"

        # Verify Vehicle Status
        v_resp = await client.get(f"{VEHICLES_URL}/{vehicle_id}", headers=headers_admin)
        assert v_resp.json()["status"] == "Active"

    async def test_frwf03_remarks_mandatory_on_approval(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        """FR-WF-03 requires remarks."""
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        headers_mgr = {"Authorization": f"Bearer {manager_token}"}
        
        vehicle_id = await _create_vehicle_with_cost(client, admin_token)
        req_resp = await client.post(f"{DISPOSALS_URL}/{vehicle_id}/request", json={"reason": "Test"}, headers=headers_admin)
        disposal_id = req_resp.json()["disposal_id"]

        # Attempt to approve without remarks
        appr_resp = await client.post(f"{DISPOSALS_URL}/{disposal_id}/approve", json={
            "status": "Approved", "remarks": ""
        }, headers=headers_mgr)
        
        assert appr_resp.status_code == 400
        assert "Remarks are mandatory" in appr_resp.text

    async def test_frtco03_finalize_disposal_updates_tco(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        headers_mgr = {"Authorization": f"Bearer {manager_token}"}
        
        vehicle_id = await _create_vehicle_with_cost(client, admin_token)
        req_resp = await client.post(f"{DISPOSALS_URL}/{vehicle_id}/request", json={"reason": "Test"}, headers=headers_admin)
        disposal_id = req_resp.json()["disposal_id"]
        
        await client.post(f"{DISPOSALS_URL}/{disposal_id}/approve", json={
            "status": "Approved", "remarks": "OK"
        }, headers=headers_mgr)

        # Finalize
        fin_resp = await client.post(f"{DISPOSALS_URL}/{disposal_id}/finalize", json={
            "disposal_method": "Resale", "sale_value": 200000.0
        }, headers=headers_mgr)
        
        assert fin_resp.status_code == 200
        assert fin_resp.json()["sale_value"] == 200000.0

        # Verify TCO reduction
        c_resp = await client.get(f"{COSTS_URL}/vehicles/{vehicle_id}", headers=headers_admin)
        data = c_resp.json()
        assert data["disposal_value"] == 200000.0
        assert data["tco"] == 300000.0  # 500k purchase - 200k resale (no maintenance/fuel)
        
        # Verify Vehicle Status
        v_resp = await client.get(f"{VEHICLES_URL}/{vehicle_id}", headers=headers_admin)
        assert v_resp.json()["status"] == "Disposed"
