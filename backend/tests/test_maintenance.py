"""
Tests for Preventative Maintenance — FR-PM-01 through FR-PM-04.

Each test maps 1:1 to a Given/When/Then acceptance criterion in PRD §8.2.
"""

import pytest
from datetime import date, timedelta
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

MAINT_URL    = "/api/v1/maintenance"
VEHICLES_URL = "/api/v1/vehicles"
TRIPS_URL    = "/api/v1/trips"

VALID_VEHICLE = {
    "registration_no": "MH12PM0001",
    "vehicle_type": "4W",
    "fuel_type": "Diesel",
}


async def _create_vehicle(client, headers) -> str:
    resp = await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["vehicle_id"]


# ===========================================================================
# FR-PM-01 — Schedule maintenance
# ===========================================================================

class TestFRPM01ScheduleMaintenance:

    async def test_frpm01_admin_schedules_by_km_interval(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Vehicle exists; interval_km=10000.
        When:  Admin POSTs /maintenance.
        Then:  201; status=Scheduled; next_due_mileage = current_odo + 10000.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "interval_km": 10000,
        }, headers=headers)

        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "Scheduled"
        assert data["next_due_mileage"] == 10000   # vehicle starts at 0 km

    async def test_frpm01_admin_schedules_by_date_interval(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Vehicle exists; interval_days=180 (6 months).
        When:  Admin POSTs /maintenance.
        Then:  201; status=Scheduled; next_due_date ≈ today + 180 days.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        today = date.today()
        resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Inspection",
            "interval_days": 180,
        }, headers=headers)

        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "Scheduled"
        # next_due_date should be today + 180 days (allow 1 day tolerance for midnight edge)
        expected = str(today + timedelta(days=180))
        assert data["next_due_date"] == expected

    async def test_frpm01_schedule_with_fixed_date_only(
        self, client: AsyncClient, admin_token: str
    ):
        """Schedule by fixed date_scheduled only (no interval)."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        future_date = str(date.today() + timedelta(days=30))

        resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Repair",
            "date_scheduled": future_date,
        }, headers=headers)

        assert resp.status_code == 201, resp.text
        assert resp.json()["date_scheduled"] == future_date

    async def test_frpm01_no_scheduling_anchor_rejected(
        self, client: AsyncClient, admin_token: str
    ):
        """When no interval or date is provided → 422."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            # no interval_km, interval_days, or date_scheduled
        }, headers=headers)
        assert resp.status_code == 422

    async def test_frpm01_audit_log_written_on_schedule(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """AuditLog entry with action='maintenance.schedule' must be written (FR-AU-01)."""
        from sqlalchemy import select
        from app.audit.models import AuditLog

        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "interval_km": 5000,
        }, headers=headers)
        maint_id = resp.json()["maintenance_id"]

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_type == "Maintenance",
                AuditLog.entity_id == maint_id,
                AuditLog.action == "maintenance.schedule",
            )
        )
        assert result.scalar_one_or_none() is not None

    async def test_frpm01_driver_cannot_schedule_maintenance(
        self, client: AsyncClient, admin_token: str, driver_token: str
    ):
        """RBAC: Driver must be denied scheduling (§7 matrix — only Admin/SuperAdmin can Create)."""
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)

        resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "interval_km": 5000,
        }, headers={"Authorization": f"Bearer {driver_token}"})
        assert resp.status_code == 403


# ===========================================================================
# FR-PM-02 — Reminder window
# ===========================================================================

