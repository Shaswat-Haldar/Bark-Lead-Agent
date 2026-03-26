from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.settings import get_settings


def _to_async_database_url(url: str) -> str:
    # Accepts sync-style URLs and normalizes to psycopg async driver.
    # Examples:
    # - postgresql+psycopg://... -> postgresql+psycopg://... (already ok for async engine)
    # - postgresql://... -> postgresql+psycopg://...
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


settings = get_settings()
engine = create_async_engine(_to_async_database_url(settings.database_url), pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session

