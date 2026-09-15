import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
import bcrypt

from app.database import Base
from app.config import settings
from app.user.models import User, Role, RoleName

# Import all models to ensure they are registered with Base
import app.user.models
import app.vehicle.models
import app.audit.models
import app.trip.models
import app.fuel.models
import app.maintenance.models
import app.compliance.models
import app.cost.models
import app.disposal.models

async def seed_db():
    engine = create_async_engine(settings.database_url, echo=True)
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
        
    async_session = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        # Create roles
        roles = {}
        for role_name in RoleName:
            role = Role(name=role_name.value)
            session.add(role)
            roles[role_name.value] = role
        await session.flush()
        
        # Create users
        hashed_pw = bcrypt.hashpw("password123".encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        
        users_to_create = [
            ("admin@fleetmx.com", "Admin User", RoleName.ADMIN.value),
            ("accounts@fleetmx.com", "Accounts User", RoleName.ACCOUNTS.value),
            ("manager@fleetmx.com", "Manager User", RoleName.MANAGER.value),
            ("superadmin@fleetmx.com", "Super Admin", RoleName.SUPERADMIN.value),
        ]
        
        for email, name, role_name in users_to_create:
            user = User(
                email=email,
                name=name,
                password_hash=hashed_pw,
                role_id=roles[role_name].role_id
            )
            session.add(user)
            
        await session.commit()
    print("Database seeded successfully with admin@fleetmx.com, accounts@fleetmx.com, manager@fleetmx.com, superadmin@fleetmx.com. Password: password123")

if __name__ == "__main__":
    asyncio.run(seed_db())
