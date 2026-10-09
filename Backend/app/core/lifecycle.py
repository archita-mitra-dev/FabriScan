"""Maruti FabriScan - Application Lifespan & Initialization Lifecycle.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import setup_logging, logger
from app.database.session import init_db, async_engine, AsyncSessionLocal
from app.services.authentication_service import AuthenticationService
from app.actuator.state_machine import actuator_coordinator


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handles startup initialization and graceful shutdown."""
    # 1. Initialize logging
    setup_logging(settings.LOG_LEVEL)
    logger.info("Starting Maruti FabriScan Backend [Environment: %s]", settings.APP_ENV)

    # 2. Initialize database schema & hypertable
    try:
        await init_db(async_engine)
        logger.info("Database schema validated and ready")
    except Exception as e:
        logger.error("Database initialization failed: %s", e)

    # 3. Seed default operational users if required
    try:
        async with AsyncSessionLocal() as session:
            auth_service = AuthenticationService(session)
            await auth_service.seed_default_users()
            await session.commit()
    except Exception as e:
        logger.warning("Default user seeding notice: %s", e)

    # 4. Connect actuator gateway
    try:
        await actuator_coordinator.gateway.connect()
    except Exception as e:
        logger.error("Failed to connect actuator gateway: %s", e)

    yield

    # Shutdown
    logger.info("Shutting down Maruti FabriScan Backend...")
    try:
        await actuator_coordinator.gateway.disconnect()
        await async_engine.dispose()
    except Exception as e:
        logger.error("Error during graceful shutdown: %s", e)
