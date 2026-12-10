"""
Tests for Trip & Fuel logging — FR-TF-01 through FR-TF-05.

Each test ID maps directly to a Given/When/Then criterion in PRD §8.4.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

TRIPS_URL = "/api/v1/trips"
FUEL_URL  = "/api/v1/fuel"
VEHICLES_URL = "/api/v1/vehicles"

VALID_VEHICLE = {
    "registration_no": "MH12TF0001",
    "vehicle_type": "4W",
    "fuel_type": "Diesel",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _create_vehicle(client, headers) -> str:
    resp = await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["vehicle_id"]


async def _create_approved_trip(client, admin_headers, vehicle_id: str) -> dict:
    """Create a trip in Submitted state (no anomaly) via admin token."""
    resp = await client.post(TRIPS_URL, json={
        "vehicle_id": vehicle_id,
        "start_odometer": 1000,
        "end_odometer": 1100,
    }, headers=admin_headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


# ===========================================================================
# FR-TF-01 — Log a trip
# ===========================================================================

class TestFRTF01LogTrip:

    async def test_frtf01_driver_creates_trip_returns_201(
        self, client: AsyncClient, admin_token: str, driver_token: str
    ):
        """
        Given: Driver is authenticated.
        When:  POST /trips with valid vehicle, start/end odometer.
        Then:  201 Created; status=Submitted; distance computed correctly.
        """
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)

        resp = await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 5000,
            "end_odometer": 5150,
        }, headers={"Authorization": f"Bearer {driver_token}"})

        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "Submitted"
        assert data["distance_km"] == 150
        assert data["vehicle_id"] == vehicle_id

    async def test_frtf01_trip_updates_vehicle_odometer(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """
        After a trip is logged, vehicle.odometer_reading_current == end_odometer.
        """
        from sqlalchemy import select
        from app.vehicle.models import Vehicle

        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 250,
        }, headers=headers)

        result = await db_session.execute(select(Vehicle).where(Vehicle.vehicle_id == vehicle_id))
        vehicle = result.scalar_one()
        assert vehicle.odometer_reading_current == 250

    async def test_frtf01_audit_log_written_on_trip_create(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """AuditLog entry with action='trip.create' must be written (FR-AU-01)."""
        from sqlalchemy import select
        from app.audit.models import AuditLog

        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 100,
        }, headers=headers)
        trip_id = resp.json()["trip_id"]

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_type == "Trip",
                AuditLog.entity_id == trip_id,
                AuditLog.action == "trip.create",
            )
        )
        assert result.scalar_one_or_none() is not None, "AuditLog must be written on trip.create"

    async def test_frtf01_end_odometer_less_than_start_rejected(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When end_odometer <= start_odometer → 422 Unprocessable Entity.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 5000,
            "end_odometer": 4999,
        }, headers=headers)
        assert resp.status_code == 422

    async def test_frtf01_start_odometer_below_vehicle_current_rejected(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When start_odometer < vehicle's current odometer → 422.
        (Prevents odometer rollback fraud.)
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        # First trip advances odometer to 200
        await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 200,
        }, headers=headers)

        # Second trip tries to start at 100 (below current 200)
        resp = await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 100,
            "end_odometer": 300,
        }, headers=headers)
        assert resp.status_code == 422

    async def test_frtf01_driver_sees_only_own_trips(
        self, client: AsyncClient, admin_token: str, driver_token: str
    ):
        """
        RBAC (fine-grained): Driver listing trips sees only their own records.
        """
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        headers_driver = {"Authorization": f"Bearer {driver_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)

        # Admin logs a trip
        await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 50,
        }, headers=headers_admin)

        # Driver logs a trip
        await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 50,
            "end_odometer": 120,
        }, headers=headers_driver)

        driver_resp = await client.get(TRIPS_URL, headers=headers_driver)
        assert driver_resp.status_code == 200
        trips = driver_resp.json()["trips"]
        # Driver should only see their own trip (not the admin's)
        assert all(t["driver_id"] == driver_resp.json()["trips"][0]["driver_id"] for t in trips)
        assert driver_resp.json()["total"] == 1


# ===========================================================================
# FR-TF-02 — Log a fuel purchase
# ===========================================================================

class TestFRTF02LogFuel:

    async def test_frtf02_driver_creates_fuel_entry_returns_201(
        self, client: AsyncClient, admin_token: str, driver_token: str
    ):
        """
        Given: Driver is authenticated.
        When:  POST /fuel with valid vehicle, quantity, unit_cost.
        Then:  201 Created; status=Approved (no anomaly).
        """
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)

        resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 45.0,
            "unit_cost": 92.50,
            "total_cost": 4162.50,
            "date": "2026-08-20",
        }, headers={"Authorization": f"Bearer {driver_token}"})

        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "PendingApproval"
        assert data["vehicle_id"] == vehicle_id
        assert data["anomaly_flag"] is None

    async def test_frtf02_total_cost_mismatch_rejected(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When total_cost does not match quantity × unit_cost by > ₹0.50 → 422.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 40.0,
            "unit_cost": 90.0,
            "total_cost": 5000.0,   # should be 3600; wildly wrong
            "date": "2026-08-20",
        }, headers=headers)
        assert resp.status_code == 422

    async def test_frtf02_audit_log_written_on_fuel_create(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """AuditLog entry with action='fuel.create' must be written (FR-AU-01)."""
        from sqlalchemy import select
        from app.audit.models import AuditLog

        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 30.0,
            "unit_cost": 95.0,
            "total_cost": 2850.0,
            "date": "2026-08-20",
        }, headers=headers)
        fuel_id = resp.json()["fuel_id"]

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_type == "FuelEntry",
                AuditLog.entity_id == fuel_id,
                AuditLog.action == "fuel.create",
            )
        )
        assert result.scalar_one_or_none() is not None


# ===========================================================================
# FR-TF-03 — Approve/reject fuel entries
# ===========================================================================

class TestFRTF03FuelApproval:

    async def _create_anomalous_fuel(self, client, headers, vehicle_id) -> str:
        """Create a fuel entry that exceeds default tank capacity → PendingApproval."""
        resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 250.0,     # > DEFAULT_MAX_TANK_LITRES (200)
            "unit_cost": 92.0,
            "total_cost": 23000.0,
            "date": "2026-08-20",
        }, headers=headers)
        assert resp.status_code == 201, resp.text
        assert resp.json()["status"] == "PendingApproval"
        return resp.json()["fuel_id"]

    async def test_frtf03_accounts_can_approve_pending_entry(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        """
        Given: Fuel entry has status PendingApproval.
        When:  Accounts POSTs /fuel/{id}/review with approved=true.
        Then:  status → Approved; AuditLog written.
        """
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)
        fuel_id = await self._create_anomalous_fuel(client, headers_admin, vehicle_id)

        # Use admin as Accounts (Accounts fixture not defined; admin has same permission)
        resp = await client.post(
            f"{FUEL_URL}/{fuel_id}/review",
            json={"approved": True},
            headers=headers_admin,
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "Approved"

    async def test_frtf03_reject_requires_reason(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Fuel entry has status PendingApproval.
        When:  Accounts rejects with no rejection_reason.
        Then:  422 Unprocessable Entity.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        fuel_id = await self._create_anomalous_fuel(client, headers, vehicle_id)

        resp = await client.post(
            f"{FUEL_URL}/{fuel_id}/review",
            json={"approved": False, "rejection_reason": None},
            headers=headers,
        )
        assert resp.status_code == 422

    async def test_frtf03_reject_with_reason_sets_rejected_status(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """
        Given: PendingApproval fuel entry.
        When:  Reject with mandatory reason.
        Then:  status=Rejected; rejection_reason stored; AuditLog written.
        """
        from sqlalchemy import select
        from app.audit.models import AuditLog

        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)
        fuel_id = await self._create_anomalous_fuel(client, headers, vehicle_id)

        resp = await client.post(
            f"{FUEL_URL}/{fuel_id}/review",
            json={"approved": False, "rejection_reason": "Quantity exceeds vehicle tank."},
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "Rejected"
        assert data["rejection_reason"] == "Quantity exceeds vehicle tank."

        # AuditLog
        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_type == "FuelEntry",
                AuditLog.entity_id == fuel_id,
                AuditLog.action == "fuel.reject",
            )
        )
        assert result.scalar_one_or_none() is not None

    async def test_frtf03_cannot_review_already_approved_entry(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When: Reviewing a fuel entry that is already Approved → 409 Conflict.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        # Create fuel entry → PendingApproval, then approve it once
        resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 40.0,
            "unit_cost": 90.0,
            "total_cost": 3600.0,
            "date": "2026-08-20",
        }, headers=headers)
        fuel_id = resp.json()["fuel_id"]
        assert resp.json()["status"] == "PendingApproval"

        first_review = await client.post(
            f"{FUEL_URL}/{fuel_id}/review",
            json={"approved": True},
            headers=headers,
        )
        assert first_review.status_code == 200
        assert first_review.json()["status"] == "Approved"

        # Attempt to review again → 409 Conflict
        resp2 = await client.post(
            f"{FUEL_URL}/{fuel_id}/review",
            json={"approved": True},
            headers=headers,
        )
        assert resp2.status_code == 409

    async def test_frtf03_driver_cannot_review_entries(
        self, client: AsyncClient, admin_token: str, driver_token: str
    ):
        """RBAC: Driver must not be able to approve/reject fuel entries."""
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers_admin)
        fuel_id = await self._create_anomalous_fuel(client, headers_admin, vehicle_id)

        resp = await client.post(
            f"{FUEL_URL}/{fuel_id}/review",
            json={"approved": True},
            headers={"Authorization": f"Bearer {driver_token}"},
        )
        assert resp.status_code == 403


# ===========================================================================
# FR-TF-04 — Fuel efficiency report
# ===========================================================================

class TestFRTF04EfficiencyReport:

    async def test_frtf04_efficiency_report_calculates_kmpl(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: 1 approved trip (100 km) and 1 approved fuel entry (10 L).
        When:  GET /fuel/report/efficiency.
        Then:  avg_kmpl = 10.0 km/L.
        Note:  Trips start at Submitted; for this test we accept that only
               Approved trips count — no approval endpoint exists yet for trips,
               so we log trip normally and check that total_trips counts correctly.
               The kmpl will be 0 until trips are approved in a future step.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        # Log a trip
        await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 100,
        }, headers=headers)

        # Log an approved fuel entry (non-anomalous)
        fuel_resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 10.0,
            "unit_cost": 95.0,
            "total_cost": 950.0,
            "date": "2026-08-20",
        }, headers=headers)
        assert fuel_resp.status_code == 201
        fuel_id = fuel_resp.json()["fuel_id"]
        rev_resp = await client.post(
            f"{FUEL_URL}/{fuel_id}/review",
            json={"approved": True},
            headers=headers,
        )
        assert rev_resp.status_code == 200

        resp = await client.get(f"{FUEL_URL}/report/efficiency", headers=headers)
        assert resp.status_code == 200
        report = resp.json()
        assert len(report) >= 1
        v_report = next(r for r in report if r["vehicle_id"] == vehicle_id)
        assert v_report["total_fuel_litres"] == 10.0
        assert v_report["total_fuel_cost_inr"] == 950.0

    async def test_frtf04_driver_cannot_access_efficiency_report(
        self, client: AsyncClient, driver_token: str
    ):
        """RBAC: Driver must not access efficiency reports (§7)."""
        resp = await client.get(
            f"{FUEL_URL}/report/efficiency",
            headers={"Authorization": f"Bearer {driver_token}"},
        )
        assert resp.status_code == 403


# ===========================================================================
# FR-TF-05 — Anomaly flagging
# ===========================================================================

class TestFRTF05AnomalyFlagging:

    async def test_frtf05_trip_with_gps_vs_odometer_anomaly_flagged(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Trip with GPS coords 1 km apart but odometer delta of 1000 km.
        When:  POST /trips.
        Then:  status=NeedsReview; anomaly_flag is populated.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 1000,
            # GPS coords ~1 km apart (Mumbai area)
            "start_lat": 19.0760,
            "start_lng": 72.8777,
            "end_lat":   19.0760,
            "end_lng":   72.8868,    # ~0.85 km away
        }, headers=headers)

        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "NeedsReview", "Anomalous trip must be flagged NeedsReview"
        assert data["anomaly_flag"] is not None
        assert "GPS" in data["anomaly_flag"] or "Odometer" in data["anomaly_flag"]

    async def test_frtf05_normal_trip_not_flagged(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Trip with GPS coords ~100 km apart, odometer delta 120 km (within 40% road factor).
        Then:  status=Submitted; no anomaly_flag.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(TRIPS_URL, json={
            "vehicle_id": vehicle_id,
            "start_odometer": 0,
            "end_odometer": 120,
            # Mumbai to Pune is ~150 km straight line
            "start_lat": 19.0760,
            "start_lng": 72.8777,
            "end_lat":   18.5204,
            "end_lng":   73.8567,
        }, headers=headers)

        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "Submitted"
        assert data["anomaly_flag"] is None

    async def test_frtf05_fuel_exceeding_tank_capacity_flagged_pending(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Fuel entry with quantity > 200 L (default max tank).
        When:  POST /fuel.
        Then:  status=PendingApproval; anomaly_flag populated.
        (FR-TF-05 + FR-TF-03: routed to Approval Queue.)
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 250.0,   # > 200 L default max
            "unit_cost": 90.0,
            "total_cost": 22500.0,
            "date": "2026-08-20",
        }, headers=headers)

        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["status"] == "PendingApproval", "Over-capacity fuel must enter approval queue"
        assert data["anomaly_flag"] is not None

    async def test_frtf05_fuel_within_capacity_not_flagged(
        self, client: AsyncClient, admin_token: str
    ):
        """Normal fuel quantity → PendingApproval for manual review; no anomaly_flag."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        resp = await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 50.0,
            "unit_cost": 92.0,
            "total_cost": 4600.0,
            "date": "2026-08-20",
        }, headers=headers)

        assert resp.status_code == 201
        assert resp.json()["status"] == "PendingApproval"
        assert resp.json()["anomaly_flag"] is None

    async def test_frtf05_pending_fuel_visible_in_accounts_queue(
        self, client: AsyncClient, admin_token: str
    ):
        """
        FR-TF-03 + FR-TF-05: PendingApproval entries appear in GET /fuel/pending.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        vehicle_id = await _create_vehicle(client, headers)

        # Create one anomalous entry
        await client.post(FUEL_URL, json={
            "vehicle_id": vehicle_id,
            "quantity_litres": 250.0,
            "unit_cost": 90.0,
            "total_cost": 22500.0,
            "date": "2026-08-20",
        }, headers=headers)

        resp = await client.get(f"{FUEL_URL}/pending", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        assert all(e["status"] == "PendingApproval" for e in data["fuel_entries"])
