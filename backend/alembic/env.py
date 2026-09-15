"""
Alembic migration environment — async SQLAlchemy setup.

Key differences from the default alembic/env.py:
 - Uses AsyncEngine (required for aiomysql / PlanetScale).
 - Reads DATABASE_URL from environment via app.config.settings
   (never hardcoded here).
 - target_metadata is set to Base.metadata so autogenerate works.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings
from app.database import Base

# ── Import all models so Base.metadata is fully populated ────────────────────
# Add new model imports here as modules are built.
import app.user.models        # noqa: F401  (User, Role, Driver, RefreshToken)
import app.vehicle.models     # noqa: F401  (Vehicle)
import app.audit.models       # noqa: F401  (AuditLog)
import app.trip.models        # noqa: F401  (Trip)
import app.fuel.models        # noqa: F401  (FuelEntry)
import app.maintenance.models # noqa: F401  (Maintenance)
import app.compliance.models  # noqa: F401  (Compliance, Document)
import app.cost.models        # noqa: F401  (Cost)
import app.disposal.models    # noqa: F401  (Disposal, ApprovalRequest)

# ── Alembic config ────────────────────────────────────────────────────────────
config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


# ── Offline migrations (generate SQL without DB connection) ───────────────────
def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


# ── Online migrations (connect to DB and apply) ───────────────────────────────
def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine = create_async_engine(settings.database_url)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
