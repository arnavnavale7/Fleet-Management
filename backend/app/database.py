"""
SQLAlchemy async engine + session factory.
All database access uses async sessions; no synchronous DB calls anywhere.
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# PlanetScale requires SSL; the connection string in .env should include
# ssl_verify_cert=true&ssl_verify_identity=true for production.
engine = create_async_engine(
    settings.database_url,
    echo=(settings.app_env == "development"),
    pool_pre_ping=True,
    pool_recycle=3600,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """
    Shared declarative base for all ORM models.
    Import this in every models.py file — do NOT create a second Base.
    """
    pass


async def get_db() -> AsyncSession:
    """
    FastAPI dependency that yields an async DB session per request
    and guarantees it is closed on exit (even on exception).

    Usage:
        @router.get("/")
        async def handler(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
