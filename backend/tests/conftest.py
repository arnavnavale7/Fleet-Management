"""
Shared pytest fixtures — in-memory SQLite database + FastAPI test client.

Uses SQLite (aiosqlite) for tests so no PlanetScale connection is required.
SQLite is schema-compatible with the models for testing purposes.
"""

import os
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# ── Set env vars BEFORE importing the app ────────────────────────────────────
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-not-for-production")

from app.database import Base, get_db
from app.main import app as fastapi_app

# Import all models so Base.metadata is populated for create_all
import app.user.models      # noqa: F401
import app.vehicle.models   # noqa: F401
import app.audit.models     # noqa: F401

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    bind=test_engine, class_=AsyncSession, expire_on_commit=False
)


@pytest.fixture(scope="function", autouse=True)
async def setup_db():
    """Create all tables before each test and drop after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db_session():
    """Yield a test DB session."""
    async with TestSessionLocal() as session:
        yield session


async def _override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


fastapi_app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture
async def client():
    """AsyncClient backed by the FastAPI app with the test DB injected."""
    async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url="http://test") as c:
        yield c


# ---------------------------------------------------------------------------
# Convenience: seed the 5 roles and create an Admin user, return a token
# ---------------------------------------------------------------------------

@pytest.fixture
async def admin_token(client: AsyncClient, db_session: AsyncSession):
    """Seed roles, register an Admin user, and return a valid JWT access token."""
    from app.user.models import Role, RoleName

    # Seed roles
    for role_name in RoleName:
        db_session.add(Role(name=role_name, is_system_role=True))
    await db_session.commit()

    # Register Admin
    resp = await client.post("/api/v1/auth/register", json={
        "name": "Test Admin",
        "email": "admin@example.com",
        "password": "Passw0rd!",
        "role_name": "Admin",
    })
    assert resp.status_code == 201, resp.text

    # Login
    resp = await client.post("/api/v1/auth/login", json={
        "email": "admin@example.com",
        "password": "Passw0rd!",
    })
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
async def manager_token(client: AsyncClient, db_session: AsyncSession):
    """Seed roles (if not already done), register a Manager, return JWT."""
    from sqlalchemy import select
    from app.user.models import Role, RoleName

    result = await db_session.execute(select(Role))
    if not result.scalars().all():
        for role_name in RoleName:
            db_session.add(Role(name=role_name, is_system_role=True))
        await db_session.commit()

    resp = await client.post("/api/v1/auth/register", json={
        "name": "Test Manager",
        "email": "manager@example.com",
        "password": "Passw0rd!",
        "role_name": "Manager",
    })
    assert resp.status_code == 201, resp.text

    resp = await client.post("/api/v1/auth/login", json={
        "email": "manager@example.com",
        "password": "Passw0rd!",
    })
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
async def driver_token(client: AsyncClient, db_session: AsyncSession):
    """Seed roles (if needed), register a Driver, return JWT."""
    from sqlalchemy import select
    from app.user.models import Role, RoleName

    result = await db_session.execute(select(Role))
    if not result.scalars().all():
        for role_name in RoleName:
            db_session.add(Role(name=role_name, is_system_role=True))
        await db_session.commit()

    resp = await client.post("/api/v1/auth/register", json={
        "name": "Test Driver",
        "email": "driver@example.com",
        "password": "Passw0rd!",
        "role_name": "Driver",
        "license_no": "MH1234567",
    })
    assert resp.status_code == 201, resp.text

    resp = await client.post("/api/v1/auth/login", json={
        "email": "driver@example.com",
        "password": "Passw0rd!",
    })
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
