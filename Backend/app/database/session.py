"""Maruti FabriScan - Database Session & Connection Pooling Management.
Uses SQLAlchemy 2.0 async engine with connection pooling and health checking.
"""

from typing import AsyncGenerator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.core.config import settings
from app.core.logging import logger
from app.models.base import Base

# Engine configuration parameters
engine_kwargs = {
    "echo": False,
}

if "sqlite" in settings.DATABASE_URL:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs.update({
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "pool_timeout": settings.DB_POOL_TIMEOUT,
        "pool_recycle": settings.DB_POOL_RECYCLE,
        "pool_pre_ping": True,
    })

async_engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for obtaining an isolated async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db(engine=async_engine) -> None:
    """Initializes tables and configures TimescaleDB hypertable if running on PostgreSQL."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # Attempt to create TimescaleDB hypertable on PostgreSQL
        if "postgresql" in str(engine.url):
            try:
                # Enable TimescaleDB extension if permitted
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;"))
                # Convert inspection_logs into hypertable
                await conn.execute(text(
                    "SELECT create_hypertable('inspection_logs', 'timestamp', if_not_exists => TRUE);"
                ))
                logger.info("TimescaleDB hypertable 'inspection_logs' initialized successfully")
            except Exception as e:
                logger.warning("TimescaleDB extension or hypertable setup notice: %s", e)
