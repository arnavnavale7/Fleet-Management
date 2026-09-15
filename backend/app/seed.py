"""
Seed script — inserts the 5 default system roles if they don't already exist.
Run once after running `alembic upgrade head`:

    python -m app.seed
"""

import asyncio
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.user.models import Role, RoleName


async def seed_roles() -> None:
    async with AsyncSessionLocal() as db:
        for role_name in RoleName:
            result = await db.execute(select(Role).where(Role.name == role_name))
            if not result.scalar_one_or_none():
                db.add(Role(name=role_name, is_system_role=True))
                print(f"  ✓ Created role: {role_name.value}")
            else:
                print(f"  · Role already exists: {role_name.value}")
        await db.commit()
    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(seed_roles())
