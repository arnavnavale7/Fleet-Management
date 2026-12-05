"""
Tests for Vehicle Acquisition — FR-VA-01, FR-VA-02, FR-VA-03.

Each test maps to a Given/When/Then acceptance criterion in the PRD (§8.1).
Test IDs are prefixed with the requirement ID so failures trace back to the PRD.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

VEHICLES_URL = "/api/v1/vehicles"

VALID_VEHICLE = {
    "registration_no": "MH12AB1234",
    "vin": "1HGCM82633A123456",
    "vehicle_type": "4W",
    "make": "Toyota",
    "model": "Innova",
    "year": 2022,
    "fuel_type": "Diesel",
    "purchase_date": "2022-01-15",
    "purchase_cost": 1800000.00,
    "color": "White",
}


# ===========================================================================
# FR-VA-01 — Register a new vehicle
# ===========================================================================

class TestFRVA01RegisterVehicle:

    async def test_frva01_admin_creates_vehicle_returns_201(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Admin is logged in.
        When:  POST /vehicles with valid registration, type, fuel_type.
        Then:  201 Created; Vehicle has status=InAcquisition.
        """
        resp = await client.post(
            VEHICLES_URL,
            json=VALID_VEHICLE,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["registration_no"] == "MH12AB1234"
        assert data["status"] == "InAcquisition"
        assert data["vehicle_id"] is not None

    async def test_frva01_vehicle_persisted_with_correct_fields(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Admin creates a vehicle.
        Then:  GET /vehicles/{id} returns same data; all submitted fields present.
        """
        create_resp = await client.post(
            VEHICLES_URL,
            json=VALID_VEHICLE,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        vehicle_id = create_resp.json()["vehicle_id"]

        get_resp = await client.get(
            f"{VEHICLES_URL}/{vehicle_id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["make"] == "Toyota"
        assert data["model"] == "Innova"
        assert data["year"] == 2022
        assert data["fuel_type"] == "Diesel"
        assert data["purchase_cost"] == 1800000.0

    async def test_frva01_audit_log_written_on_create(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ):
        """
        Given: Admin creates a vehicle.
        Then:  An AuditLog record with action='vehicle.create' exists in the DB.
        """
        from sqlalchemy import select
        from app.audit.models import AuditLog

        resp = await client.post(
            VEHICLES_URL,
            json=VALID_VEHICLE,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201
        vehicle_id = resp.json()["vehicle_id"]

        result = await db_session.execute(
            select(AuditLog).where(
                AuditLog.entity_type == "Vehicle",
                AuditLog.entity_id == vehicle_id,
                AuditLog.action == "vehicle.create",
            )
        )
        log = result.scalar_one_or_none()
        assert log is not None, "AuditLog entry must be written on vehicle creation (FR-AU-01)"
        assert log.before_state is None
        assert log.after_state["registration_no"] == "MH12AB1234"

    async def test_frva01_registration_no_normalised_to_uppercase(
        self, client: AsyncClient, admin_token: str
    ):
        """registration_no is stored uppercase regardless of submitted case."""
        payload = {**VALID_VEHICLE, "registration_no": "mh12ab9999"}
        resp = await client.post(
            VEHICLES_URL,
            json=payload,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201
        assert resp.json()["registration_no"] == "MH12AB9999"

    async def test_frva01_driver_cannot_create_vehicle(
        self, client: AsyncClient, driver_token: str
    ):
        """
        RBAC: Driver role must be denied vehicle creation (§7 matrix).
        """
        resp = await client.post(
            VEHICLES_URL,
            json=VALID_VEHICLE,
            headers={"Authorization": f"Bearer {driver_token}"},
        )
        assert resp.status_code == 403, "Driver must not be allowed to create vehicles"

    async def test_frva01_unauthenticated_request_rejected(self, client: AsyncClient):
        """No token → 403 (HTTPBearer returns 403 when header is absent)."""
        resp = await client.post(VEHICLES_URL, json=VALID_VEHICLE)
        assert resp.status_code in (401, 403)


# ===========================================================================
# FR-VA-02 — Prevent duplicate registration numbers
# ===========================================================================

class TestFRVA02DuplicateRegistration:

    async def test_frva02_duplicate_registration_returns_409(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given:  Vehicle MH12AB1234 already exists.
        When:   Admin submits another vehicle with registration MH12AB1234.
        Then:   409 Conflict; no new record is created.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}

        # First creation should succeed
        resp1 = await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers)
        assert resp1.status_code == 201

        # Second creation with same registration_no must fail
        resp2 = await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers)
        assert resp2.status_code == 409, resp2.text
        assert "already exists" in resp2.json()["detail"].lower()

    async def test_frva02_case_insensitive_duplicate_check(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Duplicate check is case-insensitive:
        MH12AB1234 and mh12ab1234 should be treated as the same registration.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}

        await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers)  # MH12AB1234

        payload_lower = {**VALID_VEHICLE, "registration_no": "mh12ab1234"}
        resp = await client.post(VEHICLES_URL, json=payload_lower, headers=headers)
        assert resp.status_code == 409, "Case-insensitive duplicate must be rejected"

    async def test_frva02_different_registration_allowed(
        self, client: AsyncClient, admin_token: str
    ):
        """Different registration_no should succeed even after a previous creation."""
        headers = {"Authorization": f"Bearer {admin_token}"}

        await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers)

        payload2 = {**VALID_VEHICLE, "registration_no": "DL01XY9999"}
        resp = await client.post(VEHICLES_URL, json=payload2, headers=headers)
        assert resp.status_code == 201


# ===========================================================================
# FR-VA-03 — Search and filter vehicles
# ===========================================================================

class TestFRVA03SearchFilter:

    async def _create_fleet(self, client: AsyncClient, headers: dict):
        """Helper — create 3 test vehicles for search/filter tests."""
        vehicles = [
            {**VALID_VEHICLE, "registration_no": "MH01AA0001", "fuel_type": "Petrol",
             "vehicle_type": "4W", "make": "Honda", "model": "City"},
            {**VALID_VEHICLE, "registration_no": "MH01AA0002", "fuel_type": "Diesel",
             "vehicle_type": "LCV", "make": "Tata", "model": "Ace"},
            {**VALID_VEHICLE, "registration_no": "GJ05BC9999", "fuel_type": "CNG",
             "vehicle_type": "2W", "make": "Hero", "model": "Splendor"},
        ]
        ids = []
        for v in vehicles:
            resp = await client.post(VEHICLES_URL, json=v, headers=headers)
            assert resp.status_code == 201, resp.text
            ids.append(resp.json()["vehicle_id"])
        return ids

    async def test_frva03_list_all_vehicles_returns_all(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: 3 vehicles exist.
        When:  GET /vehicles with no filters.
        Then:  All 3 returned; total == 3.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(VEHICLES_URL, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 3
        assert len(data["vehicles"]) == 3

    async def test_frva03_filter_by_registration_no(
        self, client: AsyncClient, admin_token: str
    ):
        """
        Given: Multiple vehicles.
        When:  Filter by registration_no=MH01AA0001.
        Then:  Exactly 1 result with that registration.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(
            VEHICLES_URL, params={"registration_no": "MH01AA0001"}, headers=headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["vehicles"][0]["registration_no"] == "MH01AA0001"

    async def test_frva03_filter_by_fuel_type(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When: Filter by fuel_type=Diesel.
        Then: Only Diesel vehicles returned.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(
            VEHICLES_URL, params={"fuel_type": "Diesel"}, headers=headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert all(v["fuel_type"] == "Diesel" for v in data["vehicles"])

    async def test_frva03_filter_by_vehicle_type(
        self, client: AsyncClient, admin_token: str
    ):
        """When: Filter by vehicle_type=LCV. Then: Only LCVs returned."""
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(
            VEHICLES_URL, params={"vehicle_type": "LCV"}, headers=headers
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 1
        assert resp.json()["vehicles"][0]["vehicle_type"] == "LCV"

    async def test_frva03_free_text_search_by_make(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When: search=Tata (free-text across make/model/registration/VIN).
        Then: Only Tata Ace returned.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(
            VEHICLES_URL, params={"search": "Tata"}, headers=headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["vehicles"][0]["make"] == "Tata"

    async def test_frva03_free_text_search_by_registration_prefix(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When: search=MH01 (partial match on registration_no).
        Then: Both MH01AA0001 and MH01AA0002 returned.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(
            VEHICLES_URL, params={"search": "MH01"}, headers=headers
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 2

    async def test_frva03_pagination_skip_limit(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When: skip=1, limit=1.
        Then: Exactly 1 vehicle returned; total still reflects full count.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(
            VEHICLES_URL, params={"skip": 1, "limit": 1}, headers=headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 3          # total count unchanged
        assert len(data["vehicles"]) == 1  # only 1 page

    async def test_frva03_manager_can_list_vehicles(
        self, client: AsyncClient, admin_token: str, manager_token: str
    ):
        """
        RBAC: Manager role must be able to read vehicles (§7 matrix).
        """
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers_admin)

        resp = await client.get(
            VEHICLES_URL,
            headers={"Authorization": f"Bearer {manager_token}"},
        )
        assert resp.status_code == 200

    async def test_frva03_driver_sees_only_assigned_vehicles(
        self, client: AsyncClient, admin_token: str, driver_token: str
    ):
        """
        RBAC: Driver must not see unassigned vehicles (§7 — Driver sees only own assigned).
        """
        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        headers_driver = {"Authorization": f"Bearer {driver_token}"}

        me_resp = await client.get("/api/v1/auth/me", headers=headers_driver)
        assert me_resp.status_code == 200
        driver_id = me_resp.json()["user_id"]

        # Unassigned vehicle should not be visible to the driver
        await client.post(VEHICLES_URL, json=VALID_VEHICLE, headers=headers_admin)
        resp = await client.get(VEHICLES_URL, headers=headers_driver)
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

        # Vehicle assigned to this driver should be visible
        assigned_vehicle = {
            **VALID_VEHICLE,
            "registration_no": "MH12CD5678",
            "vin": "1HGCM82633A004353",
            "assigned_driver_id": driver_id,
        }
        await client.post(VEHICLES_URL, json=assigned_vehicle, headers=headers_admin)

        resp = await client.get(VEHICLES_URL, headers=headers_driver)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["vehicles"][0]["registration_no"] == "MH12CD5678"

    async def test_frva03_empty_result_for_nonexistent_filter(
        self, client: AsyncClient, admin_token: str
    ):
        """
        When: search=ZZZnonexistent.
        Then: total=0, empty list — no error.
        """
        headers = {"Authorization": f"Bearer {admin_token}"}
        await self._create_fleet(client, headers)

        resp = await client.get(
            VEHICLES_URL, params={"search": "ZZZnonexistent"}, headers=headers
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 0
        assert resp.json()["vehicles"] == []