class TestFRPM02Reminders:

    async def test_frpm02_record_in_window_appears_in_upcoming(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Maintenance record with date_scheduled = today + 3 days.
        When:  GET /maintenance/upcoming (default 7-day window).
        Then:  Record appears in response.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        soon = str(date.today() + timedelta(days=3))

        await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "date_scheduled": soon,
        }, headers=headers)

        resp = await client.get(f"{MAINT_URL}/upcoming", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        assert any(r["date_scheduled"] == soon for r in data["records"])

    async def test_frpm02_record_outside_window_not_in_upcoming(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Maintenance record with date_scheduled = today + 60 days (outside 7-day window).
        When:  GET /maintenance/upcoming with default reminder_days=7.
        Then:  Record does NOT appear.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        far_future = str(date.today() + timedelta(days=60))

        await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "date_scheduled": far_future,
        }, headers=headers)

        resp = await client.get(f"{MAINT_URL}/upcoming", headers=headers)
        assert resp.status_code == 200
        ids = [r["date_scheduled"] for r in resp.json()["records"]]
        assert far_future not in ids

    async def test_frpm02_custom_reminder_window(
        self, client: AsyncClient, admin_token: str
    ):
        """GET /maintenance/upcoming?reminder_days=90 includes far-future records."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        d60 = str(date.today() + timedelta(days=60))

        await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "date_scheduled": d60,
        }, headers=headers)

        resp = await client.get(
            f"{MAINT_URL}/upcoming", params={"reminder_days": 90}, headers=headers
        )
        assert resp.status_code == 200
        scheduled_dates = [r["date_scheduled"] for r in resp.json()["records"]]
        assert d60 in scheduled_dates


# ===========================================================================
# FR-PM-03 — Complete maintenance + cost
# ===========================================================================

class TestFRPM03CompleteMaintenance:

    async def _create_scheduled(self, client, headers, vehicle_id: str) -> str:
        resp = await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "interval_km": 10000,
            "interval_days": 180,
            "date_scheduled": str(date.today()),
        }, headers=headers)
        assert resp.status_code == 201, resp.text
        return resp.json()["maintenance_id"]

    async def test_frpm03_complete_sets_status_and_cost(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Scheduled maintenance record.
        When:  Admin POSTs /maintenance/{id}/complete with cost and date.
        Then:  status=Completed; cost stored; AuditLog written.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        maint_id = await self._create_scheduled(client, headers, vehicle_id)

        today = str(date.today())
        resp = await client.post(
            f"{MAINT_URL}/{maint_id}/complete",
            json={"date_completed": today, "cost": 4500.0, "service_provider": "Bosch"},
            headers=headers,
        )

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["status"] == "Completed"
        assert data["cost"] == 4500.0
        assert data["service_provider"] == "Bosch"

    async def test_frpm03_next_due_recalculated_after_completion(
        self, client: AsyncClient, admin_token: str
    ):
        """
        After completion with interval_km=10000 and current odometer=200,
        next_due_mileage should be 200 + 10000 = 10200.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        # Advance odometer to 200 via a trip
        await client.post("/api/v1/trips", json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 200,
        }, headers=headers)

        maint_id = await self._create_scheduled(client, headers, vehicle_id)

        resp = await client.post(
            f"{MAINT_URL}/{maint_id}/complete",
            json={"date_completed": str(date.today()), "cost": 2000.0},
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        # next_due_mileage = vehicle odometer (200) + interval_km (10000)
        assert data["next_due_mileage"] == 10200

    async def test_frpm03_audit_log_written_on_completion(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """AuditLog entry with action='maintenance.complete' must be written (FR-AU-01)."""
        from sqlalchemy import select
        from app.audit.models import AuditLog

        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        maint_id = await self._create_scheduled(client, headers, vehicle_id)

        await client.post(
            f"{MAINT_URL}/{maint_id}/complete",
            json={"date_completed": str(date.today()), "cost": 1000.0},
            headers=headers,
        )

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_type == "Maintenance",
                AuditLog.entity_id == maint_id,
                AuditLog.action == "maintenance.complete",
            )
        )
        log = result.scalar_one_or_none()
        assert log is not None
        # Before state should have status=Scheduled
        assert log.before_state["status"] == "Scheduled"
        assert log.after_state["status"] == "Completed"

    async def test_frpm03_cannot_complete_already_completed(
        self, client: AsyncClient, admin_token: str
    ):
        """Completing an already-Completed record → 409 Conflict."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        maint_id = await self._create_scheduled(client, headers, vehicle_id)

        payload = {"date_completed": str(date.today()), "cost": 1000.0}
        await client.post(f"{MAINT_URL}/{maint_id}/complete", json=payload, headers=headers)

        resp2 = await client.post(
            f"{MAINT_URL}/{maint_id}/complete", json=payload, headers=headers
        )
        assert resp2.status_code == 409

    async def test_frpm03_vehicle_status_restored_to_active(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """
        If vehicle was UnderMaintenance, completing maintenance restores it to Active.
        """
        from sqlalchemy import select
        from app.vehicle.models import Vehicle, VehicleStatus

        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        # Manually set vehicle to UnderMaintenance via PATCH
        await client.patch(
            f"{VEHICLES_URL}/{vehicle_id}",
            json={"status": "UnderMaintenance"},
            headers=headers,
        )

        maint_id = await self._create_scheduled(client, headers, vehicle_id)

        await client.post(
            f"{MAINT_URL}/{maint_id}/complete",
            json={"date_completed": str(date.today()), "cost": 3000.0},
            headers=headers,
        )

        result = await db_session.execute(select(Vehicle).where(Vehicle.vehicle_id == vehicle_id))
        vehicle = result.scalar_one()
        assert vehicle.status == VehicleStatus.ACTIVE.value


# ===========================================================================
# FR-PM-04 — Maintenance history
# ===========================================================================

class TestFRPM04MaintenanceHistory:

    async def test_frpm04_list_all_returns_paginated_history(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: 3 maintenance records across 1 vehicle.
        When:  GET /maintenance.
        Then:  total=3; all records returned.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        for mtype in ["Service", "Inspection", "Repair"]:
            await client.post(MAINT_URL, json={
                "vehicle_id": vehicle_id,
                "type": mtype,
                "interval_km": 5000,
            }, headers=headers)

        resp = await client.get(MAINT_URL, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 3

    async def test_frpm04_filter_by_vehicle(
        self, client: AsyncClient, admin_token: str
    ):
        """Filter by vehicle_id returns only that vehicle's records."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        v1_id = await _create_vehicle(client, headers)
        v2_resp = await client.post(VEHICLES_URL, json={
            **VALID_VEHICLE, "registration_no": "MH12PM0002"
        }, headers=headers)
        v2_id = v2_resp.json()["vehicle_id"]

        await client.post(MAINT_URL, json={"vehicle_id": v1_id, "type": "Service", "interval_km": 5000}, headers=headers)
        await client.post(MAINT_URL, json={"vehicle_id": v2_id, "type": "Inspection", "interval_km": 5000}, headers=headers)

        resp = await client.get(MAINT_URL, params={"vehicle_id": v1_id}, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["records"][0]["vehicle_id"] == v1_id

    async def test_frpm04_filter_by_status(
        self, client: AsyncClient, admin_token: str
    ):
        """Filter by status=Scheduled returns only Scheduled records."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        maint_id = (await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id,
            "type": "Service",
            "interval_km": 5000,
            "date_scheduled": str(date.today()),
        }, headers=headers)).json()["maintenance_id"]

        # Complete one of them
        await client.post(
            f"{MAINT_URL}/{maint_id}/complete",
            json={"date_completed": str(date.today()), "cost": 1000.0},
            headers=headers,
        )

        # Create another Scheduled one
        await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id, "type": "Inspection", "interval_km": 5000,
        }, headers=headers)

        resp = await client.get(MAINT_URL, params={"status": "Scheduled"}, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert all(r["status"] == "Scheduled" for r in data["records"])

    async def test_frpm04_manager_can_view_history(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        """RBAC: Manager role has R access to maintenance history (§7)."""
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)
        await client.post(MAINT_URL, json={
            "vehicle_id": vehicle_id, "type": "Service", "interval_km": 5000,
        }, headers=headers_admin)

        resp = await client.get(
            MAINT_URL, headers={"Authorization": f"Bearer {manager_token}"}
        )
        assert resp.status_code == 200

    async def test_frpm04_driver_cannot_view_maintenance_history(
        self, client: AsyncClient, driver_token: str
    ):
        """RBAC: Driver must not access global maintenance history (§7)."""
        resp = await client.get(
            MAINT_URL, headers={"Authorization": f"Bearer {driver_token}"}
        )
        assert resp.status_code == 403
